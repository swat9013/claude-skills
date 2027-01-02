# 呼び出し元の巡の手順

本書の `${CLAUDE_SKILL_DIR}` は、本書を置いた `references/` の親の絶対 path に置き換える。進行役への依頼を渡す前にも置き換える。手順番号は [SKILL.md](../SKILL.md) のもの。

## 進行役への依頼

手順 1 で進行役に委ねるときは次の文だけを渡す。自分が進行役なら同じ入力で [runner.md](runner.md) を進める。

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

`<受け取った args>` には、手順 1 の args をそのまま渡す。既存の PR / MR 本文があるときだけ `pr-body=<file>` を 1 回含める (args の中の `'` だけは `'\''` と書く)。

「報告の確認」で本文を待つ。停止出力か runner.md「進行役の報告」のどちらも読めずに終わったか、起動に失敗したら、[進行役の報告が届かない](launch-failures.md#進行役の報告が届かない) に従う。代行でも `start` から通す。

## 観点への依頼

手順 2 で [進行役の報告](runner.md#進行役の報告) を読む。`dir`・`diff`・`commit_messages`・`spec`・`dependency_evidence`・`claim_sources` は `paths:` の同名の path を使う。

- **欠陥探し**。差分が持ち込んだ欠陥を箇所・根拠・発生経路・影響とともに返させる。担い手と失敗理由は注記に残す。結果を読めなければ [欠陥探しを実行できない](launch-failures.md#欠陥探しを実行できない) に従う。
- **原則・Spec・設計**。それぞれ `reviewer`（Agent tool なら `subagent_type: swat-skills:reviewer`）に頼む。`prompts:` の `principle` / `spec` / `design` を使う。[雛形](prompts/) と [rubric](rubric.md) は script が読む。reviewer に区分させない。起動できなければ [reviewer の名前が解決しない](launch-failures.md#reviewer-の名前が解決しない) に従う。
- **adversarial verification**。`adversarial-verifier`（Agent tool なら `subagent_type: swat-skills:adversarial-verifier`）に頼む。`adversarial` の file には差分と主張の出どころが入る。該当時は生成物として除いた path・再レビューの指定・重要領域・レビュー指示の path も入る。作者の意図・経緯・差分の要約を足さない。起動できなければ [adversarial-verifier の名前が解決しない](launch-failures.md#adversarial-verifier-の名前が解決しない) に従う。

`入力を読めず: <path>` が返ったら [担い手が入力を読めない](launch-failures.md#担い手が入力を読めない) に従う。攻撃役の Claim と出どころは Finding に写す。impact scenario には `オラクル: <Oracle> / 攻撃: <Attack>` と書く。Location・Evidence・Suggestion は同名の欄へそのまま写す。

## 報告の確認

進行役・観点の担当・反証者の起動ごとに [報告の待ち方](../../claude-config-reference/references/wait-for-report.md) に従う。

- tool の戻り、完了通知の `<result>`、別の message のいずれかで最終報告の本文を読む。案内だけなら案内先を読む。`<summary>`・`<status>` は停止の事実しか示さない。観点なら指摘一覧・指摘なし・`入力を読めず:` のいずれかを確認する。別の作業中は届かないことがあるので、別の作業を終えた後も同じ確認をする。
- 起動経路の完了状態と取得した本文で、報告なしで止まったかを判定する。進行役は「進行役への依頼」、欠陥探しは「観点への依頼」に戻って失敗の分岐を使う。それ以外は [報告なしの分岐](launch-failures.md#reviewer攻撃役反証者が報告を返さずに止まった) に従う。起動し直した担当にも本節を当てる。
- 観点の担当か反証者を途中で替えるときは、返し終えた観点・候補の結果だけを採る。残りは前任を止めてから同じ入力で後任を起こし、報告を待つ。交代のための停止には失敗の分岐を当てない。

[起動できた観点が 0 本の巡](launch-failures.md#起動できた観点が-0-本の巡) に当たれば、同節の注記を渡す。進行役を代行したときは `--runner-incomplete` も渡す。

```bash
${CLAUDE_SKILL_DIR}/scripts/render-output.py halted --stage <進行役の報告の `段階:` 行の先頭の段階名 (docs / 軽量 / 標準)> --reviewed <進行役の報告の reviewed> --note <注記> ... [--runner-incomplete=<起きたこと>]
```

## 規範と設計の照合

手順 3 で使う規範は規約・設計 doc（`design-doc:`）・決定記録・原則。規約には CLAUDE.md・rules と原則の prompt の `<declared-rules>` にある file を含める。`<review-instructions>` の REVIEW.md も規約に当たる。同じ context で読んだ索引と leaf は読み直さない。

設計を走らせたら [原則の索引](../../principle-index/SKILL.md) から `principle-design-conformance` と `principle-norm-precedence` を読む。

- 前者が agent が直すとするものは Act on、人へ返すとするものは Consider。Noted・`[既存]`・落とし候補は他と同じ。旧様式だけは設計の注記 `設計規則の番号を引く行を照らす:` の一覧に Location があれば、差分外でも基準②を満たす。
- 設計 doc の書き換えは前者の「差分が設計 doc を書き換えているとき」に従う。発端は `spec` の file とし、issue ref や取得した本文がなければ発端なし。発端が引いていない書き換えで人に返す決定があれば、呼び出し元が `[設計 doc の書き換え]` の Consider を 1 件立てる。Evidence に書き換えた hunk、人に委ねる理由に当たる判断と変える決定を書く。reviewer の同じ hunk への指摘もこの 1 件に寄せる。
- 設計 doc と他の規範が食い違う指摘は後者で裁く。設計が勝てば区分を維持する。他が勝てば勝った規範の file:line を Evidence に添えて落とし候補にする。決まらなければ Consider（方針の変更）にする。

## 前巡との照合

手順 3 で再レビューなら `prev=` の全区分と今巡の指摘を Finding と Evidence の引用で照合する。`増分に絞れず:` の有無にかかわらず、一致するものは新規に数えず前巡側に寄せる。

- 前巡 Act on は今回走らせない観点も同じ照合で 1 件ずつ判定する。進行役の `diff` に直った箇所を file:line と引用で示せたものだけ `解消` とする。ほかは `未解消` として Act on にも載せる。`増分なし:` なら全件未解消。

## 反証者の起動

手順 4 では [反証者の prompt](refute.md) に従い、候補ごとの file を `dir` に書く。攻撃役の指摘には `claim_sources` の path をそのまま渡す。起動時は入力 file の path 1 行だけを渡す。Agent tool なら `subagent_type: swat-skills:refuter`。reviewer の `model` を引き継がない。

- 0 件なら起動しない。同時上限を超える分は終了のたびに空いた数だけ起こす。host の上限で失敗したら [反証者の立て直し](launch-failures.md#反証者の立て直し) に従う。
- 他の起動失敗は [反証者の名前が解決しない](launch-failures.md#反証者の名前が解決しない)、`入力を読めず: <path>` は [反証者が入力を読めない](launch-failures.md#反証者が入力を読めない) に従う。交代・報告待ち・報告なしには「報告の確認」を当てる。

## 設計か要件が変わる Act on の印

手順 4 で docs 以外の初回に、症状の上限を当てた後の Act on の修正が次のどちらかを変えるときだけ、行末に `設計・要件の変更: <何がどう変わるか 1 行>` を付ける。重要領域や命名・テスト・文言の修正でも同じ。既存の設計・要件に合わせるだけなら付けない。

- 設計: 設計 doc の設計意図 (旧様式では保証・設計規則・境界)、module の分け方、外から見える interface・データの形
- 要件: 発端の issue の受け入れ条件、約束した振る舞い

## 観点ごとの記入

手順 5 の各節は、各手順と進行役の報告がその節に割り当てた注記を先頭に全行置く。`走らせず: <理由>` も写す。走らせた観点では候補 0 件でも次の出力を雛形の `反証対象:` 行に使う。走らせなかった観点ではこの行を省く。

```bash
${CLAUDE_SKILL_DIR}/scripts/render-output.py refute-count --candidates <その節の落とし候補の件数> --findings <その節の今巡の指摘の件数>
```

注記に続けて区分ごとに記入する。再レビューでは増分の有無にかかわらず、未解消の前巡 Act on を `[前巡持ち越し]` として Act on に載せる。前巡の Consider / Noted / Dismissed は同じ見出しに引き継ぐ。空の見出しには「該当なし」と 1 行書く。

```markdown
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
```

- adversarial verification は報告の `壊せなかった主張:` を注記にそのまま写す。
- 原則は宣言の節を読めなければ `宣言を読めず:`、宣言した file が無ければ `宣言の file 不在:` を注記する。Act on / Consider / Noted の行頭に `[規約違反]` か `[症状]` を付ける。`[既存]`・`[上限超過]`・`[承認済みの文面]` はその前に置く。承認済みなら Noted は `[承認済みの文面]` `[症状]`、Consider は `[承認済みの文面]` `[規約違反]` とする。
- 設計は当たる設計 doc がなければ `設計 skip:` を注記する。Act on / Consider / Notedの行頭に `[conformance]` か `[design drift]` を付ける。`[既存]` はその前に置く。呼び出し元が立てた書き換えの Consider だけは `[設計 doc の書き換え]` とする。

## 再レビューの行

手順 5 の `再レビュー:` には次の出力をそのまま使う。

```bash
${CLAUDE_SKILL_DIR}/scripts/render-output.py rereview --mode <mode> --stage <段階名> \
  --act-on <全観点の出力件数。前巡に寄せた後の持ち越しを含む Act on> \
  [--design-changes <設計・要件の変更の印を付けた件数>] [--next <進行役の次巡の値>] \
  [--unreadable <principle | spec | design | adversarial>]... [--reviewer-unstarted] \
  [--rereview-round <進行役の「再レビューの巡」の番号>] [--increment <あり | なし>]
```

- `入力を読めず:` の観点ごとに `--unreadable` を渡す。原則・Spec・設計の `reviewer 未起動:` があるときだけ `--reviewer-unstarted` を渡す。攻撃役だけの不読や未起動は、それだけでは再レビューの値を変えない。
- docs 以外の初回だけ `--design-changes` を 0 件でも渡す。`要` には次の再レビューの巡の番号が載る。次巡は `prev=` から読む。
- 再レビューだけ `--rereview-round` と `--increment` を渡す。後者は `増分なし:` なら `なし`、それ以外は `あり`。停止に当たらず Act on が 0 件、増分なし、または script の上限に達したときは `不要 — 再レビュー済み` になる。
