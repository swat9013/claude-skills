-- Claude Code の transcript の adapter。`~/.claude/projects/` の on-disk 形式を知り、common.sql が読む port の view と、
-- Claude Code 固有の view を作る。生の key 名はここと schemas/claude.json の外に書かない。
--
-- script が用意するものに加えて、次を読む。
--   variable record_structure: json_transform に渡す列の宣言 (schemas/claude.json から作る)

-- session id は 2 つの表記を持つ。どちらを先に見るかはここの 1 本だけが決める。
CREATE MACRO lake_session_of(camel, snake) AS coalesce(nullif(camel, ''), nullif(snake, ''), '');
CREATE MACRO lake_line_session(line) AS
    lake_session_of(lake_line_text(line, '$.sessionId'), lake_line_text(line, '$.session_id'));
-- 行の時刻 (unix 秒)。欠損・解釈不能は NULL。窓の条件で NULL をどちらへ倒すかは問いの側が決める。
CREATE MACRO lake_line_epoch(line) AS
    CASE WHEN json_valid(line) THEN lake_ts_epoch(json_extract_string(line, '$.timestamp')) END;

-- 置き場の判定 (設計規則 (8)): 何が subagent の transcript かはここの 1 本だけが決める。
-- <project>/<session>/ の下は subagents/ の直下と subagents/workflows/<run>/ の直下の agent-<id>.jsonl だけが
-- subagent の transcript で、workflow の進行ログは transcript でない。それ以外は読まずに件数に出す。
CREATE MACRO lake_file_kind_of(rel) AS
    CASE
        WHEN regexp_full_match(rel, '[^/]+/[^/]+\.jsonl') THEN 'main'
        WHEN regexp_full_match(rel, '[^/]+/[^/]+/subagents/agent-[^/]+\.jsonl') THEN 'subagent'
        WHEN regexp_full_match(rel, '[^/]+/[^/]+/subagents/workflows/[^/]+/agent-[^/]+\.jsonl') THEN 'subagent'
        WHEN regexp_full_match(rel, '[^/]+/[^/]+/subagents/workflows/[^/]+/journal\.jsonl') THEN 'workflow_journal'
        ELSE 'unrecognized'
    END;

-- transcript file が属する project の dir 名。
CREATE MACRO lake_project_dir(path) AS
    regexp_extract(substr(path, getvariable('lake_root_length') + 2), '^([^/]+)/', 1);

-- 問いが transcript を名指すと、読む範囲はその file と session dir の下だけになる。
CREATE MACRO lake_in_named_session(rel) AS
    getvariable('named_session') IS NULL
    OR rel = getvariable('named_session') || '.jsonl'
    OR starts_with(rel || '/', getvariable('named_session') || '/');

-- 読めない dir が母集団に関わるか。main の transcript は project dir の直下にだけ置かれる。
-- agent id で名指す問いでも dir は名指しで絞らない。読めない dir の下に名指した transcript がありうる。
CREATE MACRO lake_dir_in_population(rel) AS
    lake_in_named_session(rel) AND (list_contains(getvariable('population'), 'subagent') OR NOT contains(rel, '/'));

CREATE MACRO lake_agent_id_of(rel) AS regexp_extract(rel, 'agent-([^/]+)\.jsonl$', 1);

-- 問いが subagent を agent id で名指すと、読む範囲はその id の transcript と meta だけになる。
-- 何が subagent の transcript かは lake_file_kind_of が決め、ここは file 名の id だけを見る。
CREATE MACRO lake_in_named_scope(rel) AS
    lake_in_named_session(rel)
    AND (getvariable('named_agent') IS NULL
         OR lake_agent_id_of(regexp_replace(rel, '\.meta\.json$', '.jsonl')) = getvariable('named_agent'));
CREATE MACRO lake_workflow_run_of(rel) AS regexp_extract(rel, '/workflows/([^/]+)/', 1);

CREATE VIEW lake_file AS
SELECT path, rel, readable, size_bytes, file_kind,
       CASE WHEN file_kind IN ('main', 'subagent') THEN file_kind END AS transcript_kind,
       CASE WHEN file_kind = 'subagent' THEN lake_agent_id_of(rel) END AS agent_id,
       CASE WHEN file_kind IN ('subagent', 'workflow_journal') THEN lake_workflow_run_of(rel) END AS workflow_run_id,
       regexp_extract(rel, '^([^/]+/[^/]+)/', 1) AS session_dir
FROM (SELECT *, lake_file_kind_of(rel) AS file_kind FROM lake_entry
      WHERE regexp_full_match(rel, '[^/]+/.+\.jsonl') AND lake_in_named_scope(rel));

SET VARIABLE population_paths = (
    SELECT coalesce(list(path ORDER BY path), [])
    FROM lake_file
    WHERE readable AND list_contains(getvariable('population'), transcript_kind)
);
SET VARIABLE subagent_meta_paths = (
    SELECT coalesce(list(path ORDER BY path), [])
    FROM lake_entry
    WHERE readable AND suffix(rel, '.meta.json') AND lake_in_named_scope(rel)
      AND lake_file_kind_of(regexp_replace(rel, '\.meta\.json$', '.jsonl')) = 'subagent'
);

-- read_csv は file の一覧が空だと bind で落ちるので、理由の分かる失敗で先に止める。
SELECT CASE WHEN len(getvariable('population_paths')) = 0 THEN error('lake_empty') END;

CREATE VIEW lake_line AS
SELECT path, row_number() OVER () AS line_seq, line
FROM lake_read_lines(getvariable('population_paths'));

