---
name: playbook-implementation
description: コード・設定・docs の変更で受け入れ条件が閉じる実装作業を、原則の索引 Read から PR を ready にするまでの番号付き step で通す. Use when 呼び出し元 (user / skill / spawn prompt) が実装の playbook を名指しで通すよう指示したとき.
user-invocable: true
metadata:
  deliverable: cl
  dispatch-when: コード・設定・docs の変更で受け入れ条件が閉じる issue 全般 (既存 skill の改修を含む)。
---

# 実装の playbook

コード・設定・docs を変更して PR へ出し、PR を ready にして作業を終えるまでの手順。ready は実装者の作業が完了し、PR の内容がもう変わらないことを示す。

本 playbook を通す実行主体 (以下、委ねる側) は、受け入れ条件の確定・変更の形・検証・レビュー・PR を持ち、テストと実装 (レビュー工程で直すとした変更を含む) は書く役 `swat-skills:implementer` に委ねる。

## 使い方

入口は 4 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-implementation` で開くか、skill / セッションが Skill tool で invoke するか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`
- **複数の issue / PR に続けて適用するときは、issue ごとに本文を読み直してから step 1 から通す**。記憶で工程を再現すると、context が薄れた分だけ必須工程 (反証・読み直し・原則 leaf の Read) が silent に欠ける。skill を invoke する step は issue ごとに invoke し直す — 前 issue の記憶から reviewer の subagent を直接立てると、invoke 先 skill の手順が抜ける

## step

1. 原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 受け入れ条件を確定する。依頼の本文 (issue 等) を逐語で読み、何を満たせば完了かを列挙する。作業ツリーの外にある実体を触る条件は自分の担当から外し、誰の担当として残るかを書き出す (作業ツリーの外の変更は CL の差分にもレビューにも載らないので、抱えたままだと完了を示せない)。

3. 土台を最新にする。既定ブランチから分岐した作業ブランチにいることを確かめてから、作業ツリーの repo で `git pull --no-rebase <remote> <既定ブランチ>` を実行する (既定ブランチ上にいるなら先に作業ブランチを作る)。古い土台の上に積んだ差分は merge のときにやり直しになる。

4. 変更の形を決める。先に `${CLAUDE_SKILL_DIR}/references/coding-agents.md` を Read する。adapter ごとに、委ねる工程 (修正の計画・書く役) と書く役に挙げた種類に、この作業と変更の主が当たるかを決める。選択肢が複数あるなら `principle-design-derivation-order` (制約 → アーキテクチャ特性 → 構造の順で導く) と `principle-state-coupling-complexity-code` (状態 > 結合 > 複雑性 > コード量の順に比べ、波及を抑える案を取る) で選ぶ。自前実装と既製品が拮抗したら `principle-build-vs-buy`。決めた理由と退けた案を書き留める — step 7 の PR 説明文で使う。

   別の提供元の coding agent に委ねる分岐 (この step の修正の計画と、step 5 の書く役) に共通する決まり: その工程を挙げた adapter を上から順に「使えるかの確かめ」に当て、最初に通った adapter を使う。依頼は作業ツリーの外の file に書いて渡し、最後の message を返した file だけを読む。adapter の条件 (host の model など) に当たらないか、工程を挙げた adapter が無ければ委ねない。工程か変更の主が adapter の挙げたものに当たるのに委ねなかったか、使えなかった (条件に当たらない・確かめが通らない・exit 非 0・打ち切り・最後の message の file が無い) ときは、理由を step 7 の `## 判断` に 1 行で残す。

   bug の修正で、原因が実行の証拠 (再現コマンドの output・計測) で確定しているときは、変更の形を決める前に、修正の計画を挙げた adapter の「読み取りだけの実行」で計画を書かせる。頼みには原因と証拠・受け入れ条件と、計画 (触る file・変更の形・退けた案と理由) を返すことを書き、終わりを待つ。10 分たっても終わらなければ止めて打ち切る。

   計画は案として受け、この step の基準で採るかを決める。委ねられなかったときは自分で決める。

