---
name: retro
description: 作業の経験から失敗と再利用できる成功を拾い、原因を分析・反証して、再発防止と持続的な学びを人が承認した方針の範囲で反映し、効果を次の機会で確かめる振り返り。人が起動する (daily・weekly は人が設定した定期実行から起動する)。
disable-model-invocation: true
argument-hint: "[<作業の参照 | session id | 対象> | daily | weekly]"
---

# retro

実行中の repo の harness (指示文・検査・設定・道具) を、作業の経験から直す。人が決めるのは目的・価値観と、根本課題ごとの改善方針と期待する効果で、方針の範囲の手段・検証・再改善は本 skill が進める。

- 引数が作業の参照 (branch・issue・session id) か対象なら、それを即時診断する。省略したら今の session を診断する。人が名指した 1 件を診断するので、daily の「独立した作業 2 件」の条件は当てない
- `daily` は日次の集計、`weekly` は週次のまとめ。どちらも人が設定した定期実行が `claude -p "/swat-skills:retro daily"` の形で起動する

## 守ること

- 原則 leaf は `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/<名前>.md` にある。手順が名前で指す leaf は、その手順で Read して従う
- 書き換えてよいのは、人が承認した改善方針の範囲だけ。方針は `${CLAUDE_SKILL_DIR}/scripts/retro-store.py policy list` で引く (有効な方針だけが返る)。範囲に入るか迷うときは範囲の外にする。範囲の外の改善は方針判断として人に示す。人の答えは `policy add --target 目的|価値観|根本課題` で新しい方針に記録する。範囲・方向・効果の見直しは `policy revise`、取り下げは `policy retire` で記録する
- 方針の範囲でも、設計の決定を足す・変える変更、skill の分割、gate・hook・script を書く Computational 化、設計 doc の書き換えは反映しない。具体案と検証方法を示すか、起票で終える (daily は示さず weekly に回す)
- 変更先が実行中の repo の外なら、具体案と検証方法を示すだけにする
- 変更の届け方は実行中の repo の運用に従う。指示文は `swat-skills:write-for-harness` に書かせる。その前後は `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` の「委譲後の変更 path の照合」に従う。書いてよい path は、3 で選んだ変更先の file とその skill の `references/` に限る。外が変わっていたら、反映を止めて採用を記録せず、対象外の path の一覧を会話 (daily では `swat-skills:worklist`) に残す。merge は repo が宣言した auto-merge の条件に任せ、条件を緩めない
- store (`retro-store.py` が repo の git common dir の下に持つ) には集計だけを書き、発話の原文と仮説を書かない
- 採用した改善は、新しい機会が来るたびに効果を確かめる。再発なら原因を診断し直して手段を変える (人に問わない)。同じ機会の中で何度も試し直さない。人に返すのは、方針の変更が要るときだけ。再診断が原因を方針の側と判断したとき、または手段が方針の範囲で反映できないときは、`retro-store.py mark-policy-change --id <採用 id>` で記録し、再改善せずに weekly へ回す
- 費用に見合わない案は示さない。必要な品質・安全性を満たす案の中で費用対効果が同程度なら、人の介入を減らす案、品質を上げる案、時間・費用を減らす案の順に選ぶ

## 即時診断

