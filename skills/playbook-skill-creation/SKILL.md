---
name: playbook-skill-creation
description: 新規 skill 作成を、skill 化の要否判定からレビュー工程の通過までの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  deliverable: cl
  dispatch-when: skill を新規に作る issue だけ (既存 skill の改修は、description や本文の手直しを含めて対象外)。
---

# skill 作成の playbook

新規 skill を作って PR へ出すまでの手順。step の中でどの skill と原則を使うかを名前で置いてある。既存 skill の改修は対象外で、呼び出し元のフローに委ねる。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-skill-creation` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. skill 化の要否を判定する。`principle-least-code` (作るのは依頼が求めるものだけ) に照らし、その手順・知識が反復して要ることを依頼の根拠から確かめる。1 回限りのタスク、source や `--help` を読めば分かる情報は skill 化せず、その判断を理由付きで依頼元へ返し、残りの step を通さずに終える。作る場合は、導入済み skill の一覧から同じ責務・同じ trigger 語彙の skill が既に無いことを確かめる — 既にあるなら新設ではなくその skill の改修を提案する。

3. 責務と境界を確定する。この skill が「何を書くか / 何をするか」を 1 文で書き、対象外 (隣接するが扱わない作業) を添えて書き留める — description と本文冒頭でそのまま使う。1 文に収まらないなら責務が複数混ざっているので、skill を分ける。

4. 配置と invocation を決める。配置 (plugin 配布 / project-local / global) と登録先は対象 repo の skill 規約 (CLAUDE.md / rules / docs) に従い、規約が無ければ project-local (`.claude/skills/`) に置く。invocation は用途で選ぶ: model にも自動起動させる (user + model 両用) / 他 skill・spawn prompt からだけ呼ぶ (model 専用) / 人が名指しでだけ呼ぶ (user 専用)。`principle-context-budget`: model が読む description は全セッションの context に常時載るので、自動起動が要らないなら user 専用にして context 負担を 0 にする。

5. 文面を書く。先に `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` (呼び出し元向けの契約) を Read し、契約が定める事項は契約に従う。`swat-skills:write-for-harness` を Skill tool で args `新規: skill <目的>` を添えて invoke する。frontmatter・description の書式・本文の文面規範の Read から、検証 subagent と構造 reviewer の指摘反映までを同 skill の手順が持つ — 本 playbook 側で文面規範を重複して当てない。step 3 の責務 1 文と step 4 の invocation を入力として渡す。invoke が戻ったら、返答のうち契約の「返答を呼び出し元の報告へ運ぶ」節と契約の「反映を終えられなかったとき」節が載せさせるものを、本 playbook の最終返答へ逐語で載せる — 後の step の作業に紛れると、書かれた文面と返った指摘が人に届かない。

6. 起動導線で受け入れ確認する。`principle-verify-the-real-artifact`: file が置けたことではなく、step 4 で決めた入口 (Skill tool invoke / `/` メニュー / description trigger) から本文が実際に届くことを確かめる。新規 skill は起動中のセッションの一覧に載らないので、セッション再起動を挟む確認は残作業として依頼元へ明示する。対象 repo に skill の機械検証 (gate / lint) があれば、その規約に従い実行して pass させる。

7. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。条件: skill を repo へ commit するとき。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「新規 PR」の項に従う
