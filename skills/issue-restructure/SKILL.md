---
name: issue-restructure
description: open issue を根本課題ごとのクラスタに束ねて課題型の issue へまとめ直す案を、人間の承認を通して tracker へ反映し、続けて backlog-triage の手順へ進む対話。
disable-model-invocation: true
---

# issue-restructure

open issue を原因で束ね直し、人の承認を得て tracker に反映し、triage へ渡す。閉じることになる issue や、原因の重なる issue に、triage の判断を費やさないため。束ね方は人が、実装に回せるかは triage が決める。

## 完了条件

- open issue を全件読み、どれも「束ねる・書き直す・閉じる・そのまま」のどれかに決まっている。
- 承認された操作がすべて反映され、結果を報告し、同じ session で `backlog-triage` の手順へ続けている。
- 取得に失敗したら、欠けたまま案を作らずに止まる。反映に失敗か停止があれば、triage へ進まず、残った作業を人に渡して終える。

## 判断基準

- **根本課題で束ねる。** 2 件以上を説明し、解決すればメンバーがすべて不要になる原因のうち、最も浅いものを採る。まとめたらメンバーは閉じる。変更する file や component が同じだけの issue は束ねない。1 件にすると、どの課題が解けたかを見分けられなくなる。
- **上流の課題は別の issue にする。** 構造か前提にあり、同じ種類の issue を 2 件以上生んだ原因を指す。解決しても今の issue は残るので、メンバーは閉じずにリンクする。close 済みの issue と軽微な不適合も件数に数える。
- **原因は仮説として扱う。** 既定 branch のコードと規範で裏を取り、独立した `refuter` の反証に耐えたものだけを人に見せる。反証を得られなかった案は、理由を伝えて見送る。
- **解き方より問題を書く。** 問題か受け入れ条件が欠けた issue は書き直す。観測した事実と制約は引き継ぎ、元の解き方は候補として残す。
- **既にある issue を活かす。** 根本課題の議論が進んでいる issue があれば、新しく作らずに書き直す。1 つの CL に収まらない問題は子 issue に分ける。子がすべて閉じた `tracking-issue` の親は、閉じる案にする。
- **2 回のやりとりで決まらなければ区切る。** 根本課題は決まった範囲で `needs-grilling` の issue にまとめて深掘りへ渡し、上流の課題は取り下げる。

## 制限

- 変更する文面と操作 (label・依存・CL の差し戻しを含む) は、束ねる単位ごとに 1 問ですべて示す。反映するのは承認された版だけ。返信で文面が直されたら、直した所と影響を受ける操作だけを見せ、改めて承認を受ける。
- 反映は共通の script `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/apply-plan.py` で行う。script が止めた操作を、別の方法で実行しない。
- 作る issue は `needs-triage` か `needs-grilling` にし、`ready-for-agent` を付けない。その判断は triage がする。

## 参照

path は `${CLAUDE_SKILL_DIR}/../` から。

- issue と CL を集める・本文を書く・反映するとき、label が無いとき: `issue-tracker-operations/SKILL.md`
- 原因をどこまで深く採るか迷うとき: `principle-index/references/leaves/principle-root-cause-and-hierarchy-of-controls.md`
- 反証の担当を決めて頼むとき: `agent-routing/SKILL.md` と `${CLAUDE_SKILL_DIR}/references/refutation.md`
- 人への問いを書くとき: `worklist/references/body-writing.md`
- triage へ続けるとき: `${CLAUDE_SKILL_DIR}/../backlog-triage/SKILL.md`
