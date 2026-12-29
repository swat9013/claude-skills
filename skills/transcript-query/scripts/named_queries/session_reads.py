"""ファイルを読んだ根拠を path ごとの回数で引く。Claude Code は、名指しした session の main と subagent が Read tool で読んだ file を、path ごとの回数で引く slice。

読んだかを確かめる呼び出し元は session の transcript の置き場を知らないので、session id から adapter が transcript を引く。
呼び出し元の手順は subagent の中でも動くので、母集団は main と subagent の両方に固定し、選ばせない。
呼び出しの結果が error か user-reject の Read は、file を読めていないので数えない (結果の record が無い Read は数える側に倒す)。
ここが持つのは path を数える範囲と並べ方だけで、path は transcript に記録されたまま返す。Codex は名指しした rollout の定型読み取りと対応する結果を使う。
"""

from __future__ import annotations

import os
from collections import Counter

from named_query import ALL_POPULATION, NamedQuery, Stopped

CONTRACT = {
    "rows": "読み取りの対象 path ごとに 1 行。path の順に並ぶ",
    "columns": {
        "path": "transcript に記録された Read の対象 path。正規化しない",
        "reads": "その path を Read した回数",
    },
    "notes": [
        "Claude Code で数えるのは Read tool の呼出しだけで、Bash の cat・grep や hook・skill の注入で載った本文は数えない",
        "Claude Code では結果が error か user-reject の Read は数えない。結果の record が無い Read と、結果から成否を決められない Read は数える",
        "Claude Code の母集団は名指しした session の main と、その session の subagent の transcript。保証するのは同じ session のどれかの agent が読んだことまでで、どの agent が読んだかは区別しない",
        "Codex の母集団は名指しした rollout のみ。単一の絶対 path の cat と対応する exit 0 の結果を数える。同じ対象の再読に成功したら、その結果で照合する",
        "Antigravity の母集団は名指しした transcript のみ。行範囲・バイト位置の指定が無い read_file と対応する切り詰め無しの成功結果を数える。同じ対象の再読に成功したら、その結果で照合する",
        "path は正規化しない。symlink・worktree の表記の違いは呼び出し元が畳む",
        "観測窓は形式の照合の範囲で、行の絞り込みには使わない",
    ],
}

SQL = """
SELECT target_path AS path, count(*) AS reads
FROM lake_read_evidence
WHERE counted_in_history
GROUP BY target_path
ORDER BY path
"""


CURRENT_CONTRACT = {
    **CONTRACT,
    "notes": [
        "対象の絶対 path ごとに成功した読み取りを数える。対象の指定を省くと現在の母集団の読み取り全体を調べる",
        "現在セッションの特定、読み取りと成功結果の対応は入力元の adapter の契約に従う",
        "Claude Code を非対話 (claude -p) で起動した session の subagent は、成否の印を省いた読める結果を成功と推定する。"
        "結果の記録そのものから非対話の起動を確かめられる場合に限る (Claude Code 2.1.356〜2.1.358 の記録で確かめた)",
    ],
}

def verified_rows(con, paths: tuple[str, ...], degradation: dict) -> list[tuple[str, int]]:
    """成功の証拠を数える。組が壊れた対象は成功した再読があれば照合できる。"""
    unreadable_dirs = con.execute(
        "SELECT count(*) FROM unnest(getvariable('unreadable_lake_dirs')::VARCHAR[]) AS d(rel) "
        "WHERE lake_dir_may_hide_read_evidence(rel)"
    ).fetchone()[0]
    if unreadable_dirs:
        raise Stopped("incomplete_reads", "対象セッションの読み取り記録を含みうるディレクトリを読めません",
                      cause="unreadable_session_dirs", unreadable_dirs=unreadable_dirs)
    if any(degradation[key] for key in ("broken_lines", "undecodable_files", "unreadable_files")):
        raise Stopped("incomplete_reads", "現在のセッションに読めない記録があるため、読み取りの証拠を照合できません")
    targets = {os.path.realpath(path) for path in paths}
    successes: Counter[str] = Counter()
    complete: set[str] = set()
    incomplete: dict[str, set[str]] = {}
    for raw_path, succeeded, missing_path in con.execute(
        "SELECT target_path, read_succeeded, missing_path FROM lake_read_evidence"
    ).fetchall():
        if not os.path.isabs(raw_path):
            continue
        canonical = os.path.realpath(raw_path)
        if targets and canonical not in targets:
            continue
        if succeeded is None:
            missing = incomplete.setdefault(canonical, set())
            if missing_path:
                missing.add(missing_path)
        elif succeeded:
            successes[raw_path] += 1
            complete.add(canonical)
    unresolved = incomplete.keys() - complete
    missing_paths = sorted({key for path in unresolved for key in incomplete[path]})
    if missing_paths:
        raise Stopped("schema_mismatch", "照合対象の読み取りの結果形式が一致しません", missing_paths=missing_paths)
    if unresolved or (not targets and not successes):
        raise Stopped("incomplete_reads", "照合対象の読み取りに対応する成功結果を確かめられません")
    return sorted(successes.items())

QUERY = NamedQuery(sql=SQL, contract=CONTRACT, params={"session_id": None}, population=lambda _params: ALL_POPULATION,
                   named_session_id="session_id")
