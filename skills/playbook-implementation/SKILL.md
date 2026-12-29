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

本 playbook を通す実行主体 (以下、委ねる側) は、受け入れ条件の確定・変更の形・検証・レビュー・PR を持ち、テストと実装 (レビュー工程で直すとした変更を含む) は自分か別の担当が書く。

## 使い方

入口は 4 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-implementation` で開くか、skill / セッションが Skill tool で invoke するか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`
- **複数の issue / PR に続けて適用するときは、issue ごとに本文を読み直してから step 1 から通す**。記憶で工程を再現すると、context が薄れた分だけ必須工程 (反証・読み直し・原則 leaf の Read) が silent に欠ける。skill を invoke する step は issue ごとに invoke し直す — 前 issue の記憶から reviewer の subagent を直接立てると、invoke 先 skill の手順が抜ける

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。対象 repo の指示と利用できる起動機能を照らし、実装と必須の独立レビューの実行経路を先に確認する。実装の経路を確保できなければ、不足する機能・制約と利用可能な経路を示し、編集前に止まる。独立レビューだけが不足する場合は、未実施になる観点・理由・再開条件を事前に伝え、実装・検証を進めて ready 化を保留する。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 受け入れ条件を確定する。依頼の本文 (issue 等) を逐語で読み、何を満たせば完了かを列挙する。操作を変える場合は、利用者の開始時の知識と手元の情報で目的の操作を完了できるかを条件にする。該当時は値を見つけられるか、再指定が何回要るかも含める。作業ツリーの外にある実体を触る条件は自分の担当から外し、誰の担当として残るかを書き出す (作業ツリーの外の変更は CL の差分にもレビューにも載らないので、抱えたままだと完了を示せない)。

3. 土台を最新にする。既定ブランチから分岐した作業ブランチにいることを確かめてから、作業ツリーの repo で `git pull --no-rebase <remote> <既定ブランチ>` を実行する (既定ブランチ上にいるなら先に作業ブランチを作る)。古い土台の上に積んだ差分は merge のときにやり直しになる。

4. 変更の形を決める。選択肢が複数あるなら `principle-design-derivation-order` (制約 → アーキテクチャ特性 → 構造の順で導く) と `principle-state-coupling-complexity-code` (状態 > 結合 > 複雑性 > コード量の順に比べ、波及を抑える案を取る) で選ぶ。自前実装と既製品が拮抗したら `principle-build-vs-buy`。決めた理由と退けた案を書き留める — step 7 の PR 説明文で使う。

   修正計画を別の役に頼む場合は読み取り専用にし、原因と実行の証拠、受け入れ条件を渡す。触る file・変更の形・退けた案と理由を受け、委ねる側が上の基準で検討する。計画が得られないときは対象 repo の失敗時の指示に従い、理由を step 7 の判断に残す。

