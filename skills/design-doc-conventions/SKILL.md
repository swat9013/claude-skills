---
name: design-doc-conventions
user-invocable: false
description: 設計ドキュメント (設計 doc) の種類によらない様式 (判断基準・設計規則の表・番号・見直し条件・用語集・根拠と記録の置き場)、書いた経緯を知らない読み手に読ませる検証の手順、図の描画と検査の script を持つ。Use when「設計 doc の決定・規則・番号・見直し条件・根拠の書き方を引く」「設計 doc の `.puml` を描画する」「状態遷移図の網羅を検査する」「設計 doc の番号と見直し条件の有無を検査する」「設計 doc の変えた行の範囲を求める」.
---

# design-doc-conventions

設計 doc の種類によらず使う様式・検証の手順・script を持つ。設計 doc の種類別の様式・設計の手順・図の検査の違反の直し方は持たず、呼び出し元のフローに委ねる。

| 文書 | いつ Read するか |
|---|---|
| [common-form.md](references/common-form.md) | 設計 doc に決定・規則・番号・見直し条件・根拠・用語・記録を書くか直すとき |
| [reader-check.md](references/reader-check.md) | 設計 doc を書き始める前 (手順 1 の版の控え) と、書き終えたか直し終えたとき |

| script | 何をするか | 起動 |
|---|---|---|
| [check-form.py](scripts/check-form.py) | 設計 doc の決まった位置に、規則の番号と見直し条件があるかを判定する | `uv run ${CLAUDE_SKILL_DIR}/scripts/check-form.py <設計 doc の置き場>` |
| [changed-lines.py](scripts/changed-lines.py) | 書き始める前の版を控え、今の版と比べて変えた行の範囲を出す | 書き始める前に `uv run ${CLAUDE_SKILL_DIR}/scripts/changed-lines.py base`、書き終えた後に `uv run ${CLAUDE_SKILL_DIR}/scripts/changed-lines.py ranges --base <base の出力> <file>...` |
| [check-statechart.py](scripts/check-statechart.py) | 状態遷移図の状態×イベントの組合せを網羅検査する | `uv run ${CLAUDE_SKILL_DIR}/scripts/check-statechart.py <図の .puml>` |
| [render-puml.py](scripts/render-puml.py) | `.puml` を検査し、同じ名前の `.svg` へ描画する (`plantuml` が PATH に要る) | `uv run ${CLAUDE_SKILL_DIR}/scripts/render-puml.py <file.puml か dir>` |

検査する項目・対応する記法・exit code の正本は、各 script の冒頭の docstring。`--help` は引数だけを確かめるのに使う。`--help` に docstring が出ない script があるので、項目と exit code は script の冒頭を Read して引く。

この file を Read で開いたときは、本文に残る `${CLAUDE_SKILL_DIR}` を、この file のディレクトリの絶対 path と読み替える。