-- 壊れた行は DuckDB が全列 NULL の行として残すので、text のまま判定する。空行は壊れた行に数えない。
-- 1 要素の list の unnest は、行を解釈する式を 1 か所に留める壁。optimizer は上の問いの絞り込みを doc の field ごとに
-- 解釈の式へ書き戻し、JSON の関数は呼ぶ箇所ごとに領域を持つので、書き戻した数だけ memory を積む (実測)。
CREATE VIEW lake_parsed AS
SELECT path, line_seq, line AS raw_line,
       line IS NULL OR trim(line) = '' AS blank,
       lake_is_record(line) AS is_record,
       unnest([CASE WHEN lake_is_record(line) THEN json_transform(line, getvariable('record_structure')) END]) AS doc,
       strlen(coalesce(line, '')) + 1 AS line_bytes
FROM lake_line;

-- record の正規化。session id は 2 つの表記があるので、どちらを見るかを問いの側に選ばせない。
-- 種類は lake_file と join せずに path から引く。join すると optimizer が行の側を hash に積み、memory の上限を超える。
CREATE VIEW lake_record AS
SELECT path, lake_file_kind_of(substr(path, getvariable('lake_root_length') + 2)) AS transcript_kind, line_seq, raw_line,
       coalesce(doc.uuid, '') AS record_uuid,
       coalesce(doc.parentUuid, '') AS parent_uuid,
       coalesce(doc.sourceToolUseID, '') AS source_tool_use_id,
       coalesce(doc."type", '') AS record_type,
       coalesce(doc.subtype, '') AS subtype,
       lake_session_of(doc.sessionId, doc.session_id) AS session_id,
       coalesce(doc."timestamp", '') AS ts,
       lake_ts_epoch(doc."timestamp") AS ts_epoch,
       coalesce(doc.cwd, '') AS cwd,
       coalesce(doc.gitBranch, '') AS git_branch,
       coalesce(doc."version", '') AS cli_version,
       coalesce(doc.isMeta, false) AS is_meta,
       coalesce(doc.isSidechain, false) AS is_sidechain,
       coalesce(doc.isCompactSummary, false) AS is_compact_summary,
       doc.promptSource AS prompt_source,
       json_type(doc.origin) = 'OBJECT' AS origin_is_object,
       json_extract_string(doc.origin, '$.kind') AS origin_kind,
       json_extract_string(doc.origin, '$.name') AS origin_name,
       coalesce(doc.attributionSkill, '') AS attribution_skill,
       doc.toolDenialKind AS denial_kind,
       doc.toolUseResult AS structured_result,
       doc.message AS message_doc,
       doc.message -> '$.content' AS message_content,
       doc.attachment AS attachment_doc,
       doc.compactMetadata AS compact_doc
FROM lake_parsed
WHERE is_record;

-- 劣化の件数のうち file ごとに数える分。session の出来事の record だけが時刻を持つ。設定の記録などの種類は
-- 時刻を持たないのが正常なので、欠損に数えない。
CREATE VIEW lake_file_read AS
SELECT path,
       count(*) FILTER (WHERE is_record) AS records,
       count(*) FILTER (WHERE NOT is_record AND NOT blank) AS broken_lines,
       count(*) FILTER (WHERE doc."type" IN ('user', 'assistant', 'attachment', 'system')
                          AND lake_ts_epoch(doc."timestamp") IS NULL) AS ts_missing_records,
       sum(line_bytes) AS bytes_read
FROM lake_parsed
GROUP BY path;

-- session の cwd の判定材料。全行を読むので lake_record を経ない。contains は key の解釈の前に行を絞る前置き。
CREATE VIEW lake_port_session AS
SELECT path, line_seq, lake_line_session(line) AS session_id, coalesce(lake_line_text(line, '$.cwd'), '') AS cwd,
       lake_line_epoch(line) AS ts_epoch
FROM lake_line
WHERE contains(line, '"cwd"');

-- content block を 1 行に開く。JSON の解釈は chunk ごとに領域を積むので、生の text で tool の行に絞ってから解釈する
-- (全行を解釈すると所要が数倍になり、巨大な行が続く chunk で memory の上限を超える)。
-- tool_result の block が 2 つ以上ある record の構造化された結果は、
-- どの block の真値か決められないので block に帰属させない。
CREATE VIEW lake_block AS
SELECT * EXCLUDE (blocks),
       unnest(blocks) AS block,
       generate_subscripts(blocks, 1) - 1 AS block_no,
       len(list_filter(blocks, lambda item: json_extract_string(item, '$.type') = 'tool_result')) AS result_blocks
FROM (
    SELECT path, transcript_kind, line_seq, raw_line, record_type, record_uuid, is_sidechain, session_id, ts, ts_epoch, cwd,
           attribution_skill, denial_kind, structured_result,
           json_transform(message_content, '["JSON"]') AS blocks
    FROM lake_record
    WHERE (contains(raw_line, '"tool_use"') OR contains(raw_line, '"tool_result"'))
      AND record_type IN ('assistant', 'user') AND json_type(message_content) = 'ARRAY'
);

CREATE VIEW lake_port_tool_call AS
SELECT path, transcript_kind, line_seq, block_no, raw_line, record_uuid, is_sidechain, session_id, ts, ts_epoch, cwd,
       attribution_skill,
       coalesce(json_extract_string(block, '$.id'), '') AS tool_use_id,
       coalesce(json_extract_string(block, '$.name'), '') AS tool,
       tool_input,
       lake_first_string(tool_input, '$.command', '$.command', '$.command') AS command,
       lake_first_string(tool_input, '$.file_path', '$.path', '$.notebook_path') AS target_path,
       lake_first_string(tool_input, '$.url', '$.url', '$.url') AS target_url,
       list_filter(coalesce(list_sort(json_keys(tool_input)), []),
                   lambda key: key NOT IN ('command', 'file_path', 'path', 'notebook_path', 'url')) AS param_keys,
       CASE json_extract_string(block, '$.name')
           WHEN 'Skill' THEN trim(lake_first_string(tool_input, '$.skill', '$.skill', '$.skill'))
           WHEN 'Agent' THEN trim(lake_first_string(tool_input, '$.subagent_type', '$.subagent_type', '$.subagent_type'))
           ELSE ''
       END AS unit_id,
       json_extract_string(tool_input, '$.args') AS skill_args,
       CASE WHEN json_extract_string(block, '$.name') IN ('Task', 'Agent') THEN 'subagent'
            WHEN json_extract_string(block, '$.name') = 'Workflow' THEN 'workflow'
       END AS launch_kind