5. テストと実装を書く。書く役は `implementer` の定義に従い、指定した作業ツリーで作業する。対象 repo が許し、現在の担当が条件を満たせるなら、自分で同じ定義を読んで実行できる。別の担当なら step 1 で確認した経路と役の契約を使う。自分が書くときも次の項目を確定し、委ねるときは prompt に渡す。
   - 作業ツリーの絶対 path・branch・担当範囲
   - 依頼の原文の該当箇所と、step 2 で確定した受け入れ条件
   - step 4 で決めた変更の形。触る file の path・データの形・成功条件まで委ねる側が決めて渡す
   - 当てる原則 leaf の絶対 path (`${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/<name>.md` を絶対 path に直す)。どの依頼にも `principle-verify-the-real-artifact` を渡す。実装には `principle-structure-simplicity` (責務の置き場と共通化の有無) / `principle-intention-revealing-names` (識別子と概念名) / `principle-signature-intent` (引数とシグネチャ) / `principle-fail-loudly` (エラー処理とフォールバック) を渡す。テストを先に書かせるなら `principle-tdd-rhythm` (失敗するテストを先に置く) / `principle-test-level-allocation` (レベル) / `principle-test-as-spec` (名前と構造) も渡す
   - テストを先に書くか。条件: 振る舞いを追加・修正し、その対象にテストを書くと `principle-test-thickness-by-property` が決めるとき、先に書かせる。振る舞いが変わらない作業 (文書・設定・構造だけのリファクタリング) と、テストを書かない性質の対象 (推論で効く文を含む) では先に書かせない

   別の書く役の起動・完了待ち・報告の取得には step 1 で確認した経路の手順を使う。Agent tool の待ち方は `${CLAUDE_SKILL_DIR}/../claude-config-reference/references/wait-for-report.md` を引く。

   直しには元の依頼と前の報告と直す指摘の逐語を使う。委ねる場合は新しい実行に渡す。

   作業前の HEAD の SHA、git status、index と作業ツリーの差分、未追跡 file の中身を控える。担当範囲の外は書き換えず、hook や権限が拒否した操作を別の手段で通さない。commit を委ねる側が行う場合は、書く役には commit しないよう伝える。受け入れ条件ごとの判定と証拠、テスト結果、範囲外に必要な変更を報告に残す。

   書く役を途中で替えるとき (条件は step 1 で Read した agent-routing) は、後任が未 commit の変更も引き継げる。委ねる側は前の担当の停止を確かめてから、控えた HEAD からの commit、index と作業ツリーの差分、未追跡 file を作業前と照らす。後任には、上の項目に加えて担当範囲の変更・残り・未確認の点を渡す。範囲外の変更には次の段落の保全と対処を当てる。委ねる側の commit と step 6 への移行は後任の終了後にする。

   書く役 (替えたときは後任) の終了後は、控えた HEAD からの commit と、未追跡 file を含む状態と差分を作業前と照合する。失敗・報告なし・範囲外の変更があれば既存の変更を保全し、原因と残った差分を確かめてから対象 repo の手順で対処する。担当範囲の変更だけを commit し、step 6 へ進む。

6. 受け入れ条件ごとに実物で確かめる。書く役の報告 (判定と証拠) は意図として受け、確かめる対象と手段を引くのに使う。`principle-verify-the-real-artifact` の根拠の強さの段で受け入れ条件を 1 つずつ確かめ、判定 (検証済み・未検証・判断不能) と到達した段を書き留める — step 7 の PR 説明文で使う。検証済みと書ける段はこの leaf に従い、判断不能は合格に数えない。書く役か委ねる側の commit は `git log` と `git diff` で確かめる。書く役を途中で替えたときは、引き継いだ変更を検証済みに数えない。交代の前の判定を使わず、全ての受け入れ条件を実物で確かめ直す。

7. PR 到達前にレビュー工程を通す。
   - `${CLAUDE_SKILL_DIR}/references/review-to-pr.md` を Read し、その手順で `swat-skills:review-stage` を開く。PR 説明文は同書の「新規 PR」の項に従う
   - step 4 で書き留めた理由と退けた案は、同書の `## 判断` の節の項の形で短く載せる。呼び出し元が判断を書く節を求めなければ、`## 判断` の節を template の節と並べて足す (`## 人が判断すること` に挙げた件は除く。中身が無ければ省く)
   - 同書の手順で直すとした変更 (Act on など) は、step 5 の直しの頼み方で書く役が直す。報告を受けたら step 6 で受け入れ条件を確かめ直し、同書の手順の続き (invoke し直すかレビューを終えるか) へ進む
   - step 6 で書き留めた受け入れ条件ごとの判定と到達した段は、`## 受け入れ条件の検証` の節を template の節と並べて足して載せる
   - 未検証か判断不能が残る受け入れ条件は、同書の「人の選択が要る件」として `## 人が判断すること` に挙げ、`ready-for-human` の役の label を付ける。その受け入れ条件は同書の「未確定の値」に当たらないので、CL は止めずに ready まで進める
