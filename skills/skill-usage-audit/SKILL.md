---
name: skill-usage-audit
disable-model-invocation: true
argument-hint: "<skill-name> [transcript数]"
description: 指定 skill の実呼出 transcript を一次証拠に、SKILL.md 記述と実挙動の乖離および工程の消費構造 (時間 / token) を監査し、記述起因の欠陥だけを最小差分で改善して最適化候補を報告する監査ループ。
---

# skill-usage-audit

指定 skill の「書かれた仕様」と「実行時の挙動」の乖離を、実呼出 transcript を一次証拠として検証する監査ループ。逸脱の原因を分類し、**skill 記述起因のものだけ**を SKILL.md の改善として反映する。

乖離と並んで**工程の消費構造** (時間 / turn 数 / token / subagent 数) と呼出しごとの skill 本文の注入字数も測り、仕様どおりだが高コストな工程を最適化候補として報告する。

## args

`/skill-usage-audit <skill-name> [n]` — n は監査する transcript 数の上限 (省略時 3)。

## 手順

### 1. 正本の読込と監査基準の抽出

**対象は skill を定義している repo に限る** — 手順 5 で SKILL.md を編集するので、編集権のある repo でなければ監査が完結しない。既定は cwd repo。cwd が対象 skill を持たない場合は、その skill の定義元 repo を user に確認してから進める (install 済み plugin の cache ディレクトリは対象にしない — そこへの編集は上流に還らない)。以降、その repo root を `<repo-root>` と書く。

args に plugin prefix (`swat-skills:` 等) が付いていれば除去し、**配布 skill と repo-local skill の両方**を glob で解決する — 配布 skill は平置きの `skills/<skill-name>/SKILL.md` と category 階層の `skills/*/<skill-name>/SKILL.md` の両方、repo-local skill は plugin 配布外の project-local 配置の `.claude/skills/<skill-name>/SKILL.md`。当たった path が 2 つ以上なら、当たった path を全部 user に示し (下の監査対象外に当たる path はそう添える)、どれを監査するか確かめてから進め、選ばれた path を以降の判定に使う (優先規則で 1 つに決めない — 同名でも別の skill なので、決め打ちで選ぶと user が意図しない SKILL.md を監査基準にして手順 5 の編集まで進む)。解決した repo 相対 path を以降 `<skill-path>` として手順 4 の版差分コマンドにもそのまま渡す (category を決め打ちで組み立て直さない — 実在しない path を `git log` に渡すと空ログになり、版差分確認が silent に skip される)。見つからない場合と、以下のいずれかに該当する場合は、監査対象外である旨を報告して終了する:

- **vendor 配置の skill** (上流 repo から取り込んだもの。上流 diff 最小化のため SKILL.md を編集しない)。swat-skills では、category 階層の glob で `*` が `third` に当たった path
- **SKILL.md 単独編集が片肺更新になる skill** — 「正本 → SKILL.md へ蒸留」のような 2 段更新規約を持つもの。swat-skills では `principle-index` が該当し (一覧は leaf の frontmatter からの生成物)、直すのは leaf 側

