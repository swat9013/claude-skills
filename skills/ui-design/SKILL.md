---
name: ui-design
user-invocable: true
argument-hint: "[設計名または設計したい画面群の説明]"
description: UI の設計意図を対話で 1 枚にまとめ、実装に渡す仕様を決める。Use when「画面設計を作る・更新する」「情報の構造と画面遷移を設計する」「component やデザイントークンを決める」「UI の設計から挙動を予測できるか確かめる」.
---

# ui-design

[共通の様式](../design-doc-conventions/references/common-form.md) を Read し、「進め方」に従う。画面の設計には下の問いと仕様の渡し方を使う。

## 対話

既存の設計と実装から事実を集め、人には体験と価値の優先順位、委譲の境界の外の判断を問う。更新では変更が及ぶ問いに絞る。

- 目的 — 誰がどんな用事で来て、何ができたと分かって画面を離れるか。
- Tenets (価値の優先順位) — 速さと誤操作の防止などが食い違ったら、どちらを優先するか。
- Conceptual Model (概念モデル) — 人が名前を呼んで扱う object は何か。互いの関係と主な操作を文字の図と語で表す。
- 構造 — 画面と領域をどう分けるか。何を最初に見せ、どの操作で詳細を開くか。modal・drawer・toast は遷移の宛先なら画面と数える。主な流れと戻り先はどこか。
- Design Rationale (設計根拠) — どの価値のためにその見せ方にしたか。

## 書く・渡す

新様式は共通の雛形を使う。ドメインも同時に変えるなら `${CLAUDE_SKILL_DIR}/../sud-design/SKILL.md` の問いと渡し方も読む。新様式は置き場ごとに 1 枚にまとめる。

細部は共通の様式の一覧で返す。実装の構成から実際の path と記号名を決め、これから作る file は新規と示す。折りたたみは 2 階層までとし、breakpoint ごとの非表示と積み替えを渡す。通常時と中断・復帰時の操作シナリオは画面・操作・遷移先・変化をテストへ渡す。

| 決まり | 渡す先の file と箇所 | 確かめ方 |
|---|---|---|
| 支払い中は再送を止める | `src/PayButton.tsx` の props と state | `tests/PayButton.test.tsx` で連打する |
| 失敗時は確認画面へ戻る | `src/routes.ts` の画面 × 操作の遷移表 | `tests/routes.test.ts` で自動遷移と遷移しない組も照合する |
| 操作の間隔は 8px | `src/tokens.css` の `--action-gap` | 使用箇所の参照と狭い幅での配置を確かめる |

component ごとに出現画面と入力を対応づけ、種別ごとに次の state を渡す。

| component | 必須 state |
|-----------|-----------|
| Button | default / hover / focus-visible / active / disabled / loading |
| Input | default / hover / focus / error / disabled / read-only |
| Link | default / hover / focus-visible / visited |
| Checkbox / Radio | default / hover / focus-visible / checked / indeterminate / disabled |
| Modal | closed / opening / open / closing |
| Alert | info / success / warning / error |

token の値は対象のテーマに合わせる。選定が要るときは [既製品](references/presets.md) と `references/scale-templates/` の CSS を引き、値・用途・実装形式を渡す。

実装済みの HTML/CSS の静的検査とチェックリストは `frontend-review` が受け持つ。
