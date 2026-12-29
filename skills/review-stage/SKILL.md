---
name: review-stage
description: CL を出す前の差分を、差分の重さに応じた複数の観点で並列にレビューし、PR へ貼れる 1 枚で返す。Use when「CL 前のレビュー」「rubric でレビュー」.
user-invocable: true
argument-hint: "[<base>..<head>] [base=<branch>] [stage=docs|軽量|標準] [issue=<ref>[,<ref>…]] [prev=<前巡の出力 file>] [pr-body=<PR・MR 本文の file>]"
---

# レビュー工程

CL を出す前の差分を、差分の重さで選んだ **レビュー段階** に応じて、下の表の観点で並列にレビューする。

| 観点 | 見るもの | 担い手 |
|---|---|---|
| 欠陥探し | 差分が持ち込んだ正しさの欠陥 (crash / データ破損 / 到達可能性) | 独立した欠陥探しの担当 |
| adversarial verification | 差分が宣言する主張 (issue・docstring・既存の契約・暗黙の主張) を壊しにいき、破れた主張 | adversarial-verifier subagent |
| 原則 | 規約違反 (repo の規約を逐語で引用できる違反) と症状 (rubric に照らした書き方の判断呼び) | reviewer subagent |
| Spec | 発端の issue との食い違い | reviewer subagent |
| 設計 | `principle-design-conformance` が設計 doc の様式ごとに定める conformance と design drift | reviewer subagent |

**同時に立てる subagent の上限**: 5 体。本 skill を並列に走らせる呼び出し元は、1 巡が同時に占める subagent をこの値で数える。

巡の間は、誰も対象 repo の作業ツリーを書き換えない。進行役・担い手・反証者の起動前に、対象 repo が許す起動経路と、その完了待ち・報告取得の手順を確認する。Agent tool で結果だけを受け取る役には `name` を付けない。名前を付けた役が teammate になり、その内側で起動した担当の報告を受け取れないことがある。待ち方は `${CLAUDE_SKILL_DIR}/../claude-config-reference/references/wait-for-report.md` を引く。

## 進行の置き場

範囲・段階・Spec 源の確定と入力の準備 ([references/runner.md](references/runner.md)) は、各巡の **進行役** が進める。手順 2 の担い手の起動から手順 5 までは、呼び出し元が進める。担い手の起動と区分は呼び出し元が行う。

`${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、対象 repo の指示に従って各役の担い手を決める。各担当は役の定義と権限の範囲を守る。独立した担当には本文所定の入力だけを渡し、作者の作業文脈から分ける。役に必要な条件がそろわない場合は [references/launch-failures.md](references/launch-failures.md) に従う。呼び出し元は PR・MR 本文が既にあれば file に置いて args に `pr-body=<file>` を足し、自分が進行役なら同じ手順で入力をそろえる。委ねる場合の prompt は次の形だけにする (作業の経緯を足さない)。

```
最初の message で、次のコマンドの起動と file の Read をすべて並べる (`docs/agents/` の file は、対象 repo に無ければ無いものとして進む)。コマンドの出力と file の中身は、その応答の結果として全文を受け取る (変数に入れて後の応答で表示し直さない・途中で切らない)。以降も、読んだもの・撃ったものの結果は同じ応答の結果で受け取り、1 つの message に並べられる呼び出しは並べる。続けて runner.md の手順を「範囲」から「入力をそろえる」まで進めて、同書の「進行役の報告」を返す。

コマンド:
cd '<対象 repo の作業ツリーの絶対 path>' && ${CLAUDE_SKILL_DIR}/scripts/prepare-inputs.py start --args='<受け取った args。無ければ空>'