1. **経験を集める**: 名指しされた作業 (省略時は今の session) の transcript を `swat-skills:transcript-query` の `human-words` (人の言葉) と `session-reads` (読んだ file) で引く。git log と、CL があればその説明文も読む。引けないときは、そのことを示して読めた分で進める
2. **分析する**: 失敗と、次も使える成功を拾う。失敗は原因を出来事・パターン・構造・前提の層で分析する (原則 leaf `principle-root-cause-and-hierarchy-of-controls`)。原因の主張は 1 件ずつ `swat-skills:refuter` に反証させ、残った主張だけを先へ進める
3. **correct (再発を防ぐ)**: 直し方を、構造で防ぐ、機械の検査、判断を要する文の順に選ぶ (原則 leaf `principle-root-cause-and-hierarchy-of-controls`・`principle-when-to-automate`)。下の段を選ぶときは、上の段を退けた理由を添える。既存の検査や指示がその場面に届いているかと、過去の失敗例に当てて防げたかで、選んだ直し方を確かめる。探す観点は `${CLAUDE_SKILL_DIR}/references/viewpoints.md`
4. **reflect (学びを置く)**: 成功も含め、次の行動を変える持続的な学びを置く。置く前に、同じ内容が既にあるか、あっても読み手に届いていないかを確かめ、既にあって届いているなら足さない
5. **反映する**: 方針の範囲なら、変更先の運用に従って反映する。範囲の外は方針判断として人に示す (原則 leaf `principle-ai-delegation-boundary`)。対話で起動されたときは、改善候補を重大度順に並べて会話で示す。daily は示さず、weekly に回す
6. **記録する**: 採用した改善ごとに、再発を見る現象キーと、効果を見られる機会の現象キーを決める。決める前に `retro-store.py adoptions list` を読み、同じ現象には既存のキーを使う。`retro-store.py adopt` に `--id`・`--policy` (方針 id)・`--failure-key`・`--opportunity-key` を渡して記録する

## daily

1. cwd の repo の前日 1 日の session だけを読む (1 つの session は 1 つの日にしか入れない)。`swat-skills:transcript-query` の `scan-prompts` を問う。`--since` と `--until` には、前日の 0 時から 24 時までを時差つきの ISO 8601 で渡す (例 `2026-12-16T00:00:00+09:00` と `2026-12-16T23:59:59+09:00`)。日付だけだと UTC の 0 時と読まれ、窓が空になる。行の repo が cwd の repo の識別子と完全に一致する session だけを残す。観測の範囲は `scan-prompts` が拾う、人の手入力がある session で、手入力の無い session は観測しない。transcript は約 7 日で消えるので、消える前に session を読む。観測が劣化したとき (問いが答えを返さない・transcript が読めない) は、record も evaluate もせず、理由を返して終える
2. 解釈の前に `retro-store.py adoptions list` で採用済みの現象キーと機会キーを読み、同じ現象には同じキーを使う。失敗・再利用できる成功・機会 (採用した改善の効果を見られる場面) を、同じ現象を束ねる短い現象キー (例 `test-skipped-before-commit`) で解釈する
3. 解釈を JSON の配列にして file に書く。要素は `{"key": 現象キー, "kind": "failure" か "success" か "opportunity", "work": branch か issue, "session": session id}`。同じ作業の再試行は `work` を揃えて 1 件にする。`retro-store.py record --date <前日> --input <file>` に渡す (`--date` は session を観測した日)。前日に 0 件で、観測が劣化していないと確かめたときだけ、空の配列を `--none-observed` を付けて渡す
4. `retro-store.py recurring` で、独立した作業 2 件以上に出た現象を失敗と成功の両方について引く。深掘りして、方針の範囲の改善だけ即時診断の 2 から 6 で反映する。範囲の外の件は人に問わず、weekly に回す
5. `retro-store.py evaluate` で採用した改善を判定する。`next` が `再改善` のものは、原因の診断からやり直して手段を変え、同じ `--id` で `adopt` し直す。`next` は新しい再発につき 1 回だけ返る
6. 重大な被害 (データの損失・漏洩・本番の障害・費用の急増) が広がっている現象は、weekly を待たず `swat-skills:worklist` で知らせる。prompt 数の増減では判定しない

## weekly

`retro-store.py weekly` の結果と、週の transcript の深掘りから、方針判断が要る件を拾う。範囲の外の改善・方針の見直し・`policy_decisions` に出た採用 (再診断が原因を方針の側と判断した件) が当たる。日次は方針判断を人に問わないので、方針の問いは週次だけが持つ。件数の上限を置かず、番号つきの設問にまとめて `swat-skills:worklist` の問いとして示し、設問ごとに推奨を添える。採用した改善の判定 (効いた・再発・未判定) を添える。判断が要る件が無い週は何も示さない。
