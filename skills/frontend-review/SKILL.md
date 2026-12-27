---
name: frontend-review
user-invocable: true
argument-hint: "[target-html] [target-css]"
description: >-
  実装済みの HTML/CSS を デザインシステムの規範 (Refactoring UI tactics / WCAG AA /
  Rams・Nielsen heuristics) に照らして検査する。静的検査 script + 51 項目のチェックリストで
  Red Flag と Green Light を出す。設計ドキュメントの作成と browser 表示検証は対象外。
  Use when「この画面をレビューして」「HTML デザインをレビューして」「実装が規範に沿うか見て」.
---

# frontend-review

実装済みのフロントエンド成果物 1 つを、静的検査 script と 51 項目のチェックリストにかけて洗練度を判定する。**設計判断はしない** — 何の画面があり component が何を持つかは `ui-design` skill が決め、本 skill はその実装が規範に沿うかだけを見る。

## 実装中に使う (レビュー前)

実装役は [references/tactics.md](references/tactics.md) の各 tactic を self-check する。実装のテーマで満たしていると確かめた `[T]` だけは省く。実装が終わってから本 skill の「レビューする」へ進む。

[設計への適合](../principle-index/references/leaves/principle-design-conformance.md) の「設計 doc の置き場の引き方」を Read し、同節の引き方で実装する画面に適用される設計 doc を読む。呼び出し元から UI の仕様の一覧を受け取ったら、その path を引き、実装前に semantic token をテーマに反映し、各 state を満たす。一覧がなければ、実装のテーマと component の型・テストから semantic token と各 state を確認し、不足分を未確認と明記する。

## レビューする

### 処理順

1. 静的検査を走らせる → JSON on stdout:

   ```bash
   uv run ${CLAUDE_SKILL_DIR}/scripts/review-static.py <target-html> [<target-css>]
   ```

   CSS を省くと HTML の link から集める。exit 2 (入力が読めない) なら stderr の path を確かめ、CSS を引数で明示して再実行する

2. [references/checklist.md](references/checklist.md) を Read する
3. 51 項目のうち Claude 主観 37 項目を Y/N 判定する
4. script 出力 + 主観判定を統合して `/tmp/frontend-review/design-review-<timestamp>.md` に書き出す (対象 repo には何も残さない)
5. stdout に Red Flag 件数と優先修正 3 件までのサマリを出す

### 判定閾値

- Red Flag = 0 & Green Light ≥ 40/51 → 「洗練済み」
- Red Flag > 0 → 「未達」(Red Flag が最優先修正)
- Green Light < 40 → 「洗練不足」(Rams / Nielsen の主観項目を見直す)

### stdout サマリ形式

```
[frontend-review]
Red Flag: <N> 件
  R1. <file>:<line> - <rule 概要>
  R2. ...
Green Light: <M>/51 (<pct>%)
洗練度判定: <verdict>
詳細: <出力先の絶対 path>
```

## 何をしない skill か

- **設計しない**: 情報の構造・画面・遷移・component・トークンの決定は `ui-design` skill の対象。本 skill は実装物だけを見る
- **描画を検証しない**: HTML/CSS の syntax verify や browser 表示検証は呼び出し元のフローに委ねる (本 skill が見るのは source の静的検査と rubric 判定だけ)
- **修正しない**: 指摘までが終点。直すかどうかと直し方は呼び出し元が決める
