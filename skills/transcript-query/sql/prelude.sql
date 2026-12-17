-- adapter と common.sql が共有する、形式を知らない道具。adapter の SQL より先に読む。
-- ここに生の key 名を書かない (`$.text` のように、どの入力元の schema にも載る key だけを置く)。

-- token の概算の係数の正本。CJK は 1 字 1 token、その他は 4 字 1 token。tokenizer ではないので桁の比較にだけ使う。
CREATE MACRO lake_cjk_chars(body) AS
    length(coalesce(body, ''))
    - length(regexp_replace(coalesce(body, ''), '[\x{3000}-\x{9fff}\x{f900}-\x{faff}\x{ff00}-\x{ffef}]', '', 'g'));
CREATE MACRO lake_estimate_tokens(cjk_chars, other_chars) AS
    ceil(cjk_chars / 1.0 + other_chars / 4.0)::BIGINT;

-- JSON の値が整数のときだけ値を返す。欠けた値を 0 に丸めない (未観測と 0 を混ぜない)。
CREATE MACRO lake_json_int(doc, json_path) AS
    CASE WHEN json_type(doc, json_path) IN ('BIGINT', 'UBIGINT')
         THEN json_extract_string(doc, json_path)::BIGINT END;
CREATE MACRO lake_json_is_true(doc, json_path) AS
    coalesce(json_type(doc, json_path) = 'BOOLEAN' AND json_extract_string(doc, json_path) = 'true', false);
CREATE MACRO lake_json_strings(doc) AS
    coalesce(list_filter(json_transform(doc, '["VARCHAR"]'), lambda item: item IS NOT NULL AND item <> ''), []);

-- 時刻 (unix 秒)。欠損・解釈不能は NULL。窓の条件で NULL をどちらへ倒すかは問いの側が決める。
CREATE MACRO lake_ts_epoch(ts) AS epoch(try_cast(ts AS TIMESTAMP));

-- JSON の関数は壊れた行で例外を投げ、AND は短絡しないので、CASE で守る。
CREATE MACRO lake_is_record(line) AS
    CASE WHEN json_valid(line) THEN json_type(line) = 'OBJECT' ELSE false END;

-- 行から key を 1 つ引く。text のまま絞りきれない多くの行を読む view は、record 全体を解釈せずにこれで引く。
-- record 全体の解釈は巨大な行の chunk で memory の上限を超える。fixture は小さいので、この上限はテストでは見えない。
CREATE MACRO lake_line_text(line, json_path) AS
    CASE WHEN lake_is_record(line) THEN json_extract_string(line, json_path) END;

-- 行は text として順に読む。parallel=false の row_number() OVER () が file の中で行の順に連番を振る
-- (PARTITION BY は順序を保たないので使わない)。line_seq は file の中で増えるが 1 から始まらない。
-- 1 から数える行番号が要る問いは lake_line_position を引く。
-- ignore_errors は UTF-8 として読めない行と delim の文字を含む行を黙って捨てるので、
-- lake_file_read がバイト数の差で undecodable として数える。
CREATE MACRO lake_read_lines(paths) AS TABLE
SELECT filename AS path, line
FROM read_csv(paths,
              columns = {'line': 'VARCHAR'}, delim = chr(1), quote = '', escape = '',
              header = false, auto_detect = false, filename = true, parallel = false,
              max_line_size = 200000000, ignore_errors = true);

-- path の値。JSON の object を文字列に encode して持つ値は解いて返す (引数を JSON の文字列で記録する形式)。
-- 照合 (schemas の decode) と view は同じ解き方をこの macro で使う。
CREATE MACRO lake_json_value(doc, json_path) AS
    CASE WHEN json_type(doc, json_path) = 'VARCHAR' THEN try_cast(json_extract_string(doc, json_path) AS JSON)
         ELSE json_extract(doc, json_path) END;

CREATE MACRO lake_first_string(doc, path_a, path_b, path_c) AS
    coalesce(CASE WHEN json_type(doc, path_a) = 'VARCHAR' THEN json_extract_string(doc, path_a) END,
             CASE WHEN json_type(doc, path_b) = 'VARCHAR' THEN json_extract_string(doc, path_b) END,
             CASE WHEN json_type(doc, path_c) = 'VARCHAR' THEN json_extract_string(doc, path_c) END,
             '');

-- 秘密を示す名前の線。KEY=値 と JSON の key と値の組で同じ線を使う (割れると同じ名前の値が書き方で伏せられたり残ったりする)
CREATE MACRO lake_secret_name() AS
    '(?:[A-Z][A-Z0-9_]*|(?i:[A-Za-z0-9_-]*(?:token|secret|passw(?:or)?d|key|credential|auth(?:orization)?)[A-Za-z0-9_-]*))';
