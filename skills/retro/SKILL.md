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
- 書き換えてよいのは、人が承認した改善方針の範囲だけ。方針は `${CLAUDE_SKILL_DIR}/scripts/retro-store.py policy list` で引く (有効な方針だけが返る)。方針の記述を変更先と変更の種類に照らす。別件に承認を持ち越さない。迷うものも範囲外とし、範囲外の案は検証方法とともに人に示す。daily の新たな方針判断は weekly に回す。人の答えは `policy add --target 目的|価値観|根本課題` で新しい方針に記録する。範囲・方向・効果の見直しは `policy revise`、取り下げは `policy retire` で記録する
- 方針内でも次は書かない。設計の決定の追加・変更、skill の分割、Computational 化 (gate・hook・script を書く変更)、設計 doc の書き換え、実行中の repo の外の変更。終わらせ方は `viewpoints.md` の「反映の分岐」に従う
- 無人の commit も含め、変更の届け方は実行中の repo の運用に従う。merge は repo が宣言した auto-merge の条件に任せ、条件を緩めない
- 候補の状態はその実行で閉じる。次は観測から診断し直せる。repo 内の store に残すのは観測集計・承認済みの方針・採用した改善の観測条件と集計結果に限る。原文と仮説は保持しない。反映しなかった候補は store に残さない。観測と集計は script に任せ、agent は同じ現象を束ねる解釈だけを行う
- 観測が答えを返さず止まったら、止まった操作・理由・案内を逐語で返す。欠けた観測は 0 件の根拠にできない
- 採用した改善は、新しい機会が来るたびに効果を確かめる。再発なら新しい機会ごとに 1 回だけ再診断し、人に問わず手段を変える。再改善の回数で打ち切らない。人に返すのは、方針の変更が要るときだけ。再診断が原因を方針の側と判断したとき、または手段が方針の範囲で反映できないときは、`retro-store.py mark-policy-change --id <採用 id>` で記録し、再改善せずに weekly へ回す
- 費用に見合わない案は示さない。必要な品質・安全性を満たす案の中で費用対効果が同程度なら、人の介入を減らす案、品質を上げる案、時間・費用を減らす案の順に選ぶ

## 即時診断

