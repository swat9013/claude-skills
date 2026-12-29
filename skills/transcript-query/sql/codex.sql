-- Codex の rollout の adapter。$CODEX_HOME/sessions/ の rollout-*.jsonl の on-disk 形式を知り、common.sql が読む port の
-- view を作る。生の key 名はここと schemas/codex.json の外に書かない。
--
-- script が用意するものに加えて、次を読む。
--   variable named_session_id: 問いが session を id で名指すとき、その id。無ければ NULL

-- 置き場の判定: rollout は rollout-*.jsonl の名前で置かれる。ほかの file は lake の一覧から外す。
DELETE FROM lake_entry WHERE NOT regexp_matches(rel, '(^|/)rollout-[^/]*\.jsonl$');
SELECT CASE WHEN NOT coalesce(bool_or(readable), false) THEN error('lake_empty') END FROM lake_entry;

CREATE MACRO lake_line_epoch(line) AS
    CASE WHEN json_valid(line) THEN lake_ts_epoch(json_extract_string(line, '$.timestamp')) END;

-- rollout ごとの session。session id と cwd は最初の session_meta の値で、subagent の rollout は source に subagent を持つ。
SET VARIABLE population_paths = (SELECT coalesce(list(path ORDER BY path), []) FROM lake_entry WHERE readable);
CREATE TEMP TABLE lake_codex_rollout AS
WITH headers AS (
    SELECT path, row_number() OVER () AS seq, line AS meta
    FROM lake_read_lines(getvariable('population_paths'))
    WHERE contains(line, 'session_meta') AND lake_line_text(line, '$.type') = 'session_meta'
)
SELECT path, first(lake_line_text(meta, '$.payload.id') ORDER BY seq) AS session_id,
       first(lake_line_text(meta, '$.payload.cwd') ORDER BY seq) AS cwd,
       coalesce(bool_or(json_exists(meta, '$.payload.source.subagent')
                        OR lake_line_text(meta, '$.payload.source') = 'subagent'), false) AS is_agent
FROM headers
GROUP BY path;

SET VARIABLE agents = (SELECT list(rel) FROM lake_codex_rollout JOIN lake_entry USING (path) WHERE is_agent);
-- session id で名指すと、問いの母集団に含まれる同じ id の rollout がちょうど 1 つでなければ止まる。
SET VARIABLE named_session = CASE WHEN getvariable('named_session_id') IS NULL THEN getvariable('named_session')
    ELSE (SELECT CASE WHEN count(*) = 1 THEN regexp_replace(first(rel), '\.jsonl$', '')
                      ELSE error('ambiguous_session') END
          FROM lake_codex_rollout JOIN lake_entry USING (path)
          WHERE session_id = getvariable('named_session_id')
            AND list_contains(getvariable('population'), CASE WHEN is_agent THEN 'subagent' ELSE 'main' END)) END;

-- rollout は日付の dir に置かれ、subagent かは file の置き場でなく session_meta が決める。
CREATE MACRO lake_file_kind_of(rel) AS
    CASE WHEN list_contains(getvariable('agents')::VARCHAR[], rel) THEN 'subagent' ELSE 'main' END;

CREATE MACRO lake_in_named_session(rel) AS
    getvariable('named_session') IS NULL OR rel = getvariable('named_session') || '.jsonl';

-- 読めない dir の下には main も subagent もありうるので、読めない dir は常に母集団に関わる。
CREATE MACRO lake_dir_in_population(rel) AS true;

-- rollout は agent id と workflow を置き場に持たない。subagent の rollout は空文字、main は NULL にする。
CREATE VIEW lake_file AS
SELECT path, rel, readable, size_bytes, file_kind, file_kind AS transcript_kind,
       CASE WHEN file_kind = 'subagent' THEN '' END AS agent_id,
       CASE WHEN file_kind = 'subagent' THEN '' END AS workflow_run_id, NULL::VARCHAR AS session_dir
FROM (SELECT *, lake_file_kind_of(rel) AS file_kind FROM lake_entry WHERE lake_in_named_session(rel));

