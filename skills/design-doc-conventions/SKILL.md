---
name: design-doc-conventions
user-invocable: false
description: 設計意図を 1 枚で書く様式と予測の手順、設計を検査する script を持つ。Use when「設計 doc の雛形や字数の上限を引く」「予測の手順を引く」「決定記録を書く」「この plugin の状態遷移を引く」「状態遷移図を検査する」「PlantUML を描画する」.
---

# design-doc-conventions

設計の問いと細部の仕様を渡す先は、呼び出し元の設計手順で決める。

| 文書 | いつ Read するか |
|---|---|
| [common-form.md](references/common-form.md) | 新規・更新の前に様式、直す先、決定の残し方を引くとき |
| [状態の定義](references/statecharts/) | この plugin の状態遷移を調べるとき。`swat-skills.puml` は issue、`goal.puml` は goal を扱う。`review.puml` はレビューの巡と指摘、`steering.puml` は改善候補、`supply-chain.puml` は skill の役割を扱う。各図に遷移と未定義の理由がある |
| [reader-check.md](references/reader-check.md) | 1 枚を書いた後、直した後、検証だけのとき |

`check-form.py` は初回に `uv` が network 経由で `markdown-it-py` と `mdurl`（計約 100 KB）を取得する。`uv` が無いか取得に失敗したら理由を返して止まる。

| script | 何をするか | 起動 |
|---|---|---|
| [check-form.py](scripts/check-form.py) | 必須の節と本文、文字の図、字数を検査する | `uv run ${CLAUDE_SKILL_DIR}/scripts/check-form.py <1 枚の path>` |
| [check-statechart.py](scripts/check-statechart.py) | 状態遷移図の状態×イベントの組合せを網羅検査する | `uv run ${CLAUDE_SKILL_DIR}/scripts/check-statechart.py <図の .puml>` |
| [render-puml.py](scripts/render-puml.py) | `.puml` を検査し、同じ名前の `.svg` へ描画する (`plantuml` が PATH に要る) | `uv run ${CLAUDE_SKILL_DIR}/scripts/render-puml.py <file.puml か dir>` |

検査する項目・対応する記法・exit code の正本は、各 script の冒頭の docstring。`--help` は引数だけを確かめるのに使う。`--help` に docstring が出ない script があるので、項目と exit code は script の冒頭を Read して引く。

この file を Read で開いたときは、本文に残る `${CLAUDE_SKILL_DIR}` を、この file のディレクトリの絶対 path と読み替える。