1. **経験を集める**: 作業の transcript を `swat-skills:transcript-query` で引く。`human-words` (人の言葉) と `session-reads` (読んだ file) を使う。git log と、CL があればその説明文も読む。`${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「経験の観測」で材料を揃え、確認できない範囲と理由を報告に添える
2. **分析する**: 観測結果に `${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「前提の診断」を当てる。失敗は原因を出来事・パターン・構造・前提の層で分析する (原則 leaf `principle-root-cause-and-hierarchy-of-controls`)。`viewpoints.md` の「根本課題」で原因を分ける。原因ごとに、主張（観点と出典を含む）・裏づけの一次資料（path か引用）・具体物に数える実物の種類を `swat-skills:refuter` に渡し、1 回反証させる。診断の経緯と他の原因は渡さない。崩れた原因は理由とともに報告し、残った主張だけを先へ進める
3. **correct (再発を防ぐ)**: 直し方を、構造で防ぐ、機械の検査、判断を要する文の順に選ぶ (原則 leaf `principle-root-cause-and-hierarchy-of-controls`・`principle-when-to-automate`)。下の段を選ぶときは、上の段を退けた理由を添える。既存の検査や指示がその場面に届いているかと、過去の失敗例に当てて防げたかで、選んだ直し方を確かめる。探す観点は `${CLAUDE_SKILL_DIR}/references/viewpoints.md`
4. **reflect (学びを置く)**: `${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「reflect の確かめ」を読む。成功と人の判断から、次の行動を変える学びを選ぶ
5. **反映する**: 3 の再発防止策と 4 の学びを人に示す前に、[反映の分岐](references/viewpoints.md#反映の分岐) を読み、編集できるかから順に確かめる。判断軸の方針と書き先は人の決定を使い、未決の点を方針判断に回す。未決の前提に依存する改善は 2 の診断に従って保留する。対話で起動されたときは、改善候補を重大度順に会話で示す。
   - 分岐の表に当たる改善は反映しない。具体案と検証方法を示すか、起票で終える。分割の依頼文や daily での扱いは表に従う。
   - 反映できる範囲内の改善はこの実行で反映する。指示文は先に `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` を読む。この契約に従い控えを取り、`swat-skills:write-for-harness` に趣旨の承認として渡す。索引行が指す文書には同じ turn で component を `claude-md` と宣言する。観測元が消えても読めるよう、原意を広げず根拠の記録や固有名詞を転記しないよう伝える。一般化できないものは反映しない。
   - 委譲後の変更 path の照合と報告もこの契約に従う。書いてよい path は反映すると決めた変更先の file とその skill の `references/` に限る。外が変わっていたら、反映を止めて採用を記録せず、対象外の path の一覧を会話 (daily では `swat-skills:worklist`) に残す。
   - 照合の不一致以外で止まった候補は未反映として残りへ進む。起票失敗も含め、止まった操作と返答の逐語、途中まで書いた file を返し、反映・起票・提案の成果には数えない。反映後は全差分と戻す手順を示す。
6. **記録する**: 採用ごとに失敗キーと機会キーを決める。決める前に `retro-store.py adoptions list` を読み、判断軸のキーは [評価の手順](references/evaluation.md) に従って選ぶ。ほかは同じ現象に既存のキーを使う。記録には `retro-store.py adopt` を使う。
   `--id`・`--policy` (方針 id)・`--failure-key`・`--opportunity-key` を渡す。判断軸を初めて採用する場合は `--judgment-axis` も渡す。同じ ID の再採用では種類を引き継ぐ

## 週次の問いへの答え

daily と weekly は、ほかの手順より先に、`swat-skills:worklist` の「次の実行で答えを読む」の手順で、名前が `retro weekly` の thread を読む。

- 方針を採る答えは、対応する方針と照らして `policy add`・`policy revise`・`policy retire` で記録する。`policy add` の `--id` は、答えた問いの `<message id>/<key>` にする。`方針 <id> は既にある` と返れば、前の実行が記録済みなので次へ進む
- 記録した方針の範囲の改善は、「守ること」に従って即時診断の 2 から 6 で 1 回だけ反映する。判断軸の適用条件・選び方と書き先は、承認された内容を方針に含める
- 却下と保留は、方針を記録せずに thread で処理済みとする。保留した件は報告の未決の件数と一覧に含める
- 答えがどの判断かを決められない問いは、daily でも 1 回だけ問い直す。問い直しの答えでも決まらなければ未決とし、件数と一覧を報告に残す

## daily

1. cwd の repo の前日 1 日の session だけを読む (1 つの session は 1 つの日にしか入れない)。`swat-skills:transcript-query` の `scan-prompts` を問う。`--since` と `--until` には、前日の 0 時から 24 時までを時差つきの ISO 8601 で渡す (例 `2026-12-16T00:00:00+09:00` と `2026-12-16T23:59:59+09:00`)。日付だけだと UTC の 0 時と読まれ、窓が空になる。行の repo が cwd の repo の識別子と完全に一致する session だけを残す。観測の範囲は `scan-prompts` が拾う、人の手入力がある session で、手入力の無い session は観測しない。transcript は約 7 日で消えるので、消える前に session を読む。問いが答えを返さないか transcript が読めないときは、2 の観測が劣化した場合と同じ手順で終える
2. `${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「経験の観測」を 1 で選んだ作業に当てる。日次の観測に必要で、対象作業から辿れると分かった記録を取得できなければ、観測の劣化として扱う。劣化までに確認できた重大な被害の拡大を 6 に従って通知し、理由を返して終える。record と evaluate は行わない。観測に不要な補足が欠けた場合は、確認できた事実で進める。判断軸の機会を観測でき、結果だけを裏づけられない場合は、未判定として扱う。
   解釈の前に `retro-store.py adoptions list` で採用済みの現象キーと機会キー、判断軸かどうかを読む。判断軸のキーは次の行の規則に従う。ほかは同じ現象に同じキーを使う。失敗・再利用できる成功・機会 (採用した改善の効果を見られる場面) を、同じ現象を束ねる短い現象キー (例 `test-skipped-before-commit`) で解釈する。
   判断軸の機会は `${CLAUDE_SKILL_DIR}/references/evaluation.md` に従って符号化する
3. 解釈を JSON 配列で file に書く。要素には `key` (現象キー) と `kind` (`failure`・`success`・`opportunity` のいずれか) を入れる。`work` は branch か issue、`session` は session id を使う。同じ作業の再試行は `work` を揃えて 1 件にする。`retro-store.py record --date <前日> --input <file>` に渡す。`--date` は session を観測した日。観測が劣化せず、前日に 0 件と確認できた日は、空の配列を `--none-observed` を付けて渡す
4. `retro-store.py recurring` で、独立した作業 2 件以上に出た現象を失敗と成功の両方について引く。深掘りして、方針の範囲の改善だけ即時診断の 2 から 6 で反映する。範囲の外の件は人に問わず、weekly に回す
5. `retro-store.py evaluate` で採用した改善を判定する。`next` が `再改善` のものは、即時診断の 2 からやり直す。
   判断軸は `next_work_ids` の作業を 1 件ずつ再診断し、終えるたびに `retro-store.py diagnosed --id <採用 id> --work <作業 id>` で完了を記録する。採用 ID ごとの再診断を終えてから、方針の変更が要る場合は「守ること」に従って週次に回し、手段を変えて反映した場合は同じ `--id` で 1 回だけ `adopt` し直す
6. 重大な被害 (データの損失・漏洩・本番の障害・費用の急増) が広がっている現象は、weekly を待たず `swat-skills:worklist` で知らせる。Inbox に送れなかったら、その件数と理由を報告に残す。prompt 数の増減では判定しない

## weekly

週の作業の transcript と作業記録を読む。
`${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「経験の観測」で揃えた材料と、`retro-store.py weekly` の結果を使う。
`${CLAUDE_SKILL_DIR}/references/viewpoints.md` の「前提の診断」「根本課題」「reflect の確かめ」を当て、方針判断か提案が要る件を拾う。
材料が欠けたら範囲と理由を示し、確認できた分で進める。
方針の外の改善・方針の見直し・`policy_decisions` に出た採用と、人がまだ採っていない設計の決定・設計 doc の変更を方針判断の対象にする。
方針の範囲内でも、分割と repo 外の変更は週の経験から拾い直し、[反映の分岐](references/viewpoints.md#反映の分岐) に従って提案する。
方針判断が要る件が無ければ、提案と材料の欠けを示したところで終える。どちらも無ければ何も示さない。
判断が要る件を、対象の方針と推奨を添えた番号つきの設問にし、件数の上限なしで 1 回にまとめて `swat-skills:worklist` で問う。thread の名前は `retro weekly` にする。同じ判断を問う設問がその thread で答え待ちなら、重ねて出さない。
採用した改善の判定 (効いた・再発・未判定) と再改善の回数を添える。
答えは別の実行が読むので、設問だけで方針を記録できるように、対象 (`目的`・`価値観`・`根本課題`)・方向・期待する効果・範囲・検証方法と、見直しか取り下げなら方針の id を設問の中に書く。
問うたら、答えを待たずに、未決の件数と一覧と、Inbox に送れなかった件数と理由を報告に残して終える。同じ session に答えが届いたら、「週次の問いへの答え」の手順で扱う。
