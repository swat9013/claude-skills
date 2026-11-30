---
name: principle-sensor-convergence
description: 事後に検査する sensor (テスト・lint・レビュー・LLM による評価) を新しく置くとき、sensor を当てる対象を広げるとき、sensor が返した指摘を直すかを決めるときに適用する。合否に使う sensor は直せば指摘が 0 件に届く (収束する) 形で書き、欠陥を探す sensor の指摘は助言にとどめる。
---

# 合否に使う sensor は収束させ、探す sensor は助言にとどめる (convergence)

- **収束は、sensor の指摘を直して同じ対象にもう一度かけると、基準に反する指摘が 0 件になること** (直さなくてよい印を付けた改善提案は数えない)。合否に使う sensor (指摘を直すまで先へ進めない検査) には収束を求める — 収束しない検査は、直しても次の回に別の指摘を返し、何回かけても通過の条件に届かない。通過できない線は合否の線として働かない
- **Computational な sensor (同じ入力に同じ結果を返す決定的な検査) は、そのままで収束する**。Inferential な sensor (LLM の意味判断) は、同じ入力にも回ごとに違う指摘を返しうるので、次の書き方で収束させる:
  - 基準を閉じる: 返してよい指摘は、書かれた基準に反する箇所だけにする
  - 基準ごとに、何を満たせば指摘しないか (合格の条件) を基準の文に含める — 合格の条件の無い基準は、直した後にも「もっと良くできる」を返し続ける
  - 既定の対象は、変更した箇所にする — 既存の全体へ当てると、変更と関係の無い既存の箇所の指摘が毎回混ざり、変更を直しても 0 件に届かない
  - 既存の全体へ当てるのは、同じ対象へ独立にかけた複数回の指摘が重なることを測ってからにする。重なりの閾値と回数は、sensor を使う project が決める
  - 重ならない基準の行き先は、判定の形で選ぶ。機械で判定できる形 (構文・名前・数値) なら、Computational な検査へ移すかを `principle-when-to-automate` で決める。意味判断が要り、合格の条件を文に足せるなら、重なるまで文面を直す。どちらでもなければ合否から外し、探す sensor の側へ回す
- **探す sensor (欠陥を見つけるための検査) には収束を求めない**。回ごとに違う箇所を見ることが見つける力になるので、収束を求めるとその力を捨てることになる。指摘は助言として扱い、合否に使わない。探す sensor は回すたびに新しい指摘を返しうるので、終わりは指摘の件数ではなく、かける回数の上限で決める。上限まで回しても指摘が残るなら、続けるかを人に返す
- **どちらの sensor にも、「基準に反する指摘」と「任意の改善提案」を分けて返させる**。改善提案には、直さなくてよい印 (コードレビューの `Nit:` に当たるもの) を付けさせる — 分けないと、直さなくてよい提案まで合否の指摘として直され、直した箇所がまた次の提案を呼ぶ
- **収束は合否に使うための必要な条件で、正しさの証拠ではない**。同じ見落としを毎回繰り返す sensor も 0 件に収束する。見落としを確かめる仕組み (既知の欠陥を混ぜて、検出できるかを見る) は本原則の範囲に入れない

`principle-quarantine-flaky` は、同じ入力で結果が変わるテストを見つけたときの扱いを決める。本原則は、Inferential を含む sensor 一般について、合否に使うかと、合否に使う sensor を収束させる書き方を決める。

出典: Martin Fowler「Harness engineering」(<https://martinfowler.com/articles/harness-engineering.html>) の guides / sensors と computational / inferential の枠組み、SonarQube「Clean as You Code」(<https://docs.sonarsource.com/sonarqube-server/latest/user-guide/clean-as-you-code>) の新しいコードだけに条件を当てる quality gate、Google Engineering Practices「The Standard of Code Review」(<https://google.github.io/eng-practices/review/reviewer/standard.html>, Google LLC, CC-BY 3.0 — <https://creativecommons.org/licenses/by/3.0/>) の `Nit:` の印、Klishevich ほか「Measuring Determinism in Large Language Models for Software Code Review」(<https://arxiv.org/abs/2502.20747>) の temperature を最小にしても LLM のレビューが回ごとに変わるという観測、Hamel Husain の evals FAQ (<https://hamel.dev/blog/posts/evals-faq/why-do-you-recommend-binary-passfail-evaluations-instead-of-1-5-ratings-likert-scales.html>) の二値の合否を翻案。
