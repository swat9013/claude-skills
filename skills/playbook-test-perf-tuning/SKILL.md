---
name: playbook-test-perf-tuning
description: テスト実行時間の短縮を、原則の索引 Read からレビュー工程の通過までの番号付き step で通す playbook。
disable-model-invocation: true
metadata:
  deliverable: cl
  dispatch-when: テストスイートの実行時間短縮を主目的とする issue だけ (テストの追加・修正やテスト対象の実装変更は対象外)。
---

# テスト時間チューニングの playbook

テストスイートの実行時間を実測し、green と短縮を実測確認できた変更だけを残すまでの手順。step の中でどの skill と原則を使うかを名前で置いてある。変更影響ベースの selective testing と CI 基盤側の最適化は提案止まりで、適用は担当外。

## 使い方

入口は 3 つあり、どれも届くのは本文 1 枚だけ。人が `/swat-skills:playbook-test-perf-tuning` で開くか、人が名指しで起動した `task-router` が依頼を分類して本 file を Read で開くか、spawn prompt から本 file の path を Read して開く。Read で開いたときは本文の `${CLAUDE_SKILL_DIR}` が literal のまま見えるので、本 file のディレクトリと読み替えて path を解決する。

- **step は本文のまま、番号順に 1 つずつ通す。** 要約・統合・並べ替えで変形した分だけ、必須工程が silent に欠ける。条件付きの step は、条件に当たらなければ何もせずに次の step へ進む
- **成果を返す前に、判断に当てた原則を申告して確かめる。** 最終返答を書く前と、CL を ready にするか CL へ push する前に (途中で終える経路も含む)、`${CLAUDE_SKILL_DIR}/../principle-index/references/principle-declaration.md` を Read し、その手順を通す。渡す session の id は `${CLAUDE_SESSION_ID}`

## step

1. 最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。原則の索引を Read する。`${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って今回の作業に当たる leaf を読む。本 playbook は索引を内蔵していないので、この step を飛ばすと原則が 1 つも手元に来ない。以降の step が `principle-*` を名指ししたときも、索引の読み方に従う。

2. 対象と基準コマンドを確定する。依頼で対象パスが指定されていればそれを、無ければテストスイート全体を対象にする。テストの実行コマンドを repo の実体 (test script / CI 設定 / runner 設定) から発見し、どれを計測の基準に選んだかを明示してから計測に入る — 人の返答は待たないが、比較の前提を後から監査できる形で先に残す。**以降の 2 点比較はすべて同じコマンド・同じ環境で行う** (条件の変わった計測は比較にならない)。完了条件は「基準時間と変更後時間が同条件の実測で対に記録され、green と短縮を実測確認できた変更だけが作業ツリーに残っていること」。

3. baseline を実測する。既存の計測データ (CI の時間ログ・junit.xml・`--durations` 出力等) があれば流用し、無ければ基準コマンドで実測する。runner の計時機能 (pytest なら `--durations` 等) で遅いテスト・遅い setup の上位を特定する。`principle-verify-the-real-artifact`: 実測の無いまま推測で手を入れ始めたら、この step へ戻る。

4. 既存設定の意図を確かめる。直列実行・並列化の除外・timeout 等の現行設定には理由がありうる — コメント・docs・commit log から意図を読み、意図が読み取れた設定は変更対象から外して「意図あり」としてレポートへ回す。変更候補に入れるのは意図の読み取れなかった設定だけ。

5. 個別最適化を適用する。条件: step 3 で遅いテストを特定できたとき。上位から、setup の重複 (fixture の生成回数・scope)、実時間待ち (sleep・実時刻依存 — `principle-test-double-boundary` の注入で置換)、不要な I/O を直す。1 変更ごとに step 7 の実測確定 (green と短縮) を通してから次の変更へ進む — 複数の変更を混ぜると、どれが効いたか・どれが壊したかを実測で切り分けられない。

6. 並列化を導入・調整する。条件: runner に並列化手段があるとき。先にテスト間の共有状態 (共有ファイル・共有 DB・共有 env — `principle-isolate-shared-writes`) を確かめ、共有の残るテストは並列化の対象から外す。導入済みの repo では worker 数・分配方式の調整だけを見る。

7. 変更を実測で確定する。本 step は step 5・6 の各変更に繰り返し適用し、最後の変更の確定をもって完了とする。1 変更ごとに、基準コマンドで green と時間短縮を実測する。並列化に触れた変更は直列と並列の両方で green を確認する (直列でだけ通るテストは並列化が壊した状態共有の症状)。どちらかが確認できない変更は revert する — `principle-verify-the-real-artifact`: 「たぶん速くなった」を作業ツリーに残さない。

8. レポートを書く。基準と結果の対 (コマンド・実測時間) を逐語で記録し、適用した変更と revert した変更 (revert の理由付き) を列挙する。適用範囲の外に置いたもの — selective testing、CI 基盤側の最適化 (キャッシュ・シャーディング) — は提案として列挙し、step 4 で「意図あり」とした設定は読み取った意図付きの判断材料として列挙する (変更提案ではない)。テスト設計側の問題 (レベル配分・実装詳細への結合・剪定候補・対象の性質に合わない厚さ) を見つけていたら、診断せず「`/swat-skills:playbook-test-optimization` の領分」として節を分けて列挙する。置き場は実行 project の doc 規約に従い、定めが無ければ gitignore 済みの作業ディレクトリへ書き、それも無ければレポート全文を応答で返す。

9. PR 到達前にレビュー工程を通す。出力は PR を出した後にコメントで投稿する。条件: 変更が作業ツリーに残っているとき。全変更を revert して差分が出ないなら通さない。
   - `swat-skills:review-stage` を Skill tool で invoke する前に `${CLAUDE_SKILL_DIR}/../playbook-implementation/references/review-to-pr.md` を Read し、その手順を通す。PR 説明文は同書の「新規 PR」の項に従う
