-- 入力元を問わない集計の層。prelude.sql と入力元の adapter (sql/<入力元>.sql) の後に読む。
-- adapter が作る port の view と表だけを読み、入力元の名前で分岐しない。生の key 名を書かない。
--
-- 読み込む前に script が次を用意する。
--   table lake_entry (path, rel, readable, size_bytes): lake の file の一覧 (rel は lake からの相対 path)
--   variable population: 読む transcript_kind の一覧
--   variable named_session: 問いが transcript を名指すとき、lake からの相対 path から .jsonl を外した値。無ければ NULL
--   variable named_session_id: 問いが session を id で名指すとき、その id。無ければ NULL
--   variable named_agent: 問いが subagent を agent id で名指すとき、その id。無ければ NULL
--   variable lake_root_length: lake の絶対 path の長さ (path から rel を切り出す)
--
-- port (adapter が必ず作るもの)。列は下の view が読む列で、どの adapter も同じ名前と意味で返す。
--   macro lake_file_kind_of(rel): file の種類 ('main' / 'subagent' と、adapter が知る transcript でない種類)
--   macro lake_dir_in_population(rel): 読めない dir が母集団に関わるか
--   macro lake_dir_may_hide_read_evidence(rel): 名指しした session の読み取り証拠が dir に残りうるか
--   macro lake_read_evidence_rows(outcomes): 読み取りの path・成功の有無・対応した結果に欠けた path・履歴で数えるかを返す
--   macro lake_requires_read_evidence(): named session-reads の履歴にも対応する成功結果を要求するか
--   macro lake_line_epoch(line): 行の時刻 (unix 秒)
--   view lake_file: 名指しの範囲の file と、その種類・transcript_kind
--   view lake_line: 母集団の transcript の行 (line_seq は file の中で行の順に増える)
--   view lake_file_read: file ごとの record・壊れた行・時刻の欠けた record・読んだバイト数
--   view lake_port_session: session の cwd を観測した行 (Session)
--   view lake_port_message: user と assistant の発話 (Message)。text_blocks は本文の text の並び
--   view lake_port_tool_call: tool の呼出し (ToolCall)。tool_input は入力の object、command などは照合の対象に持ち上げた値、is_inner は REPL の中から呼んだ記録
--   view lake_port_tool_result: tool の結果 (ToolResult)。outcome_base は success / error / user-reject / unknown
--   view lake_port_token_usage: 応答の使用量 (TokenUsage)。同じ message_id の行は同じ応答の書きかけを含む
--   view lake_question_answer: 人が問いに選んだ答え。入力元が持たなければ行を持たない
--
-- repo の解決は git を呼ぶので view に書けない。問いが lake_cwd_repo (cwd, repo, unresolved_cause) を
-- 読むときに script が表を作る。この表で消えた cwd の repo は NULL で、消えた cwd を祖先で解決する問いは
-- この表の代わりに同じ解決を祖先へ当てる。

-- 1 から数える行番号。
CREATE VIEW lake_line_position AS
SELECT path, line_seq, line_seq - min(line_seq) OVER (PARTITION BY path) + 1 AS line_no
FROM (SELECT path, line_seq FROM lake_line);

CREATE VIEW lake_session_cwd AS
SELECT line_seq, session_id, cwd, ts_epoch
FROM lake_port_session
WHERE session_id <> '' AND cwd <> '';

-- 形式を読めなかった記録も数える入力元は、共通の列に unread_records を加えた view を先に作る。
-- 同じ走査で数え、判定のない入力元に 0 件と報告しない。
CREATE VIEW IF NOT EXISTS lake_read_counts AS SELECT * FROM lake_file_read;

-- 観測の劣化の件数。読んだ file・record・壊れた行は population の母集団で数える。
-- 置き場の判定に当たらない file は main にも subagent にも属さないので母集団を問わず数え、
-- workflow の進行ログは劣化ではないので別の件数に出す。
-- 読んだ行が 1 つも残らなかった file も数えるので、file の一覧を起点にする。
CREATE VIEW lake_degradation AS
WITH read_files AS (
    SELECT f.size_bytes, r.* EXCLUDE (path)
    FROM lake_file f
    LEFT JOIN lake_read_counts r ON r.path = f.path
    WHERE f.readable AND list_contains(getvariable('population'), f.transcript_kind)
)
SELECT
    count(*) AS files_read,
    coalesce(sum(COLUMNS('^(records|broken_lines|ts_missing_records|unread_records)$')), 0) AS "\1",
    count(*) FILTER (WHERE size_bytes - coalesce(bytes_read, 0) > 1) AS undecodable_files,
    (SELECT count(*) FROM lake_file
     WHERE NOT readable AND list_contains(getvariable('population'), transcript_kind)) AS unreadable_files,
    (SELECT count(*) FROM lake_file WHERE file_kind = 'unrecognized') AS unrecognized_nested_files,
    (SELECT count(*) FROM lake_file WHERE file_kind = 'workflow_journal') AS workflow_journal_files