SET VARIABLE population_paths = (
    SELECT coalesce(list(path ORDER BY path), [])
    FROM lake_file
    WHERE readable AND list_contains(getvariable('population'), transcript_kind)
);

-- read_csv は file の一覧が空だと bind で落ちるので、理由の分かる失敗で先に止める。
SELECT CASE WHEN len(getvariable('population_paths')) = 0 THEN error('lake_empty') END;

CREATE VIEW lake_line AS
SELECT path, row_number() OVER () AS line_seq, line
FROM lake_read_lines(getvariable('population_paths'));

-- 行ごとの出来事。発話・tool・使用量のどれに当たるかをここの 1 本で決め、port の view はこれを読む。
-- turn は file の中で turn_context の record を区切りに数えた番号で、最初の区切りの前は 0。
-- 発話は user_message のイベントと item_completed の UserMessage の text の両方から採る。同じ発話の二重記録は 1 つに数える:
-- 同じ turn の中で本文が同じものどうしを現れた順に 1 対 1 で組み、組んだ相手との時刻の差が lake_codex_echo_seconds 以内なら
-- その UserMessage を数えない。別の turn の同じ本文・組む相手の無い繰り返し・時刻の欠けた記録・時刻の離れた記録は組まずに
-- 両方を数える (決めきれない記録は落とさずに数える側に倒す)。
-- record_uuid は session id と file の中の 1 始まりの行番号。
CREATE MACRO lake_codex_echo_seconds() AS 5;

CREATE VIEW lake_codex_event AS
WITH events AS (
    SELECT l.path, l.line_seq, l.line, r.session_id AS rollout_session, r.cwd AS rollout_cwd,
           lake_line_text(l.line, '$.type') AS kind, lake_line_epoch(l.line) AS ts_epoch,
           CASE WHEN lake_is_record(l.line) THEN l.line -> '$.payload' END AS p,
           l.line_seq - min(l.line_seq) OVER (PARTITION BY l.path) + 1 AS pos
    FROM lake_line l LEFT JOIN lake_codex_rollout r USING (path)
), spoken AS (
    SELECT *, CASE WHEN kind = 'response_item' THEN json_extract_string(p, '$.type') END AS item_kind,
           coalesce(sum(CASE WHEN kind = 'turn_context' THEN 1 END) OVER (PARTITION BY path ORDER BY line_seq), 0) AS turn,
           CASE WHEN kind = 'event_msg' AND json_extract_string(p, '$.type') = 'user_message'
                     AND json_type(p, '$.message') = 'VARCHAR'
                    THEN json_extract_string(p, '$.message')
                WHEN kind = 'event_msg' AND json_extract_string(p, '$.type') = 'item_completed'
                     AND json_extract_string(p, '$.item.type') = 'UserMessage'
                    THEN array_to_string(list_transform(list_filter(json_transform(p -> '$.item.content', '["JSON"]'),
                        lambda b: json_extract_string(b, '$.type') = 'text'),
                        lambda b: json_extract_string(b, '$.text')), chr(10)) END AS spoken_words,
           CASE WHEN kind = 'event_msg' THEN json_extract_string(p, '$.type') END AS event_kind,
           CASE WHEN kind = 'token_usage_record' THEN p -> '$.usage'
                WHEN kind = 'event_msg' AND json_extract_string(p, '$.type') = 'token_count'
                    THEN p -> '$.info.last_token_usage' END AS tokens
    FROM events
), ranked AS (
    SELECT *, CASE WHEN spoken_words IS NOT NULL
                   THEN row_number() OVER (PARTITION BY path, turn, event_kind, spoken_words ORDER BY line_seq) END AS nth
    FROM spoken
), items AS (
    SELECT r.* EXCLUDE (spoken_words, event_kind, nth),
           CASE WHEN r.event_kind = 'item_completed' AND EXISTS (
                    SELECT 1 FROM ranked e
                    WHERE e.path = r.path AND e.turn = r.turn AND e.event_kind = 'user_message'
                      AND e.spoken_words = r.spoken_words AND e.nth = r.nth
                      AND abs(e.ts_epoch - r.ts_epoch) <= lake_codex_echo_seconds())
                THEN NULL ELSE r.spoken_words END AS words
    FROM ranked r
)
SELECT path, lake_file_kind_of(substr(path, getvariable('lake_root_length') + 2)) AS transcript_kind, line_seq,
       line AS raw_line, lake_is_record(line) AS is_record, line IS NULL OR trim(line) = '' AS blank,
       strlen(coalesce(line, '')) + 1 AS line_bytes,
       rollout_session, coalesce(rollout_session, '') AS session_id, coalesce(rollout_cwd, '') AS cwd,
       coalesce(rollout_session || ':' || pos, '') AS record_uuid,
       coalesce(lake_line_text(line, '$.timestamp'), '') AS ts, ts_epoch, turn,
       kind, p, item_kind, words, tokens,
       CASE WHEN words IS NOT NULL OR item_kind IN ('function_call_output', 'custom_tool_call_output') THEN 'user'
            WHEN item_kind IN ('function_call', 'custom_tool_call', 'local_shell_call') OR tokens IS NOT NULL
                 OR (item_kind = 'message' AND json_extract_string(p, '$.role') = 'assistant'
                     AND json_type(p, '$.content') = 'ARRAY') THEN 'assistant'
       END AS role
