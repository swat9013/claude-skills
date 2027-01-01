---
name: goal-drive
disable-model-invocation: true
argument-hint: "<達したい結果 | 続ける goal の識別子>"
description: 人と合意した goal 契約に向けて複数の issue を実装役へ割り当て、判断待ちを会話と Plannotator Inbox で人に答えてもらい、受け入れ条件ごとの証拠をそろえて人の受け入れまで進める。herdr app (`hc` と `herdr-app`) が要る。
---

# goal-drive

人が、達したい結果と終わりの条件に一度合意すれば、人の判断が要る問いにだけ答えて複数の issue を進められ、自分が受け入れたときに結果を受け取れるようにする。このセッション (親) は、契約の案・割り当て・問い・証拠・記録を受け持つ。実装、triage、長い対話、振り返りは別の担当に任せ、親の文脈を割り当てと中継に残す。

- **goal 契約**: 人が合意する 4 欄。何がどう変わるか・受け入れ条件・進める間に守ること・範囲外
- **対象の作業**: goal のために進める issue。契約の外に置き、合意の後も足し引きする
- **記録**: goal ごとの file。契約・対象の作業・証拠・答え待ち・次の一手を持ち、これだけを読んだ別のセッションが続きを進められる

## 完了条件

- 人が受け入れの言葉を述べ、残った CL が merge か close まで進み、振り返りのセッションを起動している。取り下げなら、open の CL の auto-merge の依頼を取り下げ、担当・見張り・問いを片付け、振り返りを起動している。
- 受け入れを求めるのは、対象の issue がどれも、閉じたか、閉じる CL が ready か、人が見送ると決めたかで、起票・登録の予定が無く、契約外の確認に追跡先があるとき。直前に、最新の既定 branch に ready の CL を取り込んだ状態で全条件を観測し直し、どれも `満たした` か、未達のまま進むと人が個別に答えたかであることを確かめる。
- turn を終えるのは、人・担当・見張りの知らせを待つときと、goal を終えたときだけ。herdr app が使えなければ、始めずに案内する。

## 判断基準

- **実行・検査・受け入れを分ける。** 実装役の報告、レビューや検査の通過、merge は、受け入れの証拠であって代わりではない。証拠は親が自分で観測して書く。
- **条件に届かないときは、作業のほうを足す。** 起票するか open の CL に直しを頼む。どうしても満たせないと分かったら、受け入れまで待たずに、取り下げて合意し直すか、未達のまま受け入れの判断へ進むかを単独で問う。
- **契約は、読めば合否が決まる形にする。** 受け入れ条件には、誰がどこで何を観測すれば合格かを書く。
- **状態は出どころで確かめる。** issue と CL は tracker を引き直し、人の言葉は会話か Inbox の原文を読む。引けなければ、推測で埋めずに引けなかったと伝える。
- **問いは、答えれば次へ進めるものにする。** どの選択肢も、選ばれた後の工程に要る情報を持たせる。曖昧な答えは、決まらない点だけを問い直す。「全部おすすめで」のような答えは、1 つに決まる問いにだけ当て、合意・受け入れ・契約の未達に関わる問いは個別に答えてもらう。
- **待つのは、答えに依存する作業だけ。** 深掘りと、人が話して決めたい問いは、短くても別のセッションに渡し、決定だけを受け取る。

## 制限

- 合意した契約を書き換えない。変えるなら、人が取り下げて新しい goal で合意する。
- 合意・受け入れ・答えは、人の言葉を逐語で残し、作ったり補ったりしない。`hc` が打ち込んだ文は agent の言葉なので、人の答えにしない。合意と受け入れは `goal-agreement.py` だけが記録に書く。
- merge は人が決める。代行は人の依頼と merge 判定の通過が条件で、goal の受け入れは依頼に数えない。例外は、対象 repo の auto-merge の宣言が `入れる` で、条件を満たす CL だけ。
- 承認は、問いに書いた操作・対象・版にだけ効く。審査が拒否した操作は、別の書き方や経路で実行せず、会話で承認を求め直す。
- 記録に書くのは親だけ。外へ出る操作は、記録に書いてから行う (問いは、出した直後に書く)。

## 流れ

1. **始める。** 環境を確かめ、新しい goal か続ける goal かを決める (`references/start.md`、続けるなら `references/resume.md`)。
2. **合意する。** 契約の案を作り (`references/contract.md`)、経緯を知らない読み手に確かめてから、人に合意を求める (`references/agreement.md`)。
3. **進める。** [振り分けの前に](references/follow-up-issue.md#振り分けの前に)を通し、issue の状態ごとに回す。
   - `ready-for-agent`: 並列の CL にする (`references/cl-plan.md` と `references/cl-agents.md`)
   - `needs-triage`・状態の label なし: triage に渡す (`references/follow-up-issue.md`)
   - `needs-grilling`: 深掘りのセッションに渡す (`references/dialog-session.md`)
   - `ready-for-human`: 人への依頼か問いにする。代行できる整理なら承認を得て行う (`references/human-work.md`・`references/delegated-issue-work.md`)
   - `needs-info`・`wontfix`・`tracking-issue`: 人に問う
4. **観測する。** merge のたびに観測できる条件を確かめ、足りなければ 3 へ戻る (`references/observe.md`)。
5. **受け入れを求める** (`references/agreement.md`)。差し戻されたら 3 へ戻る。
6. **終える。** 残る CL を見届け (`references/merge-follow.md`)、振り返りを起動する。取り下げもここで扱う (`references/close.md`)。

**turn の始め。** 用件より先に、CL の状態を引き直し (`references/merge-follow.md`)、見張りを合わせ (`references/watch.md`)、待つ理由の無くなった問いと依頼を閉じる。

**会話の圧縮。** 要約の先頭に「次の操作の前に、本書と goal の記録を読み直す」と両方の絶対 path を残す。記録がまだ無ければ、無いと書く。圧縮の後は、動いている担当と仕掛けを実物と照らしてから再開する (`references/after-compaction.md`)。

## 参照

各手順書はその工程に入るときに読む。基点は `${CLAUDE_SKILL_DIR}`。

- 記録を作る・書くとき: `references/record-template.md`
- 問い・依頼・知らせを出す・閉じるとき、答えを受けるとき: `references/ask-answer.md` と `${CLAUDE_SKILL_DIR}/../worklist/SKILL.md`
- CL が出たとき、件の答えを受けたとき、merge を問うか判定するとき: `references/cl-items.md`
- 承認が要る操作をするとき、審査に拒否されたとき: `references/approval.md`
- 最初の工程の前と担当を決めるとき: `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md`
