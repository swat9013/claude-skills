---
name: issue-tracker-operations
user-invocable: false
description: issue tracker への操作 (本文の書き換え・状態の label の付け替え・close / reopen・親子の関係の記録・依存先の記録・人が決めた内容の書き写し) の手順と、issue 置き場・CL 置き場の解決順と、issue 本文の要素と、tracker ごとの issue の取得結果の鍵の正本と、起票しないとした欠陥 (軽微な不適合) を CL の説明文に残す形と集め方。Use when「issue 本文を書き換える」「issue 本文の要素を確かめる」「issue の label を付け替える」「issue を close / reopen する」「子 issue を親に結ぶ」「issue の依存先を記録する」「人が答えで決めた内容を issue に書く」「issue 置き場・CL 置き場を決める」「issue の取得結果 (JSON) を tracker の形で読む」「軽微な不適合を集める・上流の課題の issue に挙げる」.
---

# issue-tracker-operations

skill の手順が issue tracker に行う操作の手順と、操作を撃つ先 (置き場) の解決順と、issue 本文の要素と、軽微な不適合を CL の説明文に残す形と集め方。どの skill から操作するときも、操作ごとに下の file を Read して従う。手順は、呼び出し元の判定で決まる値 (裁いた行き先の label と付け替えで外す label・止めたときの宛先) を受ける形で書いてあり、呼び出し元はその値だけを持つ。GitHub・GitLab での再構成は、下表の apply-plan に従い共通 script が CLI を呼ぶ。ほかは実行側が対象 repo の CLI を呼ぶ。GitHub・GitLab で script に渡す取得コマンドと鍵はこの skill が決める。

| file | いつ Read するか |
|---|---|
| [apply-plan](references/apply-plan.md) | 再構成の調査を始めるとき・計画を人に示すとき・反映するとき |
| [placement](references/placement.md) | issue か CL へのコマンドを撃つ前に、置き場を決めるとき・文面に置き場をまたぐ issue の参照を書くか読むとき |
| [body-rewrite](references/body-rewrite.md) | issue の本文を書き換えるとき |
| [body-elements](references/body-elements.md) | issue の本文を書くとき・検査するとき |
| [JSON 取得](references/json-fetch.md) | tracker の出力を file に取得して判定に渡すとき |
| [fetch-result-keys](references/fetch-result-keys.md) | issue の取得結果 (JSON) から番号・本文・コメントなどを読むとき・その取得に要る指定を決めるとき |
| [state-label](references/state-label.md) | issue の状態の label を付け替えるとき |
| [decision-transcription](references/decision-transcription.md) | 人が答えで決めた内容を issue に書くとき (確かめずに書いて知らせるか、書く前に問うかを決める) |
| [close-reopen](references/close-reopen.md) | issue を close / reopen するとき |
| [parent-child](references/parent-child.md) | 子 issue を親 issue に結ぶとき・issue を子に分けたとき |
| [dependency](references/dependency.md) | issue の依存先を記録するとき・記録済みかを確かめるとき・記録を消すとき |
| [filing-criteria-defaults](references/filing-criteria-defaults.md) | 対象 repo の「follow-up issue の起票」節の基準の箇条を、既定の値の見出し語と照らすとき |
| [minor-nonconformity](references/minor-nonconformity.md) | 窓の中の軽微な不適合 (起票しないとした欠陥) を集めるとき・上流の課題の issue の本文で挙げるとき・CL の説明文に残す形の正本を確かめるとき |

gh と glab の issue の取得コマンド・取得結果の検査・共通の鍵への正規化・本文の切り出しは `${CLAUDE_SKILL_DIR}/scripts/issue-fetch.py` (subcommand `command` / `read` / `body`) で行い、表の fetch-result-keys はその鍵の対応の正本として読む。軽微な不適合の集計は `${CLAUDE_SKILL_DIR}/scripts/minor-nonconformity.py` (subcommand `collect`) で行い、取得は表の JSON 取得、出力の読み方は表の minor-nonconformity を参照する。

再構成の計画を除き、issue の起票と、`body-rewrite.md` の待ちのコメントを除く自由文のコメントの手続きは持たない。起票は対象 repo の issue の規範に従う。そのとき起票とコメントについて持つのは、人が決めた内容を書く前に問うかと書いた後の知らせ、節から欠けた基準の箇条の既定の値、軽微な不適合を残す形と集め方だけ。
