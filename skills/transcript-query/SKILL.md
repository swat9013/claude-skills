---
name: transcript-query
user-invocable: true
description: 実行環境の transcript を読み取り専用で問い、出力先の path と件数と劣化の meta を返す観測の呼び出し口。Use when「観測窓の中の利用を named query で集計する」「過去の session で skill や tool がどれだけ使われたかを一度きり調べる」.
---

# transcript-query

skill や tool の利用実績を transcript から確かめる。観測担当が問いを選び、範囲と結果を返す。候補の解釈と採否は呼び出し元が決める。

この skill を呼ぶ手順を書くときは [呼び出し口](references/caller-contract.md) を読む。会話の圧縮で本文や使う節が要約されたら、再開前に読み直す。

## 完了条件

- 成果物の `path`・行数 `rows`・観測範囲・欠測を呼び出し元へ返す。手入力の本文は成果物に留める。`read-mode` は読み方だけを返す。
- `path` 先（`/tmp/<consumer>/`）の JSON の `rows` が本体。列と `meta` は `contract` に従う。ad-hoc では null。
- 毎回[返り値の読み方](#返り値の読み方)に従う。答えが無ければ問い直すか理由を返す。

## 入力元

起動には `uv` が要る。初回は `uv` が network 経由で `duckdb` (約 49 MB) を取得する。1 回に 1 入力元の transcript の置き場 (lake) を DuckDB で直接読む。読み取り専用で、書くのは成果物だけ。

ほかのセッションを問う前に次のコマンドで入力元・既定の置き場・対応する問いを確かめ、[探索と設定](references/queries.md#探索と設定) を読む。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py --help
```

`--source <入力元>` と `--lake <dir>` はサブコマンドの前に置く。`--lake` を渡すとその場所だけを探索する。利用者の設定の読み取り先は変わらない。観測窓は ISO 8601 で渡す。offset の省略は UTC。

## named query

集計や切り出しは[一覧](references/queries.md#問いごとの条件)から選ぶ。問いが指定済みでも、実行前に一覧で条件と読み方を確かめる。呼び出し元が渡す条件ごとに `--param` を繰り返す。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py named <名前> [--since <ISO 8601>] [--until <ISO 8601>] --consumer <出力 dir 名> [--param <条件の名前>=<値> ...]
```

`human-words` の `text` は人の言葉を逐語で写す。秘密の形も伏せない。agent が人に示した文 (`shown`) は既知の形の秘密だけを伏せる。探す言葉が無ければ、発話が無かったと決めずに `meta.excluded_notices` を見る。

## ad-hoc の問い

named query に無い一度きりの問いだけ、lake 内を読む SELECT を 1 本渡す。繰り返し要るなら手順に埋めず、plugin の保守者に named query の追加を提案する。

SQL を書く前に [SQL の組み立て](references/queries.md#sql-の組み立て) を読む。`${CLAUDE_SKILL_DIR}/sql/common.sql` と `${CLAUDE_SKILL_DIR}/sql/<入力元>.sql` を開く。
`lake_` で始まる view を使う。view に無い事実だけ `lake_line` の `line` の生 JSON で問う。期間は SQL で絞り、形式の照合専用の `--since` と `--until` にも同じ期間を渡す。配布物の `sql/` と `schemas/` は手元で直さない。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py ad-hoc --limit <行数の上限> --consumer <出力 dir 名> --sql '<SELECT 文>' [--since <ISO 8601>] [--until <ISO 8601>]
```

## 現在のセッションでの読み取りの照合

対象を開く前に `read-mode` を実行し、`instruction` に従って読む。その後 `current-reads` に対象ごとの絶対 path を渡す。省略時は全体を調べる。session ID はあれば補助で渡す。両方とも今の実行環境で入力元を選ぶ。`read-mode` は lake を開かない。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py read-mode
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py current-reads --consumer <出力 dir 名> [--session-id <id>] [--path <file> ...]
```

`current-reads` は `session-reads` と同じ列を返す。対象ごとに同じセッションの成功結果を証拠とする。一部の結果が欠けても同じ対象の再読に成功すれば照合できる。記録自体の破損や成否不明で止まったら、理由を添えて未確認とする。

## 担当の最終報告

Agent tool の結果に id があれば `last-reply` の `agent_id` に渡す。

id の無い担当は [原本からの伏せ字](references/results.md#原本からの伏せ字) を読む。完了を確かめた最終報告 1 件の UTF-8 原本を標準入力に渡す。`redact-reply` は lake を開かない。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py redact-reply --consumer <出力 dir 名> < <原本の path>
```

どちらも既知の形の秘密だけを `***` に伏せた `reply` を整形せずに使う。取れなくても代作せず、前の返答や手で写した本文で代えない。

## 返り値の読み方

stdout は JSON 1 個。exit 0 は回答。exit 1 で `stopped` があれば停止で、答えは無い。named・ad-hoc・`current-reads` は探索先が決まれば、成功・0 件・停止のどれでも `lake` に絶対 path を返す。

### 起動失敗

非 0 で `stopped` の JSON が無ければ、起動自体の失敗で答えは無い。`uv` が無いときも依存の取得に失敗したときも、理由と stderr をそのまま呼び出し元に返す。観測を使う分岐だけを止め、transcript の自前の読み取りで代えない。

### 0 件と欠測

結果を解釈する前に [劣化の集計範囲](references/results.md#劣化の集計範囲) と [形式の照合と meta](references/results.md#形式の照合と-meta) を読む。欠けた項目や停止を 0 件と読まない。

- `degradation` のうち `files_read`・`records`・`workflow_journal_files` は劣化ではない。ほかの項目が 1 件以上なら、該当 0 件でも不使用の判断を保留し、件数を添えて返す。`unread_records` の値が 1 以上なら、読めなかった記録の内容が欠けた可能性を伝える。停止時も `degradation` があれば添える。
- 問いが読む path が `absent_optional_paths` にあれば、0 件でも不使用と形式の変化を区別できない。`absent_counted_paths` があれば、`contract` が示す件数にはこちらを使う。`absent_counted_paths` が空なら、その件数に `absent_optional_paths` は影響しない。
- ad-hoc は形式の食い違いで止まらない。`missing_paths` が 1 件以上なら 0 件や NULL を信用せず、`lake_line` の `line` を少数行 SELECT する。今の形に合わせてその問いの SQL だけ直す。`snapshot_not_checked` があれば 0 件は形式の変化と区別できず、値を添えて返す。`truncated` が true なら `--limit` で打ち切った結果。

### 停止後の判断

表のどの停止でも、呼び出し元が決めた打ち切り条件に従う。指定の変更ができないときや、同じ停止が続き復旧の見込みが無いときは、理由と未確認の範囲を呼び出し元へ返す。他の集計と窓を揃える手順があれば、`memory` でも自分で窓を狭めず、その手順へ戻す。

| `stopped` | 誰がどうするか |
|---|---|
| `memory` | 観測担当が `next_action` に従い、窓か列を絞って呼び直す |
| `permission`・`syntax`・`query_failed`・`bad_argument`・`output_rejected` | 観測担当が `next_action` に従う。値の誤りは SQL や引数を直して呼び直す。同じ問いの再実行なら指示どおり待って呼び直す。原本や ID を得られなければ理由を、保守者への報告なら `error_type` ごと返す |
| `empty_window`・`unknown_query` | 窓を決める手順が呼び出し元にあれば、そこへ返す。なければ観測担当が `empty_window` では窓を広げ、`unknown_query` では一覧の名前で呼び直す |
| `schema_mismatch`・`lake_missing`・`lake_unreadable`・`lake_empty`・`config_unreadable` | 返り値をそのまま呼び出し元に返す。設定は利用者が直す |
| `runtime_unidentified`・`incomplete_reads` | 理由を返し、読み取りの証拠にも未読や 0 件の根拠にもしない |
| `agent_transcript_unavailable`・`reply_unfinished`・`reply_empty` | 返り値をそのまま呼び出し元に返す。未完了なら完了後に呼び直せる。完了後も `reply_unfinished` なら形式の変化として返す。`reply_empty` は再取得しても変わらない。再依頼は呼び出し元が決める |

設定や読み取りで止まったら [設定と読み取りの停止理由](references/results.md#設定と読み取りの停止理由)、返答を取り出せなければ [最後の返答の照合](references/results.md#最後の返答の照合) を読む。