FROM (SELECT *, CASE WHEN json_type(block, '$.input') = 'OBJECT' THEN block -> '$.input' END AS tool_input FROM lake_block)
WHERE record_type = 'assistant' AND json_extract_string(block, '$.type') = 'tool_use';

-- permission entry の拒否の文言。本文は切る前の全文で見る (長い command の拒否は、切ると末尾の文言を失う)。
-- 文言は本文の先頭だけで見る: guard の hook の拒否は拒んだ command を本文に写しうるので、途中の一致を数えると
-- guard の拒否を permission entry の拒否と読む
CREATE MACRO lake_is_permission_denial_text(result_text) AS
    regexp_matches(coalesce(result_text, ''),
                   '(?s)^\s*(<tool_use_error>\s*)?(Permission denied for [A-Za-z_][A-Za-z0-9_-]*:\s*)?Permission to use\s+[A-Za-z_][A-Za-z0-9_-]*(\s+with\s+command\s+.+?)?\s+has been denied\.');

-- tool 実行の outcome の判定の 1 本。語彙は success / error / user-reject / unknown。
-- is_error が真なら構造化された結果より先に見る (そのとき構造化された結果は生の error 文字列で判定を持たない)。
-- 判定材料が無いときは success に丸めず unknown にする。
CREATE MACRO lake_base_outcome(is_error, result_text, structured_result, denial_kind) AS
    CASE
        WHEN is_error IS TRUE THEN
            CASE
                WHEN denial_kind = 'user-rejected' THEN 'user-reject'
                WHEN denial_kind IN ('permission-rule', 'automode-blocked', 'automode-unavailable', 'hook') THEN 'error'
                WHEN lake_is_permission_denial_text(result_text) THEN 'error'
                WHEN contains(lower(result_text), 'the user doesn''t want')
                     OR contains(lower(result_text), 'user rejected the')
                     OR contains(lower(result_text), 'request interrupted by user')
                     OR contains(lower(result_text), 'tool call was rejected')
                    THEN 'user-reject'
                ELSE 'error'
            END
        WHEN structured_result IS NOT NULL AND json_type(structured_result) <> 'NULL' THEN
            CASE
                WHEN lake_json_is_true(structured_result, '$.interrupted') THEN 'user-reject'
                WHEN lake_json_is_true(structured_result, '$.is_error') THEN 'error'
                WHEN json_type(structured_result, '$.success') = 'BOOLEAN'
                     AND json_extract_string(structured_result, '$.success') = 'false' THEN 'error'
                ELSE 'success'
            END
        WHEN is_error IS FALSE THEN 'success'
        ELSE 'unknown'
    END;

CREATE VIEW lake_port_tool_result AS
SELECT path, line_seq, block_no, tool_use_id, denial_kind, full_text, structured_result,
       lake_base_outcome(is_error, full_text, structured_result, denial_kind) AS outcome_base,
       -- 拒否は is_error が真の結果にだけ載るので、ほかの結果の本文に正規表現を当てない。切る前の全文で見る
       CASE WHEN is_error IS TRUE THEN lake_is_permission_denial_text(full_text) ELSE false END AS is_permission_denial
FROM (
    SELECT path, line_seq, block_no, denial_kind,
           coalesce(json_extract_string(block, '$.tool_use_id'), '') AS tool_use_id,
           CASE WHEN json_type(block, '$.is_error') = 'BOOLEAN' THEN json_extract_string(block, '$.is_error')::BOOLEAN END AS is_error,
           lake_flatten_result_text(block -> '$.content') AS full_text,
           CASE WHEN result_blocks = 1 THEN structured_result END AS structured_result
    FROM lake_block
    WHERE record_type = 'user' AND json_extract_string(block, '$.type') = 'tool_result'
);

-- 1 つの応答は content block ごとに複数の record に分かれ、各 record が同じ message id の usage を
-- 重ねて持つ (前の record は書きかけの値)。同じ turn の再掲である iterations は足さない。
CREATE VIEW lake_port_token_usage AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, attribution_skill,
       json_extract_string(message_doc, '$.id') AS message_id,
       -- client が書く assistant record (REPL の中の tool 呼出しの記録・API error の通知)。model の応答ではない
       coalesce(json_extract_string(message_doc, '$.model'), '') = '<synthetic>' AS is_synthetic,
       coalesce(lake_json_int(message_doc, '$.usage.input_tokens'), 0) AS input_tokens,
       coalesce(lake_json_int(message_doc, '$.usage.output_tokens'), 0) AS output_tokens,
       coalesce(lake_json_int(message_doc, '$.usage.cache_creation_input_tokens'), 0) AS cache_creation_input_tokens,
       coalesce(lake_json_int(message_doc, '$.usage.cache_read_input_tokens'), 0) AS cache_read_input_tokens
FROM lake_record
WHERE contains(raw_line, '"usage"') AND record_type = 'assistant' AND json_type(message_doc, '$.usage') = 'OBJECT';

