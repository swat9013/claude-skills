---
name: playbook-ci-fix
description: 既存 CL の CI 失敗修正を、原則の索引 Read から既存 branch への push までの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  dispatch-when: 既存 CL の失敗した CI check を直す issue だけ (新規 CL を作る変更は対象外)。
---

# CI 修正の playbook

既存 CL の head branch 上で、失敗した check の原因を直して push するまでの手順。対象 CL の番号・URL・head / base branch は呼び出し元 (spawn prompt / 依頼文) から受け取る。新規 CL は作らず、既存 branch へ push する。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-ci-fix` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`
- playbook を複数渡されたときは、渡された順に本文を Read し、その順に step を通す (並び順は渡す側の契約が決める)

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 失敗した check を読む。[JSON 取得](../issue-tracker-operations/references/json-fetch.md) の「CI の照会」に従い `cl-checks.json` を取得し、失敗した check を列挙する。取得に失敗したらコマンド・終了コード・stderr を添え、原因の判定を保留する。GitHub Actions なら `gh run view <run-id> -R <CL repo> --log-failed` で失敗 log を読む。

3. 失敗を作業ツリーで再現する。手元で再現できない失敗は推測で push せず、続行不能として呼び出し元のフローで人へ返す。原因が自分の変更の外にある失敗 (base branch でも落ちる / 外部サービス起因) も同じく人へ返す。

4. 原因を直す。手元で失敗が通ることを確かめてから commit する — テストを消して通すのは修正ではない。この CL の失敗と同じ種類の失敗が他の branch でも出ていて ([JSON 取得](../issue-tracker-operations/references/json-fetch.md) の「CI の照会」の `run-workflow.json` で workflow 名を引き、`failed-runs.json` で直近の失敗を見る。取得に失敗した場合は、他 branch の失敗の判定を保留してコマンド・終了コード・stderr を返す)、繰り返しを生む側 (テストの書き方・検査の設定) の原因がこの CL の範囲の外なら、担当範囲の外で見つけたものとして、作業ツリーの repo の issue の規範に従う。

5. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。既存 CL では push が PR 到達に当たり、対象差分は原因を直した修正差分に絞る (`swat-skills:review-stage` の args に `<修正前の head>..HEAD` を渡す。渡さないと起点 branch からの CL 全体を見る)。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「既存 CL」の項に従う

6. 既存 branch へ push し、step 5 で保存したレビュー出力を step 5 で Read した手順どおり CL へ投稿する。原因を直した commit を push した時点で解消扱いとし、**push 後の check の結果は待たない** — 合否は呼び出し元の観測 (claude-dispatcher なら次 tick) が持ち、再失敗はそちらが拾う。