FROM items;

-- 発話・tool・使用量の行だけが時刻を持つ出来事で、ほかの行の時刻の欠けは欠損に数えない。
CREATE VIEW lake_file_read AS
SELECT path,
       count(*) FILTER (WHERE is_record) AS records,
       count(*) FILTER (WHERE NOT is_record AND NOT blank) AS broken_lines,
       count(*) FILTER (WHERE role IS NOT NULL AND ts_epoch IS NULL) AS ts_missing_records,
       sum(line_bytes) AS bytes_read
FROM lake_codex_event
GROUP BY path;

CREATE VIEW lake_port_session AS
SELECT path, line_seq, session_id, cwd, ts_epoch
FROM lake_codex_event
WHERE kind = 'session_meta';

-- 入力の写しや既知の注入文で始まる発話は手入力に数えない。自動で送った依頼とは区別できない。
CREATE VIEW lake_port_message AS
SELECT path, transcript_kind, cwd AS project_dir, line_seq, record_uuid, session_id, ts, ts_epoch, cwd,
       '' AS git_branch, '' AS cli_version, role,
       CASE WHEN words IS NOT NULL THEN [words]
            WHEN item_kind = 'message' THEN list_transform(list_filter(json_transform(p -> '$.content', '["JSON"]'),
                lambda b: json_extract_string(b, '$.type') = 'output_text' AND json_type(b, '$.text') = 'VARCHAR'),
                lambda b: json_extract_string(b, '$.text'))
            ELSE []::VARCHAR[] END AS text_blocks,
       coalesce(item_kind IN ('function_call_output', 'custom_tool_call_output'), false) AS has_tool_result,
       CASE WHEN words IS NOT NULL AND session_id <> ''
                AND NOT regexp_matches(words, '^\s*(# AGENTS\.md instructions|<(environment_context|permissions instructions|skills_instructions|skill|turn_aborted|subagent_notification|system-reminder|developer_instructions|user_instructions)>)')
            THEN 'typed' END AS prompt_source,
       false AS is_meta, false AS is_sidechain, false AS is_compact_summary,
       NULL::BOOLEAN AS origin_is_object, NULL::VARCHAR AS origin_kind, NULL::VARCHAR AS origin_name
FROM lake_codex_event
WHERE role IN ('user', 'assistant') AND (words IS NOT NULL OR item_kind IS NOT NULL);

