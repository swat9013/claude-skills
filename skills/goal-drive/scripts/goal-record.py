#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の記録 (goal 1 つにつき 1 つの SQLite の file) を読み書きする。

goal を進めるセッション・対話用のセッション・dashboard (goal-dashboard.py が module として読む) が同じこの script を通す。
記録の中の書き込み先は書き手ごとに分ける: `driver_rows` は goal を進めるセッション、`dialog_rows` は対話用のセッション、
`dashboard_rows` は dashboard だけが書く。subcommand の群 (`driver` / `dialog`) が書く表を決め、群の外の表へは書かない。
どの行も追記だけで、書き換えも消しもしない。今の状態 (goal の状態・goal が引く issue・答えの無い判断待ち) は行から組み立てる。

`<db>` は記録の file の path。記録の形の版 (`meta` の `version`) が VERSION と違う file は、どの subcommand も読まない。

goal を進めるセッション (`driver`):

- `driver create <db> --issue-repo <置き場> --cl-repo <置き場> --tracker <gh|glab|other>`: 記録を作る (状態は 合意前)。file が既にあれば exit 1
- `driver contract <db> --file <JSON>`: goal 契約の案 (`result`・`acceptance`・`invariants`・`out_of_scope` の 4 欄) を書く。合意前の間だけ
- `driver state <db> <状態> [--words-file <file>] [--reason <文>]`: goal の状態を進める。人が決める遷移 (合意・受け入れ・
  差し戻し・取り下げ) は `--words-file` に人の言葉を逐語で渡し、差し戻しは `--reason` も渡す。遷移は TRANSITIONS の表に従う
- `driver issue <db> <add|remove> <置き場>#<N> --reason <文>`: goal が引く issue を足し引きする
- `driver question <db> --file <JSON>`: 判断待ちに問いを積み (`question`・`options`・`recommendation`・`raised_by`)、番号 `Q<n>` を出す
- `driver request <db> --to <対話セッションの名前> --file <依頼文の file>`: 対話用のセッションへの依頼の行を書き、行の番号を出す
- `driver evidence <db> --file <JSON>`: 受け入れ条件の証拠 (`condition`・`target`・`checked_at`・`fact`) を書く
- `driver event <db> --text <文>`: 起きたことを追記する
- `driver unread <db>`: goal を進めるセッションに宛てた行 (dashboard の答えと、対話用のセッションの知らせ) のうち、
  acknowledgement の無いものを JSON の配列で出す
- `driver ack <db> <dashboard|dialog>:<行の番号>...`: 読んだ行に acknowledgement を書く。宛てた行でない・既に付いている行は exit 1
- `driver watch <db> [--interval <秒>]`: 起動したときに acknowledgement の無い宛てた行を 1 行ずつ出し、その後は宛てた行が
  書かれるたびに 1 行出し続ける (Monitor tool に渡す)。記録が読めなくなったら理由を 1 行出して exit 1
- `driver wait-ack <db> <依頼の行の番号> --timeout <秒>`: 依頼の行に対話用のセッションの acknowledgement が付けば exit 0、
  付かないまま時間が切れたら exit 3
- `driver show <db>`: 行から組み立てた記録の全体を JSON で出す
- `driver list <置き場の root>`: root の下の記録を 1 件 1 行の JSON で出す (`path`・`state`、読めない file は `unreadable` に理由)

対話用のセッション (`dialog`):

- `dialog read <db> <依頼の行の番号>`: 依頼の宛先と依頼文を出す
- `dialog ack <db> <依頼の行の番号>`: 依頼を読んだ acknowledgement を書く。既に付いていれば exit 1
- `dialog notice <db> --request <依頼の行の番号> [--question Q<n>] --file <知らせの file>`: 知らせを書く。人の答えを運ぶ知らせは
  `--question` に問いの番号を付け、file に人の言葉を逐語で書く

exit code: 0 = 成功 / 1 = 記録の規則に反する操作か、読めない記録 (理由を stderr) / 2 = 引数の誤り /
3 = `wait-ack` の時間切れ。

invariant:

