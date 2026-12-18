---
name: playbook-test-optimization
description: テストスイートの軸ごとの診断を、原則の索引 Read から適用判断の返却までの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  dispatch-when: テストスイートを軸ごとに診断し、最適化案を返す issue だけ (テストの書き換え・削除 (適用) と、実行時間の短縮は対象外)。
---

# テスト戦略・設計最適化の playbook

既存テストスイートを軸 (レベル配分 / ダブル境界 / リファクタリング耐性 / 剪定候補 / 対象ごとの厚さ) ごとに診断し、最適化案を判断材料として渡すまでの手順。step の中でどの skill と原則を使うかを名前で置いてある。テストの書き換え・削除 (適用) は担当外。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-test-optimization` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 対象と完了条件を確定する。依頼で対象パスが指定されていればそれを、無ければ repo のテストスイート全体を対象にする。完了条件は「step 4 の全軸の診断結果と最適化案が具体物 (`path:line`) 付きでレポートに言明され、適用の判断が依頼元へ返っていること」— テストコードを書き換え始めたら本 playbook の外に出ている。

3. スイートの現状を観測する。テストの層別 (単体 / 統合 / e2e 相当) の分布、mock・patch の使用箇所、テストの実行手段、テストごとの対象 file とその対象の性質 (所有者・振る舞いの有無・決定的か推論的か・利用者の範囲・黙って壊れるか・被害の回復性) を repo の実体 (test script / CI 設定 / runner 設定) から読み取る。カバレッジの計測手段が repo にあれば計測する。`principle-fail-loudly`: 計測できなかったもの・読み取れなかったものは「できなかった」とレポートに残す (黙って落とすと、観測していない軸が観測済みに見える)。

4. 次の軸で監査する。指摘には具体物 (`path:line` と、どの規則に照らしたか) を添え、具体物の無い指摘は出さない。対象ごとの厚さの軸を先に通し、各テスト対象が判断表のどの行に当たるかを決めてから剪定候補の軸へ進む。
   - **対象ごとの厚さ**: `principle-test-thickness-by-property` — 対象の性質と厚さのずれを厚すぎ・薄すぎの両方向で見る (推論で効く文の言い回しを assert するテスト、vendor や宣言だけの設定へのテスト、開発者しか使わない対象への境界値・書式揺れの網羅、黙って壊れて取り消せない対象の薄いテスト)
   - **レベル配分**: `principle-test-level-allocation` — 投資配分のずれ (委譲だけの glue code への単体テスト集中、ユースケースを検査する自動テストの不在)
   - **ダブル境界**: `principle-test-double-boundary` — managed dependency の mock、時刻・乱数・環境変数の非注入
   - **リファクタリング耐性**: `principle-observable-behavior` — 実装詳細 (内部の呼び出し順・private 状態・中間データ構造) への assert
   - **剪定候補**: `principle-test-pruning` — 厚さの軸で行 4・5 に当たった対象にだけ当てる。候補には限界価値がゼロに見える根拠と、適用側が確定判定に使う検証手順 (剪定前後のカバレッジ 2 点比較等) を添える。確定判定そのものは適用側の作業

5. レポートを書く。軸ごとに指摘と最適化案を列挙し、指摘の無かった軸は「問題なし」と明記する (見なかったのか無かったのかを区別する)。実行時間・並列化の問題を見つけていたら、診断せず「`/swat-skills:playbook-test-perf-tuning` の領分」として節を分けて列挙する。置き場は実行 project の doc 規約に従い、定めが無ければ gitignore 済みの作業ディレクトリへ書き、それも無ければレポート全文を応答で返す。

6. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。条件: 診断結果を repo へ commit するとき。read-only で終わり差分が出ないなら通さない。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「新規 PR」の項に従う

7. 適用の判断を依頼元へ返す。最適化案を適用するかの判断と実行は依頼元のフロー (人 / triage) に委ねる — レポートがそのまま適用作業の判断材料になる形 (具体物と検証手順付き) で渡っていることを確かめる。