`<skill-path>` に適用される設計 doc を、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-design-conformance.md` の「設計 doc の置き場の引き方」で決める。置き場の宣言は `<repo-root>` のものを読む。当たる設計 doc が無ければ、報告の 1 に「設計 doc なし」と書く。

解決した SKILL.md と当たった設計 doc を Read し、以下を checklist 化する。設計 doc からは保証・設計規則を同じ 3 項目へ足す:

- **目的**: skill が何を成果物とするか
- **成功条件**: 完了条件・報告要件 (明示されていなければ手順の終端から導出)
- **制約条件**: 実行順序・除外規則・禁止事項・責務境界 (「やらないこと」)

checklist の各項目には出所 (SKILL.md / 設計 doc) を付け、SKILL.md と設計 doc が同じ点で食い違う項目は食い違いとして控える — 出所が無いと、SKILL.md どおりに動いて設計 doc に反した挙動を手順 4 で見分けられない。できた checklist を user に提示する (提示は報告のみで、承認待ちはしない。完了条件 1 はこの提示を指す)。

checklist とは別に、設計 doc のうち対象 skill の決定に添えてある見直し条件 (観測する量・閾値・超えたら見直す判断) を、手順 4 で照らすために控える。

この checklist が手順 3 の監査基準になる。曖昧で checklist 化できない項目は、それ自体を「記述起因の欠陥候補」として記録する。

### 2. 実呼出 transcript の特定

Skill tool で `swat-skills:transcript-query` を invoke し、named query `find-invocations` を `--consumer skill-usage-audit`・`--param skill=<対象 skill 名>`・`--param limit=<n>`・`--param invoked_name=<手順 1 で選んだ skill の呼ばれ方>`・`--since <今日の 7 日前>` で呼ぶ。監査するのは最後に呼ばれた n 件で、期間ではない — この問いの窓は呼出しを絞らず、形式の照合の範囲にだけ効くので、直近に絞るほど最近の形式の変化で止まれる。`empty_window` が返ったら `--since` を外して呼び直し、形式の照合が全期間で通ったと報告に添える。**自前で grep しない** — 呼出しかどうかは問いの側が record の構造で判定するので、行 grep では再現できない。

- 返り値は invoke が返す本文の「返り値の読み方」で読み、`path` の成果物を Read する (**本体は返らない**)。列と `meta` の読み方は成果物の `contract` が持つ
- 本文の読み方に従っても `stopped` が解けないときと、道具を取得できないときは、理由を報告して終了する — 手順 3 以降は呼出しの位置に依存し、transcript を自前で読むと内部の形式に依存する
- `meta.matched_files` と `meta.other_invoked_name_calls` がともに 0 なら「実呼出なし・監査不能」を報告フォーマットで報告して終了する。`degradation` の劣化の件数が 0 でなければ、実呼出なしと断定せず件数を添える
- `meta.matched_files` が 0 で `meta.other_invoked_name_calls` が 0 でなければ、渡した `invoked_name` と実際の呼ばれ方が違うとみて user に確かめてから呼び直す (install 時の名前が plugin.json の `name` と違うことがある)
- `meta.emitted_files` が n 未満ならある分だけで進め、その旨を報告に明記する
- `invoked_name` は、配布 skill なら `<plugin>:<skill-name>` (`<plugin>` は `<repo-root>/.claude-plugin/plugin.json` の `name`。その file が無ければ、どの名前で呼ばれているかを user に確かめる)、project-local skill なら `<skill-name>` — 渡さないと、選んだ SKILL.md の基準で別の skill の呼出しを監査することになる
- 呼ばれ方で選んだ skill を見分け切れないとき (project-local skill を選んだ — 他の repo の project-local skill や `~/.claude/` の skill・command も同じ `<skill-name>` で呼ばれる / 手順 1 で呼ばれ方の同じ候補が並んだ) は、報告の 2 の各 transcript に「同名の skill の呼出が混ざりうる」と添え、手順 4 で逸脱を分類する前に、逸脱した呼出が選んだ skill のものかを transcript で確かめる
- 各行の `path` が transcript の絶対 path で、`invocations` (呼出ごとの位置) が手順 3 の subagent に渡す anchor になる。各呼出の `injected_chars` はその呼出しで入った skill 本文の注入字数で、手順 4 の見直し条件の照合と報告の 2 に使う。値の読み方は成果物の `contract` に従う。`null` なら「計測不能」と `injected_chars_reason` で書く — 0 と書くと、本文の入らなかった呼出しと区別できない
- 成果物の `meta.reinvocation_notice_unverified` が真なら、contract のその key の注記から `injected_chars` の読み方を言い換えずに写し、報告の 2 の表の全呼出しに掛かる注記として 1 回添える

### 3. 各 transcript の監査 (subagent 並列委譲)

transcript 1 件 = subagent 1 体で、`subagent_type: swat-skills:transcript-auditor` を同じ message で並列に起動する。`name` は付けず、Agent tool の `model` / `effort` 引数も渡さない — 報告は各 subagent の最終メッセージで届き、深さは agent 定義が固定している。prompt に渡すのは次の 4 つだけにする:

- 対象 transcript の**絶対 path**
- 手順 2 で得たその transcript の `invocations` (呼出の anchor)
- 手順 1 の監査基準 checklist
- 対象 skill の手順の一覧 — 手順 1 で Read した SKILL.md の手順を番号と見出し (見出しの無い手順は先頭文) で並べたもの。監査 subagent はこれを工程の単位にするので、全 subagent に同じものを渡す (transcript ごとの消費を同じ区切りで突き合わせるため)

報告の項目・工程の境界の決め方・transcript の読み方は agent 定義が持つので、prompt に書き写さない (写すと 2 箇所の指示が食い違ったときにどちらが効くか決まらない)。

監査 subagent は Bash を持たず、集計しない。報告が届いた transcript ごとに、報告の「工程ごとの境界」を `stages` (`[{"stage": <工程名>, "from_uuid": <最初の record>, "to_uuid": <最後の record>}, ...]`) にし、named query `sum-stage-usage` を `--consumer skill-usage-audit`・`--param transcript=<絶対 path>`・`--param 'stages=<stages の JSON>'` で呼び (手順 2 の呼出しが通った形に揃え、`--since` を外して通ったならここでも外す。JSON の中の `'` は `'\''` と書く)、返り値の `path` を Read する。監査 subagent が「境界不明」とした工程は `stages` から外す (形の崩れた要素があると問いが止まり、境界の分かる工程まで計測できなくなる)。工程ごとの値は成果物の `rows` にあり、次のように手順 4 以降の消費として使う。

- 所要は `duration_seconds`、subagent 数は `subagents.count`、token 概算は `tokens`、cache read は `cache_read_input_tokens` を別掲、subagent の token は `subagents.tokens`、turn 数は `turns`、subagent の turn 数は `subagents.turns` (`turns` に足さず別に書く)
- 上の値のうち `null` のもの・`error` に値がある工程・監査 subagent が「境界不明」とした工程は「計測不能」と理由 (`error` / `duration_reason` / `subagents.reason` と `subagents.unmatched_tool_use_ids`) で書く — 0 と書くと、消費が無かった工程と区別できない
- 本文の読み方に従っても `stopped` が解けない transcript と、道具を取得できないときの全 transcript は、全工程を「計測不能」と `stopped` の値か取得の失敗の理由で書く。逸脱の監査はそのまま進める
- transcript ごとの消費は工程の値の合計にする。計測不能の工程があれば部分和と書き、その工程名を添える。`meta.unresolved_agent_ids` が空でなければ subagent 数と subagent の token と subagent の turn 数も部分和と書いて agent id を添え、`degradation.unrecognized_nested_files` が 0 でなければ同じく部分和と書いてその件数を添える (両方に当たれば両方を添える)。`degradation` のほかの劣化の件数が 0 でなければ、件数を添える
- 報告の実行日時が「不明」なら手順 2 のその行の `mtime` で補い、file の mtime で代用したと書く。`mtime` が空なら不明のままにし、手順 4 の版差分は現行版で評価する

`swat-skills:transcript-auditor` の名前が解決しないときは、`general-purpose` で代わりに起こさない — 代わりに起こすと model・effort・tools が呼出元の値へ黙って戻り、指名した深さで監査したように見える。手順 4 以降はすべて監査 subagent の報告に依存するので、次の 3 つを返して終了する: 停止理由 (Agent tool の error が挙げた available agents)・手順 1 の checklist と手順 2 の slice の path・次の手順 (swat-skills plugin の agent が読み込まれる状態にしてから再実行する)。

### 4. 総合判定

手順 3 で起動した全 subagent の終了 (完了またはエラー) が届いてから判定に入る。報告を返さずに終わった subagent (エラーで終わった・項目が欠けた・呼出が見つからず監査不能と返した) の transcript は、「報告なし」か欠けた項目を明記した上で残りで判定する — 欠落を伏せると、その transcript の逸脱が無かったことになる。

全報告を突合し、逸脱ごとに原因を 4 分類する:

| 分類 | 例 | 扱い |
|---|---|---|
| (a) skill 記述起因 | 手順の曖昧さ・落とし穴が手順に書かれていない・template のバグ | **改善対象** |
| (b) executor の不遵守 | 警告を読んだ上で禁止パターンを実行 | 記述強化 (警告文 → NG/OK code block 化等) で抑止できる場合のみ改善対象 |
| (c) 外的要因 | user の中断・pivot、同一セッション内の別 skill の所作 | 逸脱に計上しない。是非の評価も書かず、判定は対象 skill の挙動に閉じる |
| (d) 設計 doc と SKILL.md の食い違い | SKILL.md と設計 doc が同じ点で食い違い、SKILL.md どおりに動いて設計 doc に反した (手順 1 で控えたものか、手順 3・4 で初めて見つかったものかを問わない) | 改善対象にしない。SKILL.md を直さず、方針の変更として報告に載せる — 設計 doc と SKILL.md のどちらを直すかは人が決める |

同じ版の SKILL.md で動いた複数の transcript に同じ逸脱が出ていれば、(b) に数える前に、その逸脱が起きた手順の記述に、表の (a) の例に当たるものを探す。見つかれば (a)、見つからなければ (b) に数え、どちらにしたかの根拠を逸脱リストに書く — 繰り返す逸脱を確かめずに (b) に数えると、逸脱を生む記述が直されずに残る。

判定前に**版差分を確認する** (監査セッションの cwd は任意なので `-C` で repo を明示する):

```bash
git -C <repo-root> log --format='%h %ci %s' -- <skill-path>
```

各 transcript の実行日時 (監査 subagent の報告にある呼出時の実行日時。不明なら手順 3 で補った mtime) と突合して実行時点の版を特定し、旧版準拠の挙動を現行仕様違反と誤判定しない。実行時点の版が現行と違う transcript は、`git -C ... show <hash>:<path>` でその版の本文を取得し、手順 3 の手順の一覧と同じ作り方で手順を並べて、現行版の一覧と異なるかを控える — 異なれば、その transcript の工程の区切りは現行版とずれている。log が空 (未 commit の新設 skill 等) なら版差分確認は skip し、現行版のみで評価する。現行版で是正済みの逸脱は「是正の実証」として記録するに留める。

#### 最適化候補

逸脱の原因分類とは別軸で、**仕様どおりだが高コスト**な工程を挙げる。手順 3 で `sum-stage-usage` から得た工程ごとの消費と、監査 subagent の報告にある手戻りを突合し、次の形に当たる工程を候補にする:

- 指摘数・対象数に比例して subagent が増える委譲
- 差分に絞れる工程での全量再走査
- 目的に対して過大な effort / model / レビュー回数
- 最も遅い 1 体の待ち合わせが全体の所要を決める並列

版差分の確認で工程の区切りが現行版とずれていると控えた transcript は、工程ごとの消費を他の transcript の同じ工程と突き合わせず、報告の 2 にその旨を書く — 同じ名前の工程が同じ範囲を指さないので、比べると差を取り違える。transcript の合計は工程の区切りに依存しないので、見直し条件の照合を含め他の transcript と同じく使う。

候補には消費の実測値 (所要 / subagent 数 / turn 数 / subagent の turn 数 / token 概算 / cache read / subagent の token。見直し条件から加えた候補は、その条件が観測した値も) を添える — 実測の無い候補は次の改善ループで順位を付けられない。subagent の token は token 概算と合算しない。token 概算 (`tokens`) と turn 数 (`turns`) は main 側の消費だけを数えるので、subagent を起こした工程が重いかは subagent の token と turn 数も含めて判断する — main 側の値だけで判断すると、委譲の重い工程が過小に見えて候補から漏れる。候補が出なかったときは、消費構造のどこを見てそう判断したかを書く。

手順 1 で控えた見直し条件は、最適化候補の有無にかかわらず 1 件ずつ照らす。置かない理由を添えた決定は照合から外す — 測れる量が無いので、載せても計測不能が並ぶだけになる。見直し条件が観測する量を、手順 3 の工程ごとの消費か、手順 2 の呼出しごとの注入字数か、監査 subagent の報告から取って閾値と比べ、超えたかを書く。観測した量が閾値を超えた見直し条件は、それが当たる工程を最適化候補に加える。注入字数の見直し条件は工程に当たらないので、超えたら対象 skill の本文を候補に加える。手順 2 の `meta.reinvocation_notice_unverified` が真なら、注入字数の照合の結果と、それで加えた候補に、手順 2 で報告の 2 に写した注記を添える — 添えないと、見込みの値を実測の値と同じ確かさで閾値と比べたことになる。どれからも取れない量は「計測不能」と理由を書く。照らすのはこの監査の値だけにする — 過去の値は持たず、改善の前後は次の監査が同じ見直し条件に照らして比べる。

**最適化候補は手順 5 の改善対象に入れない。** 工程の作り替えは対象 skill の再設計にあたるので、報告に載せて別ループへ送る。

### 5. 改善の適用

- (a) あり、または (b) のうち記述強化で抑止できるものあり → 改善候補ごとに人の承認を取る (下記) → git の状態を控える (5-2) → `swat-skills:write-for-harness` を 1 回 invoke し、承認された**証拠に紐づく最小差分**の案すべてを趣旨として渡し、委譲先が文面にして `<repo-root>` の SKILL.md へ反映する (5-1。反映先は 1 file なので、契約の「invoke の回数」のとおり 1 回にまとめる) → 変更 path を照合 (5-2) → 対象 repo の gate 検証。変更の届け方は対象 repo の運用に従う。**成果物は対象 SKILL.md の差分のみ** — executor 側の挙動改善 (rules 化・hook 化) と対象 skill の再設計は、この監査報告を入力とする別ループへ送る
- それ以外 (逸脱ゼロ / (c)・(d) のみ / (b) だが記述強化で抑止不能 / 承認された候補が 0 件) → SKILL.md を編集せず監査報告のみで終了 (改善しない根拠を明記)

**改善候補は、人が承認したものだけを反映する。** 反映に回す改善候補 1 件を 1 問にし、逸脱リストの該当する逸脱 (証拠) と最小差分の案を添えて承認か却下を問う。問うのは候補を採るかで、案の文面は承認の対象にしない — 文面は委譲先が規範に沿うよう書き、人は報告フォーマットの 4 の差分で読む。AskUserQuestion は 1 回あたり 4 問までなので、4 問ずつ載せて全候補を問い終えるまで繰り返す — 候補の多さを理由に本 skill が打ち切ると、問わなかった候補の採否を LLM が決めたことになる。人が提示を打ち切ったら、答えの出ていない候補 (示して答えが無い候補と、まだ示していない候補) を `undecided` とし、件数と一覧を報告フォーマットの 4 に残して、承認された候補だけで上の流れの反映へ進む。配置を変える案 (外出し・分割・構造の作り替え) は示さずに報告フォーマットの 4 へ回す — 5-1 の制約で反映しないので、承認を取っても書けない。採用が明らかに見える候補も問う

#### 5-1. `write-for-harness` への委譲

SKILL.md 指示文は Inferential harness なので、**文面規範の Read と検証は `swat-skills:write-for-harness` に委ねる** — 本 skill は規範を持たない。invoke の前に `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` (呼び出し元向けの契約) を Read し、契約が定める事項は契約に従う。

- **args の path は `<repo-root>/<skill-path>` の絶対 path にする** (手順 1 の `<skill-path>` は repo 相対で、監査セッションの cwd は任意)。args なしだと委譲先が差分から対象を自動検出する経路に落ち、まだ編集していない作業ツリーでは差分が空なので「対象なし」で正常終了して規範が一度も読まれない
- **invoke は main agent 自身が行う** — 手順 3 の subagent には渡さない (手順 3 の subagent は transcript 1 件分の証拠しか持たず、採否を縛る手順 4 の総合判定と下記の委譲制約は main agent にしか無い)
- **承認された案を変更の趣旨として渡し、文面と反映は委譲先が行う** (委譲先は main agent の context で動く)。人は文面を承認していないので、契約の「検証の範囲」節の `文面は承認済み` は宣言しない
- 改善候補が契約の「反映を終えられなかったとき」の未反映の条件に当たったら、その候補を**承認済み・未反映**とし (invoke が `未反映:` 行を返したときは、その行が示す変更の候補。報告も `未反映:` 行も返さずに終わったときは全候補)、同節が載せさせるものと一緒に報告フォーマットの 4 に残す

invoke の直前に、承認された案と監査の証拠と次の制約を宣言する (委譲先は監査側の制約を知らない):

- **依頼は承認された候補の反映で、変更は候補ごとの案の趣旨と範囲に収める。** 改善の採否を縛るのは手順 4 の総合判定と人の承認で、監査で観測していない変更はどの証拠にも紐づかない
- **構造提案 (`structural_proposals`) と、配置を変えるパッチ (外出し・分割) は反映しない。** 配置・統廃合は対象 skill の再設計にあたるので、報告フォーマットの 4 に載せて別ループへ送る

#### 5-2. 委譲後の変更 path の照合

5-1 で Read した契約の「委譲後の変更 path の照合」節の手順で、invoke ごとに照合する。この skill での値は次のとおり:

- **repo**: 監査セッションの cwd は任意で反映先は `<repo-root>` なので、契約の照合の script の `--repo` には `<repo-root>` を渡す
- **許可 path**: `<skill-path>` (repo 相対) の 1 本
- **止めたとき**: gate 検証へ進まない。記録先は報告フォーマットの 4 で、契約が残させるものを残す (invoke は 1 回なので、照合で止めたら承認された全候補を**承認済み・未反映**とする)

## 返却 (統合の棚卸しから開かれたとき)

`inventory-harness` の subagent として Read で開かれ、skill 名を渡されたときは、人に問わず、SKILL.md を書き換えない。n は省略時の値にする。手順 1〜4 を進め (checklist の提示は行わない)、手順 5 は行わずに、最終報告で次を返す。観測窓の中の本文の差分の path も渡されたときは、それを Read し、手順 4 で逸脱ごとに原因の行 (監査した SKILL.md の行か、差分で消えた行) を決めて、その行が差分の追加か削除の行に当たるかを「差分の中」「差分の外」「原因の行を特定できず」のどれかで逸脱リストに添える — 消した行が担っていた手順の欠落も、変更が持ち込んだ逸脱に数える。差分を渡されたときは、手順 4 の版差分の確認も `git -C <repo-root> log --first-parent --format='%h %ci %s' -- <skill-path>` で取り (差分と同じく、変更が今の branch に入った時刻で版を決める)、差分の中で最も古い commit (patch の末尾の commit) より前の版で動いたと分かった transcript の逸脱は、この 3 つのどれにもせず「変更の前の版」と添える — 本文の変更が持ち込んだ逸脱を、前からある逸脱と分けて統合の棚卸しに返すため。

- 手順 1 の監査対象外に当たったら「監査の対象外」と理由だけを返す
- 手順 1・2 が user に確かめるとした分岐のどれかに当たったら、問わずに「監査不能」と、確かめる必要のあった事項を返す。実呼出が無いときと、道具か監査 subagent を使えないときも、「監査不能」と理由を言い換えずに返す
- 報告フォーマットの 1〜3 と 5
- 改善候補の一覧 (手順 5 が承認を取るとした候補)。1 件ごとに: 番号 / 該当する逸脱と証拠 / 最小差分の案 (採否を判断する材料。文面は委譲先が規範に沿うよう書く) / 反映 (反映先 `<repo-root>/<skill-path>` の絶対 path。同じ file なので invoke は 1 回にまとめ、反映の後に対象 repo の gate 検証を通す) / 添える制約 (5-1 の宣言の 2 項)
- 配置を変える案 (外出し・分割・構造の作り替え) は、改善候補と分けて「反映しない」と付けて返す

## 報告フォーマット (完了条件)

以下 5 点を user に提示したら完了:

1. 監査基準 (目的 / 成功条件 / 制約) の整理と、照らした設計 doc の path (無ければ「設計 doc なし」の 1 行)
2. transcript ごとの判定サマリ表 (環境・判定・主要逸脱・消費 (所要 / subagent 数 / turn 数 / subagent の turn 数 / token 概算 / cache read / subagent の token)、呼出しごとの skill 本文の注入字数) と、transcript ごとの工程別の turn 数 (main の `turns` と subagent の `subagents.turns`。計測不能の工程は理由)。手順 4 で工程ごとの消費を突き合わせから外した transcript にはその旨。手順 2 で `meta.reinvocation_notice_unverified` が真なら、呼び直しの通知の注記
3. 逸脱リスト (severity・原因分類つき。(d) は設計 doc と SKILL.md の該当箇所を並べ、どちらを直すかは人が決めると添える)
4. 適用した改善の差分と、反映しなかった案 (承認に回さなかった配置を変える案。改善なしの場合はその根拠) と、別立てで委譲先の返答 (契約の「返答を呼び出し元の報告へ運ぶ」節が載せさせるもの。5-1 が 4 に回すとしたものもここに載せる) と、却下された改善候補、`undecided` の改善候補 (件数と一覧)、承認済み・未反映の改善候補 (候補ごとに載せるものは 5-1・5-2 が決める)
5. 最適化候補 (仕様どおりだが高コストな工程。実測値つき。候補が無ければその判断根拠) と、見直し条件ごとの照合 (観測した値・閾値・超えたか。計測不能なら理由)

