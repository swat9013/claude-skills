---
name: playbook-conflict-resolution
description: 既存 CL の merge conflict 解消を、原則の索引 Read から既存 branch への push までの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  dispatch-when: 既存 CL の merge conflict を解消する issue だけ (新規 CL を作る変更は対象外)。
---

# コンフリクト解消の playbook

既存 CL の head branch 上で base branch との merge conflict を解消し、push するまでの手順。対象 CL の番号・URL・head / base branch は呼び出し元 (spawn prompt / 依頼文) から受け取る。新規 CL は作らず、既存 branch へ push する。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-conflict-resolution` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`
- playbook を複数渡されたときは、渡された順に本文を Read し、その順に step を通す (並び順は渡す側の契約が決める)

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. conflict を解消する。CL の head branch から作った作業ツリーで `git merge origin/<base>` を撃つ (base は呼び出し元から受け取った CL の base branch を使う — stack した CL の base は main でない)。conflict を解消して commit し、解消の判断 (どちらの変更を採ったか) を反映して、CL 説明文のうち判断を書いた節 (呼び出し元が判断を書かせた節。無ければ既存の `## 判断` の節。それも無ければ `## 判断` の節を足す) を最終状態で書き直す — base 側を採った解消は step 3 のレビューの差分に出ないので、この節が唯一の記録になる。解消できない conflict と、merge が何も変えない場合は、続行不能として呼び出し元のフローで人へ返す。

3. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。既存 CL では push が PR 到達に当たり、対象差分は取り込んだ base の上に乗った CL の差分にする。`swat-skills:review-stage` を invoke するたびに、step 2 で merge した ref を `base=origin/<base>` として args に渡す — 解消前の head を範囲の起点にすると、merge commit の差分は base 側から取り込んだ変更全体になり、CL と無関係な file までレビューする。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「既存 CL」の項に従う

4. 既存 branch へ push し、step 3 で保存したレビュー出力を step 3 で Read した手順どおり CL へ投稿する。push が終わった時点で conflict は解消扱い — 結果の見届けは呼び出し元の観測 (claude-dispatcher なら次 tick) が持つ。