-- 名前と token の接頭辞の手前の語の境目。抜粋は JSON の直列化を含むので、改行の escape (\n) の直後も境目にする
CREATE MACRO lake_secret_boundary() AS '(^|[^A-Za-z0-9_]|\\[nrt])';
-- JSON の key が秘密を示す名前で終わる組の、値の手前まで。q は引用符の escape の段 ("・\"・\\\")
CREATE MACRO lake_json_secret_key(q) AS
    q || '(?:[A-Za-z0-9_.: -]*[.: -])?' || lake_secret_name() || q || '\s*:\s*' || q;

-- 成果物に写す抜粋から、既知の秘密の形を伏せる: URL に埋めた認証情報・Bearer / Basic の値・KEY=値 の値・JSON の key と
-- 値の組の文字列の値・token の接頭辞。成果物に写す列はこの macro を通し、問いごとに伏せない (伏せ方が問いごとに割れる)。
-- 照合にだけ使う列は伏せない。伏せられるのは既知の形だけで、漏らさないことまでは約束しない。字数の上限は伏せた後に切る。
-- JSON の組は、入力そのものと、command などに埋めた JSON の escape した形 (2 段まで) を伏せる。key は名前の形の字
-- (英数字と . : - _ 空白) の並びが秘密を示す名前で終わるものとする。escape した値は、同じ段の閉じの引用符の手前で止め、
-- 閉じの引用符が無ければ次の引用符の字か行末まで伏せる。値の中の escape した引用符では止めない。
-- KEY=値 の値: 引用符で囲んだ値が改行をまたぐのは、閉じの引用符の後が空白か本文の終わりのときだけにする (複数行の
-- 鍵の値は伏せ、地の文の後の行の引用符までは伸ばさない)。escape した引用符の値も同じ。閉じない引用符の値は行末まで
-- 伏せる (escape した引用符なら、改行の escape か JSON の文字列の終わりまで)。値の中の escape した引用符では止めない。
-- 引用符の無い値は空白・引用符・& ; |・バッククォート・和文と全角の約物・JSON の escape の終わり (\" \n \r \t) で止め、ほかのバックスラッシュの escape は値に含める。地の文の閉じのバッククォートと約物を
-- 残し、ASCII でない字を含む値は最後まで伏せる。句読点の無い後続の和文は値に巻き込んで伏せる側に倒し、約物を含む値は
-- 約物の手前までしか伏せない。
CREATE MACRO lake_redact_secrets(text) AS
    regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(coalesce(text, ''),
        '(' || lake_json_secret_key('"') || ')(?:[^"\\\r\n]|\\.)*'
            || '|(' || lake_json_secret_key('\\"') || ')' || '(?:[^"\\\r\n]|\\+[^"\\\r\n]|\\{2,}")*'
            || '|(' || lake_json_secret_key('\\\\\\"') || ')' || '(?:[^"\\\r\n]|\\+[^"\\\r\n]|\\{4,}")*',
        '\1\2\3***', 'g'),
        '([A-Za-z][A-Za-z0-9+.-]*://)[^/\s"''\\]*@', '\1***@', 'g'),
        '(?i)' || lake_secret_boundary() || '(bearer\s+|authorization:\s*basic\s+)[A-Za-z0-9._~+/=-]+', '\1\2***', 'g'),
        lake_secret_boundary() || '(' || lake_secret_name() || '=)'
            || '(?:\\\\\\"(?:[^"\\\r\n]|\\+[^"\\\r\n]|\\{4,}")*\\\\\\"|\\"(?:[^"\\\r\n]|\\+[^"\\\r\n]|\\{2,}")*\\"|\\"[^"]*\\"(\s|$)|\\"(?:[^"\\\r\n]|\\[^"nrt])*|"(?:[^"\\\r\n]|\\.)*"|''[^''\r\n]*''|"[^"]*"(\s|$)|''[^'']*''(\s|$)|"[^"\r\n]*|''[^''\r\n]*'
            || '|(?:[^\s\x{00A0}\x{2026}\x{3000}-\x{303F}\x{30FB}\x{FF01}-\x{FF0F}\x{FF1A}-\x{FF20}\x{FF3B}-\x{FF40}\x{FF5B}-\x{FF65}"''\\&;|`]|\\[^"nrt])+)',
        '\1\2***\3\4\5', 'g'),
        lake_secret_boundary() || '(gh[pousr]_|github_pat_|glpat-|xox[abprs]-|xapp-|sk-ant-|sk-|[sr]k_live_|[sr]k_test_|AKIA|AIza)[A-Za-z0-9._-]{8,}',
        '\1\2***', 'g'),
        -- 一般の識別子と同じ綴りで始まりうる接頭辞は、token の長さと文字種に当たるときだけ伏せる
        lake_secret_boundary() || '(ASIA)[A-Z0-9]{16}|' || lake_secret_boundary() || '(npm_)[A-Za-z0-9]{36}|'
            || lake_secret_boundary() || '(hf_)[A-Za-z0-9]{30,}|' || lake_secret_boundary() || '(pypi-)[A-Za-z0-9_-]{50,}',
        '\1\2\3\4\5\6\7\8***', 'g');

-- tool_result の content (文字列か block の list) を 1 本の text に潰す。
CREATE MACRO lake_flatten_result_text(content) AS
    CASE json_type(content)
        WHEN 'VARCHAR' THEN json_extract_string(content, '$')
        WHEN 'ARRAY' THEN array_to_string(
            list_filter(
                list_transform(json_transform(content, '["JSON"]'),
                               lambda item: CASE WHEN json_type(item, '$.text') = 'VARCHAR'
                                                 THEN json_extract_string(item, '$.text') END),
                lambda item: item IS NOT NULL),
            ' ')
        ELSE ''
    END;

-- slash 呼出しの判定の 1 本: 行頭で一致する・wrapper でない・先頭に slash がある。
-- 引数の無い呼出しには引数の tag が付かないので、引数の tag は条件にしない。
CREATE MACRO lake_is_slash_expansion(body) AS
    regexp_matches(coalesce(body, ''), '^\s*<command-(name|message)>');
