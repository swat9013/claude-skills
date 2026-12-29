---
name: transcript-query
user-invocable: true
description: 実行環境の transcript を読み取り専用で問い、出力先の path と件数と劣化の meta を返す観測の呼び出し口。Use when「観測窓の中の利用を named query で集計する」「過去の session で skill や tool がどれだけ使われたかを一度きり調べる」.
---

# transcript-query

選んだ入力元の transcript 全体 (lake) を DuckDB で直接読み、成果物 (`contract` と `rows` を持つ JSON) を `/tmp/<consumer>/` に書く。返る項目は[返り値の読み方](#返り値の読み方)に従い、本体は成果物の path から Read する。この skill を呼ぶ手順を書くときは `${CLAUDE_SKILL_DIR}/references/caller-contract.md` を読む。

`uv` が前提で、初回の起動で `uv` が `duckdb` (約 49 MB) を取得する。network が要る。`uv` が無いか取得に失敗したら、その理由をそのまま呼び出し元へ返して止まる。

stdout は 1 個の JSON で、exit 0 は答えた、exit 1 は止まった。`stopped` の JSON が無いまま非 0 で終わったら起動自体の失敗で、答えは無い。stderr をそのまま呼び出し元へ返す。観測窓は ISO 8601 で渡し、offset を省くと UTC として読む。

## 入力元

ほかのセッションの記録を問うときは、コマンドの `--help` にある入力元・既定の置き場・提供する問いを確認する。`--source <入力元>` と `--lake <dir>` はサブコマンドの前に置く。

`--lake` を渡せばその場所だけを探索する。省いた場合、Claude Code は設定ディレクトリ配下の `projects/` を探索する。設定ディレクトリには `CLAUDE_CONFIG_DIR` の値をそのままパスとして使い、変数が未設定か空なら `~/.claude` を使う。`--lake` の指定にかかわらず、利用者の `settings.json`・skill・plugin はこの設定ディレクトリから読み取る。利用者の MCP 設定はホーム直下の `~/.claude.json` から読む。

## 現在のセッションでの読み取りの照合

照合する file を開く前に `read-mode` を実行し、返った JSON の `instruction` に従って本文を読む。読み取りを照合するときは `current-reads` を使う。どちらも現在の実行環境から入力元を選ぶ。照合する file は絶対 path の `--path <file>` を繰り返して渡す。呼び出し元が session ID を持つ場合は補助の引数として渡し、値が無ければ省く。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py read-mode
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py current-reads --consumer <出力 dir 名> [--session-id <id>] [--path <file> ...]
```

`current-reads` は `session-reads` と同じ列を返す。対象ごとに同じセッションの成功結果を照合し、対象の指定を省くと全体を調べる。一部の結果が欠けても、同じ対象の再読に成功した証拠があれば照合できる。セッションの記録自体に破損があるか、対象の成否を決められない場合は理由付きで停止する。

## agent id のない担当の報告

完了を確かめた最終報告 1 件の UTF-8 原本を標準入力に渡す。lake を開かず、`last-reply` と同じ伏せ字処理だけを行う。空白だけや読めない入力は停止する。出力は `path` と `rows` (1)。成果物の 1 行の `reply` に本文を持ち、`contract.source` は `report-file`。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py redact-reply --consumer <出力 dir 名> < <原本の path>
```

## named query

集計や切り出しは、次の一覧の問いを呼ぶ。一覧に無い問いは「ad-hoc の問い」へ進む。

| 名前 | 答える問い |
|---|---|
| `find-invocations` | 名指しした skill は実際にどの transcript のどこで呼ばれたか (呼出しの位置と、呼出しごとの skill の注入字数つきの slice) |
| `sum-stage-usage` | 名指しした transcript の工程ごとの所要・subagent 数・turn 数・token はいくつか (工程の境界は呼び出し元が渡す) |
| `permissions` | permission entry・hook 設定と tool の実績の突き合わせ (条件: `section`・`transcript_kind`・`repo_root`) |
| `invocations` | skill・agent・MCP・plugin は窓の中でどれだけ提示され、呼ばれたか。token 経済と未使用の候補を含む。条件は `repo_root` (分母を読む project。既定は cwd) と `body_changed_at` (skill の id から本文が変わった時刻 (時差つきの ISO 8601) への JSON。渡したときだけ、skill ごとの本文の注入字数の合計と、渡した skill ごとのその時刻より後の呼出数を返す。注入字数の合計だけが要るときは `{}` を渡す) |
| `scan-prompts` | 観測窓の中で人間が手入力した prompt は何か (全 project 横断の mart) |
| `select-prompt-candidates` | 手入力 prompt のうち読むべき候補はどれか (長さ・repo・正規形で絞った slice。`repo` の既定は実行中の dir の repo で、`all` で全 repo) |
| `overhead` | cwd の repo の session に載った静的コンテキストの量と、memory file が注入された session 数と、compaction で捨てた token |
| `last-reply` | 名指しした subagent の最後の返答の本文は何か (条件: `agent_id` — Agent tool の結果が返した agent id。本文は行の `reply` が整形せずに持ち、既知の形の秘密は `***` に伏せてある) |
| `review-execution` | Claude Code で検査用 dir を受けた Skill 起動と同じ実行記録に、読み取り・コマンド・対応する結果があるか (条件: `session_id` — 親 session、`skill` — 起動時の skill 名、`run_dir` — 起動ごとの絶対 path) |
| `human-words` | 名指しした main の session で、人が手入力した発話と、AskUserQuestion への答えと、Plannotator Inbox からの返信の本文は何か (条件: `session_id` — 読む main の session の id。行は読み順で、`ref` が行を指し、本文は `text` が整形せずに持つ。人の言葉として逐語で写す本文なので、秘密の形も伏せない。自動の通知として除いた発話は行にせず、件数と、元の record を指す `ref` の並びを `meta.excluded_notices` に返す。人が通知を引用した発話もここに入るので、探す言葉が行に無ければ見る。`shown=1` を足すと、直前の人の言葉より後に agent が人に向けて書いた本文を、秘密の形を伏せて `shown` に載せる。観測窓を渡さなければ、名指しした session の最初の発話から最後の発話までを窓にして、lake の main の record で形式を照合する) |
| `session-reads` | 名指しした session で読めた file はどれか (条件: `session_id`。対象範囲と読み取りの判定は入力元の契約が持つ) |
| `read-sessions` | 名指しした repo 内の文書ごとに、cwd の repo の session のうち窓の中でその文書を Read した session はいくつか (条件: `paths` — repo root からの相対 path のカンマ区切り) |
| `playbook-events` | Claude Code の親子の記録に、playbook の起動・読み取り・手順の実行・不採用と PR 作成のどの証拠があるか。`repo` は所有者名/repo 名で必須。`host` は既定の `github.com` のみ。`worker_prompt` は最初の発話に当てる RE2 正規表現。`worker_branch` は branch の接頭辞。`worker_path` は cwd の部分文字列。空の条件は使わず、一つでも一致すれば無人起動として除く。 |

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py named <名前> [--since <ISO 8601>] [--until <ISO 8601>] --consumer <出力 dir 名> [--param <条件の名前>=<値> ...]
```

`--param` は問いが定める条件で、条件ごとに繰り返す。問いごとの条件は呼び出し元の手順が渡す。

## ad-hoc の問い

どの named query も答えない一度きりの問いは、SQL を渡す。

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript_query.py ad-hoc --limit <行数の上限> --consumer <出力 dir 名> --sql '<SELECT 文>' [--since <ISO 8601>] [--until <ISO 8601>]
```

- SQL を書く前に `${CLAUDE_SKILL_DIR}/sql/common.sql` と、選んだ入力元の `${CLAUDE_SKILL_DIR}/sql/<入力元>.sql` を Read し、`lake_` で始まる view から選ぶ。view に無い事実だけ、`lake_line` の `line` の生の JSON へ書く
- 問いは 1 本の SELECT に限る。結果は出力先に書かれるので、書き出しの文は要らない。lake の外は読めない
- SQL の文字列 literal の `'` は shell の単一引用符を閉じるので、`--sql` の値は `'\''` で書くか、heredoc で変数に入れて渡す
- 母集団は main と subagent の全部で、`transcript_kind` 列で絞れる。列を持たない view は `lake_file` を `path` で join して絞る。main の session を数える問いは `transcript_kind = 'main'` で絞る
- repo で絞る問いは `lake_cwd_repo` (`cwd`・`repo`・`unresolved_cause`) を join する
- `truncated` が true なら、結果は `--limit` で打ち切られている
- `--since` / `--until` は形式の照合の窓で、問いの絞り込みは SQL に書く。期間を絞る問いには同じ期間を渡す — 渡さないと全期間で照合し、変化の前の record で通る
- ad-hoc の問いは形式の食い違いで止まらず、返り値の `missing_paths` に出す。空でなければ view の結果は黙って 0 件や NULL になっているので、`lake_line` の `line` を少数行 SELECT して今の形を見て、その問いの SQL だけを書き換える。`sql/` と `schemas/` はこの skill の配布物なので手元で直さない
- 同じ問いが繰り返し要るとわかったら、手順に埋めずに named query の追加を plugin の保守者へ提案する。ad-hoc の問いは `contract` を持たないので、読み方が手順ごとに割れる

## 返り値の読み方

- named query・ad-hoc の問い・`current-reads` は、探索先の決定後に `lake` でその絶対 path を返す。成功・該当 0 件・停止のいずれも同じ欄を使う。成果物の出力先は `path` に載る。`read-mode` と `redact-reply` は lake を探索しない
- `degradation` のうち `files_read`・`records`・`workflow_journal_files` は劣化ではない。ほかの項目は観測の劣化を示す。どれかが 1 件以上なら、該当 0 件でも不使用の判断を保留し、件数を添えて呼び出し元へ返す
  - Claude Code の `unread_records` は、種類や本文の形を読み取れなかった記録の件数。1 件以上なら、その記録の内容が欠けた可能性を伝える。他の入力元はこの項目を返さない。停止時も `degradation` があれば添える。項目が無いことを 0 件と読まない
- 返り値に `files_outside_window` があれば、その問いは更新時刻が `--since` より 1 秒を超えて前の `.jsonl` を読んでいない。値は lake 全体で外した通常の file の数で、母集団に入らない file と読めない file も含む。外した file は劣化に数えず、その record は時刻の欠けたものも答えに入らない。外した file の更新時刻が実際の書き込みより古ければ (時計のずれ・古い更新時刻での復元)、窓の中の record も答えに入らない
- 劣化の件数は、期間と母集団で範囲が決まる。期間は、`files_outside_window` があれば file を外した後で数え、無ければ (ad-hoc は常に) 観測窓で絞らない。`unreadable_dirs` は常に期間で絞らない。母集団は、named query なら成果物の母集団、ad-hoc なら main と subagent の全部で、SQL の絞り込みに連動しない。`unrecognized_nested_files` は母集団を問わない
- `undecodable_files` は読めない行を含む file の数で、その file の行の番号は読めない行の分だけずれる
- `absent_optional_paths` は窓で形式を確かめられなかった path を並べる。並ぶのは、現れるはずの record (親) が窓に無かったので確かめなかった path と、その機能を使ったときだけ現れ、無いのが正常な path のうち窓に現れなかったものである。問いが読む path がここにあれば、その 0 件は機能の不使用と形式の変化を区別できない。subagent の meta の path は窓を問わず全 meta で見るので、窓の外の meta が持てばここに並ばない
- `absent_counted_paths` は、窓で形式を確かめられなかった path のうち、その問いの数え方が読むものを並べる。数え方を宣言した問いの返り値にだけあり、どの件数を覆うかは成果物の `contract` が持つ。この key を返す問いでは、空なら `absent_optional_paths` の path はその件数を変えないので、path がどの問いに効くかを呼び出し元で突き合わせず、この値で読む
- `meta` は行に載らない値で、持つ問いの返り値にだけある。成果物にも同じ値が載り、読み方は成果物の `contract` が持つ
- `snapshot_not_checked` があれば ad-hoc の問いは形式を照合しておらず、`missing_paths` の key も無い。値は照合を止めた種類で、その問いの 0 件は形式の変化と区別できないので、値を添えて呼び出し元へ返す
- `stopped` があれば答えは無い
  - `schema_mismatch`・`lake_missing`・`lake_unreadable`・`lake_empty`・`config_unreadable` は答えなしで止まり、返り値をそのまま呼び出し元へ返す。`schema_mismatch` を 0 件へ読み替えない。`config_unreadable` の `next_action` は `invocations` または `permissions` が読めない利用者の設定 file やディレクトリを示す。修正は利用者が行う
  - `permission`・`syntax`・`memory`・`query_failed`・`bad_argument`・`output_rejected` は渡した値の失敗で、`next_action` に従って SQL や引数を直して呼び直す。`next_action` が保守者への報告なら、`error_type` ごと呼び出し元へ返す
  - `runtime_unidentified` は現在の実行環境を識別できなかった。 `cause` の `missing_marker` は実行環境の印が無い場合、`conflicting_markers` は複数の印が競合した場合。返された理由を使い、読み取りの証拠として扱わない
  - `incomplete_reads` は照合に必要な読み取りの証拠が不足している。`cause` の `unreadable_session_dirs` は対象セッションの証拠が残りうるディレクトリを読めなかったことを示す。未読や 0 件へ読み替えず、止まった理由を使う
  - `empty_window`・`unknown_query` は問いの選び直しで、窓を広げるか一覧の名前で呼び直す。窓を決める手順がある呼び出し元は、その手順へ返す
  - `agent_transcript_unavailable`・`reply_unfinished`・`reply_empty` は、名指しした subagent の返答を取り出せなかった。どれも返答の代わりを作らず、返り値をそのまま呼び出し元へ返す。前の返答や手で写した本文で代えると、逐語でない本文が返答として使われる。返答の形は、subagent が返答を渡す tool (返す tool) の呼出しの入力か、tool を呼ばない text の 2 つ
    - `agent_transcript_unavailable` は `cause` が理由を分ける。`transcript_missing` は当たる transcript が無く、渡した id を確かめる。`transcript_ambiguous` は当たる transcript が `transcripts` 個ある。`transcript_unreadable` に `unreadable_dirs` (止まった返り値の key で、`degradation` のものとは別) が付けば、読めない dir の下にあるかを確かめられなかった。付かなければ、当たる transcript を読めない (権限か symlink)
    - `reply_unfinished` は、最後の message が返答の形でない。subagent がまだ返していない (tool の結果を待つ・返答の後に続きを頼まれた) なら、返し終えた後に呼び直せば取れる。返し終えたはずなのに呼び直しても同じなら、形式の変化として返り値ごと返す
    - `reply_empty` は返答の本文が空白だけで、呼び直しても変わらない。subagent に頼み直すかは呼び出し元が決める
    - 返す tool の呼出しの入力の形が変わったときは、`schema_mismatch` で止まる