FROM read_files;

CREATE VIEW lake_tool_use AS
SELECT path, transcript_kind, line_seq, block_no, raw_line, record_uuid, is_sidechain, session_id, ts, ts_epoch, cwd,
       attribution_skill, tool_use_id,
       -- 呼出しで入る本文の record が親に持つ値。lake_skill_injection の body_key と同じ値
       tool_use_id AS body_key,
       tool, command,
       -- 成果物に写す command の元 (集約の鍵の command_head など)。照合は伏せる前の command で行う
       lake_redact_secrets(command) AS redacted_command,
       target_path, target_url,
       left(lake_redact_secrets(trim(coalesce(tool_input::VARCHAR, ''))), 200) AS input_excerpt,
       -- key の名前だけを持つ。値を持たないので prompt の本文を含まない
       coalesce(list_sort(json_keys(tool_input)), []) AS input_keys,
       -- 照合の対象として上の列へ持ち上げた key を除いたもの。permission の param rule はこの key しか名指せない
       param_keys,
       unit_id,
       lake_redact_secrets(skill_args) AS skill_args,
       launch_kind
FROM lake_port_tool_call;

CREATE VIEW lake_tool_result AS
SELECT path, line_seq, block_no, tool_use_id, outcome_base,
       coalesce(denial_kind, '') AS denial_kind,
       left(trim(full_text), 4000) AS result_text,
       -- 成果物に写す拒否の文言。本文の最初の行を、秘密の形を伏せてから持つ (字数は問いの側が切る)
       lake_redact_secrets(regexp_replace(regexp_extract(full_text, '^\s*([^\r\n]*)', 1), '\s+$', '')) AS message_head,
       is_permission_denial,
       structured_result
FROM lake_port_tool_result;

-- tool_use と tool_result の対応。id の一意性が lake で保証されないので、1 つの結果を受け取る
-- tool_use を高々 1 件に保つ: 同じ id の tool_use が続いたら、結果はそれより前で直近の tool_use が受け取る。
CREATE VIEW lake_tool_outcome AS
WITH uses AS (
    SELECT *, lead(line_seq) OVER (PARTITION BY path, tool_use_id ORDER BY line_seq, block_no) AS next_seq
    FROM lake_tool_use
)
SELECT u.* EXCLUDE (next_seq),
       coalesce(r.outcome_base, 'unknown') AS outcome_base,
       coalesce(r.denial_kind, '') AS denial_kind,
       coalesce(r.result_text, '') AS result_text,
       coalesce(r.message_head, '') AS message_head,
       coalesce(r.is_permission_denial, false) AS is_permission_denial,
       r.tool_use_id IS NOT NULL AS paired
FROM uses u
LEFT JOIN lake_tool_result r
       ON r.path = u.path AND r.tool_use_id = u.tool_use_id AND u.tool_use_id <> ''
      AND r.line_seq > u.line_seq AND (u.next_seq IS NULL OR r.line_seq < u.next_seq)
QUALIFY row_number() OVER (PARTITION BY u.path, u.line_seq, u.block_no ORDER BY r.line_seq, r.block_no) = 1;

-- 何を読み取りとみなすかと成功の判定は adapter が持つ。対応付け済みの tool を使う adapter に同じ表を渡す。
CREATE VIEW lake_read_evidence AS SELECT * FROM lake_read_evidence_rows('lake_tool_outcome');

-- 応答ごとに書き終えた値、つまり output が最大の行だけを数える。session の再開で応答の途中までが別の file へ
-- 写るので、file をまたいで id を 1 回だけ数える。
-- first_line_seq はその応答の file の中で最初の行で、応答を工程へ帰属させる位置になる。
CREATE VIEW lake_file_usage AS
SELECT *, CASE WHEN message_id IS NULL THEN line_seq
               ELSE min(line_seq) OVER (PARTITION BY path, message_id) END AS first_line_seq
FROM lake_port_token_usage
QUALIFY message_id IS NULL
     OR row_number() OVER (PARTITION BY path, message_id ORDER BY output_tokens DESC, line_seq DESC) = 1;

