# レビューから PR まで

playbook の「PR 到達前にレビュー工程を通す」step の続きとして、「手順」を上から通し、続けて「PR 説明文」のうち step が名指した型の項を通す。本書の `${CLAUDE_SKILL_DIR}` は、本書を置いた `references/` の親ディレクトリと読み替える。

## 手順

- 各巡の必須の独立レビューがそろったかを先に確かめる。対象外の観点を除き、自己レビュー・起動失敗・入力や報告の欠落・対象 repo の提供元条件を満たさない結果があれば、`再レビュー: 不要` でもレビュー済みにしない。実装と検証は続けてよい。未実施の理由と残作業を伝え、不足を解消して初回から通すまで ready 化を保留する。

- `swat-skills:review-stage` ([本文](../../review-stage/SKILL.md)) に args を渡し、全工程を通す。
- `swat-skills:review-stage` は commit 済みの差分だけを読む。発端の issue があれば `issue=<ref>` を args で渡す。出力の `再レビュー:` 行の先頭の語で次を決める
  - `停止` で理由が `未 commit`、`停止理由:` 行の file がすべてこの作業の変更: commit して同じ args で invoke し直す (この出力は `prev=` に渡さない)
  - それ以外の `停止` (`reviewer 未起動`・`その他`・無関係な変更を含む `未 commit`): user へ報告して止まる (spawn prompt から開いたときは最終返答に載せる)
  - `要`: Act on を直して commit し、前巡の出力を保存した file を `prev=<file>` で渡して invoke し直す
  - そのほか: Act on を直して commit し、レビューを終える
- 巡ごとの出力は、注記行まで含めて逐語で、作業ツリーの外の file に保存する
- PR を出したら (既存の PR なら push したら)、remote を fetch し、[merge-check.md](../../review-stage/references/merge-check.md) の「script の走らせ方」の「CL の file」を読んで取得する。同項の取得成功の条件を満たした file で `lint` を走らせる (引数は `--help`)。まだ投稿していない保存した file を投稿の順に `--pending-output` で、下の `ready-for-human` の役の label の綴りを `--human-label` で渡す。exit 0 になるまで出力の指示どおりに直す。続けて、保存した file を走らせた順に 1 file 1 コメントでそのまま投稿する (`gh pr comment <番号> --body-file <file>` / `glab mr note create <番号> --resolvable=false < <file>`)。新規 PR では、最後の巡は「新規 PR」の項の判定を済ませてから投稿する
- 直さなかった指摘と担当範囲の外で見つけた欠陥は、作業ツリーの repo の issue の規範に従って起票するかを決める。規範の起票の節に無い基準の見出し語は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/filing-criteria-defaults.md` の既定の値で読む
- 人の選択が要る件 (答えのない Consider と、書かれた規範から決まらない件) が残る CL は、説明文の先頭に `## 人が判断すること` の節を置いて件を番号つきで挙げ (指摘・選択肢・推奨・人に委ねる理由)、`ready-for-human` の役の label (綴りは作業ツリーの repo の `docs/agents/triage-labels.md`。無ければ `ready-for-human`) を付ける
  - 設計 doc か規範の文面・構造を変える件には、前後の考え方・構造を `diff` の fence の素描 (`-` が前、`+` が推奨の状態。推奨の無い件は選択肢ごとに fence を分ける) で添える — 件は判断待ちの問いとして差分から離れても読まれる
  - 推奨のある件は推奨を実装して出し、件に、実装済みであることと覆すときに戻す変更 (commit か、file と箇所) を書く。実装しないのは、下の「CL を分けるか」の箇条で分けた変更が混ざるときと、呼び出し元の CL 計画の担当範囲の外に出るときだけで、その理由を件に書く
  - 人が答えた件は節の中の `### 人が答えた件` に移し、答えの逐語と出典 (答えを書いた記録と、その中の場所) を添える。件の番号は変えない
  - 人が CL のコメントか review thread で、規範から決めた判断を覆すか、その判断に指示を出したら、その判断を `### 人が答えた件` に新しい番号の件として足す。件には人の言葉の逐語と出典 (そのコメントか thread) を添える。答えの無い件が残らない CL でも足し、`## 人が判断すること` の節が無ければ説明文の先頭に置く
  - 件の全部に答えがついたら label を外す。CL にレビュー出力があれば、外す前に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「人の判断を待つ CL の label」の外す条件を確かめる
- CL を分けるかは、最初のレビューの前に、人が判断する箇所の多さで決め (1 本では人が正否を判断しきれないと見たら分ける)、人には問わない。分けるなら、構造を変える CL を設計 doc の直しの CL の上に積み、分けた CL もそれぞれこの手順を通す。呼び出し元が CL 計画を渡したときは自分では分けず、分ける案を呼び出し元へ返す。既存の CL へ push する作業では分けず、分けなかった理由を `## 人が判断すること` の 1 件に書く

## PR 説明文

### 新規 PR

- 節の構成は `swat-skills:pr` ([本文](../../pr/SKILL.md)) の template を土台にする。中身の無い節は省く。呼び出し元が求める節は、中身が無くても見出しを残して「なし」と書く
- PR は draft で出す (`gh pr create --draft` / `glab mr create --draft`)。ready にするのは、必須の独立レビューがそろい、説明文に未確定の値が無く、保存した出力を投稿し終えたとき。待ちの長い値は、待つ値と手段を書いて未確定と明記し、draft のまま待つ。待ちきれずに終えるときは、未確定の値と手段を最終返答に載せる
- ready にする直前に (最後の巡を投稿する前なら、その投稿の前に)、remote を fetch して `git remote set-head <remote> --auto` を走らせ、取り直した CL の file で「手順」の `lint` を exit 0 にしてから、まだ投稿していない保存した file だけを `--pending-output` に、同じ `--human-label` を渡して `check --purpose ready` を走らせる。`line` が null で exit 0 なら判定の行を書かずに進み、そうでなければ `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「ready にするときの判定」に従う。ready は `gh pr ready <番号>` / `glab mr update <番号> --ready`

### 既存 CL

- 説明文は、今回の変更で最終状態が変わった節だけを書き換える。`swat-skills:pr` の template に無い節 (呼び出し元か人が足した節) は見出しを保って中身を書き換え、消さない。呼び出し元が求める節が無く、今回その中身が生まれたら足す