5. テストと実装を書く役に委ねる。書く役は、この step の末尾の段落の場合に別の提供元の coding agent に代わる。それ以外は Agent tool で `subagent_type: swat-skills:implementer` を `name` も `isolation` も付けずに起動し、委ねる側の作業ツリーに書かせる。指名が解決しなければ、汎用の agent で代えず自分でも書かずに止まる。止まったら、解決しなかった名前と、人が次にやること (swat-skills plugin と書く役の agent 定義が読み込まれているかを確かめ、読み込まれた状態で本 step からやり直す) を返す。prompt には次を渡す。
   - 作業ツリーの絶対 path・branch・担当範囲
   - 依頼の原文の該当箇所と、step 2 で確定した受け入れ条件
   - step 4 で決めた変更の形。触る file の path・データの形・成功条件まで委ねる側が決めて渡す
   - 当てる原則 leaf の絶対 path (`${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/<name>.md` を絶対 path に直す)。どの依頼にも `principle-verify-the-real-artifact` を渡す。実装には `principle-structure-simplicity` (責務の置き場と共通化の有無) / `principle-intention-revealing-names` (識別子と概念名) / `principle-signature-intent` (引数とシグネチャ) / `principle-fail-loudly` (エラー処理とフォールバック) を渡す。テストを先に書かせるなら `principle-tdd-rhythm` (失敗するテストを先に置く) / `principle-test-level-allocation` (レベル) / `principle-test-as-spec` (名前と構造) も渡す
   - テストを先に書くか。条件: 振る舞いを追加・修正し、その対象にテストを書くと `principle-test-thickness-by-property` が決めるとき、先に書かせる。振る舞いが変わらない作業 (文書・設定・構造だけのリファクタリング) と、テストを書かない性質の対象 (推論で効く文を含む) では先に書かせない

   書く役を起動する前に `${CLAUDE_SKILL_DIR}/../claude-config-reference/references/wait-for-report.md` を Read し (同じ context で Read 済みなら読み直さない)、そのとおりに起動して待つ。

   直しを頼むとき (step 6 で落ちた受け入れ条件・step 7 のレビューで直すとした変更・書く役が報告を返さずに止まったときの残りの作業) は、終了した書く役を再開させず、元の依頼と前の報告と直す指摘の逐語を渡して新しく起動する。

   変更の主が、adapter が書く役に挙げた種類に当たると step 4 で決めたときは、書く役を `swat-skills:implementer` から、その adapter の agent に代え、step 4 の共通の決まりに従う。prompt は、上の項目に次を足して書く: 書く役の定義 `${CLAUDE_SKILL_DIR}/../../agents/implementer.md` を Read し、「守ること」の「**担当範囲の外は書き換えない。**」と「**hook か権限に拒否された操作は、別の手段で同じ結果にしない。**」で始まる 2 項を逐語で写したもの / commit せず、受け入れ条件ごとの判定と証拠・走らせたテストと結果・担当範囲の外に要る変更を最後の message で返すこと。起動の前に作業ツリーの `git status --porcelain` が空であることを確かめ (空でなければ先に委ねる側が commit する)、adapter の「作業ツリーに限った書き込みの実行」を背景で起動して終わりを待つ。

   終わったら最後の message の file を書く役の報告として受け、`git diff` で差分が担当範囲に収まるかを確かめる。担当範囲の外の変更は捨てて、step 2 の担当の書き出しに担当範囲の外に要る変更として足す。残りを委ねる側が commit してから step 6 へ進む。commit の hook が落ちたら、直しの頼み方で同じ agent に頼む。exit 非 0 か、打ち切られたか、報告が無いときは、agent が書いた未 commit の変更を捨ててから、足す前の prompt で `swat-skills:implementer` を起動する。確かめが通る adapter が無かったときも、足す前の prompt で `swat-skills:implementer` を起動する。直しを頼むときも、同じ書く役を上の頼み方で新しく起動する。

6. 受け入れ条件ごとに実物で確かめる。書く役の報告 (判定と証拠) は意図として受け、確かめる対象と手段を引くのに使う。`principle-verify-the-real-artifact` の根拠の強さの段で受け入れ条件を 1 つずつ確かめ、判定 (検証済み・未検証・判断不能) と到達した段を書き留める — step 7 の PR 説明文で使う。検証済みと書ける段はこの leaf に従い、判断不能は合格に数えない。書く役か委ねる側の commit は `git log` と `git diff` で確かめる。

7. PR 到達前にレビュー工程を通す。
   - `${CLAUDE_SKILL_DIR}/references/review-to-pr.md` を Read し、その手順で `swat-skills:review-stage` を Skill tool で invoke する。PR 説明文は同書の「新規 PR」の項に従う
   - step 4 で書き留めた理由と退けた案は、呼び出し元が判断を書く節を求めればその節に書く。求めなければ、`## 判断` の節を template の節と並べて足して短く載せる (`## 人が判断すること` に挙げた件は除く。中身が無ければ省く)
   - 同書の手順で直すとした変更 (Act on など) は、step 5 の直しの頼み方で書く役に書かせる。報告を受けたら step 6 で受け入れ条件を確かめ直し、同書の手順の続き (invoke し直すかレビューを終えるか) へ進む
   - step 6 で書き留めた受け入れ条件ごとの判定と到達した段は、`## 受け入れ条件の検証` の節を template の節と並べて足して載せる
   - 未検証か判断不能が残る受け入れ条件は、同書の「人の選択が要る件」として `## 人が判断すること` に挙げ、`ready-for-human` の役の label を付ける。その受け入れ条件は同書の「未確定の値」に当たらないので、CL は止めずに ready まで進める