CREATE VIEW lake_assistant_usage AS
SELECT * FROM lake_file_usage
QUALIFY message_id IS NULL
     OR row_number() OVER (PARTITION BY message_id ORDER BY output_tokens DESC, path DESC, line_seq DESC) = 1;

-- 親子の agent の発話。tool の呼び出しと思考は text_blocks に入らない。
CREATE VIEW lake_agent_message AS
SELECT path, line_seq, record_uuid, session_id, ts_epoch, text_blocks, is_sidechain
FROM lake_port_message
WHERE role = 'assistant';

-- main の session で agent が人に向けて書いた本文。
CREATE VIEW lake_agent_text AS
SELECT path, line_seq, text_blocks
FROM lake_agent_message
WHERE NOT is_sidechain;

-- 手入力 prompt の判定材料。形の解釈は adapter が持ち、発話の分類は問いの側に置く。
CREATE VIEW lake_user_prompt AS
SELECT path, project_dir, transcript_kind, line_seq, record_uuid, session_id, ts, ts_epoch, cwd, git_branch, cli_version,
       is_meta, is_sidechain, is_compact_summary, prompt_source, origin_is_object, origin_kind, origin_name,
       trim(array_to_string(text_blocks, chr(10)), chr(32) || chr(9) || chr(10) || chr(13)) AS body,
       text_blocks, has_tool_result
FROM lake_port_message
WHERE role = 'user';

-- 決定的ルールの器。mart の unit 1 行を受け取り、候補・導出過程・未判定の条件までを出す純関数で、
-- bucket を確定しない。条件の入力が NULL なら満たしていないと読む (判定できない unit を発火させない)。
CREATE MACRO lake_rule_evaluation(rule_id, bucket_candidate, checks, rule_inputs, open_predicates) AS
    {'rule_id': rule_id, 'bucket_candidate': bucket_candidate,
     'failed': list_filter(checks, lambda c: NOT coalesce(c.passed, false)),
     'rule_inputs': rule_inputs, 'open_predicates': open_predicates};

-- 1 unit の評価をまとめる。発火も near miss も無い unit は NULL を返す。
-- near_misses は「あと 1 条件」だけで、落ちた条件が母集団を絞る条件なら載せない (載せると母集団の写しになる)。
CREATE MACRO lake_rule_verdict(unit, evaluations) AS
    (WITH applied AS (SELECT list_filter(evaluations, lambda e: e IS NOT NULL) AS items),
          split AS (SELECT items,
                           list_filter(items, lambda e: len(e.failed) = 0) AS fired,
                           list_filter(items, lambda e: len(e.failed) = 1 AND e.failed[1].report_near_miss) AS near
                    FROM applied)
     SELECT CASE WHEN len(fired) + len(near) > 0 THEN
         {'unit': unit,
          'bucket_candidate': fired[1].bucket_candidate,
          'rule_fired': list_transform(fired, lambda e: e.rule_id),
          -- json_merge_patch は null の key を消すので、入力名を凍結できない
          'rule_inputs': to_json(list_reduce(list_transform(items, lambda e: CAST(e.rule_inputs AS MAP(VARCHAR, JSON))),
                                             lambda merged, next: map_concat(merged, next))),
          'open_predicates': flatten(list_transform(fired, lambda e: e.open_predicates)),
          'near_misses': list_transform(near, lambda e: {'rule_id': e.rule_id,
                                                         'failed_condition': e.failed[1].name,
                                                         'inputs': e.rule_inputs})}
     END FROM split);

