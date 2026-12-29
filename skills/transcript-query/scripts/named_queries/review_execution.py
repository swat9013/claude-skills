"""検査の一時 dir を受けた Skill 起動と、同じ記録の tool の入出力を引く。"""

from named_query import ALL_POPULATION, NamedQuery

SQL = """
WITH launches AS (
    SELECT path, line_seq, tool_use_id, skill_args
    FROM lake_port_tool_call
    WHERE tool = 'Skill' AND unit_id = $skill
      AND list_contains(string_split(skill_args, chr(10)), '検査記録の dir: ' || $run_dir)
), bounds AS (
    SELECT l.*, (SELECT min(c.line_seq) FROM lake_port_tool_call c
                 WHERE c.path = l.path AND c.line_seq > l.line_seq
                   AND c.tool = 'Skill' AND c.unit_id = $skill) AS next_line
    FROM launches l
)
SELECT l.path AS transcript, l.tool_use_id AS invocation,
       c.tool_use_id AS call, c.line_seq AS position, c.tool,
       lake_redact_secrets(CASE c.tool WHEN 'Skill' THEN c.skill_args WHEN 'Read' THEN c.target_path
                           ELSE c.command END) AS input,
       r.outcome_base AS outcome,
       CASE WHEN r.tool_use_id IS NOT NULL THEN lake_redact_secrets(r.full_text) END AS output
FROM bounds l
JOIN lake_port_tool_call c ON c.path = l.path AND c.line_seq >= l.line_seq
    AND (l.next_line IS NULL OR c.line_seq < l.next_line)
LEFT JOIN lake_port_tool_result r ON r.path = c.path AND r.tool_use_id = c.tool_use_id
    AND r.line_seq > c.line_seq AND (l.next_line IS NULL OR r.line_seq < l.next_line)
WHERE c.tool_use_id = l.tool_use_id
   OR (c.tool = 'Read' AND starts_with(c.target_path, $run_dir || '/'))
   OR (c.tool = 'Bash' AND contains(c.command, $run_dir || '/'))
ORDER BY transcript, position, c.block_no
"""

QUERY = NamedQuery(
    sql=SQL,
    contract={
        "rows": "検査 dir を受けた起動と、その次の同じ skill の起動までに同じ transcript で dir を使った呼出し",
        "columns": {
            "transcript": "実行記録の参照", "invocation": "起動の識別子", "call": "各呼出しの識別子",
            "position": "記録内の順序", "tool": "tool 名", "input": "実際の引数・コマンド・読み取り先",
            "outcome": "対応する結果の成否。結果なしは null",
            "output": "結果の本文。空で結果が一意なら、標準出力、Read の本文、文字列の結果を補う。出力なしは空文字、結果なしは null",
        },
        "notes": ["既知の形の秘密は伏せる。伏せ字や切り詰めで照合できない場合は証拠に使わない。",
                  "Claude Code を非対話 (claude -p) で起動した session の subagent は、成否の印を省いた読める結果の outcome を "
                  "success と推定する。結果の記録そのものから非対話の起動を確かめられる場合に限る "
                  "(Claude Code 2.1.356〜2.1.358 の記録で確かめた)。"],
    },
    params={"session_id": None, "skill": None, "run_dir": None},
    named_session_id="session_id",
    population=lambda _params: ALL_POPULATION,
)