1. 版の違う記録・記録でない file は、読みも書きもせず exit 1 (読めたものとして扱わない)
2. 合意前でない goal の契約は書かない (合意の後は契約を書き換えない)
3. 状態の遷移は TRANSITIONS の表にあるものだけで、人が決める遷移は人の言葉が無ければ書かない
4. acknowledgement は読み手に宛てた行にだけ、1 つの行に 1 つまで書く
5. dashboard の答えは、ある問いにだけ、答え (dashboard の答えか、問いの番号を付けた知らせ) の無い問いに 1 つまで書く。確かめと
   書き込みは 1 つの transaction で行う (並行する書き手が両方とも「答えが無い」と読んで書くことを防ぐ)。問いの番号を付けた知らせは、
   ある問いにだけ書く (対話の中で答えを決め直すことがあるので、1 つの問いに複数を許す)
6. `unread` と `watch` が挙げるのは goal を進めるセッションに宛てた行 (答えと知らせ) だけで、acknowledgement の付いた行は `unread` に出さない。
   `watch` は起動したときに acknowledgement の無い行も出す (張り直す前後に書かれた行を落とさない)
7. 既にある file に `create` しない (前の goal の記録を消さない)。作りかけの file を置き場に残さない
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1"
WRITER_TABLES = {"driver": "driver_rows", "dialog": "dialog_rows", "dashboard": "dashboard_rows"}
SCHEMA = [
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    *(
        f"CREATE TABLE {t} (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL)"
        for t in WRITER_TABLES.values()
    ),
]
STATES = ("合意前", "進行中", "受け入れ待ち", "受け入れ済み", "取り下げ")
# (今の状態, 次の状態) → 遷移の名前と、人の言葉が要るか
TRANSITIONS = {
    ("合意前", "進行中"): ("合意", True),
    ("進行中", "受け入れ待ち"): ("証拠がそろった", False),
    ("受け入れ待ち", "受け入れ済み"): ("受け入れ", True),
    ("受け入れ待ち", "進行中"): ("差し戻し", True),
    ("合意前", "取り下げ"): ("取り下げ", True),
    ("進行中", "取り下げ"): ("取り下げ", True),
    ("受け入れ待ち", "取り下げ"): ("取り下げ", True),
}
TRACKERS = ("gh", "glab", "other")
CONTRACT_KEYS = ("result", "acceptance", "invariants", "out_of_scope")
QUESTION_KEYS = ("question", "options", "recommendation", "raised_by")
EVIDENCE_KEYS = ("condition", "target", "checked_at", "fact")
# goal を進めるセッションに宛てた行: (表の書き手, 行の kind)
ADDRESSED_TO_DRIVER = {("dashboard", "answer"), ("dialog", "notice")}
ISSUE_REF_RE = re.compile(r"[^\s#]+#[0-9]+")
QUESTION_ID_RE = re.compile(r"Q([0-9]+)")