-- user と assistant の record。prompt_source と origin_kind と origin_name の NULL は key が無いことを表す。
CREATE VIEW lake_port_message AS
SELECT path, transcript_kind, lake_project_dir(path) AS project_dir, line_seq, record_uuid, session_id, ts, ts_epoch, cwd,
       git_branch, cli_version, record_type AS role,
       CASE json_type(message_content)
           WHEN 'VARCHAR' THEN [json_extract_string(message_content, '$')]
           WHEN 'ARRAY' THEN list_filter(block_texts, lambda item: item IS NOT NULL)
           ELSE []::VARCHAR[]
       END AS text_blocks,
       coalesce(json_type(message_content) = 'ARRAY'
                AND list_contains(block_types, 'tool_result'), false) AS has_tool_result,
       prompt_source, is_meta, is_sidechain, is_compact_summary, origin_is_object, origin_kind, origin_name
FROM (
    SELECT *,
           list_transform(blocks, lambda item: json_extract_string(item, '$.type')) AS block_types,
           list_transform(blocks, lambda item:
               CASE WHEN json_extract_string(item, '$.type') = 'text' AND json_type(item, '$.text') = 'VARCHAR'
                    THEN json_extract_string(item, '$.text') END) AS block_texts
    FROM (
        SELECT *, CASE WHEN json_type(message_content) = 'ARRAY'
                       THEN json_transform(message_content, '["JSON"]') END AS blocks
        FROM lake_record
        WHERE record_type IN ('user', 'assistant')
    )
);

-- AskUserQuestion の結果の record から、問いごとに人の答えを開く。答えは問いの文を key にした object に載り、
-- key は問いの順に並ぶ (JSON を MAP に写しても key の順は保たれる)。question_no はその key の並びの 1 始まりの順。
-- 答えが文字列でない問いは行にしない。
CREATE VIEW lake_question_answer AS
SELECT path, transcript_kind, line_seq, record_uuid, ts, question_no, question, answer ->> '$' AS answer
FROM (
    SELECT path, transcript_kind, line_seq, record_uuid, ts,
           unnest(map_keys(answers)) AS question, unnest(map_values(answers)) AS answer,
           generate_subscripts(map_keys(answers), 1) AS question_no
    FROM (
        SELECT *, CAST(structured_result -> '$.answers' AS MAP(VARCHAR, JSON)) AS answers
        FROM lake_record
        WHERE contains(raw_line, '"answers"') AND record_type = 'user'
          AND json_type(structured_result, '$.answers') = 'OBJECT'
    )
)
WHERE json_type(answer) = 'VARCHAR';

-- ここから下は Claude Code に固有の view。
CREATE MACRO lake_is_wrapper(body) AS contains(coalesce(body, ''), '<transcript-data>');
CREATE MACRO lake_slash_command(body) AS
    CASE WHEN lake_is_slash_expansion(body) AND NOT lake_is_wrapper(body)
         THEN nullif(trim(regexp_extract(body, '<command-name>/([^<]+)</command-name>', 1)), '') END;

CREATE VIEW lake_slash_invocation AS
-- body_key は呼出しで入る本文の record が親に持つ値 (slash の呼出しは呼出しの record の uuid)。lake_skill_injection の
-- body_key と同じ値で、呼出しの側の key を問いごとに選ばせない。
SELECT path, transcript_kind, line_seq, raw_line, record_uuid, is_sidechain, session_id, ts, ts_epoch, cwd,
       command_name, command_args, record_uuid AS body_key
FROM (
    SELECT *, lake_slash_command(json_extract_string(message_content, '$')) AS command_name,
           lake_redact_secrets(regexp_extract(json_extract_string(message_content, '$'), '(?s)<command-args>(.*?)</command-args>', 1)) AS command_args
    FROM lake_record
    WHERE record_type = 'user' AND json_type(message_content) = 'VARCHAR'
)
WHERE command_name IS NOT NULL;

-- plugin の接頭辞を外した skill の名前。
CREATE MACRO lake_bare_skill(name) AS trim(regexp_extract(name, '[^:]*$'));

-- skill の実際の呼出し。record の構造で判定するので、本文に引用された記述は入らない。
-- 全期間を読むので、名前を含む行に絞ってから解釈する (全行を解釈すると memory の上限を超える)。
-- 2 つの経路を UNION で 1 本にしない。optimizer が共通の行の読み取りを積んで memory の上限を超える。
CREATE MACRO lake_skill_tool_call(bare) AS TABLE
SELECT path, line_seq, record_uuid, is_sidechain, ts, ts_epoch, 'skill_tool' AS channel, unit_id AS called_name,
       lake_redact_secrets(skill_args) AS args, tool_use_id AS body_key, lake_bare_skill(unit_id) AS bare_name
FROM lake_port_tool_call
WHERE contains(raw_line, bare) AND tool = 'Skill' AND lake_bare_skill(unit_id) = bare;

CREATE MACRO lake_skill_slash_call(bare) AS TABLE
SELECT path, line_seq, record_uuid, is_sidechain, ts, ts_epoch, 'command' AS channel, command_name AS called_name, command_args AS args,
       body_key, lake_bare_skill(command_name) AS bare_name
FROM lake_slash_invocation
WHERE contains(raw_line, bare) AND lake_bare_skill(command_name) = bare;

