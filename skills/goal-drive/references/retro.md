# goal の振り返り

この書を Read した session は、終わった goal (受け入れ済みで merge への追従を終えた goal か、取り下げた goal) の振り返りを行う。goal の記録と、goal を進めた session の人の言葉から、次の goal の進め方と環境の改善の候補を出し、重さの順に人に示し、人が選んだ候補だけを直す。直し方は候補ごとに分ける: すぐ直せるものは 1 つの CL にまとめ、設計を詰める要るものは、深掘りが要る論点を本文に書いた `needs-triage` の issue にする。

合図が渡す記録の path は、goal の記録の database file。対象 repo は、この session の cwd の repo。本書の path から末尾の `references/retro.md` を除いた dir を、本書では skill dir と呼ぶ。

## 守ること

- 記録は読むだけにする。使う subcommand は `<skill dir>/scripts/goal-record.py driver show <記録の path>` だけで、書く subcommand は呼ばない
- 直すのも起票するのも、人が選んだ候補だけにする。選ばれなかった候補は、直さず起票もしない
- 直す先が対象 repo に無い候補は、CL にも issue にもせず、直しの案を人に示すだけにする。原因が plugin の skill 本文にあり、対象 repo がその skill の file を持たない候補が当たる。持つかは、対象 repo で `git ls-files` をその skill の path に当てて確かめる

## 1. 材料を集める

- **goal の記録**: `driver show` の出力を読む。問い (選択肢・推奨・答え・取り消し・問い直しの thread)・人に宛てた依頼と応え・差し戻しの理由 (状態の履歴)・受け入れ条件ごとの証拠の判定の推移 (確かめた時刻の順)・「経過」の行 (失敗の行と、CL が merged か closed と知った時刻を含む) を使う。CL の merge の時刻は tracker から引く
- **goal を進めた session の人の言葉**: Skill tool で `swat-skills:transcript-query` を invoke し、named query `human-words` を問う。条件 `session_id` に、`driver show` の `session_ids` の id を 1 つずつ当て、`--consumer` に `goal-drive` を渡す。人が goal を進める session で言った言葉を、問いの答えと差し戻しの理由に並べて読む。引けないとき (invoke できない・`stopped` が返る・記録の `session_ids` が空) は、transcript を引けなかったことを人に示し、記録だけで進める。一部の id だけ引けなければ、引けなかった id を人に示し、引けた分で進める

## 2. 候補を出す

次の観点で、記録から改善の候補を出す。候補 1 つに、観測した事実 (記録の行か人の言葉)・直す先・直し方の案を添える。

goal 固有の観点:

1. **人が推奨と違う選択肢を選んだ問い・問い直しになった問い**: 既存の規範で決まらなかった判断。次も現れ、その件固有の事実に頼らず、規範がまだ決めていないなら、判断軸 (どんな場面で・どう決めるの 1 本の規則) として対象 repo の規範に書き起こす候補にする。書き起こしの条件と書き込む先は、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-ai-delegation-boundary.md` の「規範を扱う場」が持つ。この session は、その場に当たる
2. **既存の規範から決まるのに人に問うた問い**: 対象 repo の規範 (CLAUDE.md・rules・規約の文書・原則 leaf) の当てはめで答えが決まる問い。人に返す判断 (目的・価値観・構造の方針を変える判断、戻しにくく規範から選べないトレードオフ、人しか持たない入力) には当たらない。問いを上げた手順か、規範が読み手に届く経路を直す候補にする
3. **受け入れの直前に初めて「まだ満たしていない」か「満たす道が無い」と判定された受け入れ条件と、差し戻し・取り下げの理由**: 契約の書き方 (受け入れ条件の確かめ方・合意の前に測る材料) を直す候補にする
4. **人に宛てた依頼**: 人手でしか進まなかった作業。自律で進める経路か、権限・sandbox・認証の設定で人手を無くせるかを候補にする
5. **「経過」に書いた失敗**: `hc`・`herdr-app`・sandbox・tracker の認証・dashboard の起動・既定 branch を進められなかったこと。環境を直す候補にする
6. **CL の人が判断する件・CL エージェントの見送りと返事待ち・merge から知るまでの遅れ**: 人の判断を減らせる件か、見送りと返事待ちの原因か、知るまでの遅れの原因を候補にする

加えて、vendor した retro の観点を当てる。`${CLAUDE_SKILL_DIR}/../retro/SKILL.md` を Read し (`disable-model-invocation` なので Skill tool では invoke しない)、「Steps」の 3 の category を観点にする。その SKILL.md の「現在の session を読む」手順は使わない。

## 3. 候補を示し、人が選ぶ

候補を重さの順に、番号を付けて人に示す。重さは、同じ欠けが次の goal でも起きる見込みと、起きたときに人が割く手間で決める。候補ごとに、観測した事実・直す先・すぐ直せるか設計を詰める要るか・その理由を 1 件ずつ書く。候補が無ければ、無いと示して終える。

人に、直す候補を選んでもらう。選びが読めないときは、読めない箇所を聞き直す。選ばれた候補の外には手を付けない。

## 4. 選ばれた候補を直す

選ばれた候補を、次の 3 つに分ける。

- **直す先が対象 repo に無い候補**: 直しの案を人に示すだけにする。人が、その skill を持つ repo へ持ち込む
- **すぐ直せる候補**: 変更先の file と確かめ方が決まるもの。すべてまとめて 1 つの CL として、Skill tool で `swat-skills:playbook-implementation` を invoke して通す。渡すのは、選ばれた候補の原文と、観測した事実。変更先が指示文 (CLAUDE.md・rules・skill・agent 定義・hook の注入文) の候補は、文面を Skill tool で `swat-skills:write-for-harness` に書かせ、invoke の前に `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` を Read する
- **設計を詰める要る候補**: 変更先か直し方が決まらないもの。起票の形 (重複の探し方・題名) は対象 repo の issue の規範 (起票の節) に従い、label は `needs-triage` にする。起票するかは人の選びだけで決め、規範の起票の基準で落とさない。本文には、観測した事実と、深掘りが要る論点を書く — triage が深掘りへ回すかを決める

終えたら、出した CL の URL・起票した issue の参照・案を示すだけにした候補・直さなかった候補を、人に 1 つの報告で示す。
