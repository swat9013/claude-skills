---
name: playbook-plan-verification
description: 計画・spec の検証を、原則の索引 Read から判定の差し戻しまでの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  dispatch-when: 計画・spec・ADR 案が実装可能で正本と整合しているかを検証し、判定を返す issue だけ (拮抗する設計判断の確定は対象外)。
---

# 計画検証の playbook

計画・spec・ADR 案が実装可能で正本と整合しているかを検証し、判定を返すまでの手順。step の中でどの skill と原則を使うかを名前で置いてある。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-plan-verification` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 検証対象と正本を確定する。計画本文を逐語で読み、それが依拠している正本 (ADR・仕様 doc・既存実装) を列挙する。正本を特定できない主張は、この時点で検証不能として記録する。

3. 前提の実在を確かめる。計画が名指しした path・skill 名・tool・設定・節番号を 1 件ずつ `ls` / Read / 検索で確かめる。実在しない前提は計画側の欠陥であって、実行者が現場で埋める余地ではない。引用された決定記録の status が現行か (Superseded / Deprecated を根拠にしていないか) もここで見る。

4. 受け入れ条件が観測可能か確かめる。`principle-observable-behavior`: 「〜を考慮する」形の条件は、何を見れば満たしたと言えるかへ書き直せるかを問う。実行者の作業ツリーの外にある実体を触る条件は実行者が満たせないので、担当を分けて書き出す。

5. 反証を当てる。計画が「できる」としている step を 1 つずつ取り、できない具体物 (`path:line` / 実行結果 / 矛盾する正本の引用) を探す。**具体物の無い疑義は反証として採らない** — 「うまくいかない気がする」は差し戻しの根拠にならない。

6. 判定を書いて返す。「通す」「直してから通す」「差し戻す」の 3 分類にし、分類ごとに根拠となった具体物を添える。拮抗する設計判断は自分で確定せず、トレードオフを添えて依頼元へ返す (`principle-ai-delegation-boundary`: 停止理由・そこまでの成果・次に人が実行する手順を添える)。

7. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。条件: 計画 doc の修正や検証レポートを repo へ commit するとき。判定を返すだけで差分が出ないなら通さない。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「新規 PR」の項に従う