-- 関数の引数は JSON の文字列で、カスタム tool の入力は文字列のまま input に入れる。ローカルの shell の呼出しは action を入力にする。
-- shell の command は文字列か引数の配列で、配列は空白でつないで command に持ち上げる。
CREATE VIEW lake_port_tool_call AS
SELECT path, transcript_kind, line_seq, 0::BIGINT AS block_no, raw_line, record_uuid, false AS is_sidechain,
       session_id, ts, ts_epoch, cwd, '' AS attribution_skill, false AS is_inner,
       coalesce(json_extract_string(p, '$.call_id'), '') AS tool_use_id,
       coalesce(json_extract_string(p, '$.name'), CASE WHEN item_kind = 'local_shell_call' THEN 'local_shell' END, '') AS tool,
       tool_input,
       coalesce(nullif(lake_first_string(tool_input, '$.cmd', '$.command', '$.command'), ''),
                CASE WHEN json_type(tool_input, '$.command') = 'ARRAY'
                     THEN array_to_string(lake_json_strings(tool_input -> '$.command'), ' ') END, '') AS command,
       lake_first_string(tool_input, '$.file_path', '$.path', '$.notebook_path') AS target_path,
       lake_first_string(tool_input, '$.url', '$.url', '$.url') AS target_url,
       list_filter(coalesce(list_sort(json_keys(tool_input)), []),
                   lambda key: key NOT IN ('cmd', 'command', 'file_path', 'path', 'notebook_path', 'url')) AS param_keys,
       '' AS unit_id, NULL::VARCHAR AS skill_args, NULL::VARCHAR AS launch_kind
FROM (
    SELECT *, CASE WHEN json_type(given) = 'OBJECT' THEN given END AS tool_input
    FROM (
        SELECT *, CASE WHEN item_kind = 'local_shell_call' THEN p -> '$.action'
                       WHEN json_exists(p, '$.arguments') THEN lake_json_value(p, '$.arguments')
                       ELSE json_object('input', p -> '$.input') END AS given
        FROM lake_codex_event
        WHERE item_kind IN ('function_call', 'custom_tool_call', 'local_shell_call')
    )
);

-- 結果は成否を持たないので outcome_base は unknown。
CREATE VIEW lake_port_tool_result AS
SELECT path, line_seq, ts_epoch, 0::BIGINT AS block_no, coalesce(json_extract_string(p, '$.call_id'), '') AS tool_use_id,
       NULL::VARCHAR AS denial_kind, lake_flatten_result_text(p -> '$.output') AS full_text, NULL::JSON AS structured_result,
       'unknown' AS outcome_base, false AS is_permission_denial
FROM lake_codex_event
WHERE item_kind IN ('function_call_output', 'custom_tool_call_output');

-- 入力はキャッシュ読取分を分け、推論分を出力に加算しない。キャッシュ作成量は読まない (未対応) ので 0。
-- token_count は累計値ごとに 1 つの応答とみなし、同じ累計値の繰り返しを先に 1 回へ落とす。同じ応答を token_usage_record と
-- token_count の両方に記録したものは 1 回に数える: 落とした後の行で、同じ turn の中で入力・キャッシュ読取・出力の値が同じ
-- ものどうしを現れた順に 1 対 1 で組み、組んだ token_count を数えない。token_count は tool の結果の後に書かれ、応答との時刻の差に
-- 上限が無いので、時刻では組まない。別の turn の同じ値・組む相手の無い値は組まずに両方を数える。
CREATE VIEW lake_port_token_usage AS
WITH usage AS (
    SELECT *, CASE WHEN kind = 'token_usage_record' THEN json_extract_string(p, '$.response_id')
                   ELSE rollout_session || ':' || json_extract_string(p, '$.info.total_token_usage.total_tokens')
              END AS message_id
    FROM (
        SELECT *, lake_json_int(tokens, '$.input_tokens') AS inputs,
               coalesce(lake_json_int(tokens, '$.cached_input_tokens'), 0) AS cached,
               lake_json_int(tokens, '$.output_tokens') AS outputs
        FROM lake_codex_event
        WHERE tokens IS NOT NULL
    )
    WHERE inputs >= cached AND outputs IS NOT NULL
), deduplicated AS (
    SELECT *
    FROM usage
    QUALIFY kind = 'token_usage_record' OR message_id IS NULL
         OR row_number() OVER (PARTITION BY path, kind, message_id ORDER BY line_seq) = 1
), responses AS (
    SELECT *, row_number() OVER (PARTITION BY path, turn, kind, inputs, cached, outputs ORDER BY line_seq) AS nth
    FROM deduplicated
)
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, '' AS attribution_skill, message_id,
       false AS is_synthetic,
       inputs - cached AS input_tokens, outputs AS output_tokens, 0::BIGINT AS cache_creation_input_tokens,
       cached AS cache_read_input_tokens