-- permissions の rule。入力は mart の entry の表の名前。
-- 意味の判断を allowlist にしない: 「副作用を起こせるか」を危険なコマンドの一覧として rule へ落とさない。
-- 古くなった一覧は新しい tool と改名を取りこぼすので、open_predicates に留める。
CREATE MACRO lake_rule_permissions(units, high_deny_min_match, high_deny_min_ratio) AS TABLE
SELECT unnest(verdict)
FROM (
    SELECT lake_rule_verdict(unit, [
        CASE WHEN category IN ('allow', 'ask') THEN lake_rule_evaluation(
            'revoke_candidate', 'revoke-pending',
            [{'name': 'relative_judgment_available', 'passed': sufficient, 'report_near_miss': true},
             {'name': 'zero_match', 'passed': match_count = 0, 'report_near_miss': false},
             {'name': 'matcher_exact', 'passed': matcher_confidence = 'exact', 'report_near_miss': true},
             {'name': 'no_sandbox_pair', 'passed': NOT sandbox_pair, 'report_near_miss': true}],
            to_json({'match_count': match_count, 'matcher_confidence': matcher_confidence,
                     'unmatchable_reason': unmatchable_reason, 'unobserved_input_count': unobserved_input_count,
                     'category': category, 'total_events': total_events, 'sandbox_pair': sandbox_pair}),
            ['side_effect_capability', 'exposure_opportunity', 'alias_still_in_use', 'invocation_form_pair'])
        END,
        lake_rule_evaluation(
            'compound_line_deny_miscount', 'refine-pending',
            [{'name': 'high_deny_share',
              'passed': match_count >= high_deny_min_match AND hard_deny_share >= high_deny_min_ratio,
              'report_near_miss': false},
             {'name': 'compound_line_deny_present', 'passed': compound_command_deny_count > 0, 'report_near_miss': true}],
            to_json({'hard_deny_count': hard_deny_count, 'hard_deny_share': round(hard_deny_share, 2),
                     'compound_command_deny_count': compound_command_deny_count}),
            ['deny_attributable_to_entry'])]) AS verdict
    FROM (SELECT *, CASE WHEN match_count > 0 THEN hard_deny_count / match_count ELSE 0.0 END AS hard_deny_share
          FROM query_table(units))
)
WHERE verdict IS NOT NULL;

-- invocations の rule。入力は mart の unit の表の名前 (unit_kind は skill / mcp_server / plugin)。
-- 意味の判断を allowlist にしない: 「思想系の skill か」を skill 名の一覧として rule へ落とさない。
-- 一覧に固定すると新設の skill を取りこぼすので、open_predicates に留める。
-- plugin の外しかたは配下を巻き込むので、no_sibling_usage は plugin にだけ足す。
CREATE MACRO lake_rule_invocations(units) AS TABLE
SELECT unnest(verdict)
FROM (
    SELECT lake_rule_verdict(unit, [lake_rule_evaluation(
        'unused_' || unit_kind,
        CASE unit_kind WHEN 'skill' THEN 'delete-candidate-pending'
                       WHEN 'mcp_server' THEN 'disconnect-candidate-pending'
                       WHEN 'plugin' THEN 'uninstall-candidate-pending' END,
        list_concat(
            [{'name': 'relative_judgment_available', 'passed': sufficient, 'report_near_miss': true},
             {'name': 'zero_invocation', 'passed': "count" = 0, 'report_near_miss': false},
             {'name': 'presented_at_least_once', 'passed': sessions_presented > 0, 'report_near_miss': true},
             {'name': 'denominator_source_config', 'passed': denominator_source = 'config', 'report_near_miss': true}],
            CASE WHEN unit_kind = 'plugin'
                 THEN [{'name': 'no_sibling_usage', 'passed': sibling_invocations = 0, 'report_near_miss': true}]
                 ELSE [] END),
        CASE WHEN unit_kind = 'plugin'
             THEN to_json({'count': "count", 'denominator_source': denominator_source,
                           'total_invocations': total_invocations, 'sessions_presented': sessions_presented,
                           'sibling_invocations': sibling_invocations})
             ELSE to_json({'count': "count", 'denominator_source': denominator_source,
                           'total_invocations': total_invocations, 'sessions_presented': sessions_presented})
        END,
        list_concat(['rename_or_removal_in_window', 'denominator_completeness'],
                    CASE WHEN unit_kind = 'plugin' THEN []::VARCHAR[] ELSE ['removable_independently'] END))]) AS verdict
    FROM query_table(units)
)
WHERE verdict IS NOT NULL;

-- engineering-values の rule。入力は定型の正規形の表の名前で、全 repo を対象にした slice だけを評価する。
-- 意味の判断を allowlist にしない: 「起動文か」を文面のパターンの一覧として rule へ落とさない。
-- 定型の判定は正規化した後のバイト一致だけで、規範として読めるかは open_predicates に留める。
CREATE MACRO lake_rule_cross_repo(forms, repo_scope, min_repo_count) AS TABLE
SELECT unnest(verdict)
FROM (
    SELECT lake_rule_verdict(unit, [lake_rule_evaluation(
        'cross_repo_recurrence', 'cross-repo-norm-candidate',
        [{'name': 'multi_repo', 'passed': repo_count >= min_repo_count, 'report_near_miss': true}],
        to_json({'repo_count': repo_count, 'repos': repos, 'occurrences': occurrences}),
        ['norm_readable', 'paste_boundary', 'container_classification'])]) AS verdict
    FROM query_table(forms)
    WHERE repo_scope = 'all'
)
WHERE verdict IS NOT NULL;
