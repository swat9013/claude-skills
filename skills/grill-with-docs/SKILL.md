---
name: grill-with-docs
user-invocable: true
description: 計画・設計を共有理解に至るまで問い詰め、決まった用語を用語集に、戻しにくい決定を ADR に、同じ種類の判断で再び使える決定を規範に、設計を変える決定を設計 doc に、issue の深掘りで決めた本文を issue に書き残す。用語は既知の語を優先して選ぶ。Use when「設計を詰めて決定を文書に残す」「深掘り待ち (`needs-grilling`) の issue を深掘りする」.
---

# grill-with-docs

leaf が答えを決める枝も含め、すべての設計判断を推奨とともに人に問い、回答を待つ。全枝の決定と事実がそろい、人が共有理解を確認したら対話を終える。

開始時と会話の圧縮後に `${CLAUDE_SKILL_DIR}/references/dialogue.md` を Read し、設計との照合から決定の記録・報告まで進める。規範の方針と書き先は設問で決め、決まり次第書く。issue の本文と label は深掘りの終わりに反映する。
