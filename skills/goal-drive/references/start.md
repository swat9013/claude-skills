# goal を始める前に確かめる

手順書の `${CLAUDE_SKILL_DIR}` は goal-drive の絶対 path に置き換える。手順書で「手順 N」とだけ書いた番号は [SKILL.md の流れ](../SKILL.md#流れ) を指す。担当の選択は `agent-routing` に従う。兼任でも行ごとに作業場所と記録を分け、依存順と中継を守る。対話と振り返りは別の文脈を確保する。

途中の報告は次の tool 呼び出しと同じメッセージに書く。

subagent の起動、4 分を超えうるコマンド・検査・CI の完了待ち、`exec` の初回の待ちの前に次を一度読み、従う。

`${CLAUDE_SKILL_DIR}/../claude-config-reference/references/wait-for-report.md`

## herdr app を確かめる

`hc` と `herdr-app` は単文で呼ぶ。

1. `printenv HC_TERMINAL_ID` で、このセッションが動く terminal の address を得る。空なら herdr app の terminal の外なので、herdr app の terminal の中で起動し直すよう案内して止まる
2. `hc` が見つからなければ、<https://herdr.dev> からの herdr app の導入も案内する
3. `hc get <address>` を呼ぶ。失敗したら、出力を添えて案内して止まる。socket への接続の失敗なら、sandbox から `hc` と `herdr-app` を除外する設定 (`/swat-skills:setup` が提案する) を案内する

記録を作るか開く前に `record-template.md` を読む。作るか開いたら、「このセッションの terminal」に address を書く。「進めた session」には前の id を残して `printenv CLAUDE_CODE_SESSION_ID` の値を足す。

## 続ける goal か新しい goal かを決める

- **args と同じ識別子の、`形の版` が `1` の記録がある**: その goal を続ける。`${CLAUDE_SKILL_DIR}/references/resume.md` に従う
- **args が識別子の形 (日付で始まる ASCII の語) なのに記録が無い**: 新しく始めず、cwd の repo が合っているかを人に確かめる
- **args がほかの文**: 達したい結果として読み、SKILL.md の手順 2 へ進む
- **args が無い**: 対象 repo の置き場の記録から、終わっていないものを挙げ、続けるか新しく始めるかを人に問う。挙げる記録が無ければ、達したい結果を問う
  - 終わっていないのは、状態が受け入れ済みでも取り下げでもない goal と、「goal の終わり」に merge への追従を終えたと書いていない受け入れ済みの goal
  - `形の版` が `1` でない記録も、名前と読めない理由を添えて挙げる
- **`形の版` が `1` でない記録を、args か答えで選ばれた**: 続けられないと人に伝え、新しい goal として SKILL.md の手順 2 から始めるかを問う

## 記録の置き場

`~/.local/state/swat-skills/goal-records/<repo の語>/<goal の識別子>.md` に置く。読み出しと一覧はこの置き場に限る。

- `<repo の語>`: CL 置き場 (cwd の repo) の `<owner>/<repo>` の `/` を `-` に替えたもの。remote が無ければ main checkout の root 名を使う。`git rev-parse --path-format=absolute --git-common-dir` の親が root。
- 識別子: `<記録を作った日付 (YYYY-MM-DD)>-<結果を表す短い語 (英小文字・数字・ハイフン)>`。同じ識別子の file が既にあれば、末尾に `-2` から順に番号を足す

Bash の sandbox が置き場への書き込みを拒んだら、拒まれたコマンドと出力を人に示して止まる。置き場の書き込みを許す sandbox の設定 (`/swat-skills:setup` が提案する) も案内する。