-- skill の呼出しで入った本文の record (isMeta の user record) と字数。Skill tool の呼出しの本文は起動の tool_use id を、
-- slash の呼出しの本文は呼出しの record を親に持つ。body_key は呼出しの macro の body_key と同じ値で、どちらの経路かを
-- 問いの側に選ばせない。後から Read した file は tool_result に入るので含まない。
-- 字数は本文が文字列ならその字数、text の block の list なら字数の和。text の block が無い・text が無いか文字列でない
-- block がある形は NULL にする (0 にしない)。読み込み済みの skill の呼び直しで入る通知 (本文ではない) は数えない。通知は
-- 本文の先頭 (文字列か最初の text の block) の 1 行の文言で見分ける。「読み込み済み」の通知はその後に引数が改行を挟んで
-- 続くことがあり本文は続かないので、文字列か block ごと 0 字にする。「呼び直し」の通知はその 1 行だけを外し、続く本文を数える。
-- 通知は別の record のことも、本文と同じ record の別の block や同じ文字列に続くこともある。
-- resume で同じ record が写されることがあるので、uuid ごとに 1 行にする。
CREATE MACRO lake_skill_loaded_notice(body) AS regexp_matches(body, '^\s*Skill /\S+ (is already loaded|was loaded earlier)');
CREATE MACRO lake_skill_reinvocation_notice_line() AS '^\s*\(Re-invocation of /[^\n]*\n?';
CREATE MACRO lake_skill_body_chars(body) AS
    CASE WHEN lake_skill_loaded_notice(body) THEN 0
         ELSE length(regexp_replace(body, lake_skill_reinvocation_notice_line(), '')) END;
-- 既知の文言の通知か。文言が変わると通知が本文に数えられるので、問いはこの件数で文言の変化を推定する
CREATE MACRO lake_skill_is_notice(body) AS
    lake_skill_loaded_notice(body) OR regexp_matches(body, lake_skill_reinvocation_notice_line());
CREATE MACRO lake_skill_injection(paths) AS TABLE
SELECT path, record_uuid, body_key,
       CASE WHEN readable THEN lake_skill_body_chars(head) + rest_chars END AS chars,
       coalesce(lake_skill_is_notice(head), false) AS is_notice
FROM (
    -- head は通知が載りうる本文の先頭 (文字列か最初の text の block)。字数と通知の判定はどちらもこの列を読む
    SELECT path, record_uuid, body_key,
           CASE json_type(message_content)
               WHEN 'VARCHAR' THEN json_extract_string(message_content, '$')
               WHEN 'ARRAY' THEN json_extract_string(text_blocks[1], '$.text')
           END AS head,
           CASE json_type(message_content)
               WHEN 'VARCHAR' THEN true
               WHEN 'ARRAY' THEN len(text_blocks) > 0
                                 AND len(list_filter(text_blocks, lambda block:
                                         coalesce(json_type(block, '$.text'), '') <> 'VARCHAR')) = 0
               ELSE false
           END AS readable,
           coalesce(list_sum(list_transform(text_blocks[2:], lambda block: length(json_extract_string(block, '$.text')))), 0)
               AS rest_chars
    FROM (
        SELECT path, record_uuid, message_content,
               CASE WHEN source_tool_use_id <> '' THEN source_tool_use_id ELSE parent_uuid END AS body_key,
               CASE WHEN json_type(message_content) = 'ARRAY' THEN
                   list_filter(json_transform(message_content, '["JSON"]'),
                               lambda block: json_extract_string(block, '$.type') = 'text') END AS text_blocks
        FROM lake_record
        WHERE contains(raw_line, '"isMeta"') AND list_contains(paths, path) AND record_type = 'user' AND is_meta
        QUALIFY record_uuid = '' OR row_number() OVER (PARTITION BY path, record_uuid ORDER BY line_seq) = 1
    )
);

-- 呼出しごとの本文の字数。同じ呼出しを指す record (通知と本文が分かれた形) の和で、字数を解釈できない record が
-- 1 つでも混ざると NULL にする (0 にしない)。本文の record が無い呼出しは行を持たない。notice_records はその呼出しを指す
-- record のうち既知の文言の通知の数。
CREATE MACRO lake_skill_injection_by_call(paths) AS TABLE
SELECT path, body_key, CASE WHEN bool_or(chars IS NULL) THEN NULL ELSE sum(chars) END AS chars,
       count(*) FILTER (WHERE is_notice) AS notice_records
FROM lake_skill_injection(paths)
WHERE body_key <> ''
GROUP BY path, body_key;

-- 名指しした file の最後の session id と cwd。slice の file 単位の anchor になる。
CREATE MACRO lake_file_anchor(paths) AS TABLE
SELECT path, arg_max(session_id, line_seq) FILTER (session_id <> '') AS session_id,
       arg_max(cwd, line_seq) FILTER (cwd <> '') AS cwd
FROM (
    SELECT path, row_number() OVER () AS line_seq,
           CASE WHEN lake_is_record(line) THEN lake_session_of(json_extract_string(line, '$.sessionId'),
                                                               json_extract_string(line, '$.session_id')) END AS session_id,
           CASE WHEN lake_is_record(line) THEN coalesce(json_extract_string(line, '$.cwd'), '') END AS cwd,
           CASE WHEN lake_is_record(line) THEN json_extract_string(line, '$.type') END AS record_type
    FROM lake_read_lines(paths)
)
WHERE record_type IN ('user', 'assistant')
GROUP BY path;

-- 呼出しの記述 (マーカー) を持つのに呼出しではない record を、理由を 1 つ付けて並べる。
-- assistant の record は引用と本物の呼出しが同居しうるので、呼出しの macro とは独立に数える。
CREATE MACRO lake_skill_marker_pattern(bare) AS
    '<command-name>/(?:[A-Za-z0-9_-]+:)?' || regexp_escape(bare) || '</command-name>'
    || '|"skill"\s*:\s*"(?:[A-Za-z0-9_-]+:)?' || regexp_escape(bare) || '"';
-- 生の行ではマーカーの引用符が JSON の文字列の中で escape されている。
CREATE MACRO lake_skill_marker_in_raw_line(line, bare) AS
    contains(line, bare) AND regexp_matches(line, replace(lake_skill_marker_pattern(bare), '"', '\\*"'));

