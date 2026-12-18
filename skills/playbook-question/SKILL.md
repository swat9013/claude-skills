---
name: playbook-question
description: 返答で足りる問いに、作業中の repo へ書き込まずに、主張ごとの出典を付けて答える playbook。
disable-model-invocation: true
metadata:
  deliverable: reply
  dispatch-when: 返答で足りる問いに答える issue だけ (答えを file に残す依頼は調査の playbook が受け、repo を変える依頼は対象外)。
---

# 問いに答える playbook

返答で足りる問いを、前提と答えを実物で確かめてから返答で返すまでの手順。step の中でどの原則を使うかを名前で置いてある。答えを file に残すことと、repo を変えることは担当外。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-question` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 問いと答えの形を確定する。問いを 1 文で書き、答えの形 (事実の確認 / 選択肢の比較 / やり方) を決める。作業中の repo には書き込まない — 試しに動かすなら作業ツリーの外の一時 dir で行う。

3. 問いの前提を確かめる。問いが前提に置く事実 (機能・挙動・path・既存の決定の有無) を、実物で 1 つずつ確かめる。誤った前提の上で答えると、正しい答えでも人を誤らせる。

4. 答えを確かめる。`principle-verify-the-real-artifact` に従い、実コード・実測 (実行したコマンドと出力)・一次ソース (公式 doc・仕様) で確かめる。確かめられなかった主張は、確かめられなかったと書き留める。

5. 条件: この playbook の実行中に作業ツリーへ書いた差分がある。答えを確かめる作業をそこで止め、自分が書いた差分だけを戻す — playbook を始める前からある未 commit の変更は戻さない。何を書いて戻したかを step 6 の返答に含める。

6. 返答する。前提が誤っていれば、そのことを返答の先頭に置く。主張ごとに出典 (`path:line` / URL / 実行したコマンドと出力) か確かめた証拠を添え、出典も証拠も無い主張は推測と明示して事実として書かない。選択肢を問う問いには、選択肢ごとの得失と推奨を添える。