file:
- ${CLAUDE_SKILL_DIR}/references/runner.md
- ${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md
- ${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-design-conformance.md
- <対象 repo の作業ツリーの絶対 path>/docs/agents/issue-tracker.md
- <対象 repo の作業ツリーの絶対 path>/docs/agents/domain.md
```

`<受け取った args>` には、受け取った args に上の `pr-body=<file>` を足した文字列をそのまま渡す (args の中の `'` だけは `'\''` と書く)。

進行役の最終報告の本文は、手順 5 の停止出力か「進行役の報告」の形をとる。本文の確かめ方と待ち方は、手順 2 の「全観点の待ち合わせと停止」と同じにする。

- 手順 5 の停止出力が届いたら、それを本 skill の出力にして終える
- 「進行役の報告」の形が届いたら、手順 2 の担い手の起動へ進む
- どちらも届かないとき (起動できなかったとき、または報告を返さずに止まったとき。起動経路の完了状態と取得した報告本文で判定する) は、[references/launch-failures.md](references/launch-failures.md) の「進行役の報告が届かない」を Read して進める

## 1. 範囲・段階・Spec 源を確定する

### args

args はどれも省略でき、順序は問わない。空白で区切るので、空白を含む値は引用符で囲む。読めない語があっても止まらず、出力の注記に `args を読めず:` の行が載る。

| 書式 | 意味 |
|---|---|
| `<base>..<head>` | レビューする範囲を直接渡す |
| `base=<branch>` | 起点 branch。手元の branch が上流より遅れているだけなら、上流を起点にして注記する。省略時は既定ブランチ。再レビューでも初回と同じ値を渡す |
| `stage=docs\|軽量\|標準` | 段階を指定して判定を飛ばす |
| `issue=<ref>[,<ref>…]` | Spec 源の issue。複数なら `,` 区切りで全部。再レビューでも初回と同じ値を渡す |
| `prev=<file>` | 前巡の出力を保存した file。再レビューの `<prev>` をここから読む。[references/merge-check.md](references/merge-check.md) の「ready にするときの判定」の「判定の行の読み方」が判定の行とする行は読まない |
| `pr-body=<file>` | 既にある PR・MR の本文を置いた file。Spec 源と攻撃役の出どころになる |

進行役が起動する script は `${CLAUDE_SKILL_DIR}/scripts/prepare-inputs.py` (`start` / `prompts`) と `${CLAUDE_SKILL_DIR}/scripts/render-output.py` の 2 本。配布先の permission の提案は SKILL.md 本文から script を列挙するので、runner.md だけには置かない。本 skill の手順は `${CLAUDE_SKILL_DIR}/scripts/merge-check.py` (`command` / `check`) を起動しない。起動するのは merge 判定 ([references/merge-check.md](references/merge-check.md)) を Read した側。

## 2. 観点ごとに並列で起動する

選んだ担当が既に独立した観点を任されていれば、その観点を自分で調べる。委ねる場合は、対象 repo の方針が許す範囲で並列に頼む。

### 進行役の報告

進行役の報告の形は [references/runner.md](references/runner.md)「進行役の報告」が持つ。以降の手順が進行役の報告の `dir`・`diff`・`commit_messages`・`spec`・`dependency_evidence`・`claim_sources` と呼ぶのは、`paths:` 行の同じ名前の path。

呼び出し元は、`観点:` 行の観点のうち、欠陥探しと、`prompts:` 行に path がある観点の担い手を起動する。`prompts:` 行に path が無い観点は起動しない。

`増分なし:` の巡 (`観点:` 行が なし) は担い手を起動せず、手順 3 の前巡 Act on の判定 (全件 `未解消`) だけを行って手順 5 へ進む。

担い手の起動の prompt には、`prompts:` 行の file の path 1 行だけを書き、中身を prompt へ書き足さない。

担い手が `入力を読めず: <path>` と返したら、[references/launch-failures.md](references/launch-failures.md) の「担い手が入力を読めない」に従う。

### 欠陥探し

欠陥探しは独立した読み取り専用の実行に頼む。`prompts:` の `defect` の file を渡し、`reviewed:` の SHA の範囲と既定 branch の REVIEW.md の指示が届くことを確かめる。file が無ければ同じ範囲と規約を直接渡す。差分が持ち込んだ欠陥を、箇所・根拠・発生経路・影響とともに返させる。結果が読めないときは [references/launch-failures.md](references/launch-failures.md) の「欠陥探しを実行できない」に従う。担い手と失敗理由は注記に残す。

### 原則・Spec・設計

原則・Spec・設計はそれぞれ `reviewer` の役に頼む (Agent tool の例は `subagent_type: swat-skills:reviewer`)。

prompt は進行役の報告の `prompts:` 行の `principle` / `spec` / `design` の file の path。雛形は [references/prompts/](references/prompts/)、rubric は [references/rubric.md](references/rubric.md) で、どちらも script が読む。reviewer には区分を使わせない。

この役を起動できないときは、[references/launch-failures.md](references/launch-failures.md) の「reviewer の名前が解決しない」に従う。

### adversarial verification

攻撃役は `adversarial-verifier` の役に頼む (Agent tool の例は `subagent_type: swat-skills:adversarial-verifier`)。

prompt は進行役の報告の `prompts:` 行の `adversarial` の file の path だけにする。その file には、差分と主張の出どころのほか、該当するときは生成物として除いた path・再レビューの指定・重要領域の指定・レビュー指示の file の path を script が入れている。作者の意図・作業の経緯・差分の要約は足さない。

攻撃役の報告は、手順 3 以降の欄へ次のように読み替える。Claim (と出どころ) は Finding に写す。Oracle と Attack は impact scenario に `オラクル: <Oracle> / 攻撃: <Attack>` の形で併記する。Location・Evidence・Suggestion は同名の欄へそのまま写す。

この役を起動できないときは、[references/launch-failures.md](references/launch-failures.md) の「adversarial-verifier の名前が解決しない」に従う。

### 全観点の待ち合わせと停止

観点の担当か反証者を途中で替えるときは、返し終えた観点・候補の結果だけを採る。残りは、前の担当を止めてから同じ入力で後任を起こしてやり直し、後任の報告を待つ。交代のために止めた担当は、下の「報告を返さずに止まった」に数えず、[references/launch-failures.md](references/launch-failures.md) の失敗の分岐を当てない。

起動した全観点の最終報告を待って手順 3 へ進む。ほかの観点がそろってから 10 分たっても欠陥探しが終わらなければ、その task だけを止めて失敗として扱う。最終報告が届いたとは、その観点の報告の本文 (指摘の一覧か、指摘なしの旨か、`入力を読めず:` の行) を会話の中で読める状態をいう。本文の届く先は tool の戻り・完了通知の `<result>`・別の message のどれかで、前の 2 つが起動の通知か別の message の案内なら、それは本文ではない。案内された message の本文を読む。完了通知の `<summary>` と `<status>` は、担い手が止まった事実だけを示す。指摘を持たないので、そこから節を書かない。

起動した観点を 1 つずつ挙げて本文の有無を確かめ、本文の無い観点が残る間は、完了通知だけが届いた観点も含めて、手順 3 へ進まず、その観点の節も書かずに待つ。ただし、報告を返さずに止まった観点 (起動経路の完了状態と取得した報告本文で判定する) は待ちを終える。reviewer・攻撃役なら、[references/launch-failures.md](references/launch-failures.md) の「reviewer・攻撃役・反証者が報告を返さずに止まった」を Read して進める。欠陥探しと進行役は、それぞれの節の分岐に従う。本文は別の作業の tool 呼び出しが続く間は届かないことがあるので、先に別の作業を進めたときも、終えてから同じように確かめる。

その巡で走らせる観点のうち、起動できたものが 0 本の巡は、手順 3 へ進まない。[references/launch-failures.md](references/launch-failures.md) の「起動できた観点が 0 本の巡」の条件と注記の規則に従い、次の出力を本 skill の出力にする。

```bash
${CLAUDE_SKILL_DIR}/scripts/render-output.py halted --stage <進行役の報告の `段階:` 行の先頭の段階名 (docs / 軽量 / 標準)> --reviewed <進行役の報告の reviewed> --note <注記> ... [--runner-incomplete=<起きたこと>]
```

## 3. 指摘を分ける

進行役の報告の `diff` の file を、前巡 Act on の突き合わせと手順 4 の hunk の切り出しの元にする。git で取り直さない。

手順 2 の指摘 (欠陥探しの findings と、攻撃役が返した破れた主張を含む。ただし攻撃役が Evidence に「〜を実行すれば決まる」と書いた指摘は、先に手順 4 の実行で判定する) を 1 件ずつ、次の 3 基準で **Act on / Consider / Noted / 落とし候補** に分ける。分けるのは呼び出し元 (進行役を起動した session)。

1. 作者がこれを知ったら直すか
2. この差分が持ち込んだ問題か
3. impact scenario (シナリオ・波及・spec の行) が示されていて、読んで成り立つか

| 区分 | 当てる指摘 |
|---|---|
| Act on | 3 基準をすべて満たし、Consider に当たらない。直す |
| Consider | 成り立つが、直すかを決めるのが、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-ai-delegation-boundary.md` (Read する) が人に返すとする判断か、人手でしか進まない作業に当たる。設計の指摘は下の `principle-design-conformance` の区分を優先する。ほかの指摘で境界の内側なら、設計の選好が絡んでも Act on か Noted へ分ける。同 leaf の言う既存の規範は、規約 (`CLAUDE.md`・rules と、原則の prompt の `<declared-rules>` に並んだ file と `<review-instructions>` の `REVIEW.md`)・進行役の報告の `design-doc:` 行の設計 doc・決定記録・原則 |
| Noted | 成り立つが軽微で、記録だけ残せば足りる。差分の前から在る問題 (基準 2 を満たさない指摘は、どの観点のものも) は `[既存]` を頭に付けて置く。上限を超えた症状は `[上限超過]`、人が承認した文面を指す症状は `[承認済みの文面]` を頭に付けて置く |
| 落とし候補 | 誤検知・意図的な設計と考える。手順 4 の反証へ回す |

- **原則の症状の Act on は 5 件まで。** この上限は手順 4 を終えた後の Act on 全体に当てる。超えたときは [references/rare-tags.md](references/rare-tags.md) の「上限超過」に従う。原則の症状以外 (規約違反・Spec・設計・欠陥探し・adversarial verification) には上限を置かない
- **設計の指摘の置き先は、`principle-design-conformance` の区分で決める。** 設計を走らせた巡では、原則の索引 `${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引が示す path から同 leaf と `principle-norm-precedence` を Read する。同 leaf が agent が直すとするものは Act on、人へ返すとするものは Consider に置く。Noted・`[既存]`・落とし候補への区分は他の観点と同じ。旧様式の設計 doc に限り、Location が設計の節の `設計規則の番号を引く行を照らす:` の注記の一覧の行にある指摘は、差分の外の行でも基準 2 を満たす。
- **差分が設計 doc を書き換えているとき**は、扱いも同 leaf に従い、変更の発端は進行役の報告の `spec` の file とする (issue ref が無いか本文を取得できなければ、発端は無い)。設計を走らせた巡で、発端が引いていない書き換えに、同 leaf が人へ返すとする決定があれば、reviewer の指摘の有無によらず、呼び出し元が `[設計 doc の書き換え]` の Consider を 1 件立てる。Evidence は書き換えた設計 doc の hunk とし、人に委ねる理由には、当たる判断と変える決定を書く。reviewer が同じ hunk を指した指摘は、この 1 件に寄せる
- 設計 doc と他の規範が食い違う指摘は、`principle-norm-precedence` で裁く。設計 doc が勝てば上の区分のまま、他の規範が勝てば、勝った規範の file:line を Evidence に添えて落とし候補にし、優先順位で決まらなければ Consider (人に委ねる理由: 方針の変更) に置く
- **人が承認した文面を指す原則の症状と規約違反は、Act on に置かない。** 承認済みかは、呼び出し元が作業の文脈 (人が承認した文面として渡されたか) から決める。置き先は [references/rare-tags.md](references/rare-tags.md) の「承認済みの文面」に従う
- 落とし候補を、反証を経ずに Act on / Consider / Noted のどれかへ倒さない。落とすなら手順 4 を通す (上限による Noted への移動は反証の後に行うので、これに当たらない)

この手順で Read する leaf と原則の索引は、同じ context で Read 済みなら読み直さない。

再レビューでは、今巡の指摘のうち前巡の指摘 (Act on / Consider / Noted / Dismissed) と Finding と Evidence の引用で一致するものを新規に数えず、前巡の側に寄せる。`増分に絞れず:` の注記がある巡に限らない。

再レビューでは、さらに `prev=` の file (`<prev>`) の Act on を 1 件ずつ `解消` / `未解消` に判定する。判定は進行役の報告の `diff` の file (増分の diff) の中に、直った箇所を具体物 (増分の file:line と引用) として挙げられるかで行う。挙げられたものだけを `解消` にし、挙げられないものは `未解消` に倒す。照合は Finding と Evidence の引用で当てる。この巡で走らせない観点 (Spec と原則) の前巡 Act on も、ここで同じように判定する。`増分なし:` の巡は全件 `未解消`。

## 4. 落とし候補に反証を当てる

落とし候補ごとに独立した反証を得る。今巡の指摘を Dismissed へ落とす経路はこの工程だけ。同時に動く反証者は冒頭の上限の数までにする。候補が上限より多ければ、先に立てた反証者が終わるたびに、残りの候補の反証者を空いた数だけ立てる。起動が host の subagent の同時起動の上限で失敗したときは、[references/launch-failures.md](references/launch-failures.md) の「反証者の立て直し」に従う。

落とし候補が 0 件なら 1 体も立てない。どちらの場合も、その巡で走らせた観点の節ごとに `${CLAUDE_SKILL_DIR}/scripts/render-output.py refute-count --candidates <その節の落とし候補の件数> --findings <その節の今巡の指摘の件数>` の行を注記へ置く。

反証者は `refuter` の役に頼む (Agent tool の例は `subagent_type: swat-skills:refuter`)。reviewer に渡した `model` の値は引き継がない。[references/refute.md](references/refute.md) を Read し、その雛形で候補ごとの入力 file を進行役の報告の `dir` に書く。起動の prompt には、その file の path 1 行だけを書く。adversarial verification の指摘には、進行役の報告の `claim_sources` の file の path をそのまま渡す。本文が届いたかは、手順 2 の「全観点の待ち合わせと停止」と同じに確かめる。

この役を起動できないときは [references/launch-failures.md](references/launch-failures.md) の「反証者の名前が解決しない」に、反証者が `入力を読めず: <path>` と返したときは「反証者が入力を読めない」に、報告を返さずに止まったときは「reviewer・攻撃役・反証者が報告を返さずに止まった」に従う。

**反証者の判定では、`refuted: true` かつ「具体物」が埋まっているものだけを Dismissed へ落とす** (実行すれば決まる指摘は次の段落に従う)。具体物が「なし」の `refuted: true` と `refuted: false` は Act on に載せる。症状の上限は手順 3 に従う。

反証者が `refuted: false` の説明で、実行すれば決まるコマンドを挙げた落とし候補と、攻撃役が Evidence に「〜を実行すれば決まる」と書いた指摘は、呼び出し元がその実行を行って判定する。行うのは既存の test / gate / script を作業ツリーを変えずに走らせる範囲だけで、file を書き換える probe や退避を伴う確認は行わない。破れが出なかった指摘は Dismissed へ落とし、`反証:` に実行したコマンドと結果を書く。それ以外 (破れが出た指摘と、この範囲で実行できない指摘) は、まだ区分していなければ手順 3 で区分し、区分済み (落とし候補) なら Act on に載せる。実行で破れが出た指摘は、落とし候補には区分しない。

実行で判定する攻撃役の指摘には、反証者を立てず、`反証対象:` にも数えない。反証 skip の巡でも、この判定は行う。

**設計か要件が変わる Act on の印**: docs 段階を除く初回の巡では、症状の上限まで当てて残った Act on ごとに、直すと次のどちらかが変わるかを決める。変わる行の末尾に `設計・要件の変更: <何がどう変わるか 1 行>` を付ける。重要領域に触れる差分でも同じに決める。既にある設計・要件に合わせる修正には付けない。命名・テスト・文言の修正に付けるのは、次のどちらかが変わるときだけにする。

- 設計: 設計 doc の設計意図 (旧様式では保証・設計規則・境界)、module の分け方、外から見える interface・データの形
- 要件: 発端の issue の受け入れ条件、約束した振る舞い

## 5. 観点ごとに併記する

先頭に巡全体の 3 行を置く。続けて `## 欠陥探し` / `## adversarial verification` / `## 原則` / `## Spec` / `## 設計` の観点ごとの節で併記する。観点をまたいで統合・rerank せず、総合順位も総合結論も付けない。その巡で走らせなかった観点の節も残し、注記に理由を書く。

各節は先頭に注記行を積み、続けて区分ごとの見出しを置く。注記は、節「進行の置き場」と各手順がその節の注記へ置くとした行と、進行役の報告がその節に積んだ注記の全行。段階の表で走らせない観点の節の `走らせず: <理由>` は、進行役の報告がその節に積んだものを写す。`## adversarial verification` には、攻撃役の報告の `壊せなかった主張:` の項目をそのまま写す。空の見出しには「該当なし」と 1 行書く。

観点が 1 つも走らずに止まる巡 (範囲で止まる巡、範囲か差分の確定に失敗した巡、手順 2 の「全観点の待ち合わせと停止」の巡) は、観点の節を並べず、`render-output.py` (`stop` / `failed` / `halted`) が組む次の形の 4 行だけを返す。

```
段階: <未判定 | docs | 軽量 | 標準> — 停止
reviewed: <レビューする範囲。呼び出し元が書くときは進行役の報告の `reviewed:` 行>
再レビュー: 停止 — <未 commit | reviewer 未起動 | その他: <自由文>>
停止理由: <詳細 1 行>
```

観点が一つも走らずに止まった巡の `段階:` 行は必ず `— 停止` で終わり (script が組む)、観点が走った巡の `段階:` 行 (下の template) は `— 停止` で終わらない。判定理由に `停止` を書かない。

**観点が走った巡の印**: 投稿の印は、上の段落の規則で `— 停止` で終わらない `段階:` 行と、下の template の `reviewed:` 行。PR / MR へ投稿された本 skill の出力を読む側は、観点が 1 つ以上走った巡の出力が投稿されているかを投稿の印で見分ける。投稿の印は終端値も Act on の残りも表さないので、それを見るなら `再レビュー:` 行を読む。

```markdown
段階: <docs | 軽量 | 標準> — <判定理由 1 行 (重要領域に触れたら末尾に `(重要領域: <名前>)`) / args 指定 / args 指定 (重要領域: <名前>) / 前巡から引き継ぎ>
reviewed: <base SHA>..<head SHA>
再レビュー: <要 — 次巡は再レビューの <N> 巡目: <走らせる観点> | 停止 — reviewer 未起動 | 停止 — その他: 入力を読めず | 不要 — Act on なし | 不要 — 設計・要件の変更なし | 不要 — docs 段階 | 不要 — 再レビュー済み>

## 欠陥探し

反証対象: 落とし候補 <N> 件 (今巡の指摘 <M> 件中)

### 前巡 Act on   <!-- 再レビューの巡 (`mode` が `再レビュー`) だけ -->
- <前巡の Finding> — 解消 / 具体物: <増分の file:line と引用>
- <前巡の Finding> — 未解消

### Act on
- `<file:line>` — <Finding> / impact scenario: <シナリオ> / Suggestion: <あれば> / 設計・要件の変更: <初回の巡で、手順 4 の印を付ける行だけ。何がどう変わるか>
- `[前巡持ち越し]` `<file:line>` — <Finding>   <!-- 再レビューの巡 (`mode` が `再レビュー`) だけ -->

### Consider
- `<file:line>` — <Finding> / impact scenario: <...> / 人に委ねる理由: <方針の変更 | 戻しにくいトレードオフ | 人しか持たない入力 | 人手が要る> — <1 行> / 決め方: <誰が・何を決めれば決着するか 1 行>

### Noted
- `<file:line>` — <Finding>
- `[既存]` `<file:line>` — <Finding>   <!-- 差分の前から在る問題 (手順 3) -->

### Dismissed
- `<file:line>` — <Finding> / 反証: <具体物> — <説明>

## adversarial verification

(同じ形。注記に `壊せなかった主張:` を置く)

## 原則

(同じ形。宣言の節を読めなければ注記に `宣言を読めず:` を、宣言した file が無ければ `宣言の file 不在:` を置く。Act on / Consider / Noted の各行の頭に `[規約違反]` か `[症状]` を付ける。Noted には上限を超えた症状を `[上限超過]` `[症状]` の形で、人が承認した文面を指す症状を `[承認済みの文面]` `[症状]` の形で置き、Consider には人が承認した文面を指す規約違反を `[承認済みの文面]` `[規約違反]` の形で置く。`[既存]` / `[上限超過]` / `[承認済みの文面]` は `[規約違反]` / `[症状]` の前に置く)

## Spec

(同じ形)

## 設計

(同じ形。当たる設計 doc が無ければ注記に `設計 skip:` を置く。Act on / Consider / Noted の各行の頭に `[conformance]` か `[design drift]` を付ける (手順 3 で呼び出し元が立てる書き換えの Consider は `[設計 doc の書き換え]`)。`[既存]` は `[conformance]` / `[design drift]` の前に置く)
```

- `再レビュー:` は、呼び出し元が Act on を直した後に、この出力を `prev=` に渡して本 skill を呼び直すかを示す。値は次の script の出力の行をそのまま使う
  - `${CLAUDE_SKILL_DIR}/scripts/render-output.py rereview --mode <mode> --stage <段階名 (docs / 軽量 / 標準)> --act-on <全観点の Act on の件数。前巡の側へ寄せた後の、出力に並べる件数 (`[前巡持ち越し]` を含む)> [--design-changes <`設計・要件の変更:` を付けた Act on の件数>] [--next <進行役の報告の次巡: 行>] [--unreadable <`入力を読めず:` を返した観点 (principle / spec / design / adversarial)>]... [--reviewer-unstarted] [--rereview-round <進行役の報告の `再レビューの巡:` 行の番号>] [--increment <あり | なし>]`
  - 必須の独立レビューを確保できなかった観点があれば、未実施の理由と残作業を注記し、レビュー済み扱いと ready 化を保留する。再レビューの判定は別に行う。原則・Spec・設計の `reviewer 未起動:` の注記がある場合だけ `--reviewer-unstarted` を渡す
  - `--design-changes` は docs 段階を除く初回の巡にだけ、0 件でも渡す
  - `--rereview-round` と `--increment` は再レビューの巡にだけ渡す。`--increment` は、`増分なし:` の巡が `なし`、それ以外が `あり`
  - `要` は次の巡が何巡目の再レビューかを載せ、次の巡はそれを `prev=` の出力から読む
  - 再レビューの巡は、Act on が 0 件か、増分が無いか、再レビューの巡が上限 (script が持つ) に達していれば `不要 — 再レビュー済み` を返す
  - `不要` で始まる巡の後に「人が判断すること」の件の推奨を実装したら、呼び出し元は後のレビューに通さなかった commit を記録する。`不要 — 再レビュー済み`・`不要 — 設計・要件の変更なし`・`不要 — docs 段階` の巡の後の Act on の修正も同様に扱う。最後の巡の出力の末尾に「レビュー後に修正 (未レビュー)」の行を置き、commit ごとに SHA と件名を挙げる
  - 上限に達した巡で出た、手順 3 の 3 基準を満たし規範から直し方が決まる指摘は、Consider に集約せず Act on に置く。ただし手順 3 で人の権限か手作業が要るとした指摘 (`[承認済みの文面]` の規約違反を含む) は Consider のまま
- `停止` で始まる `再レビュー:` 行の理由は `未 commit` / `reviewer 未起動` / `その他: <自由文>` の 3 つに閉じる。呼び出し元はこの理由で、commit して呼び直すか、user へ報告して止まるかを分ける
- `[前巡持ち越し]` は手順 3 で `未解消` と判定した前巡 Act on。前巡の Consider / Noted / Dismissed は今巡の同じ見出しへ引き継ぐ