-- 名前を含む行には巨大な行が多く、解釈すると memory の上限を超えるので、text のままマーカーの行へ絞りきってから解釈する。
CREATE MACRO lake_skill_marker_exclusion(bare) AS TABLE
WITH hits AS MATERIALIZED (
    SELECT path, line_seq, line
    FROM lake_line
    WHERE lake_skill_marker_in_raw_line(line, bare) AND lake_is_record(line)
), parsed AS (
    SELECT path, line_seq,
           json_extract_string(line, '$.type') AS record_type,
           json_extract_string(line, '$.subtype') AS subtype,
           coalesce(json_extract_string(line, '$.content'), '') AS record_content,
           line -> '$.message.content' AS message_content
    FROM hits
)
SELECT path, line_seq, reason
FROM (
    SELECT path, line_seq,
           CASE
               WHEN record_type = 'queue-operation'
                    AND regexp_matches(record_content, lake_skill_marker_pattern(bare)) THEN 'queue_operation'
               WHEN record_type = 'system' AND subtype = 'local_command'
                    AND regexp_matches(record_content, lake_skill_marker_pattern(bare)) THEN 'local_command_echo'
               WHEN record_type = 'assistant' AND json_type(message_content) = 'ARRAY'
                    AND regexp_matches(lake_flatten_result_text(message_content), lake_skill_marker_pattern(bare)) THEN 'quoted_marker'
               WHEN record_type = 'user' AND json_type(message_content) = 'VARCHAR'
                    AND regexp_matches(json_extract_string(message_content, '$'), lake_skill_marker_pattern(bare)) THEN
                   CASE WHEN lake_is_wrapper(json_extract_string(message_content, '$')) THEN 'wrapper_embedded'
                        WHEN lake_is_slash_expansion(json_extract_string(message_content, '$')) THEN NULL
                        ELSE 'quoted_marker' END
           END AS reason
    FROM parsed
)
WHERE reason IS NOT NULL;


-- attachment の正規化。どの field に何が載るかは形式の事実なのでここで持つ。
-- contains は record の解釈の前に行を絞る前置きで、外すと巨大な行の chunk で memory の上限を超える。
CREATE VIEW lake_attachment AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd,
       coalesce(json_extract_string(attachment_doc, '$.type'), '') AS attachment_type,
       attachment_doc
FROM lake_record
WHERE contains(raw_line, '"attachment"') AND record_type = 'attachment' AND json_type(attachment_doc) = 'OBJECT';

-- exit_code と duration_ms は成功の attachment にしか載らないので、NULL を 0 と読まない。
CREATE VIEW lake_hook_firing AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, attachment_type,
       coalesce(json_extract_string(attachment_doc, '$.hookName'), '') AS hook_name,
       -- hook の名前は `<event>:<tool>` で、tool を持たない hook は event だけ
       regexp_extract(coalesce(json_extract_string(attachment_doc, '$.hookName'), ''), '^[^:]*:(.*)$', 1) AS hook_tool,
       coalesce(json_extract_string(attachment_doc, '$.hookEvent'), '') AS hook_event,
       coalesce(json_extract_string(attachment_doc, '$.command'), '') AS command,
       lake_json_int(attachment_doc, '$.exitCode') AS exit_code,
       lake_json_int(attachment_doc, '$.durationMs') AS duration_ms,
       lake_json_is_true(attachment_doc, '$.timedOut') AS timed_out,
       coalesce(json_extract_string(attachment_doc, '$.toolUseID'), '') AS tool_use_id
FROM lake_attachment
WHERE attachment_type IN ('hook_success', 'hook_cancelled', 'hook_additional_context', 'hook_system_message');

-- session に提示された名前。除去は追わない — 分母の定義が「一度でも提示された」だから。
CREATE VIEW lake_presented_name AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, attachment_type, unnest(names) AS unit_name
FROM (
    SELECT *,
           CASE attachment_type
               WHEN 'skill_listing' THEN lake_json_strings(attachment_doc -> '$.names')
               WHEN 'mcp_instructions_delta' THEN lake_json_strings(attachment_doc -> '$.addedNames')
               WHEN 'agent_listing_delta' THEN lake_json_strings(attachment_doc -> '$.addedTypes')
               WHEN 'deferred_tools_delta' THEN list_concat(lake_json_strings(attachment_doc -> '$.addedNames'),
                                                            lake_json_strings(attachment_doc -> '$.readdedNames'))
           END AS names
    FROM lake_attachment
    WHERE attachment_type IN ('skill_listing', 'mcp_instructions_delta', 'agent_listing_delta', 'deferred_tools_delta')
);

-- attachment の本文 (文字列か文字列の list) を 1 本の text に潰す。
CREATE MACRO lake_attachment_text(field) AS
    CASE json_type(field)
        WHEN 'VARCHAR' THEN json_extract_string(field, '$')
        WHEN 'ARRAY' THEN array_to_string(lake_json_strings(field), chr(10))
        ELSE ''
    END;

CREATE VIEW lake_static_payload AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd, attachment_type,
       CASE attachment_type
           WHEN 'skill_listing' THEN 'skill_listing'
           WHEN 'mcp_instructions_delta' THEN 'mcp_instructions'
           WHEN 'deferred_tools_delta' THEN 'deferred_tools'
           WHEN 'agent_listing_delta' THEN 'agent_listing'
       END AS source,
       length(body) AS chars, lake_cjk_chars(body) AS cjk_chars
FROM (
    SELECT *,
           CASE attachment_type
               WHEN 'skill_listing' THEN lake_attachment_text(attachment_doc -> '$.content')
               WHEN 'mcp_instructions_delta' THEN lake_attachment_text(attachment_doc -> '$.addedBlocks')
               ELSE lake_attachment_text(attachment_doc -> '$.addedLines')
           END AS body
    FROM lake_attachment
    WHERE attachment_type IN ('skill_listing', 'mcp_instructions_delta', 'agent_listing_delta', 'deferred_tools_delta')
);

