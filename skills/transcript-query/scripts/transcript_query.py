#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.0"]
# ///
"""transcript の lake を DuckDB で直接読み、成果物を出力先へ書いて path と件数 meta を返す。

lake の on-disk 形式は入力元ごとの adapter (`scripts/sources/`・`sql/<入力元>.sql`・`schemas/<入力元>.json`) だけが知る。
本 script は lake を読み取り専用で開き、照合と実行と書き出しだけを持ち、入力元の名前で分岐しない。

invariant:
1. named query は schema snapshot の照合を通らなければ答えを返さない。ad-hoc の問いは止めずに照合の結果を meta に載せる
2. DuckDB は lake の外を読めず、どこにも書けない。設定は lake の中への書き出しを塞がないので、
   問いは 1 本の SELECT に限る
3. 成果物の本体を stdout に出さない。出力 dir は 0700 で、他人の dir や symlink には書かない
4. 劣化の件数は成果物と同じ母集団で数える。期間で file を絞る問いは、絞った後の file で数え、読まなかった数を別の欄で返す
5. 失敗の本文に lake の値を載せない (値を引用しない種類の失敗だけ DuckDB の文言を返す)
6. lake に読める transcript が無ければ、理由を返して止まる
7. named query は問いが宣言した条件だけを受け、宣言の無い名前と必須の条件の欠けは lake を読む前に止める

stdout は 1 個の JSON。exit 0 = 答えた / 1 = 止まった。
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib
import json
import math
import os
import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

import duckdb

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

from named_queries import session_reads  # noqa: E402
from named_query import ALL_POPULATION, RECOVERY, NamedQuery, QueryRun, Stopped, Window  # noqa: E402
from named_query import resolve_repo as _resolve_repo  # noqa: E402
from sources import agy, claude, codex  # noqa: E402
from sources.base import SQL_DIR, TranscriptSource  # noqa: E402

SKILL_DIR = SCRIPTS_DIR.parent
NAMED_QUERIES_DIR = SCRIPTS_DIR / "named_queries"
SOURCES: dict[str, TranscriptSource] = {source.name: source for source in (claude.SOURCE, codex.SOURCE, agy.SOURCE)}
# adapter の SQL の前後に読む SQL。前は adapter と共有する道具、後は port だけを読む入力元を問わない view
PRELUDE_SQL = SQL_DIR / "prelude.sql"
COMMON_SQL = SQL_DIR / "common.sql"

OUTPUT_ROOT = Path("/tmp")
# spill を無効にするので、超えた問いは失敗する
MEMORY_LIMIT = "4GB"
# 問いの途中で読む file が消えたときの試行の回数 (最初の 1 回を含む)。掃除が続いても止まり方が決まる
LAKE_CHANGE_ATTEMPTS = 3
# mtime を秒に丸める file system や複写がある。丸めた mtime でも、その秒に書いた record を期間の外にしない
MTIME_ROUNDING_SECONDS = 1


def _load_named_queries() -> dict[str, NamedQuery]:
    """`named_queries/<名前>.py` の `QUERY` を集める。`_` で始まる file は問いの部品で、問いではない。

    呼び出し名は file 名の `_` を `-` にしたもの。消費者が実在する問いだけを足す。
    """
    return {path.stem.replace("_", "-"): importlib.import_module(f"named_queries.{path.stem}").QUERY
            for path in sorted(NAMED_QUERIES_DIR.glob("[!_]*.py"))}


NAMED_QUERIES = _load_named_queries()


def _walk_lake(lake: Path) -> tuple[list[dict], list[str]]:
    """lake の file の一覧と、中へ入れなかった dir。読めるかはここで確かめる。

    symlink は読めない file と dir に数える。DuckDB は symlink の先が lake の外だと問い全体を拒むので、読む一覧に
    入れない。dir の symlink は `os.walk` が黙って降りないので、ここで拾う。
    """
    unreadable_dirs: list[str] = []
    entries = []
    for root, dirs, names in os.walk(lake, onerror=lambda error: unreadable_dirs.append(error.filename)):
        unreadable_dirs.extend(os.path.join(root, name) for name in dirs if os.path.islink(os.path.join(root, name)))
        for name in names:
            if not name.endswith((".jsonl", ".json")):
                continue
            path = os.path.join(root, name)
            try:
                info = os.lstat(path)
            except OSError:
                info = None
            entries.append({
                "path": path,
                "rel": os.path.relpath(path, lake),
                "readable": info is not None and stat.S_ISREG(info.st_mode) and os.access(path, os.R_OK),
                "size_bytes": info.st_size if info else 0,
                # symlink など通常の file でないものの mtime は、中身の更新を表さない
                "mtime": info.st_mtime if info and stat.S_ISREG(info.st_mode) else None,
            })
    return entries, [os.path.relpath(path, lake) for path in unreadable_dirs]


def _ended_before(entry: dict, since: float) -> bool:
    """transcript が期間の始まりより前に更新を終えたか。その後に書いた record は無いので、時刻の欠けた record も期間の外。

    subagent の meta は除かない — 形式の照合は窓を問わず全 meta で見る。
    """
    return (entry["path"].endswith(".jsonl") and entry["mtime"] is not None
            and entry["mtime"] < since - MTIME_ROUNDING_SECONDS)


def _sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _lock_down(con: duckdb.DuckDBPyConnection, lake: Path) -> None:
    """lake の読み込みだけを残す。spill は prompt の本文を一時 dir に出すので無効にする。"""
    for statement in (
        f"SET allowed_directories=[{_sql_string(str(lake))}]",
        "SET temp_directory=''",
        "SET enable_external_access=false",
        "SET lock_configuration=true",
    ):
        con.execute(statement)


def _prepare_repo_table(con: duckdb.DuckDBPyConnection, sql: str) -> None:
    """問いが repo を読むときだけ、record の cwd を repo へ解決した表を 1 度作る。

    git は DuckDB の中から呼べない (Python の関数を登録すると numpy が要り、取得する量が増える)。
    """
    if "lake_cwd_repo" not in sql or con.execute(
            "SELECT 1 FROM duckdb_tables() WHERE table_name = 'lake_cwd_repo'").fetchone():
        return
    cwds = [row[0] for row in con.execute("SELECT DISTINCT cwd FROM lake_port_session WHERE cwd <> ''").fetchall()]
    resolved = [_resolve_repo(cwd) for cwd in cwds]
    con.execute(
        "CREATE TEMP TABLE lake_cwd_repo AS "
        "SELECT unnest(?::VARCHAR[]) AS cwd, unnest(?::VARCHAR[]) AS repo, unnest(?::VARCHAR[]) AS unresolved_cause",
        [cwds, [r["repo"] for r in resolved], [r["cause"] for r in resolved]])


def _named_session(lake: Path, transcript: str) -> str:
    """名指しされた transcript の lake からの相対 path から `.jsonl` を外す。lake の外は読まない。"""
    path = Path(transcript).expanduser().resolve()
    if path.suffix != ".jsonl" or not path.is_relative_to(lake):
        raise Stopped("bad_argument", f"transcript は {lake} の下の .jsonl を渡してください")
    return str(path.relative_to(lake).with_suffix(""))


def _check_named_agent(con: duckdb.DuckDBPyConnection, unreadable_dirs: int) -> None:
    """名指しした agent id の subagent の transcript が lake にちょうど 1 つあり、読めることを確かめる。

    lake_file は view が名指しの id に絞ってある。`cause` は呼び出し元が取り出せなかった理由を数え分けるための区分で、
    渡した id の誤りと置き場の重なりと権限を分ける。読めない dir があれば、その下にあるかを確かめられないので
    無いとは言わない。
    """
    readable = [row[0] for row in con.execute(
        "SELECT readable FROM lake_file WHERE transcript_kind = 'subagent'").fetchall()]
    if not readable and unreadable_dirs:
        raise Stopped("agent_transcript_unavailable", "agent id に当たる subagent の transcript が見つからず、lake に"
                      "読めない dir があるので、その下にあるかを確かめられません", cause="transcript_unreadable",
                      unreadable_dirs=unreadable_dirs)
    if not readable:
        raise Stopped("agent_transcript_unavailable", "agent id に当たる subagent の transcript が lake にありません。"
                      "Agent tool の結果が返した agentId をそのまま渡したか確かめてください", cause="transcript_missing")
    if len(readable) > 1:
        raise Stopped("agent_transcript_unavailable", "同じ agent id の subagent の transcript が複数あり、どれの返答か"
                      "決められません", cause="transcript_ambiguous", transcripts=len(readable))
    if not readable[0]:
        raise Stopped("agent_transcript_unavailable", "agent id に当たる subagent の transcript を読めません"
                      " (権限が無いか symlink)", cause="transcript_unreadable")


def _lake_identity(lake: Path) -> tuple[tuple[int, int], ...]:
    """探索先とその祖先を識別し、途中で symlink に変わった経路を拒む。"""
    identity = []
    for path in (*reversed(lake.parents), lake):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise OSError(f"{path} が symlink に変わりました")
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(str(path))
        identity.append((info.st_dev, info.st_ino))
    return tuple(identity)


@dataclass(frozen=True)
class _LakeSelection:
    path: Path
    identity: tuple[tuple[int, int], ...] | Stopped

    @classmethod
    def capture(cls, lake: Path, source: TranscriptSource) -> _LakeSelection:
        # 引数や問いの検証が先に止まれるように、探索先のエラーは verify まで保つ。
        try:
            identity = _lake_identity(lake)
        except (FileNotFoundError, NotADirectoryError):
            return cls(lake, Stopped(
                "lake_missing", f"{lake} に lake がありません。--lake または {source.product} の設定を確かめてください"))
        except OSError as error:
            return cls(lake, _lake_unreadable(lake, error.strerror or str(error)))
        return cls(lake, identity)

    def verify(self) -> None:
        if isinstance(self.identity, Stopped):
            raise self.identity
        try:
            unchanged = _lake_identity(self.path) == self.identity
        except OSError as error:
            raise _lake_unreadable(self.path, str(error)) from error
        if not unchanged:
            raise _lake_unreadable(self.path, "探索先か祖先のディレクトリが変わりました")
        if not os.access(self.path, os.R_OK | os.X_OK):
            raise _lake_unreadable(self.path, "ディレクトリの読み取りか検索に必要な権限がありません")


def open_lake(selection: Path | _LakeSelection, population: tuple[str, ...], transcript: str | None = None,
              agent: str | None = None, session: str | None = None,
              source: TranscriptSource = claude.SOURCE, since: float | None = None) -> tuple[duckdb.DuckDBPyConnection, list[dict], int]:
    """読み取り専用で固めた接続に view を載せる。母集団は接続ごとに決め、`transcript` はそれを 1 session に、
    `agent` は 1 つの subagent の transcript に絞る。`session` は session id で、`transcript` の代わりに 1 session に絞る。
    `selection` は呼び出し元が選んだ探索先。`since` を渡すと、それより前に更新を終えた transcript を一覧から外し、
    外した数を変数 `files_outside_window` に置く。"""
    adapter = source
    if isinstance(selection, Path):
        selection = _LakeSelection.capture(selection, source)
    lake = selection.path
    selection.verify()
    entries, dirs = _walk_lake(lake)
    selection.verify()
    if "." in dirs:
        raise _lake_unreadable(lake)
    outside = None
    if since is not None:
        listed = len(entries)
        entries = [e for e in entries if not _ended_before(e, since)]
        outside = listed - len(entries)
    if session is not None:
        transcript = adapter.resolve_session(lake, session) or transcript
    if agent is not None and not re.fullmatch(r"[^/\s]+", agent):
        raise Stopped("bad_argument", "agent id は Agent tool の結果が返した agentId を空白と / を含めずに渡してください")
    named_session = None if transcript is None else _named_session(lake, transcript)
    con = duckdb.connect(config={"memory_limit": MEMORY_LIMIT, "threads": str(adapter.threads)})
    _lock_down(con, lake)
    con.execute(
        "CREATE TEMP TABLE lake_entry AS "
        "SELECT unnest(?) AS path, unnest(?) AS rel, unnest(?) AS readable, unnest(?) AS size_bytes",
        [[e["path"] for e in entries], [e["rel"] for e in entries],
         [e["readable"] for e in entries], [e["size_bytes"] for e in entries]])
    con.execute("SET VARIABLE population = ?", [list(population)])
    con.execute("SET VARIABLE named_session = ?::VARCHAR", [named_session])
    con.execute("SET VARIABLE named_session_id = ?::VARCHAR", [session])
    con.execute("SET VARIABLE named_agent = ?::VARCHAR", [agent])
    con.execute("SET VARIABLE lake_root_length = ?", [len(str(lake))])
    con.execute("SET VARIABLE unreadable_lake_dirs = ?::VARCHAR[]", [dirs])
    con.execute("SET VARIABLE files_outside_window = ?::BIGINT", [outside])
    for name, value in adapter.variables().items():
        con.execute(f"SET VARIABLE {name} = ?", [value])
    adapter.prepare_connection(con, lake)
    try:
        for sql in (PRELUDE_SQL, adapter.sql, COMMON_SQL):
            con.execute(sql.read_text(encoding="utf-8"))
    except duckdb.IOException as error:
        changed = _lake_change(error, con)
        if changed is None:
            raise
        raise changed from error
    except duckdb.OutOfMemoryException as error:
        raise _stop_on_query_failure(error) from error
    except duckdb.InvalidInputException as error:
        if "ambiguous_session" in str(error):
            raise Stopped("bad_argument",
                          f"session id に当たる母集団 {list(population)} の {adapter.transcript_noun} が 1 つに決まりません") from error
        if "lake_empty" not in str(error):
            raise
        if named_session is None and agent is None:
            if outside:
                # 期間で外さなくても読める transcript が無ければ、この呼び出しが lake_empty で止まる
                open_lake(selection, population, transcript, agent, session, source)[0].close()
                raise _empty_window() from error
            raise Stopped("lake_empty", f"{lake} に母集団 {list(population)} の読める {adapter.transcript_noun} がありません") from error
    if named_session is not None and con.execute(
            "SELECT 1 FROM lake_file WHERE readable AND transcript_kind = 'main' AND rel = ?",
            [named_session + ".jsonl"]).fetchone() is None:
        raise Stopped("bad_argument", f"{transcript} は lake の読める main の transcript ではありません")
    unreadable_dirs = con.execute("SELECT count(*) FROM unnest(?::VARCHAR[]) AS d(rel) WHERE lake_dir_in_population(rel)",
                                  [dirs]).fetchone()[0]
    if agent is not None:
        _check_named_agent(con, unreadable_dirs)
    return con, entries, unreadable_dirs


def _empty_window() -> Stopped:
    return Stopped("empty_window", "観測窓に record がありません。窓を広げて呼び直してください")


def _json_path(path: str) -> str:
    return "$." + path.replace("[]", "[*]")


def _window_condition(window: Window) -> str:
    bounds = []
    if window.since is not None:
        bounds.append(f"lake_line_epoch(line) >= {window.since}")
    if window.until is not None:
        bounds.append(f"lake_line_epoch(line) <= {window.until}")
    return " AND ".join(bounds) or "true"


# snapshot の型 → json_type が返す型
# 型の list は、どれかの型の値なら現れたと数える。"NULL" は key が JSON の null を持つことを許す (key が無いときだけ欠ける)
_JSON_TYPES = {"VARCHAR": ["VARCHAR"], "BIGINT": ["BIGINT", "UBIGINT"], "BOOLEAN": ["BOOLEAN"], "NULL": ["NULL"]}


def _array_split(path: str) -> tuple[str | None, str]:
    """`a.b[].c` を配列の path `a.b` と要素の中の path `.c` に割る。配列を持たなければ (None, path)。"""
    prefix, separator, rest = path.partition("[]")
    return (prefix, rest) if separator else (None, path)


def _has_type(doc: str, json_path: str, entry_type: str | list[str]) -> str:
    """doc の json_path に宣言の型の値があるか。`[*]` を含む path は値の list を返すので、どれか 1 つで足りる。"""
    path = _sql_string(json_path)
    declared = entry_type if isinstance(entry_type, list) else [entry_type]
    mapped = [_JSON_TYPES.get(name) for name in declared]
    types = None if None in mapped else [json_type for group in mapped for json_type in group]
    if "[*]" in json_path:
        return f"list_has_any(json_type({doc}, {path}), {types})" if types else f"list_contains(json_exists({doc}, {path}), true)"
    return f"list_contains({types}, json_type({doc}, {path}))" if types else f"json_exists({doc}, {path})"


def _record_condition(parent: Mapping[str, Any], entry: Mapping[str, Any] | None) -> str:
    """親の条件 (と、entry を渡せばその path) を満たす record の条件。

    親の key は snapshot の path で、値はその path が取る値 (文字列か文字列の list)。配列の要素の中の key と
    entry の path は同じ要素の上で確かめる — 別の block に path があっても、親の block の path とは数えない。
    """
    conditions: list[str] = []
    in_element: dict[str, list[str]] = {}
    for key, values in parent.items():
        listed = ", ".join(_sql_string(value) for value in ([values] if isinstance(values, str) else values))
        prefix, rest = _array_split(key)
        if prefix is None:
            conditions.append(f"json_extract_string(line, {_sql_string(_json_path(key))}) IN ({listed})")
        else:
            in_element.setdefault(prefix, []).append(f"json_extract_string(e, {_sql_string(_json_path(rest[1:]))}) IN ({listed})")
    if entry is not None:
        prefix, rest = _array_split(entry["path"])
        decoded = entry.get("decode")
        if decoded is not None:
            # 値を JSON の文字列で持つ path は、view と同じ macro で解いてから下の key を確かめる
            conditions.append(_has_type(f"lake_json_value(line, {_sql_string(_json_path(decoded))})",
                                        _json_path(entry["path"].removeprefix(decoded + ".")), entry["type"]))
        elif prefix is None:
            conditions.append(_has_type("line", _json_path(entry["path"]), entry["type"]))
        else:
            in_element.setdefault(prefix, []).append(_has_type("e", _json_path(rest[1:]), entry["type"]))
    for prefix, element_conditions in in_element.items():
        array = _sql_string(_json_path(prefix))
        conditions.append(
            f"CASE WHEN json_type(line, {array}) = 'ARRAY' THEN len(list_filter(json_transform(json_extract(line, {array}), "
            f"'[\"JSON\"]'), lambda e: {' AND '.join(element_conditions)})) > 0 ELSE false END")
    return " AND ".join(conditions) or "true"


def _prefilter(words: list[str]) -> str:
    """JSON の解釈の前に、引用符で囲んだ語を text のまま含む行へ絞る。巨大な行を解釈すると memory の上限を超える。"""
    return " AND ".join(f"contains(line, {_sql_string(chr(34) + word + chr(34))})" for word in words) or "true"


def _parent_words(parent: Mapping[str, Any]) -> list[str]:
    """親の条件の値のうち、行が必ず含む語。値が複数ある key は 1 語に決まらないので絞り込みに使わない。"""
    return [values if isinstance(values, str) else values[0]
            for values in parent.values() if isinstance(values, str) or len(values) == 1]


def _lines_match(con: duckdb.DuckDBPyConnection, words: list[str], condition: str, window: Window) -> bool:
    """窓の中に条件を満たす record が 1 件以上あるか。path ごとに LIMIT 1 で打ち切る。

    全 path を 1 回の走査にまとめると、JSON の解釈の領域が式の数だけ積まれて memory の上限を超える。
    JSON の関数は壊れた行で例外を投げ、AND は短絡しないので、CASE で守る。
    """
    return con.execute(
        "SELECT 1 FROM lake_read_lines(getvariable('snapshot_paths')) "
        f"WHERE CASE WHEN {_prefilter(words)} AND lake_is_record(line) "
        f"THEN {condition} AND {_window_condition(window)} ELSE false END LIMIT 1").fetchone() is not None


def _holds_window_record(con: duckdb.DuckDBPyConnection, path: str, window: Window) -> bool:
    con.execute("SET VARIABLE snapshot_paths = ?", [[path]])
    return _lines_match(con, [], "true", window)


def _meta_path_appears(con: duckdb.DuckDBPyConnection, entry: dict) -> bool:
    """subagent の meta に path が現れるか。meta が 1 つも無い lake では現れない。"""
    return con.execute(
        "SELECT 1 FROM lake_subagent_meta WHERE CASE WHEN json_valid(meta_text) "
        f"THEN json_exists(meta_text, {_sql_string(_json_path(entry['path']))}) ELSE false END LIMIT 1").fetchone() is not None


def check_snapshot(con: duckdb.DuckDBPyConnection, entries: list[dict], window: Window,
                   query: str | None, source: TranscriptSource = claude.SOURCE) -> tuple[list[str], list[str] | None]:
    """schema snapshot の照合。返すのは窓で確かめられなかった path と、そのうち `query` の数え方が読む path。

    数え方が読む path は、snapshot の entry の `counted_by` が `query` を名指す path。どの entry も名指さない問い
    (ad-hoc の問いは None を渡す) には None を返す。呼び出し元は path がどの問いの件数に効くかを判定できないので、
    突き合わせは観測の側が持つ。

    同じ path を、view がそれを読む親の record ごとに宣言してよい。親ごとに確かめる。
    entry の `decode` は、値を JSON の文字列で持つ path の上の段で、その段を解いてから下の key を確かめる。
    entry の `alternatives` は同じ事実を運ぶ代わりの path で、どれかを窓で確かめれば、その path の欠けを数え方の path に返さない。

    path は親 (path が現れるはずの record の条件) が窓にあるときだけ確かめ、親があるのに現れなければ止める。
    親が窓に無い path と、親を書けない path (`parent` が null。無いのが正常の旗) の欠けは止めずに返す。
    main の transcript と、子を直接名指した場合はその transcript を新しい順に読む。
    transcript を名指す問いも lake 全体で照らす。1 件の transcript には使わなかった機能の path が現れない。
    """
    # main と subagent は同じ形式を前提とする。子まで一律に照合すると読む量が数倍になる。
    # path → 名指しした session の file か
    snapshot_files = dict(con.execute(
        "SELECT path, coalesce(rel = getvariable('named_session') || '.jsonl', false) FROM lake_entry WHERE readable AND "
        "(lake_file_kind_of(rel) = 'main' OR rel = getvariable('named_session') || '.jsonl')").fetchall())
    # 窓を session から決める問いは、mtime が発話より前でも名指しした file を照らす
    named_query = NAMED_QUERIES.get(query)
    keeps_named = named_query is not None and named_query.check_window_from_session
    recent = sorted((e for e in entries if e["path"] in snapshot_files and (
        window.since is None or e["mtime"] >= window.since or keeps_named and snapshot_files[e["path"]])),
        key=lambda e: e["mtime"], reverse=True)
    # 窓の中の record が無い file はどの条件にも当たらない。path ごとに走査を繰り返す前に 1 度で外す
    paths = [e["path"] for e in recent if _holds_window_record(con, e["path"], window)]
    if not paths:
        raise _empty_window()
    con.execute("SET VARIABLE snapshot_paths = ?", [paths])
    snapshot = source.schema()
    missing: list[str] = []
    unchecked_meta = [entry for entry in snapshot.get("subagent_meta", []) if not _meta_path_appears(con, entry)]
    unchecked: list[dict] = []
    confirmed: set[str] = set()
    parent_present: dict[str, bool] = {}
    for entry in snapshot["record"]:
        parent = entry["parent"]
        # 解いて読む path の下の key は行の text に引用符つきで現れないので、解く前の path の key で絞る
        leaf = entry.get("decode", entry["path"]).replace("[]", "").rsplit(".", 1)[-1]
        if parent is None:
            if not _lines_match(con, [leaf], _record_condition({}, entry), window):
                unchecked.append(entry)
            continue
        key = json.dumps(parent, sort_keys=True)
        if key not in parent_present:
            parent_present[key] = _lines_match(con, _parent_words(parent), _record_condition(parent, None), window)
        if not parent_present[key]:
            unchecked.append(entry)
        elif _lines_match(con, [leaf, *_parent_words(parent)], _record_condition(parent, entry), window):
            confirmed.add(entry["path"])
        else:
            missing.append(entry["path"])
    # 同じ path を親ごとに宣言しうるので、path ごとに 1 度だけ返す。どれかの親で欠けた path は止める側に、
    # どれかの親で確かめた path は確かめた側に寄せる
    missing = list(dict.fromkeys(missing))
    # 別の親で確かめた path を未確認に残すと、未使用の機能が一つあるだけで 0 件を不使用の根拠にできなくなる。
    absent_optional = list(dict.fromkeys(
        [entry["path"] for entry in unchecked_meta]
        + [entry["path"] for entry in unchecked if entry["path"] not in missing and entry["path"] not in confirmed]))
    if missing:
        raise Stopped("schema_mismatch", RECOVERY, missing_paths=missing, absent_optional_paths=absent_optional)
    counted = {entry["path"] for section in snapshot.values() for entry in section
               if query is not None and query in entry.get("counted_by", ())}
    # 同じ事実を運ぶ代わりの path を窓で確かめた path は、欠けても件数を変えない
    alternatives = {entry["path"]: set(entry.get("alternatives", ())) for section in snapshot.values() for entry in section}
    return absent_optional, ([absent for absent in absent_optional
                              if absent in counted and not alternatives.get(absent, set()) & confirmed]
                             if counted else None)


def _output_file(consumer: str, kind: str) -> Path:
    """0700 の出力 dir の下に、まだ無い file を用意する。共有の /tmp なので他人の dir には書かない。"""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", consumer):
        raise Stopped("bad_argument", "consumer は英小文字・数字・ハイフンで渡してください")
    out_dir = OUTPUT_ROOT / consumer
    try:
        out_dir.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = out_dir.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise Stopped("output_rejected", f"{out_dir} が自分の dir ではありません。別の consumer 名で呼んでください")
    out_dir.chmod(0o700)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    return out_dir / f"{kind}-{stamp}.json"


def _write_result(consumer: str, kind: str, columns: list[str], rows: list[tuple],
                  contract: dict[str, Any] | None, meta: Mapping[str, Any] | None = None) -> Path:
    if len(set(columns)) != len(columns):
        raise Stopped("syntax", "列の名前が重なると値が失われます。AS で別の名前を付けて呼び直してください")
    path = _output_file(consumer, kind)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        # 呼び出し元は Read で頁を分けて読むので、1 行に潰さない
        body = {"contract": contract, **({"meta": meta} if meta else {}),
                "rows": [dict(zip(columns, row)) for row in rows]}
        json.dump(body, out, ensure_ascii=False, default=str, indent=2)
    return path


def _degradation(con: duckdb.DuckDBPyConnection, unreadable_dirs: int) -> dict:
    cursor = con.execute("SELECT * FROM lake_degradation")
    columns = [column[0] for column in cursor.description]
    return {**dict(zip(columns, cursor.fetchone())), "unreadable_dirs": unreadable_dirs}


def _stop_on_query_failure(error: duckdb.Error) -> Stopped:
    """失敗の種類と次にやることへ写す。DuckDB の文言を返すのは、問いの文字列と path しか引用しない種類だけ。

    Binder の文言は `read_csv` の header から作った列名を候補に出すので、lake の行を引用しうる。
    """
    if isinstance(error, duckdb.PermissionException):
        return Stopped("permission", "lake の外は読めず、どこにも書けません。結果は出力先に書かれるので、書き出しは要りません",
                       message=str(error))
    if isinstance(error, duckdb.ParserException):
        return Stopped("syntax", "SQL を直して呼び直してください", message=str(error))
    if isinstance(error, (duckdb.BinderException, duckdb.CatalogException)):
        return Stopped("syntax", "列と view の名前を sql/ の定義で確かめて呼び直してください")
    if isinstance(error, duckdb.OutOfMemoryException):
        return Stopped("memory", "窓か列を絞って memory の上限に収めてください")
    return Stopped("query_failed", "SQL を見直して呼び直してください", error_type=type(error).__name__)


def _stop_on_named_query_failure(error: duckdb.Error) -> Stopped:
    """呼び出し元は named query の SQL を持たないので、直す先を plugin の保守者にする。"""
    if isinstance(error, duckdb.OutOfMemoryException):
        return _stop_on_query_failure(error)
    return Stopped("query_failed", "named query の実行に失敗しました。plugin の保守者へ報告してください",
                   error_type=type(error).__name__)


class _LakeChanged(Exception):
    """問いが読む一覧の file が途中で消えた。`vanished` は消えた母集団の transcript。"""

    def __init__(self, vanished: set[str]) -> None:
        super().__init__("lake_changed")
        self.vanished = vanished


def _lake_change(error: duckdb.Error, con: duckdb.DuckDBPyConnection) -> _LakeChanged | None:
    """失敗が、問いの読む一覧に載った file の消失 (古い transcript の掃除など) によるものなら、やり直しの印を返す。

    一覧は lake を開いたときに固めるので、消えた file を読む問いは DuckDB の IO の失敗になる。失敗の文が消えた file を
    指すときだけ印を返す — 渡した SQL が lake に無い path を読んだ失敗を、同じ時に掃除が消した別の file でやり直しに倒さない。
    """
    if not isinstance(error, duckdb.IOException):
        return None
    read: dict[str, set[str]] = {}
    for name in ("population_paths", "subagent_meta_paths", "snapshot_paths"):
        try:
            read[name] = set(con.execute(f"SELECT getvariable('{name}')").fetchone()[0] or [])
        except duckdb.Error:
            read[name] = set()
    vanished = {path for paths in read.values() for path in paths if not os.path.lexists(path)}
    # DuckDB は失敗の文で path を二重引用符で囲む。囲んで照らし、消えた path を前方に含む別の path と取り違えない
    if not any(f'"{path}"' in str(error) for path in vanished):
        return None
    con.close()
    return _LakeChanged(vanished & read["population_paths"])


def _retry_on_lake_change(selection: _LakeSelection, run_once: Callable[[], dict]) -> dict:
    """消えた file を読めない file として一覧から外し、lake を開き直してやり直す。

    消えた母集団の transcript は劣化の `unreadable_files` に足す — やり直しの lake の一覧には載らないので、足さないと
    件数が黙って減る。やり直しの間にも消え続けて回数が尽きたら、渡した値の誤りや保守者への報告へ誘導せず、
    時間を置いた呼び直しを案内して止まる。
    """
    vanished: set[str] = set()
    for _ in range(LAKE_CHANGE_ATTEMPTS):
        try:
            result = run_once()
        except _LakeChanged as changed:
            selection.verify()
            vanished |= changed.vanished
            continue
        except (Stopped, duckdb.Error) as error:
            if not isinstance(error, Stopped) or error.kind not in {"lake_missing", "lake_unreadable"}:
                selection.verify()
            raise
        result["degradation"]["unreadable_files"] += len(vanished)
        return result
    raise Stopped("query_failed", "問いの途中で lake の transcript が消え続けました (古い transcript の掃除など)。"
                  "時間を置いて同じ問いを呼び直してください", error_type="IOException")


def _require_single_select(sql: str) -> None:
    """問いを 1 本の SELECT に限る。COPY と ATTACH は lake の中なら設定をすり抜ける。"""
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as error:
        raise _stop_on_query_failure(error) from error
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise Stopped("permission", "問いは 1 本の SELECT で渡してください。結果は出力先に書かれるので、書き出しは要りません")


def _snapshot_meta(con: duckdb.DuckDBPyConnection, entries: list[dict], window: Window, source: TranscriptSource) -> dict:
    """ad-hoc の問いの照合の結果。止めずに meta へ載せる — 形式の変化を黙った 0 件にしない。"""
    try:
        return {"missing_paths": [], "absent_optional_paths": check_snapshot(con, entries, window, None, source)[0]}
    except Stopped as stopped:
        if stopped.kind == "schema_mismatch":
            return stopped.detail
        return {"snapshot_not_checked": stopped.kind}
    except duckdb.Error as error:
        changed = _lake_change(error, con)
        if changed is not None:
            raise changed from error
        return {"snapshot_not_checked": _stop_on_query_failure(error).kind}


def run_ad_hoc(lake: Path | _LakeSelection, sql: str, limit: int, consumer: str, window: Window = Window(),
               source: TranscriptSource = claude.SOURCE) -> dict:
    """想定外の問い。view か lake の生の JSON への SELECT を、行数の上限まで実行する。

    窓は照合の範囲で、問いの絞り込みは SQL が持つ。全期間の照合は変化の前の record で通る。
    """
    if limit < 1:
        raise Stopped("bad_argument", "--limit は 1 以上で渡してください")
    _require_single_select(sql)
    selection = _LakeSelection.capture(lake, source) if isinstance(lake, Path) else lake
    return _retry_on_lake_change(selection, lambda: _run_ad_hoc_once(selection, sql, limit, consumer, window, source))


def _run_ad_hoc_once(selection: _LakeSelection, sql: str, limit: int, consumer: str, window: Window,
                     source: TranscriptSource) -> dict:
    con, entries, unreadable_dirs = open_lake(selection, ALL_POPULATION, source=source)
    try:
        _prepare_repo_table(con, sql)
        cursor = con.execute(sql)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(limit + 1)
        # 成果物は最後に書く。後の工程が止まると、path を返せない file が残る
        degradation = _degradation(con, unreadable_dirs)
        snapshot = _snapshot_meta(con, entries, window, source)
        selection.verify()
        path = _write_result(consumer, "query", columns, rows[:limit], None)
        return {"path": str(path), "rows": min(len(rows), limit), "truncated": len(rows) > limit,
                "degradation": degradation, **snapshot}
    except duckdb.Error as error:
        raise _lake_change(error, con) or _stop_on_query_failure(error) from error


def _resolve_params(name: str, query: NamedQuery, given: Mapping[str, str]) -> dict[str, str]:
    """問いが定める条件を解決する。問いが持たない名前と、既定の無い条件の欠けは lake を読む前に止める。"""
    unknown = sorted(set(given) - set(query.params))
    if unknown:
        raise Stopped("bad_argument", f"{name} の --param は {sorted(query.params)} だけです。渡された名前: {unknown}")
    params = {**query.params, **given}
    lacking = sorted(key for key, value in params.items() if value is None)
    if lacking:
        raise Stopped("bad_argument", f"{name} は --param {lacking} が要ります")
    return params


def _run_sql(con: duckdb.DuckDBPyConnection, sql: str, window: Window,
             params: Mapping[str, str], binds: Mapping[str, Any]) -> tuple[list[str], list[tuple]]:
    """`$since` と `$until` と問いが定める条件を、SQL が読むものだけ束縛して実行する。"""
    _prepare_repo_table(con, sql)
    # 片側を開いた窓は無限大で束縛する (NULL で束縛すると比較が全行を落とす)
    bounds = {"since": -math.inf if window.since is None else window.since,
              "until": math.inf if window.until is None else window.until}
    values = {**bounds, **params, **binds}
    cursor = con.execute(sql, {key: value for key, value in values.items() if re.search(rf"\${key}\b", sql)})
    return [column[0] for column in cursor.description], cursor.fetchall()


def run_named_query(lake: Path | _LakeSelection, name: str, window: Window, consumer: str,
                    given: Mapping[str, str] | None = None, source: TranscriptSource = claude.SOURCE, *,
                    current_read_paths: tuple[str, ...] | None = None) -> dict:
    """named query を 1 本走らせる。照合を通らなければ集計を返さない。"""
    query = NAMED_QUERIES.get(name)
    if query is None:
        raise Stopped("unknown_query", f"named query の一覧にありません: {sorted(NAMED_QUERIES)}")
    if source.queries is not None and name not in source.queries:
        raise Stopped("unknown_query", f"{source.product} では {', '.join(sorted(source.queries))} が使えます")
    params = _resolve_params(name, query, given or {})
    if name == "session-reads" and params["session_id"] == "current":
        session_id = source.current_session_id() if source.current_session_id is not None else None
        if not session_id or not session_id.strip():
            raise Stopped("bad_argument", f"{source.product} の現在のセッション ID を取得できません")
        params["session_id"] = session_id
    transcript = params[query.named_transcript] if query.named_transcript else None
    agent = params[query.named_agent] if query.named_agent else None
    session = params[query.named_session_id] if query.named_session_id else None
    population = query.population(params)
    selection = _LakeSelection.capture(lake, source) if isinstance(lake, Path) else lake
    return _retry_on_lake_change(selection, lambda: _run_named_query_once(
        selection, population, name, query, params, transcript, agent, session, window, consumer, source, current_read_paths))


def _run_named_query_once(selection: _LakeSelection, population: tuple[str, ...], name: str, query: NamedQuery,
                          params: dict[str, str], transcript: str | None, agent: str | None, session: str | None,
                          window: Window, consumer: str, source: TranscriptSource,
                          current_read_paths: tuple[str, ...] | None = None) -> dict:
    con, entries, unreadable_dirs = open_lake(selection, population, transcript, agent, session, source,
                                              since=window.since if query.prunes_by_window else None)
    meta: dict[str, Any] = {}
    try:
        outside = con.execute("SELECT getvariable('files_outside_window')").fetchone()[0]
        pruned = {} if outside is None else {"files_outside_window": outside}
        check = window
        if query.check_window_from_session and window == Window():
            check = Window(*con.execute("SELECT min(ts_epoch), max(ts_epoch) FROM lake_port_message").fetchone())
        try:
            absent_optional, absent_counted = check_snapshot(con, entries, check, name, source)
        except Stopped as stopped:
            if stopped.kind == "schema_mismatch":
                try:
                    counts = _degradation(con, unreadable_dirs)
                except duckdb.Error:
                    # 補足の集計に失敗しても、照合で特定した欠落と復旧方法を返す。
                    pass
                else:
                    if counts.get("unread_records"):
                        stopped.detail.update(degradation=counts, **pruned)
            raise
        degradation = _degradation(con, unreadable_dirs)
        contract = query.contract
        if current_read_paths is not None or (
                query is session_reads.QUERY and con.execute("SELECT lake_requires_read_evidence()").fetchone()[0]):
            columns = ["path", "reads"]
            rows = session_reads.verified_rows(con, current_read_paths or (), degradation)
            if current_read_paths is not None:
                contract = session_reads.CURRENT_CONTRACT
        elif query.build is None:
            columns, rows = _run_sql(con, query.sql, window, params, {})
        else:
            built = query.build(QueryRun(con, window, params,
                                         lambda sql, binds: _run_sql(con, sql, window, params, binds),
                                         _resolve_repo, meta, degradation))
            columns = list(built[0]) if built else []
            rows = [tuple(row[column] for column in columns) for row in built]
        # 成果物は最後に書く。後の工程が止まると、path を返せない file が残る
        selection.verify()
        path = _write_result(consumer, name, columns, rows, contract, meta)
        counted = {} if absent_counted is None else {"absent_counted_paths": absent_counted}
        return {"path": str(path), "rows": len(rows), "absent_optional_paths": absent_optional, **counted,
                "degradation": degradation, **pruned, **({"meta": meta} if meta else {})}
    except duckdb.Error as error:
        raise _lake_change(error, con) or _stop_on_named_query_failure(error) from error


def _epoch(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise Stopped("bad_argument", "観測窓は ISO 8601 で渡してください") from error
    return (moment if moment.tzinfo else moment.replace(tzinfo=dt.timezone.utc)).timestamp()


def _param(text: str) -> tuple[str, str]:
    key, separator, value = text.partition("=")
    if not key or not separator:
        raise Stopped("bad_argument", "--param は <名前>=<値> で渡してください")
    return key, value


def _parser() -> argparse.ArgumentParser:
    source_help = "\n\n".join(
        f"{source.name}:\n{source.help_text}\n"
        f"named query: {', '.join(sorted(source.queries if source.queries is not None else NAMED_QUERIES))}"
        for source in SOURCES.values()
    )
    parser = argparse.ArgumentParser(description=__doc__, epilog=source_help,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=sorted(SOURCES),
                        help="入力元。read-mode と current-reads は実行環境から選び、指定する場合もその環境と一致させる。その他の既定は claude")
    parser.add_argument("--lake", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("read-mode", help="現在のセッションで照合できる読み方を返す")
    reads = commands.add_parser("current-reads", help="現在のセッションで読めた file を照合する")
    reads.add_argument("--session-id", default="", help="呼び出し元が渡す補助のセッション ID")
    reads.add_argument("--consumer", required=True)
    reads.add_argument("--path", action="append", default=[], help="照合する絶対 path。繰り返し指定できる")
    reply = commands.add_parser("redact-reply")
    reply.add_argument("--consumer", required=True)
    named = commands.add_parser("named")
    named.add_argument("name")
    named.add_argument("--consumer", required=True)
    named.add_argument("--since", help="観測窓の始まり (ISO 8601)")
    named.add_argument("--until", help="観測窓の終わり (ISO 8601)")
    named.add_argument("--param", action="append", default=[], help="問いが定める条件 (<名前>=<値>)。繰り返せる")
    ad_hoc = commands.add_parser("ad-hoc")
    ad_hoc.add_argument("--sql", required=True)
    ad_hoc.add_argument("--limit", type=int, required=True)
    ad_hoc.add_argument("--consumer", required=True)
    ad_hoc.add_argument("--since", help="形式の照合の窓の始まり (ISO 8601)")
    ad_hoc.add_argument("--until", help="形式の照合の窓の終わり (ISO 8601)")
    return parser


def _redact_reply(consumer: str) -> dict[str, Any]:
    """完了した報告の原本だけを標準入力で受ける。lake は開かない。"""
    try:
        body = sys.stdin.buffer.read().decode("utf-8")
        if not body.strip():
            raise Stopped("bad_argument", "報告の原本が空です")
        with duckdb.connect(config={"enable_external_access": "false"}) as con:
            con.execute(PRELUDE_SQL.read_text(encoding="utf-8"))
            rows = con.execute("SELECT lake_redact_secrets(?)", [body]).fetchall()
        path = _write_result(consumer, "redact-reply", ["reply"], rows, {"source": "report-file"})
    except (UnicodeError, OSError, duckdb.Error) as exc:
        raise Stopped("bad_argument", "報告の読み込み・伏せ字処理・保存に失敗しました") from exc
    return {"path": str(path), "rows": 1}


def _current_source(requested_source: str | None) -> TranscriptSource:
    """両方の現在セッション操作で、実行環境を一意に確認してから adapter を選ぶ。"""
    matches = [source for source in SOURCES.values() if source.detects_runtime()]
    if not matches:
        raise Stopped("runtime_unidentified", "この実行環境を識別する印がありません", cause="missing_marker")
    if len(matches) != 1:
        raise Stopped("runtime_unidentified", "複数の実行環境の印があり、現在のセッションを特定できません",
                      cause="conflicting_markers")
    source = matches[0]
    if requested_source is not None and requested_source != source.name:
        raise Stopped("bad_argument", "指定した入力元が現在の実行環境と一致しません")
    return source


def _lake_unreadable(lake: Path, reason: str | None = None) -> Stopped:
    details = f" ({reason})" if reason else ""
    return Stopped("lake_unreadable", f"{lake} を開けません{details}。探索先の path と読み取り・検索権限を確かめてください")


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    lake = None
    try:
        if args.command in {"read-mode", "current-reads"}:
            source = _current_source(args.source)
        else:
            source = SOURCES[args.source] if args.source is not None else claude.SOURCE
        if args.command == "read-mode":
            print(json.dumps({"instruction": source.read_instruction}, ensure_ascii=False))
            return 0
        if args.command == "redact-reply":
            print(json.dumps(_redact_reply(args.consumer)))
            return 0
        lake = (args.lake if args.lake is not None else source.default_lake()).absolute()
        try:
            lake = lake.resolve()
        except (OSError, RuntimeError) as error:
            raise _lake_unreadable(lake, str(error)) from error
        selection = _LakeSelection.capture(lake, source)
        if args.command == "current-reads":
            # 自動識別する環境では、失敗しても呼び出し元の別 ID に読み替えない。
            session_id = "current" if source.current_session_id is not None else args.session_id
            if not session_id.strip() or session_id.startswith("$"):
                raise Stopped("bad_argument", "呼び出し元から現在のセッション ID が渡されていません")
            if any(not Path(path).is_absolute() for path in args.path):
                raise Stopped("bad_argument", "--path は絶対 path で渡してください")
            result = run_named_query(selection, "session-reads", Window(None, None), args.consumer,
                                     {"session_id": session_id}, source, current_read_paths=tuple(args.path))
        else:
            window = Window(_epoch(args.since), _epoch(args.until))
            if args.command == "ad-hoc":
                result = run_ad_hoc(selection, args.sql, args.limit, args.consumer, window, source)
            else:
                result = run_named_query(selection, args.name, window, args.consumer,
                                         dict(_param(text) for text in args.param), source)
    except Stopped as stopped:
        result = stopped.as_output()
        status = 1
    else:
        status = 0
    if lake is not None:
        result["lake"] = str(lake)
    print(json.dumps(result, ensure_ascii=False, default=str))
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
