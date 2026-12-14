"""名指しした session の main と subagent が Read tool で読んだ file を、path ごとの回数で引く slice。

読んだかを確かめる呼び出し元は session の transcript の置き場を知らないので、session id から adapter が transcript を引く。
呼び出し元の手順は subagent の中でも動くので、母集団は main と subagent の両方に固定し、選ばせない。
呼び出しの結果が error か user-reject の Read は、file を読めていないので数えない (結果の record が無い Read は数える側に倒す)。
ここが持つのは path を数える範囲と並べ方だけで、path は transcript に記録されたまま返す。
"""

from __future__ import annotations

from named_query import ALL_POPULATION, NamedQuery

CONTRACT = {
    "rows": "Read tool の呼出しの対象 path ごとに 1 行。path の順に並ぶ",
    "columns": {
        "path": "transcript に記録された Read の対象 path。正規化しない",
        "reads": "その path を Read した回数",
    },
    "notes": [
        "数えるのは Read tool の呼出しだけで、Bash の cat・grep や hook・skill の注入で載った本文は数えない",
        "結果が error か user-reject の Read は数えない。結果の record が無い Read と、結果から成否を決められない Read は数える",
        "母集団は名指しした session の main と、その session の subagent の transcript。保証するのは同じ session のどれかの agent が読んだことまでで、どの agent が読んだかは区別しない",
        "path は正規化しない。symlink・worktree の表記の違いは呼び出し元が畳む",
        "観測窓は形式の照合の範囲で、行の絞り込みには使わない",
    ],
}

SQL = """
SELECT target_path AS path, count(*) AS reads
FROM lake_tool_outcome
WHERE tool = 'Read' AND target_path <> '' AND outcome_base NOT IN ('error', 'user-reject')
GROUP BY target_path
ORDER BY target_path
"""

QUERY = NamedQuery(sql=SQL, contract=CONTRACT, params={"session_id": None}, population=lambda _params: ALL_POPULATION,
                   named_session_id="session_id")