FROM responses c
WHERE kind = 'token_usage_record' OR NOT EXISTS (
    SELECT 1 FROM responses r
    WHERE r.kind = 'token_usage_record' AND r.path = c.path AND r.turn = c.turn AND r.nth = c.nth
      AND r.inputs = c.inputs AND r.cached = c.cached AND r.outputs = c.outputs);

-- rollout は問いへの答えを構造として持たない。
CREATE VIEW lake_question_answer AS
SELECT NULL::VARCHAR AS path, NULL::VARCHAR AS transcript_kind, NULL::BIGINT AS line_seq, NULL::VARCHAR AS record_uuid,
       NULL::VARCHAR AS ts, NULL::BIGINT AS question_no, NULL::VARCHAR AS question, NULL::VARCHAR AS answer
WHERE false;

CREATE MACRO lake_requires_read_evidence() AS true;
-- 名指しした rollout 自体が母集団で、別の dir に続きの transcript を持たない。
CREATE MACRO lake_dir_may_hide_read_evidence(rel) AS false;

-- Match the whole JavaScript input. The only accepted pragma raises the output limit for a retry.
CREATE VIEW lake_strict_read_evidence AS
WITH calls AS (
    SELECT path, line_seq, item_kind, json_extract_string(p, '$.call_id') AS call_id,
           count(*) OVER (PARTITION BY path, json_extract_string(p, '$.call_id')) AS call_count,
           CASE
               WHEN item_kind = 'function_call' AND json_extract_string(p, '$.name') = 'exec_command'
                   THEN lake_json_value(p, '$.arguments')
               WHEN item_kind = 'custom_tool_call' AND json_extract_string(p, '$.name') = 'exec'
                   THEN try_cast(regexp_extract(json_extract_string(p, '$.input'),
                       '^\s*(?:// @exec: \{"max_output_tokens": 30000\}\r?\n)?text\(await tools\.exec_command\((\{[^\r\n]*\})\)\);?\s*$', 1) AS JSON)
           END AS arguments
    FROM lake_codex_event
    WHERE item_kind IN ('function_call', 'custom_tool_call', 'local_shell_call')
), reads AS (
    SELECT *, coalesce(
        nullif(regexp_extract(json_extract_string(arguments, '$.cmd'), '^cat ''(/[^''[:cntrl:]]+)''$', 1), ''),
        regexp_extract(json_extract_string(arguments, '$.cmd'), '^cat (/[A-Za-z0-9_./\p{L}\p{M}\p{N}-]+)$', 1)
    ) AS target_path
    FROM calls
    WHERE json_type(arguments) = 'OBJECT' AND json_keys(arguments) = ['cmd']
), result_envelopes AS (
    SELECT path, line_seq, item_kind, json_extract_string(p, '$.call_id') AS call_id,
           json_extract_string(p, '$.output') AS output_text,
           try_cast(json_extract_string(p, '$.output[1].text') AS JSON) AS shell_result,
           item_kind = 'function_call_output' AND json_type(p, '$.output') = 'VARCHAR' AS direct_result,
           item_kind = 'custom_tool_call_output' AND json_type(p, '$.output') = 'ARRAY'
               AND json_array_length(p, '$.output') = 2
               AND regexp_full_match(json_extract_string(p, '$.output[0].text'),
                   'Script completed\nWall time [0-9.]+ seconds\nOutput:\n') AS wrapped_result
    FROM lake_codex_event
    WHERE item_kind IN ('function_call_output', 'custom_tool_call_output')
), decoded_results AS (
    SELECT *,
           CASE WHEN direct_result THEN regexp_extract(output_text,
               '(?s)^Chunk ID: [a-f0-9]+\r?\nWall time: [0-9.]+ seconds\r?\nProcess exited with code ([0-9]+)\r?\n'
               '(?:Original token count: ([0-9]+)\r?\n)?(?:Output|Final output):(?:\r?\n|$)(.*)$',
               ['exit_code', 'original_token_count', 'contents'])
           END AS direct_shell_result,
           CASE WHEN wrapped_result THEN
               CASE
                   WHEN coalesce(json_type(shell_result, '$.exit_code'), '') NOT IN ('BIGINT', 'UBIGINT')
                       THEN 'payload.output[1].text.exit_code'
                   WHEN json_type(shell_result, '$.output') IS DISTINCT FROM 'VARCHAR'
                       THEN 'payload.output[1].text.output'
               END
           END AS missing_path
    FROM result_envelopes
), result_contents AS (
    SELECT path, line_seq, item_kind, call_id, missing_path,
           CASE WHEN direct_result THEN try_cast(direct_shell_result.exit_code AS BIGINT)
                WHEN wrapped_result AND missing_path IS NULL
                    THEN try_cast(json_extract_string(shell_result, '$.exit_code') AS BIGINT)
           END AS exit_code,
           CASE WHEN direct_result THEN direct_shell_result.contents
                WHEN wrapped_result THEN json_extract_string(shell_result, '$.output')
           END AS contents,
           CASE WHEN direct_result THEN try_cast(direct_shell_result.original_token_count AS UBIGINT)
                WHEN wrapped_result AND json_type(shell_result, '$.original_token_count') IN ('BIGINT', 'UBIGINT')
                    THEN try_cast(json_extract_string(shell_result, '$.original_token_count') AS UBIGINT)
           END AS original_token_count
    FROM decoded_results
), truncation_signals AS (
    SELECT *,
           try_cast(regexp_extract(contents,
               '^Warning: truncated output \(original token count: ([0-9]+)\)\r?\nTotal output lines: [0-9]+\r?\n\r?\n',
               1) AS UBIGINT) AS warning_token_count,
           try_cast(regexp_extract(contents, '…([1-9][0-9]*) tokens truncated…', 1) AS UBIGINT) AS omitted_tokens
    FROM result_contents
), results AS (
    SELECT path, line_seq, item_kind, call_id, missing_path,
           CASE
               -- Tool metadata takes precedence over text that may be quoted by the file.
               WHEN omitted_tokens <= coalesce(original_token_count, warning_token_count) THEN NULL
               -- A count in tokens cannot corroborate a count of omitted characters.
               WHEN warning_token_count IS NOT NULL
                    AND regexp_matches(contents, '…[1-9][0-9]* chars truncated…') THEN NULL
               ELSE exit_code
           END AS exit_code
    FROM truncation_signals
)
SELECT c.target_path,
       CASE WHEN c.call_count = 1 AND count(r.line_seq) = 1 THEN first(r.exit_code) = 0 END AS read_succeeded,
       CASE WHEN c.call_count = 1 AND count(r.line_seq) = 1 THEN first(r.missing_path) END AS missing_path
FROM reads c
LEFT JOIN results r
       ON r.path = c.path AND r.call_id = c.call_id AND c.call_id <> '' AND r.line_seq > c.line_seq
      AND r.item_kind = c.item_kind || '_output'
WHERE c.target_path <> ''
GROUP BY c.path, c.line_seq, c.target_path, c.call_count;


CREATE MACRO lake_read_evidence_rows(outcomes) AS TABLE
    SELECT target_path, read_succeeded, missing_path, read_succeeded AS counted_in_history
    FROM lake_strict_read_evidence;
