-- Antigravity の transcript の adapter。$ANTIGRAVITY_APP_DATA_DIR (既定 ~/.gemini/antigravity-cli) の
-- brain/<conversation-id>/.system_generated/logs/transcript_full.jsonl の on-disk 形式を知り、common.sql が読む port の
-- view を作る。生の key 名はここと schemas/agy.json の外に書かない。
--
-- script が用意するものに加えて、次を読む。
--   table lake_agy_session_meta (session_id, cwd, is_agent): lake 直下の conversation_summaries.db から読んだ補助メタデータ
--   variable named_session_id: 問いが session を id で名指すとき、その id。無ければ NULL

-- 置き場の判定: 全文 transcript は brain/<conversation-id>/.system_generated/logs/transcript_full.jsonl だけを対象にする。
-- 同じ dir の transcript.jsonl (truncated) や chunks/.../*.jsonl は対象外。
DELETE FROM lake_entry WHERE NOT regexp_matches(rel, '^brain/[^/]+/\.system_generated/logs/transcript_full\.jsonl$');
SELECT CASE WHEN NOT coalesce(bool_or(readable), false) THEN error('lake_empty') END FROM lake_entry;

CREATE MACRO lake_line_epoch(line) AS
    CASE WHEN json_valid(line) THEN lake_ts_epoch(json_extract_string(line, '$.created_at')) END;

-- transcript ごとの session。session_id は置き場の conversation-id、cwd と is_agent は任意 DB メタデータから引く。
CREATE TEMP TABLE lake_agy_session AS
SELECT e.path,
       regexp_extract(e.rel, '^brain/([^/]+)/\.system_generated/logs/transcript_full\.jsonl$', 1) AS session_id,
       coalesce(m.cwd, '') AS cwd,
       coalesce(m.is_agent, false) AS is_agent
FROM lake_entry e
LEFT JOIN lake_agy_session_meta m
       ON m.session_id = regexp_extract(e.rel, '^brain/([^/]+)/\.system_generated/logs/transcript_full\.jsonl$', 1);

SET VARIABLE agents = (
    SELECT coalesce(list(e.rel), []::VARCHAR[])
    FROM lake_agy_session s JOIN lake_entry e USING (path)
    WHERE s.is_agent
);
-- session id で名指すと、問いの母集団に含まれる同じ id の transcript がちょうど 1 つでなければ止まる。
SET VARIABLE named_session = CASE WHEN getvariable('named_session_id') IS NULL THEN getvariable('named_session')
    ELSE (SELECT CASE WHEN count(*) = 1 THEN regexp_replace(first(e.rel), '\.jsonl$', '')
                      ELSE error('ambiguous_session') END
          FROM lake_agy_session s JOIN lake_entry e USING (path)
          WHERE s.session_id = getvariable('named_session_id')
            AND list_contains(getvariable('population'), CASE WHEN s.is_agent THEN 'subagent' ELSE 'main' END)) END;

CREATE MACRO lake_file_kind_of(rel) AS
    CASE WHEN list_contains(getvariable('agents')::VARCHAR[], rel) THEN 'subagent' ELSE 'main' END;

CREATE MACRO lake_in_named_session(rel) AS
    getvariable('named_session') IS NULL OR rel = getvariable('named_session') || '.jsonl';

-- 読めない dir の下には main も subagent もありうるので、読めない dir は常に母集団に関わる。
CREATE MACRO lake_dir_in_population(rel) AS true;

-- Antigravity は agent id と workflow を置き場に持たない。subagent の transcript は空文字、main は NULL にする。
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

-- <USER_REQUEST>...</USER_REQUEST> があればその内側 (先頭と末尾の改行 1 つ分を整える) を手入力本文として抽出する。
CREATE MACRO lake_agy_user_text(body) AS
    CASE WHEN regexp_matches(coalesce(body, ''), '(?s)<USER_REQUEST>.*?</USER_REQUEST>')
         THEN regexp_replace(
                  regexp_replace(
                      regexp_extract(body, '(?s)<USER_REQUEST>(.*?)</USER_REQUEST>', 1),
                      '^\r?\n', ''),
                  '\r?\n$', '')
         ELSE body
    END;

-- 行ごとの出来事。発話・tool・使用量のどれに当たるかをここの 1 本で決め、port の view はこれを読む。
-- turn_group は非 GENERIC の行ごとに増える番号で、直前の PLANNER_RESPONSE と後続の GENERIC 群を結び付ける。
CREATE VIEW lake_agy_event AS
WITH base AS (
    SELECT l.path, l.line_seq, l.line, s.session_id AS conv_session, s.cwd AS conv_cwd,
           lake_is_record(l.line) AS is_record,
           l.line IS NULL OR trim(l.line) = '' AS blank,
           strlen(coalesce(l.line, '')) + 1 AS line_bytes,
           CASE WHEN lake_is_record(l.line) THEN lake_json_int(l.line, '$.step_index') END AS step_index,
           lake_line_text(l.line, '$.source') AS rec_source,
           lake_line_text(l.line, '$.type') AS rec_type,
           lake_line_text(l.line, '$.status') AS rec_status,
           coalesce(lake_line_text(l.line, '$.created_at'), '') AS ts,
           lake_line_epoch(l.line) AS ts_epoch,
           l.line_seq - min(l.line_seq) OVER (PARTITION BY l.path) + 1 AS pos
    FROM lake_line l LEFT JOIN lake_agy_session s USING (path)
)
SELECT path, lake_file_kind_of(substr(path, getvariable('lake_root_length') + 2)) AS transcript_kind,
       line_seq, line AS raw_line, line, is_record, blank, line_bytes, pos,
       step_index, rec_source, rec_type, rec_status, ts, ts_epoch,
       coalesce(conv_session, '') AS session_id, coalesce(conv_cwd, '') AS cwd,
       coalesce(conv_session || ':' || pos, '') AS record_uuid,
       sum(CASE WHEN coalesce(rec_type, '') <> 'GENERIC' THEN 1 ELSE 0 END)
           OVER (PARTITION BY path ORDER BY line_seq) AS turn_group,
       CASE WHEN rec_type = 'USER_INPUT' AND rec_source = 'USER_EXPLICIT' THEN 'user'
            WHEN rec_type = 'GENERIC' THEN 'user'
            WHEN rec_type = 'PLANNER_RESPONSE' THEN 'assistant'
       END AS role
FROM base;

CREATE VIEW lake_file_read AS
SELECT path,
       count(*) FILTER (WHERE is_record) AS records,
       count(*) FILTER (WHERE NOT is_record AND NOT blank) AS broken_lines,
       count(*) FILTER (WHERE role IS NOT NULL AND ts_epoch IS NULL) AS ts_missing_records,
       sum(line_bytes) AS bytes_read
FROM lake_agy_event
GROUP BY path;

CREATE VIEW lake_port_session AS
SELECT path, line_seq, session_id, cwd, ts_epoch
FROM lake_agy_event
WHERE pos = 1;

CREATE VIEW lake_port_message AS
SELECT path, transcript_kind, cwd AS project_dir, line_seq, record_uuid, session_id, ts, ts_epoch, cwd,
       '' AS git_branch, '' AS cli_version, role,
       CASE WHEN rec_type = 'USER_INPUT' AND rec_source = 'USER_EXPLICIT' AND json_type(line, '$.content') = 'VARCHAR'
                THEN [lake_agy_user_text(json_extract_string(line, '$.content'))]
            WHEN rec_type = 'PLANNER_RESPONSE' AND json_type(line, '$.content') = 'VARCHAR'
                 AND json_extract_string(line, '$.content') <> ''
                THEN [json_extract_string(line, '$.content')]
            ELSE []::VARCHAR[] END AS text_blocks,
       coalesce(rec_type = 'GENERIC', false) AS has_tool_result,
       CASE WHEN rec_type = 'USER_INPUT' AND rec_source = 'USER_EXPLICIT' AND session_id <> ''
                 AND json_type(line, '$.content') = 'VARCHAR'
                THEN 'typed' END AS prompt_source,
       false AS is_meta, false AS is_sidechain, false AS is_compact_summary,
       NULL::BOOLEAN AS origin_is_object, NULL::VARCHAR AS origin_kind, NULL::VARCHAR AS origin_name
FROM lake_agy_event
WHERE role IN ('user', 'assistant');

-- PLANNER_RESPONSE の tool_calls を配列位置 (0 始まり) で展開し、<step_index>:<pos> を tool_use_id とする。
CREATE VIEW lake_agy_planner_calls AS
SELECT path, turn_group,
       coalesce(step_index::VARCHAR, 'line-' || pos) AS planner_key,
       len(json_transform(line -> '$.tool_calls', '["JSON"]')) AS call_count
FROM lake_agy_event
WHERE rec_type = 'PLANNER_RESPONSE' AND json_type(line, '$.tool_calls') = 'ARRAY'
  AND len(json_transform(line -> '$.tool_calls', '["JSON"]')) > 0;

CREATE VIEW lake_port_tool_call AS
WITH expanded AS (
    SELECT path, transcript_kind, line_seq, raw_line, record_uuid, session_id, ts, ts_epoch, cwd,
           coalesce(step_index::VARCHAR, 'line-' || pos) AS planner_key,
           unnest(calls) AS call_doc,
           (generate_subscripts(calls, 1) - 1)::BIGINT AS block_no
    FROM (
        SELECT *, json_transform(line -> '$.tool_calls', '["JSON"]') AS calls
        FROM lake_agy_event
        WHERE rec_type = 'PLANNER_RESPONSE' AND json_type(line, '$.tool_calls') = 'ARRAY'
    )
)
SELECT path, transcript_kind, line_seq, block_no, raw_line, record_uuid, false AS is_sidechain,
       session_id, ts, ts_epoch, cwd, '' AS attribution_skill, false AS is_inner,
       planner_key || ':' || block_no AS tool_use_id,
       coalesce(json_extract_string(call_doc, '$.name'), '') AS tool,
       tool_input,
       lake_first_string(tool_input, '$.CommandLine', '$.command', '$.cmd') AS command,
       lake_first_string(tool_input, '$.Path', '$.file_path', '$.path') AS target_path,
       lake_first_string(tool_input, '$.url', '$.url', '$.url') AS target_url,
       list_filter(coalesce(list_sort(json_keys(tool_input)), []),
                   lambda key: key NOT IN ('CommandLine', 'command', 'cmd', 'Path', 'file_path', 'path', 'url')) AS param_keys,
       '' AS unit_id, NULL::VARCHAR AS skill_args, NULL::VARCHAR AS launch_kind
FROM (
    SELECT *, CASE WHEN json_type(call_doc, '$.args') = 'OBJECT' THEN call_doc -> '$.args' END AS tool_input
    FROM expanded
);

-- 直前の PLANNER_RESPONSE の tool_calls 数と後続 GENERIC 数が一致するときだけ順序で対応付ける。
-- 一致しない曖昧なケースは tool_use_id を空にして未対応とし、成功扱いにしない。
CREATE VIEW lake_port_tool_result AS
WITH generics AS (
    SELECT path, line_seq, ts_epoch, turn_group, line, rec_status,
           row_number() OVER (PARTITION BY path, turn_group ORDER BY line_seq) - 1 AS result_pos,
           count(*) OVER (PARTITION BY path, turn_group) AS result_count
    FROM lake_agy_event
    WHERE rec_type = 'GENERIC'
), paired AS (
    SELECT g.path, g.line_seq, g.ts_epoch, g.line, g.rec_status,
           CASE WHEN p.call_count IS NOT NULL AND g.result_count = p.call_count
                THEN p.planner_key || ':' || g.result_pos
                ELSE '' END AS tool_use_id,
           coalesce(nullif(lake_flatten_result_text(g.line -> '$.content'), ''),
                    coalesce(json_extract_string(g.line, '$.error'), '')) AS full_text,
           json_exists(g.line, '$.error') AND json_type(g.line, '$.error') <> 'NULL'
               AND coalesce(json_extract_string(g.line, '$.error'), '') <> '' AS has_error
    FROM generics g
    LEFT JOIN lake_agy_planner_calls p
           ON p.path = g.path AND p.turn_group = g.turn_group
)
SELECT path, line_seq, ts_epoch, 0::BIGINT AS block_no, tool_use_id,
       NULL::VARCHAR AS denial_kind, full_text, NULL::JSON AS structured_result,
       CASE WHEN rec_status = 'ERROR' OR has_error THEN 'error'
            WHEN rec_status = 'DONE' AND NOT has_error THEN 'success'
            ELSE 'unknown' END AS outcome_base,
       CASE WHEN rec_status = 'ERROR' OR has_error
            THEN regexp_matches(lower(full_text), '(permission denied|operation not permitted|denied by user|user rejected)')
            ELSE false END AS is_permission_denial
FROM paired;

-- input_tokens と cache_read_tokens は別計上。キャッシュ作成量は未対応のため 0。
CREATE VIEW lake_port_token_usage AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, '' AS attribution_skill,
       record_uuid AS message_id,
       false AS is_synthetic,
       lake_json_int(line, '$.input_tokens') AS input_tokens,
       lake_json_int(line, '$.output_tokens') AS output_tokens,
       0::BIGINT AS cache_creation_input_tokens,
       coalesce(lake_json_int(line, '$.cache_read_tokens'), 0) AS cache_read_input_tokens
FROM lake_agy_event
WHERE rec_type = 'PLANNER_RESPONSE'
  AND lake_json_int(line, '$.input_tokens') IS NOT NULL
  AND lake_json_int(line, '$.output_tokens') IS NOT NULL;

-- Antigravity の transcript は問いへの答えを構造として持たない。
CREATE VIEW lake_question_answer AS
SELECT NULL::VARCHAR AS path, NULL::VARCHAR AS transcript_kind, NULL::BIGINT AS line_seq, NULL::VARCHAR AS record_uuid,
       NULL::VARCHAR AS ts, NULL::BIGINT AS question_no, NULL::VARCHAR AS question, NULL::VARCHAR AS answer
WHERE false;

CREATE MACRO lake_requires_read_evidence() AS true;
-- 名指しした transcript 自体が母集団で、別の dir に続きの transcript を持たない。
CREATE MACRO lake_dir_may_hide_read_evidence(rel) AS false;

-- read_file の全文読み取りだけを成功とみなす。部分読み引数 (StartLine / EndLine / ByteOffset) 付きは対象外。
-- 成功結果はホワイトリスト判定とし、先頭の任意タイムスタンプを除いたヘッダが
-- `Showing lines 1-<N> of <N>` (N >= 1) または空ファイルの `File is empty` のときだけ true にする。
-- 未対応・曖昧・800 行上限切り詰め・Partial read・未知/空結果は NULL (未完了) とする。
CREATE MACRO lake_read_evidence_rows(outcomes) AS TABLE
SELECT target_path,
       read_succeeded,
       NULL::VARCHAR AS missing_path,
       coalesce(read_succeeded, false) AS counted_in_history
FROM (
    SELECT target_path,
           CASE
               WHEN has_partial_arg THEN false
               WHEN NOT paired OR outcome_base = 'unknown' THEN NULL
               WHEN outcome_base <> 'success' THEN false
               WHEN NOT regexp_matches(result_body, '^Partial read \(')
                AND (
                    (
                        regexp_matches(result_body, '^Showing lines [0-9]+-[0-9]+ of [0-9]+(?:\r?\n|$)')
                        AND try_cast(regexp_extract(result_body, '^Showing lines ([0-9]+)-([0-9]+) of ([0-9]+)(?:\r?\n|$)', 1) AS BIGINT) = 1
                        AND try_cast(regexp_extract(result_body, '^Showing lines ([0-9]+)-([0-9]+) of ([0-9]+)(?:\r?\n|$)', 2) AS BIGINT)
                          = try_cast(regexp_extract(result_body, '^Showing lines ([0-9]+)-([0-9]+) of ([0-9]+)(?:\r?\n|$)', 3) AS BIGINT)
                        AND try_cast(regexp_extract(result_body, '^Showing lines ([0-9]+)-([0-9]+) of ([0-9]+)(?:\r?\n|$)', 3) AS BIGINT) >= 1
                    )
                    OR regexp_matches(result_body, '^File is empty(?:\r?\n)?$')
                )
                    THEN true
               ELSE NULL
           END AS read_succeeded
    FROM (
        SELECT o.target_path,
               o.paired,
               o.outcome_base,
               (json_exists(c.tool_input, '$.StartLine') AND json_type(c.tool_input, '$.StartLine') <> 'NULL')
                 OR (json_exists(c.tool_input, '$.EndLine') AND json_type(c.tool_input, '$.EndLine') <> 'NULL')
                 OR (json_exists(c.tool_input, '$.ByteOffset') AND json_type(c.tool_input, '$.ByteOffset') <> 'NULL')
                 AS has_partial_arg,
               regexp_replace(
                   coalesce(o.result_text, ''),
                   '^Created At: [^\r\n]*\r?\nCompleted At: [^\r\n]*\r?\n',
                   ''
               ) AS result_body
        FROM query_table(outcomes) o
        JOIN lake_port_tool_call c
          ON c.path = o.path AND c.line_seq = o.line_seq AND c.block_no = o.block_no
        WHERE o.tool = 'read_file' AND o.target_path <> ''
    )
);