class RecordError(Exception):
    """記録の規則に反する操作か、読めない記録。message が理由。"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db: Path) -> sqlite3.Connection:
    """版を確かめた記録を開く。記録でない・版が違う file は RecordError。"""
    if not db.is_file():
        raise RecordError(f"記録の file が無い: {db}")
    conn = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
        if row is not None and row[0] == VERSION:
            for t in WRITER_TABLES.values():
                conn.execute(f"SELECT 1 FROM {t} LIMIT 1")
    except sqlite3.Error as e:
        conn.close()
        raise RecordError(f"goal の記録として読めない ({db}: {e})") from e
    if row is None or row[0] != VERSION:
        conn.close()
        raise RecordError(f"記録の形の版が違う ({db}: {row[0] if row else '版なし'}。読める版は {VERSION})")
    return conn


def create(db: Path, issue_repo: str, cl_repo: str, tracker: str) -> None:
    """一時 file に作り終えてから、既に無いときだけ db の名前を付ける (作りかけの file を置き場に残さない)。"""
    if db.exists():
        raise RecordError(f"記録の file が既にある: {db}")
    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_name(f".{db.name}.{os.getpid()}.tmp")
    try:
        conn = sqlite3.connect(tmp, isolation_level=None)
        try:
            with _write(conn):
                for stmt in SCHEMA:
                    conn.execute(stmt)
                conn.executemany(
                    "INSERT INTO meta (key, value) VALUES (?, ?)",
                    [("version", VERSION), ("issue_repo", issue_repo), ("cl_repo", cl_repo), ("tracker", tracker)],
                )
                _append(conn, "driver", "state", {"state": "合意前"})
            conn.execute("PRAGMA journal_mode=WAL")
        finally:
            conn.close()
        try:
            os.link(tmp, db)
        except FileExistsError as e:
            raise RecordError(f"記録の file が既にある: {db}") from e
        except OSError as e:
            raise RecordError(f"記録の file を置けない ({db}: {e})") from e
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def _write(conn: sqlite3.Connection) -> Iterator[None]:
    """確かめと書き込みを 1 つの書き込みの transaction にまとめる (並行する書き手は順に待つ)。"""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def _append(conn: sqlite3.Connection, writer: str, kind: str, body: dict) -> int:
    cur = conn.execute(
        f"INSERT INTO {WRITER_TABLES[writer]} (at, kind, body) VALUES (?, ?, ?)",
        (now(), kind, json.dumps(body, ensure_ascii=False)),
    )
    return cur.lastrowid


def append(conn: sqlite3.Connection, writer: str, kind: str, body: dict) -> int:
    with _write(conn):
        return _append(conn, writer, kind, body)


def rows(conn: sqlite3.Connection, writer: str, kind: str | None = None, after: int = 0) -> list[dict]:
    sql = f"SELECT id, at, kind, body FROM {WRITER_TABLES[writer]} WHERE id > ?"
    args: list = [after]
    if kind is not None:
        sql += " AND kind = ?"
        args.append(kind)
    return [
        {"table": writer, "id": i, "at": at, "kind": k, **json.loads(b)}
        for i, at, k, b in conn.execute(sql + " ORDER BY id", args)
    ]


def current_state(conn: sqlite3.Connection) -> str:
    return rows(conn, "driver", "state")[-1]["state"]


def _require_keys(body: object, keys: tuple[str, ...], what: str) -> dict:
    if not isinstance(body, dict) or any(k not in body for k in keys):
        raise RecordError(f"{what} の JSON は鍵 {', '.join(keys)} を持つ object にする")
    return {k: body[k] for k in keys}


def set_contract(conn: sqlite3.Connection, contract: object) -> None:
    body = _require_keys(contract, CONTRACT_KEYS, "goal 契約")
    with _write(conn):
        state = current_state(conn)
        if state != "合意前":
            raise RecordError(f"goal 契約は合意前の間だけ書ける (今の状態: {state})。欄を変えるなら取り下げて新しい goal にする")
        _append(conn, "driver", "contract", body)


def set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None) -> None:
    with _write(conn):
        _set_state(conn, new, words, reason)


def _set_state(conn: sqlite3.Connection, new: str, words: str | None, reason: str | None) -> None:
    words = words if words and words.strip() else None
    reason = reason if reason and reason.strip() else None
    old = current_state(conn)
    step = TRANSITIONS.get((old, new))
    if step is None:
        raise RecordError(f"{old} から {new} へは進めない")
    name, needs_words = step
    if needs_words and not words:
        raise RecordError(f"{name} には人の言葉 (--words-file) が要る")
    if name == "差し戻し" and not reason:
        raise RecordError("差し戻しには理由 (--reason) が要る")
    if name == "合意" and not rows(conn, "driver", "contract"):
        raise RecordError("goal 契約の案が無いまま合意にできない")
    body: dict = {"state": new, "transition": name}
    if words:
        body["words"] = words
    if reason:
        body["reason"] = reason
    _append(conn, "driver", "state", body)


def add_question(conn: sqlite3.Connection, question: object) -> str:
    body = _require_keys(question, QUESTION_KEYS, "問い")
    with _write(conn):
        qid = f"Q{len(rows(conn, 'driver', 'question')) + 1}"
        _append(conn, "driver", "question", {"qid": qid, **body})
    return qid


def _require_open_question(conn: sqlite3.Connection, qid: str) -> None:
    if qid not in {q["qid"] for q in rows(conn, "driver", "question")}:
        raise RecordError(f"問い {qid} が無い")
    if qid in answered_questions(conn):
        raise RecordError(f"問い {qid} には既に答えがある")


def answer(conn: sqlite3.Connection, qid: str, text: str) -> int:
    """dashboard が人の答えを書く。"""
    if not text.strip():
        raise RecordError("答えが空")
    with _write(conn):
        _require_open_question(conn, qid)
        return _append(conn, "dashboard", "answer", {"qid": qid, "text": text})


def answered_questions(conn: sqlite3.Connection) -> set[str]:
    return {r["qid"] for r in rows(conn, "dashboard", "answer")} | {
        r["qid"] for r in rows(conn, "dialog", "notice") if r.get("qid")
    }


def acks(conn: sqlite3.Connection, reader: str) -> set[tuple[str, int]]:
    return {(r["of_table"], r["of_id"]) for r in rows(conn, reader, "ack")}


def addressed_to_driver(conn: sqlite3.Connection, after: dict[str, int] | None = None) -> list[dict]:
    after = after or {}
    out = []
    for writer in ("dashboard", "dialog"):
        out += [r for r in rows(conn, writer, after=after.get(writer, 0)) if (writer, r["kind"]) in ADDRESSED_TO_DRIVER]
    return out


def unread(conn: sqlite3.Connection) -> list[dict]:
    done = acks(conn, "driver")
    return [r for r in addressed_to_driver(conn) if (r["table"], r["id"]) not in done]


def driver_ack(conn: sqlite3.Connection, targets: list[tuple[str, int]]) -> None:
    if len(set(targets)) != len(targets):
        raise RecordError("同じ行が 2 度挙がっている")
    with _write(conn):
        addressed = {(r["table"], r["id"]) for r in addressed_to_driver(conn)}
        done = acks(conn, "driver")
        for t in targets:
            if t not in addressed:
                raise RecordError(f"{t[0]}:{t[1]} は goal を進めるセッションに宛てた行でない")
            if t in done:
                raise RecordError(f"{t[0]}:{t[1]} には acknowledgement が既にある")
        for table, rid in targets:
            _append(conn, "driver", "ack", {"of_table": table, "of_id": rid})


def request_row(conn: sqlite3.Connection, rid: int) -> dict:
    found = [r for r in rows(conn, "driver", "request") if r["id"] == rid]
    if not found:
        raise RecordError(f"依頼の行 {rid} が無い")
    return found[0]


def dialog_ack(conn: sqlite3.Connection, rid: int) -> None:
    with _write(conn):
        request_row(conn, rid)
        if ("driver", rid) in acks(conn, "dialog"):
            raise RecordError(f"依頼の行 {rid} には acknowledgement が既にある")
        _append(conn, "dialog", "ack", {"of_table": "driver", "of_id": rid})


def notice(conn: sqlite3.Connection, rid: int, qid: str | None, text: str) -> int:
    if not text.strip():
        raise RecordError("知らせが空")
    body: dict = {"request": rid, "text": text}
    with _write(conn):
        request_row(conn, rid)
        if qid:
            if qid not in {q["qid"] for q in rows(conn, "driver", "question")}:
                raise RecordError(f"問い {qid} が無い")
            body["qid"] = qid
        return _append(conn, "dialog", "notice", body)


def summarize(conn: sqlite3.Connection) -> dict:
    """行から記録の今の姿を組み立てる (dashboard と `driver show` が使う)。"""
    meta = dict(conn.execute("SELECT key, value FROM meta"))
    driver_acks = acks(conn, "driver")
    dialog_acks = acks(conn, "dialog")
    answers: dict[str, list[dict]] = {}
    for r in addressed_to_driver(conn):
        if r.get("qid"):
            answers.setdefault(r["qid"], []).append({
                "via": r["table"], "row": r["id"], "at": r["at"], "text": r["text"],
                "acknowledged": (r["table"], r["id"]) in driver_acks,
            })
    issues: dict[str, bool] = {}
    for r in rows(conn, "driver", "issue"):
        issues[r["ref"]] = r["op"] == "add"
    states = rows(conn, "driver", "state")
    contracts = rows(conn, "driver", "contract")
    return {
        "version": meta["version"],
        "issue_repo": meta["issue_repo"],
        "cl_repo": meta["cl_repo"],
        "tracker": meta["tracker"],
        "state": states[-1]["state"],
        "state_history": states,
        "contract": contracts[-1] if contracts else None,
        "issues": [ref for ref, on in issues.items() if on],
        "issue_changes": rows(conn, "driver", "issue"),
        "questions": [{**q, "answers": answers.get(q["qid"], [])} for q in rows(conn, "driver", "question")],
        "requests": [
            {**r, "acknowledged": ("driver", r["id"]) in dialog_acks} for r in rows(conn, "driver", "request")
        ],
        "notices": [
            {**r, "acknowledged": ("dialog", r["id"]) in driver_acks} for r in rows(conn, "dialog", "notice")
        ],
        "evidence": rows(conn, "driver", "evidence"),
        "events": rows(conn, "driver", "event"),
    }


def list_records(root: Path) -> list[dict]:
    out = []
    for path in sorted(p for p in root.glob("*/*") if p.suffix in (".db", ".md")):
        if path.suffix == ".md":
            out.append({"path": str(path), "unreadable": "文書の file の記録 (記録の形の版を持たない)"})
            continue
        try:
            conn = connect(path)
        except RecordError as e:
            out.append({"path": str(path), "unreadable": str(e)})
            continue
        try:
            out.append({"path": str(path), "state": current_state(conn)})
        except (sqlite3.Error, IndexError) as e:
            out.append({"path": str(path), "unreadable": f"goal の記録として読めない ({path}: {e})"})
        finally:
            conn.close()
    return out


def _signal(r: dict, label: str) -> None:
    what = f"{r['qid']} への答え" if r.get("qid") else "知らせ"
    print(f"{label} {r['table']}:{r['id']} ({what})", flush=True)


def watch(db: Path, interval: float) -> int:
    conn = connect(db)
    conn.execute("BEGIN")  # 未読と cursor を同じ時点の記録から取る
    pending = unread(conn)
    cursor = {w: max([r["id"] for r in rows(conn, w)], default=0) for w in ("dashboard", "dialog")}
    conn.execute("COMMIT")
    conn.close()
    print(f"見張りを始めた: {db}", flush=True)
    for r in pending:
        _signal(r, "未読の行")
    while True:
        time.sleep(interval)
        try:
            conn = connect(db)
            new = addressed_to_driver(conn, cursor)
            conn.close()
        except (RecordError, sqlite3.Error) as e:
            print(f"見張りを止めた (記録が読めない): {e}", flush=True)
            return 1
        for r in new:
            cursor[r["table"]] = max(cursor[r["table"]], r["id"])
            _signal(r, "新しい行")


def wait_ack(db: Path, rid: int, timeout: float, interval: float = 1.0) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        conn = connect(db)
        request_row(conn, rid)
        got = ("driver", rid) in acks(conn, "dialog")
        conn.close()
        if got or time.monotonic() >= deadline:
            return got
        time.sleep(interval)


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RecordError(f"JSON の file を読めない ({path}: {e})") from e


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise RecordError(f"file を読めない ({path}: {e})") from e


def _ack_target(s: str) -> tuple[str, int]:
    m = re.fullmatch(r"(dashboard|dialog):([0-9]+)", s)
    if not m:
        raise argparse.ArgumentTypeError(f"<dashboard|dialog>:<行の番号> の形にする: {s}")
    return m.group(1), int(m.group(2))


def _issue_ref(s: str) -> str:
    if not ISSUE_REF_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"<置き場>#<N> の形にする: {s}")
    return s


def _qid(s: str) -> str:
    if not QUESTION_ID_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"Q<n> の形にする: {s}")
    return s


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    roles = p.add_subparsers(dest="role", required=True)

    d = roles.add_parser("driver").add_subparsers(dest="cmd", required=True)
    c = d.add_parser("create")
    c.add_argument("db", type=Path)
    c.add_argument("--issue-repo", required=True)
    c.add_argument("--cl-repo", required=True)
    c.add_argument("--tracker", required=True, choices=TRACKERS)
    for name in ("contract", "question", "evidence"):
        s = d.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--file", required=True)
    s = d.add_parser("state")
    s.add_argument("db", type=Path)
    s.add_argument("state", choices=STATES)
    s.add_argument("--words-file")
    s.add_argument("--reason")
    s = d.add_parser("issue")
    s.add_argument("db", type=Path)
    s.add_argument("op", choices=("add", "remove"))
    s.add_argument("ref", type=_issue_ref)
    s.add_argument("--reason", required=True)
    s = d.add_parser("request")
    s.add_argument("db", type=Path)
    s.add_argument("--to", required=True)
    s.add_argument("--file", required=True)
    s = d.add_parser("event")
    s.add_argument("db", type=Path)
    s.add_argument("--text", required=True)
    for name in ("unread", "show"):
        d.add_parser(name).add_argument("db", type=Path)
    s = d.add_parser("ack")
    s.add_argument("db", type=Path)
    s.add_argument("targets", nargs="+", type=_ack_target)
    s = d.add_parser("watch")
    s.add_argument("db", type=Path)
    s.add_argument("--interval", type=float, default=2.0)
    s = d.add_parser("wait-ack")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    s.add_argument("--timeout", type=float, required=True)
    d.add_parser("list").add_argument("root", type=Path)

    g = roles.add_parser("dialog").add_subparsers(dest="cmd", required=True)
    for name in ("read", "ack"):
        s = g.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("request", type=int)
    s = g.add_parser("notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--question", type=_qid)
    s.add_argument("--file", required=True)
    return p.parse_args(argv)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run(a: argparse.Namespace) -> int:
    if a.role == "driver" and a.cmd == "create":
        create(a.db, a.issue_repo, a.cl_repo, a.tracker)
        return 0
    if a.role == "driver" and a.cmd == "list":
        for r in list_records(a.root):
            print(json.dumps(r, ensure_ascii=False))
        return 0
    if a.role == "driver" and a.cmd == "watch":
        return watch(a.db, a.interval)
    if a.role == "driver" and a.cmd == "wait-ack":
        return 0 if wait_ack(a.db, a.request, a.timeout) else 3
    conn = connect(a.db)
    try:
        if a.role == "dialog":
            if a.cmd == "read":
                r = request_row(conn, a.request)
                _print_json({"to": r["to"], "text": r["text"]})
            elif a.cmd == "ack":
                dialog_ack(conn, a.request)
            else:
                print(notice(conn, a.request, a.question, _read_text(a.file)))
            return 0
        if a.cmd == "contract":
            set_contract(conn, _read_json(a.file))
        elif a.cmd == "state":
            words = _read_text(a.words_file) if a.words_file else None
            set_state(conn, a.state, words, a.reason)
        elif a.cmd == "issue":
            append(conn, "driver", "issue", {"op": a.op, "ref": a.ref, "reason": a.reason})
        elif a.cmd == "question":
            print(add_question(conn, _read_json(a.file)))
        elif a.cmd == "request":
            print(append(conn, "driver", "request", {"to": a.to, "text": _read_text(a.file)}))
        elif a.cmd == "evidence":
            append(conn, "driver", "evidence", _require_keys(_read_json(a.file), EVIDENCE_KEYS, "証拠"))
        elif a.cmd == "event":
            append(conn, "driver", "event", {"text": a.text})
        elif a.cmd == "unread":
            _print_json(unread(conn))
        elif a.cmd == "ack":
            driver_ack(conn, a.targets)
        elif a.cmd == "show":
            _print_json(summarize(conn))
        return 0
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except RecordError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
