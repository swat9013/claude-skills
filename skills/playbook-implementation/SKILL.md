---
name: playbook-implementation
description: 実装作業を、原則の索引 Read から PR を ready にするまでの番号付き step で通す. Use when 呼び出し元 (user / skill / spawn prompt) が実装の playbook を名指しで通すよう指示したとき.
user-invocable: true
metadata:
  deliverable: cl
  dispatch-when: コード・設定・docs の変更で受け入れ条件が閉じる issue 全般 (既存 skill の改修を含む)。
---

# 実装の playbook

コードを書き換えて PR へ出し、PR を ready にして作業を終えるまでの手順。ready は実装者の作業が完了し、PR の内容がもう変わらないことを示す。step の中でどの skill と原則を使うかを名前で置いてある。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-implementation` で開くか、skill / セッションが Skill tool で invoke するか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **複数の issue / PR に続けて適用するときは、issue ごとに本文を読み直してから step 1 から通す**。記憶で工程を再現すると、context が薄れた分だけ必須工程 (反証・読み直し・原則 leaf の Read) が silent に欠ける。skill を invoke する step は issue ごとに invoke し直す — 前 issue の記憶から reviewer の subagent を直接立てると、invoke 先 skill の手順が抜ける

## step

1. 原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 受け入れ条件を確定する。依頼の本文 (issue 等) を逐語で読み、何を満たせば完了かを列挙する。作業ツリーの外にある実体を触る条件は自分の担当から外し、誰の担当として残るかを書き出す (作業ツリーの外の変更は CL の差分にもレビューにも載らないので、抱えたままだと完了を示せない)。

3. 土台を最新にする。既定ブランチから分岐した作業ブランチにいることを確かめてから、作業ツリーの repo で `git pull --no-rebase <remote> <既定ブランチ>` を実行する (既定ブランチ上にいるなら先に作業ブランチを作る)。古い土台の上に積んだ差分は merge のときにやり直しになる。

4. 変更の形を決める。選択肢が複数あるなら `principle-design-derivation-order` (制約 → アーキテクチャ特性 → 構造の順で導く) と `principle-state-coupling-complexity-code` (状態 > 結合 > 複雑性 > コード量の順に比べ、波及を抑える案を取る) で選ぶ。自前実装と既製品が拮抗したら `principle-build-vs-buy`。決めた理由と退けた案を書き留める — step 7 の PR 説明文で使う。

5. テストを先に書く。条件: 振る舞いを追加・修正し、その対象にテストを書くと `principle-test-thickness-by-property` が決めるとき。`principle-tdd-rhythm` で失敗するテストを先に置き、`principle-test-level-allocation` でレベルを決め、`principle-test-as-spec` で名前と構造を決める。振る舞いが変わらない作業 (文書・設定・構造だけのリファクタリング) と、テストを書かない性質の対象 (推論で効く文を含む) では通さない。

6. 実装する。`principle-structure-simplicity` (責務の置き場と共通化の有無) / `principle-intention-revealing-names` (識別子と概念名) / `principle-signature-intent` (引数とシグネチャ) / `principle-fail-loudly` (エラー処理とフォールバック) を当てる。step 5 で書いたテストと変更が触れる範囲のテストは手で走らせる。対象 repo の commit / push の hook が走らせる検査は hook に任せて commit し (commit の前に手で走らせると、hook が同じ検査をもう一度走らせる)、どの hook も走らせない検査は commit の前に手で走らせる。hook が落ちたら、落ちた検査が指摘した箇所を直して commit し直す。

7. PR 到達前にレビュー工程を通す。通ったら PR を draft で出してレビューの出力をコメントで投稿し、作業が完了したら ready にする。`swat-skills:review-stage` を Skill tool で invoke する。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「新規 PR」の項に従う
   - step 4 で書き留めた理由と退けた案は、呼び出し元が判断を書く節を求めればその節に書く。求めなければ、`## 判断` の節を template の節と並べて足して短く載せる (`## 人が判断すること` に挙げた件は除く。中身が無ければ省く)
