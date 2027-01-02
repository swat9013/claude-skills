# 問いの選び方

## 探索と設定

Claude Code では `CLAUDE_CONFIG_DIR` をそのまま設定ディレクトリの path として使う。未設定か空なら `~/.claude` を使う。

- `--lake` を省いたときの探索先は設定ディレクトリ配下の `projects/`。
- `--lake` にかかわらず、利用者の `settings.json`・skill・plugin は設定ディレクトリから読む。利用者の MCP 設定はホーム直下の `~/.claude.json` から読む。

## 問いごとの条件

skill や記録を名指しする問いでは、観測窓は形式の照合に使い、結果を期間で絞らない。

| 名前 | 確かめること | 条件と読み方 |
|---|---|---|
| `find-invocations` | 指定した skill の呼び出し位置 | `skill` を渡す。`invoked_name` を省くと接頭辞の違う同名の skill も数える。`limit` は返す transcript 数の上限。呼び出しごとの注入字数つきの slice |
| `sum-stage-usage` | 工程ごとの所要時間・subagent 数・turn 数・token | `transcript` と、呼び出し元が決めた工程の境界 `stages` を渡す。`stages` は `stage`・`from_uuid`・`to_uuid` を持つ object の JSON 配列 |
| `permissions` | permission entry・hook 設定と tool の実績 | `--since` と `--until` は両方とも必須。`section`・`transcript_kind`・`repo_root` は任意 |
| `invocations` | 窓内での skill・agent・MCP・plugin の提示と利用、token 経済、未使用候補 | `repo_root` は分母を読む project。既定は cwd。注入字数と変更後の呼び出しは下記 |
| `scan-prompts` | 窓内で人が手入力した prompt | 全 project 横断の mart |
| `select-prompt-candidates` | 手入力 prompt のうち読む候補 | 長さ・repo・正規形で絞った slice。`repo` の既定は実行中の dir の repo。`all` で全 repo。最小字数 `min_chars` は既定で 60。候補数の上限 `limit` は省略すると打ち切りなし |
| `overhead` | 静的コンテキスト量、memory file を注入した session 数、compaction で捨てた token | cwd の repo の session が対象 |
| `last-reply` | 指定した subagent の最後の返答 | `agent_id` を渡す。取り出せないときは [最後の返答の照合](results.md#最後の返答の照合) を読む |
| `review-execution` | Claude Code の検査用 dir を受けた Skill 起動と同じ実行記録の読み取り・コマンド・対応する結果 | 親の `session_id`、起動時の名前 `skill`、起動ごとの絶対 path `run_dir` |
| `human-words` | 人の手入力、AskUserQuestion への答え、Plannotator Inbox からの返信 | main の `session_id` を渡す。発話と観測窓の扱いは下記 |
| `session-reads` | 指定した session で読めた file | `session_id` を渡す。対象範囲と読み取りの判定は入力元の契約に従う |
| `read-sessions` | cwd の repo で窓内に各文書を Read した session 数 | `paths` は repo root からの相対 path のカンマ区切り |
| `playbook-events` | Claude Code の親子の記録にある playbook 起動・読み取り・手順実行・不採用と PR 作成の証拠 | `repo` は所有者名/repo 名で必須。`host` は既定の `github.com` のみ。無人起動の除外は下記 |

- **invocations** で `body_changed_at` を渡すときは、skill の id から本文が変わった時刻 (時差つき ISO 8601) への JSON にする。渡したときだけ、skill ごとの本文の注入字数の合計と、指定した skill ごとのその時刻より後の呼び出し数を返す。合計だけが要るなら `{}` を渡す。
- **human-words** は読み順に並び、`ref` が行を指す。自動の通知として除いた発話は行にせず、件数と元の record の `ref` の並びを `meta.excluded_notices` に返す。人が通知を引用した発話も入るので、探す言葉が行に無ければここを見る。`shown=1` を渡すと、直前の人の言葉より後に agent が人に向けて書いた本文を `shown` に載せる。窓の指定が無ければ、その session の最初から最後の発話までを窓にして、lake の main の record で形式を照合する。
- **playbook-events** の `worker_prompt` は最初の発話に当てる RE2 正規表現。`worker_branch` は branch の接頭辞。`worker_path` は cwd の部分文字列。空の条件は使わず、どれかに一致すれば無人起動として除く。

## SQL の組み立て

- 母集団は main と subagent の全部。`transcript_kind` 列で絞る。列の無い view は `lake_file` を `path` で join する。main の session を数えるときは `transcript_kind = 'main'` で絞る。
- repo で絞るときは `lake_cwd_repo` (`cwd`・`repo`・`unresolved_cause`) を join する。
- 期間を絞ったのに照合の窓を省くと、全期間で照合して形式が変わる前の record で通る。
- SQL の文字列 literal の `'` は shell の単一引用符を閉じる。`--sql` の値では `'\''` と書くか、heredoc で変数に入れて渡す。

ad-hoc の成果物には読み方を示す契約が無い。手順ごとに読み方が分かれるので、繰り返す問いは [ad-hoc の問い](../SKILL.md#ad-hoc-の問い) の扱いに従う。