-- memory file の注入。本文・種類・globs は内側の object に入れ子で載り、path は内外の両方に現れうる。
CREATE VIEW lake_memory_injection AS
SELECT path AS transcript_path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd,
       coalesce(nullif(json_extract_string(attachment_doc, '$.path'), ''),
                nullif(json_extract_string(inner_doc, '$.path'), ''), '') AS memory_path,
       coalesce(json_extract_string(attachment_doc, '$.displayPath'), '') AS display_path,
       coalesce(json_extract_string(inner_doc, '$.type'), '') AS memory_type,
       lake_json_strings(inner_doc -> '$.globs') AS path_globs,
       length(body) AS chars,
       lake_cjk_chars(body) AS cjk_chars,
       CASE WHEN body = '' THEN 0 ELSE len(string_split(body, chr(10))) END AS body_lines,
       lake_json_is_true(inner_doc, '$.contentDiffersFromDisk') AS differs_from_disk
FROM (
    SELECT *, lake_attachment_text(inner_doc -> '$.content') AS body
    FROM (
        SELECT *, CASE WHEN json_type(attachment_doc, '$.content') = 'OBJECT'
                       THEN attachment_doc -> '$.content' END AS inner_doc
        FROM lake_attachment
        WHERE attachment_type = 'nested_memory'
    )
);

-- cumulative_dropped_tokens は session の中で累積する値なので、問いの側は session ごとに最後の 1 件を採る。
-- contains は subtype の条件の言い直しではなく、record の解釈の前に行を絞る前置き。
CREATE VIEW lake_compact_boundary AS
SELECT path, transcript_kind, line_seq, session_id, ts, ts_epoch, cwd,
       coalesce(json_extract_string(compact_doc, '$.trigger'), '') AS compact_trigger,
       lake_json_int(compact_doc, '$.preTokens') AS pre_tokens,
       lake_json_int(compact_doc, '$.postTokens') AS post_tokens,
       lake_json_int(compact_doc, '$.cumulativeDroppedTokens') AS cumulative_dropped_tokens,
       lake_json_int(compact_doc, '$.durationMs') AS duration_ms
FROM lake_record
WHERE contains(raw_line, '"compact_boundary"') AND record_type = 'system' AND subtype = 'compact_boundary';

-- subagent の起動元との対応。直下の体は隣の meta の id が起動した tool_use を指し、workflow の体は
-- 主 transcript の起動の結果が持つ run の id が dir 名と一致することで起動元に結び付く。
CREATE VIEW lake_workflow_run AS
SELECT path, line_seq, tool_use_id, json_extract_string(structured_result, '$.runId') AS workflow_run_id
FROM lake_port_tool_result
WHERE json_type(structured_result, '$.runId') = 'VARCHAR'
  AND json_extract_string(structured_result, '$.runId') <> '' AND tool_use_id <> '';

CREATE VIEW lake_subagent_meta AS
SELECT regexp_replace(filename, '\.meta\.json$', '.jsonl') AS path,
       try(decode(content)) AS meta_text
FROM read_blob(getvariable('subagent_meta_paths'));

-- 体は transcript か meta のどちらかが残っていれば 1 体に数える。meta だけ残った体は has_transcript が偽になる。
CREATE VIEW lake_subagent_origin AS
WITH bodies AS (
    SELECT path, session_dir, agent_id, workflow_run_id, readable AS has_transcript
    FROM lake_file
    WHERE file_kind = 'subagent'
    UNION ALL
    SELECT path, regexp_extract(rel, '^([^/]+/[^/]+)/', 1), lake_agent_id_of(rel), lake_workflow_run_of(rel), false
    FROM (SELECT regexp_replace(path, '\.meta\.json$', '.jsonl') AS path,
                 regexp_replace(rel, '\.meta\.json$', '.jsonl') AS rel
          FROM lake_entry
          WHERE suffix(rel, '.meta.json') AND lake_in_named_scope(rel))
    WHERE lake_file_kind_of(rel) = 'subagent' AND path NOT IN (SELECT path FROM lake_file)
)
SELECT f.path, f.session_dir, f.agent_id, nullif(f.workflow_run_id, '') AS workflow_run_id, f.has_transcript,
       coalesce(m.meta_ok, false) AS meta_readable,
       nullif(json_extract_string(m.meta_text, '$.parentAgentId'), '') AS parent_agent_id,
       coalesce(nullif(json_extract_string(m.meta_text, '$.toolUseId'), ''), w.tool_use_id) AS launch_tool_use_id
FROM bodies f
LEFT JOIN (SELECT path, meta_text,
                  coalesce(CASE WHEN json_valid(meta_text) THEN json_type(meta_text) = 'OBJECT' END, false) AS meta_ok
           FROM lake_subagent_meta) m
       ON m.path = f.path AND m.meta_ok
LEFT JOIN lake_workflow_run w
       ON w.workflow_run_id = f.workflow_run_id AND f.workflow_run_id <> ''
      AND regexp_replace(w.path, '\.jsonl$', '') = regexp_replace(f.path, '/subagents/.*$', '');

-- subagent の最後の返答。最後の assistant の message (同じ message id を持つ record の並び。id が無ければ最後の 1 record) の
-- block だけから決める。返す tool (SubagentHandback) の tool_use がちょうど 1 つで、入力の本文が文字列なら、その本文を
-- 返答にする (form 'handback')。tool_use が無く text の block があれば、text を record と block の順に区切りなしで
-- 連結して返答にする (form 'text')。思考の block は返答に数えない。どちらにも当たらない message (ほかの tool の結果を
-- 待つ・未知の block を持つ・client が書く合成の record・本文が空) と、message の後に tool の結果でも注入の印 (isMeta) を
-- 持つものでもない user record がある (返答の後に続きを頼まれ、まだ返していない) ときは reply_form と reply を NULL にする。
-- 本文が空白だけの返答は reply_form を 'empty' にする。ほかに返答なしの条件が無く、最後の message の返す tool の
-- 呼出しの入力に本文の文字列が無ければ、missing_path にその path を返す (形式の変化の印)。返す tool は subagent の
-- transcript にしか現れず、main だけを読む snapshot の照合では確かめられないので、ここで見分ける。
-- 返答の本文は解かずに、既知の秘密の形だけを lake_redact_secrets で伏せて返す (伏せ方を抜粋と分けない)。
CREATE MACRO lake_last_reply(agent_path) AS TABLE
WITH assistant AS (
    SELECT line_seq, message_content,
           json_extract_string(message_doc, '$.id') AS message_id,
           coalesce(json_extract_string(message_doc, '$.model'), '') = '<synthetic>' AS is_synthetic
    FROM lake_record
    WHERE path = agent_path AND record_type = 'assistant'
),
last_record AS (
    SELECT line_seq, message_id FROM assistant ORDER BY line_seq DESC LIMIT 1
),
later_requests AS (
    SELECT count(*) AS requests
    FROM lake_record r, last_record l
    WHERE r.path = agent_path AND r.record_type = 'user' AND r.line_seq > l.line_seq AND NOT r.is_meta
      AND NOT coalesce(json_type(r.message_content) = 'ARRAY'
                       AND len(list_filter(json_transform(r.message_content, '["JSON"]'),
                                           lambda b: json_extract_string(b, '$.type') = 'tool_result')) > 0, false)
),
message_records AS (
    SELECT a.line_seq, a.is_synthetic,
           CASE WHEN json_type(a.message_content) = 'ARRAY' THEN json_transform(a.message_content, '["JSON"]')
                ELSE [NULL::JSON] END AS blocks
    FROM assistant a, last_record l
    WHERE a.line_seq = l.line_seq OR a.message_id = l.message_id
),
blocks AS (
    SELECT line_seq, is_synthetic, unnest(blocks) AS block, generate_subscripts(blocks, 1) AS block_no
    FROM message_records
),
kinds AS (
    SELECT line_seq, block_no, is_synthetic,
           coalesce(json_extract_string(block, '$.type'), '') AS block_type,
           coalesce(json_extract_string(block, '$.name'), '') AS tool,
           CASE WHEN json_type(block, '$.text') = 'VARCHAR' THEN json_extract_string(block, '$.text') END AS text,
           CASE WHEN json_type(block, '$.input.message') = 'VARCHAR' THEN json_extract_string(block, '$.input.message') END
               AS handback
    FROM blocks
),
summary AS (
    SELECT (SELECT requests FROM later_requests) AS later_requests,
           count(*) FILTER (WHERE is_synthetic) AS synthetic_blocks,
           count(*) FILTER (WHERE block_type = 'tool_use' AND tool = 'SubagentHandback') AS handbacks,
           count(*) FILTER (WHERE block_type = 'tool_use' AND tool <> 'SubagentHandback') AS other_tool_uses,
           count(*) FILTER (WHERE block_type = 'text') AS texts,
           count(*) FILTER (WHERE (block_type = 'text' AND text IS NULL)
                              OR block_type NOT IN ('text', 'tool_use', 'thinking', 'redacted_thinking')) AS unknown_blocks,
           max(handback) FILTER (WHERE block_type = 'tool_use' AND tool = 'SubagentHandback') AS handback,
           string_agg(text, '' ORDER BY line_seq, block_no) FILTER (WHERE block_type = 'text') AS text_reply
    FROM kinds
)
SELECT form AS reply_form,
       CASE form WHEN 'handback' THEN lake_redact_secrets(handback) WHEN 'text' THEN lake_redact_secrets(text_reply) END AS reply,
       CASE WHEN NOT stopped AND handbacks > 0 AND handback IS NULL THEN 'message.content[].input.message' END
           AS missing_path
FROM (
    SELECT *,
           CASE WHEN stopped THEN NULL
                WHEN handbacks = 1 AND regexp_full_match(handback, '\s*') THEN 'empty'
                WHEN handbacks = 1 AND handback IS NOT NULL THEN 'handback'
                WHEN handbacks = 0 AND texts > 0 AND regexp_full_match(text_reply, '\s*') THEN 'empty'
                WHEN handbacks = 0 AND texts > 0 THEN 'text'
           END AS form
    FROM (SELECT *, later_requests > 0 OR synthetic_blocks > 0 OR unknown_blocks > 0 OR other_tool_uses > 0 AS stopped
          FROM summary)
);


-- history は Read の試行を従来の規則で数える。現在の照合には対応する成功結果が要る。
CREATE MACRO lake_requires_read_evidence() AS false;
CREATE MACRO lake_read_evidence_rows(outcomes) AS TABLE
    SELECT target_path,
           CASE WHEN paired AND outcome_base <> 'unknown' THEN outcome_base = 'success' END AS read_succeeded,
           NULL::VARCHAR AS missing_path,
           outcome_base NOT IN ('error', 'user-reject') AS counted_in_history
    FROM query_table(outcomes)
    WHERE tool = 'Read' AND target_path <> '';

-- 読み取りの証拠が隠れうるのは名指しした session の subagent が置かれる dir だけ。
CREATE MACRO lake_dir_may_hide_read_evidence(rel) AS
    lake_in_named_session(rel) AND (
        rel = getvariable('named_session')
        OR regexp_full_match(rel, '[^/]+/[^/]+/subagents(/workflows(/[^/]+)?)?')
    );
