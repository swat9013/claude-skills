#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の記録 (goal 1 つにつき 1 つの logbook の file) を、logbook の CLI (`logbook`) を通して読み書きする。

goal を進めるセッションと対話用のセッションがこの script を通す。worklist handler は同じ記録へ logbook worklist で書く。
`logbook` は host に入れる道具で、この script は subcommand ごとに 1 回 `logbook version` で有無と契約の版 (CONTRACT) を確かめ、
無いか版が違えば導入の案内を stderr に出して exit 1 で止まる。読み書きはどれも CLI の process を起動して行い、file を直に開かない。
goal の記録は worklist の logbook (`logbook worklist create`) で、出し手は `driver` (goal を進めるセッション) と `dialog` (対話用のセッション)、
worklist handler は `dashboard` (dashboard)、label は goal の識別子 (file 名から拡張子を除いたもの)。書き込み先は書き手ごとに分かれ、
subcommand の群 (`driver` / `dialog`) が書き手を決める。既存記録と同じ worklist handler 名 dashboard を使う。
goal の状態の行 (形の版などの meta・契約・状態・issue・証拠・起きたこと・session の id・決まらなかった答えの当てはめ) は、`driver` の記録の行
(`logbook record`) で、種類を header の `kind` に、欄を header に持つ (本文は種類の名前)。`driver` の最初の記録の行は `kind` が `meta` で、
形の版 `version`・issue の置き場・CL の置き場・tracker を持つ。
依頼・知らせ・問い・人の答え・答えの当てはめ・取り消しと acknowledgement は、同じ logbook の message と行にする。人に宛てた問い・依頼・知らせと、
人の答え・応え・問い直し (worklist の work item と notification) は `logbook worklist` の subcommand で書く。
direct message・Command Message・一括の答え・session で受けた答えと応え・答えの当てはめ・対話用のセッションとの行は、worklist の work item でも
notification でもない goal 固有の行なので、`logbook post` で書く。
依頼は種類が request、知らせは notice、dashboard が書く人の答えと Command Message (人が画面で送った合意・受け入れ・差し戻しの言葉。
どの言葉かを header の `command` に、画面に出した記録の版を header の `basis` に持つ) は reply の message にする。本文は文面だけで、goal が要る欄
(依頼の宛先の名前・問いの番号) は message の header に置く。知らせが応える依頼の行は、header ではなく message の応える先
(`reply_to`) に置く。
dashboard が書く direct message (人が画面で goal を進めるセッションに送った自由な文) は、header の `direct_message` を真にした request で、
応える先を持たない。goal を進めるセッションの返事は、その direct message に応える reply の行にする。goal を進めるセッションの session の id は
記録の行に書き、最後に書いた id を今の id として読む。
問いは、goal を進めるセッションが `logbook worklist ask` で dashboard に宛てて書く request で、worklist の問いの印 (`question`)・選択肢ごとの説明を持つ選択肢
(`{label, description}`)・推奨 (選択肢の label の 1 つか null)・問いを上げた作業と、goal の問いの番号 `qid` を header に持つ。
問い直しの行は、問い 1 つへの dashboard の答えから答えが決まらなかったときに `logbook worklist reask` で書く、同じ問いの番号を持つ新しい request で、
人の文への返事を本文に、決まらなかった答えの行を header の `unresolved` に持つ。問いの今の行は、問い直しの行があれば最後の
問い直しの行、無ければ問いの行。問い 1 つへの答え (dashboard の答え・人の答えを運ぶ知らせ・session で受けた答え) と、選択肢を持つ
答えの当てはめは、問いの今の行に応える行にする。人に宛てた依頼は `logbook worklist request` で書く request (header に worklist の依頼の印 `request` を持つ) で、
dashboard の人の応えから扱いが決まらなければ問い直しの行
(人の文への返事を本文に、決まらなかった応えの行を header の `unresolved` に、元の依頼が指す issue を `issue` に持つ request) を持ち、
依頼の今の行 (最後の問い直しの行か、無ければ依頼の行) に応える行と取り消しの行を書く。問いと依頼の thread (最初の行より後の、人の
答えか応えの行と問い直しの行を書かれた順に並べた列) は、記録に持たず、応える先と header から読むたびに組み立てる。
行は `<書き手>:<行の番号>` で指す (`driver:3` など)。
どの行も追記だけで、書き換えも消しもしない。今の状態 (goal の状態・goal が引く issue・答えの無い判断待ち) は、subcommand ごとに
`logbook rows` を 1 回読んで行から組み立てる (書いた後に読むときだけ読み直す)。

`<db>` は記録の file の path。`driver` の最初の記録の行が形の版 VERSION の meta でない file は、どの subcommand も読まない。

goal を進めるセッション (`driver`):

- `driver create <db> --issue-repo <置き場> --cl-repo <置き場> --tracker <gh|glab|other>`: 記録を作る (状態は 合意前)。同じ引数で呼び直せば、書けた分を飛ばして残りを書く。違う label の file か、違う meta の記録が既にあれば exit 1
- `driver contract <db> --file <JSON> [--plan-file <JSON>]`: goal 契約の案 (`result`・`acceptance`・`invariants`・`out_of_scope` の 4 欄) を書く。合意前の間だけ。`acceptance` は空白だけでない文の
  重ならない (前後の空白を除いて比べる) list にし、そうでなければ書かずに exit 1。予定の JSON は案と同じ行に保存する
- `driver contract <db> --withdraw-draft`: 合意前の案を合意の対象から外す。送信済みの古い案への合意も当てない。案が無ければ追記しない
- `driver state <db> <状態> [--words-file <file> | --from-answer <ref> | --from-dm dashboard:<行の番号>] [--seen <版>] [--reason <文>]`: goal の状態を進める。人が決める遷移 (合意・受け入れ・
  差し戻し・取り下げ) は `--words-file` に人の言葉を逐語で渡し、差し戻しは `--reason` も渡す。遷移は TRANSITIONS の表に従う。
  合意・受け入れ・差し戻しには `--seen` に提示した版が要る。問いへの答えを採るときは `--from-answer` に答えの ref を渡す。
  問いの版と今の版が一致したときに、提示版 `seen_basis`・答えの ref `answer_ref`・本文を同じ状態の行に記録する。
  人の言葉を渡したのに今の状態が遷移の元の状態に無いか、合意する案が無ければ、状態を変えず、当てなかったことと理由を起きたことに書いて exit 1。
  取り下げの言葉が direct message で届いたときは `--words-file` に代えて `--from-dm` を渡す (`session-reply` と同じ。状態の行に
  `from_direct_message` を持つ)。取り下げでない遷移に `--from-dm` を渡すと exit 1 (合意・受け入れ・差し戻しは提示した版と人の言葉を driver state に渡す)。
  進行中から受け入れ待ちへは、受け入れ条件ごとの今の判定 (`driver show` の `conditions`) がすべて `満たした` で、どの条件も今の判定を
  決めた証拠が最後に進行中へ入ったか対象作業を変更した後に書かれ、起票・登録予定の全件照合が済んだときだけ進める。そうでなければ、
  進めない条件と今の判定を stderr に挙げて exit 1。今の判定が `満たす道が無い` の条件は、その条件を `condition` に持つ取り消されて
  いない問いに、問い 1 つへの人の答え (`answers`) があるときだけ `満たした` と同じに数える (一括の答えと答えの当てはめは数えない)。
  goal が引く issue がすべて片付いたかと、その後に確かめた証拠かは、script は確かめず呼ぶ側が保証する
- `driver apply-command <db> dashboard:<行の番号>`: dashboard が書いた Command Message (合意・受け入れ・差し戻し) を読み、書かれた後に
  goal の状態、goal 契約の案、対象作業、証拠の版が一致すれば、本文を人の言葉 (差し戻しなら理由も) として状態を進め、書き換わっていれば
  当てなかったことと理由を起きたことに書く。どちらの行も header の `command_ref` にその行を持ち、書いた後に acknowledgement を書く
  (起動し直したときに `command_ref` を持つ行があれば、acknowledgement だけを書く)。stdout に、当てたか
  `applied`・今の状態 `state`・当てなかった理由 `reason` を JSON で出す。Command Message でない行と、acknowledgement の付いた行は exit 1
- `driver issue <add|remove> --db <db> --ref <置き場>#<N> --reason <文>`: goal が引く issue を足し引きする。理由が空白だけなら書かずに exit 1
- `driver issue-plan <db> --file <JSON>`: 合意後の予定を保存し、予定の id を出す。受け入れ待ち中なら進行中に戻る。差し戻しへの予定は `--send-back <状態の行の id>` を添える
- `driver issue-plan <db> --bind <予定の id> <項目番号> --ref <置き場>#<N>`: 起票済みの参照を予定の項目 (1 から) に結び付ける。照合前は `--replace-ref <旧参照>` で結び付けを訂正できる
- `driver issue-plan <db> --complete <予定の id>`: 予定の全項目の参照と登録の結果を照合し、完了を記録する
- `driver question <db> --file <JSON>`: 判断待ちに問いを、worklist の口から dashboard に宛てた request の行として積み (`question`・`options`・`recommendation`・`raised_by`)、番号 `Q<n>` を出す。
  `options` は `{"label": <選択肢>, "description": <その選択肢の説明>}` の配列 (どちらも空白だけでない文。label は重ねない)、`recommendation` は選択肢の label の 1 つと逐語で同じ文か
  null。形に反すれば積まずに exit 1。合意・受け入れの判断を問うときは `decision_basis` に提示した版を記録する。
  CL の説明文の人が判断する件から積む問いは、任意の鍵 `item` に `{"cl": <CL の tracker の page の URL>, "number": <件の番号 (1 から)>}` を
  持つ。同じ `item` の問いが既にあれば、答えの有無によらず積まずに exit 1 (同じ件を重ねて積まない)。取り消した問いは数えない。
  件への答えの反映後に merge を問うときは `merge` に `{"cl": <CL の tracker の page の URL>, "head": <40 桁の小文字 SHA>}` を
  渡す。同じ `merge` の問いがあれば、問いの文や答え・取り消しの有無によらず、積まずにその番号を出す。
  同じ中身 (JSON) の問いが取り消されずにあれば、積まずにその問いの番号を出す (書けたかが分からないまま呼び直しても問いを重ねない)。
  満たす道が無い受け入れ条件の扱い (未達のまま進むか) を問う問いは、任意の鍵 `condition` にその条件の文を持つ。最新の goal 契約の
  `acceptance` の要素と逐語で一致しなければ積まずに exit 1
- `driver request <db> --to <対話セッションの名前> --file <依頼文の file>`: 対話用のセッションへの依頼の行を書き、行の番号を出す
- `driver human-request <db> [--issue <置き場>#<N>] --file <依頼文の file>`: 人に宛てた依頼の行 (人手でしか進まない作業) を書き、行の番号を出す。
  受け手は dashboard で、人が画面で確かめたと操作したときに acknowledgement が、応えたときに応える行 (このセッションに宛てた返答) が付く。
  `--issue` は依頼が指す issue で、同じ issue への依頼に応える行の無いもの (今の行に応える行も取り消しも無い依頼) があれば、書かずに exit 1。
  goal が受け入れ済みか取り下げなら、dashboard は終わった goal の対応待ちを出さず依頼が人に届かないので、書かずに exit 1
  (同じ中身を goal を進めるセッションの発話で人に伝える)
- `driver human-request-reply <db> dashboard:<行の番号> --reply-file <file>`: dashboard の人の応えの行から人に宛てた依頼の扱いが決まらない
  とき、人の文への返事の file (空は exit 1) を本文にした問い直しの行をその依頼に書き、行の番号を出す。header に、決まらなかった応えの行
  (`unresolved`) と、元の依頼が issue を指せば同じ `issue` を持つ。問い直しの行が依頼の今の行になり、依頼は応える行の無い依頼に戻る
  (dashboard の対応待ちに戻る)。元の行が依頼の今の行に応えた dashboard の人の応えでなければ exit 1。同じ元の問い直しの行が既にあれば、
  同じ返事なら書かずにその行の番号を出し (goal が終わった後でも)、違う返事なら exit 1。新しい行を書くときに goal が受け入れ済みか
  取り下げなら exit 1
- `driver human-report <db> <dashboard|driver>:<行の番号>`: issue を指す人に宛てた依頼への人の応えを、その issue の再判定へ渡す作業結果の報告として
  受領する。応えた依頼の版 (今の行) と応える行の参照を未処理の報告として保存し、保存できた後に同じ操作で応える行に acknowledgement を書く。
  保存できなければ acknowledgement を書かない。途中で止まっても、同じ引数で呼び直せば残りだけを書く (報告は重ならない)。stdout に
  `driver show` の `human_reports` と同じ形の 1 件を出す。依頼の今の行に応えた人の応えでないか、依頼が issue を指さなければ exit 1
- `driver human-report-handled <db> <dashboard|driver>:<行の番号> --file <file>`: 受領した報告を処理済みにする。file は処理済みと確かめた証拠の文
  (空は exit 1)。裁定と反映が tracker に揃ったかは、script は確かめず呼ぶ側が保証する。処理済みなら書かずに成功にする。受領していない応えは exit 1
- `driver evidence <db> --file <JSON>`: 受け入れ条件の証拠 (`condition`・`target`・`checked_at`・`fact`・`judgment`) を書く。`judgment` は
  `満たした`・`まだ満たしていない`・`満たす道が無い` のどれか。`condition` は最新の goal 契約の `acceptance` の要素と逐語で一致する文、
  `checked_at` は時差を持つ ISO 8601 の時刻にする。どれかに反するか、goal 契約が無ければ書かずに exit 1
- `driver event <db> (--text <文> | --file <file>)`: 起きたことを追記する。本文は `--text` の文か `--file` の file の中身
  CL の起動なら `--report-file <原本の絶対 path>` か `--report-agent <agent id>` を足し、起動の番号を受け取る。
  扱ったら `--handled-report <起動の番号>` を付けて追記する。show の events で起動の report_pending が false になる。
- `driver session-id <db> --id <session の id>`: goal を進める session の id を書く。記録が持つのは最後に書いた 1 つで、前の id と置き換わる
  (dashboard がその session の transcript を読む)。英数字・`-`・`_` でない id は exit 1
- `driver dm-reply <db> dashboard:<行の番号> --reply-file <file>`: direct message への返事の file (空は exit 1) を本文にした応える行を、その
  direct message に書き、行の番号を出す。応える行は 1 つの direct message に 1 つまでで、既にあるか、行が direct message でなければ exit 1
- `driver open-human-requests <db>`: 人に宛てた依頼と人に宛てた知らせのうち、dashboard が対応待ちに出しているものを JSON の配列で出す
  (今の行 `ref`・最初の行 `first`・`issue`・`at`・人が今の行を確かめたか `acknowledged`)。goal が受け入れ済みか取り下げなら、dashboard は終わった goal の対応待ちを
  出さないので、空の配列を出す
- `driver unread <db>`: goal を進めるセッションに宛てた行 (dashboard の答えと、対話用のセッションの知らせと、人に宛てた依頼への
  人の応えと、Command Message) のうち、acknowledgement の無いものを JSON の配列で出す。人の応えは `qid` も `qids` も持たず、`reply_to` に
  応える先の依頼の今の行 (`driver:<行の番号>`) を持つ。Command Message は `command` (`合意`・`受け入れ`・`差し戻し`) を持ち、`kind` が `command`。
  direct message は `kind` が `direct_message` で、`reply_to` を持たない
- `driver open-requests <db>`: 対話用のセッションへの依頼の行のうち、応える行 (知らせ) の無いものを、acknowledgement の有無に
  よらず JSON の配列で出す
- `driver close-request <db> <依頼の行の番号>`: 対話用のセッションが知らせの行を書けず、人が知らせの全文を goal を進めるセッションに
  伝えた依頼に、そのことを記す決まった文の知らせを応える行として書き、行の番号を出す。既に応える行のある依頼には書かない。人が伝えた全文は行に写さない (受け取った
  本文を agent が打ち直して行にしない)。goal を進めるセッションが自分に宛てた行なので、logbook の CLI が acknowledgement も
  書く (`unread` と `wait` に出さない)
- `driver close-request <db> <依頼の行の番号> --rehanded-to <渡し直した依頼の行の番号>`: 宛先の対話用のセッションが残っていない
  依頼を新しい依頼として渡し直したら、元の依頼に、渡し直した先の依頼の行の番号 (header の `rehanded_to` と本文) を持つ応える行を
  書く。渡し直した先が依頼の行でなければ exit 1
- `driver close-request <db> <依頼の行の番号> --questions-settled Q<n>...`: 宛先の対話用のセッションが残っておらず、依頼が挙げた問い
  (`--questions-settled` に番号をすべて並べる) に答えの無い問いが残っていない依頼に、そのことを記す決まった文の応える行 (header の
  `settled` に問いの番号) を書く。並べた問いに答えの無い問いがあれば exit 1。依頼の行は問いの番号を持たないので、script が確かめるのは
  並べた問いだけで、並べた問いが依頼の挙げた問いのすべてかは呼ぶ側が保証する
- `driver session-reply <db> --request <依頼の行の番号> --words-file <file>`: 人が goal を進めるセッションで言った、人に宛てた依頼への応えを、
  人の言葉の逐語で、その依頼の今の行に応える行として書き、行の番号を出す (dashboard を起こせないときと、人がセッションで応えたとき)。
  `--request` は依頼の最初の行か問い直しの行の番号。今の行に応える行か取り消しが既にあれば exit 1。人の応えが direct message で届いたときは
  `--words-file` に代えて `--from-dm dashboard:<行の番号>` を渡す。script がその direct message の文を逐語で本文にし、行の header の
  `from_direct_message` にその direct message を持たせる。direct message でない行と、言葉を既に写したか acknowledgement の付いた direct message は exit 1
- `driver session-answer <db> --question Q<n>... --words-file <file>`: 人が goal を進めるセッションで言った判断待ちへの答えを、
  人の言葉の逐語で書き、行の番号を出す (session で受けた答え)。`--question` には、その言葉が答える問いの番号をすべて並べる。
  問い 1 つなら問いの今の行に応える行に、2 つ以上を並べた行は、問いごとに分けず応える先も持たない一括の答えになる。goal を進める
  セッションが自分に宛てた行なので、logbook の CLI が acknowledgement も書く (`unread` と `wait` に出さない)。答えが direct message で
  届いたときは `--words-file` に代えて `--from-dm dashboard:<行の番号>` を渡す (`session-reply` と同じ)
- `driver reading <db> <dashboard|driver>:<行の番号> --question Q<n> (--option <n> | --unresolved) [--reply-file <file>]`: 一括の答えの行 (dashboard が
  「まとめて答える」で書いた行か、問いの番号を 2 つ以上持つ session で受けた答え) を問い 1 つに当てた読み (答えの当てはめ) を書き、行の番号を出す。
  `--option` は問いの選択肢の何番目 (1 から) かで、行には選択肢の文を逐語で写し、問いの今の行に応える行にする。選択肢が 1 つに
  決まらなければ `--unresolved` にし、元の一括の答えの行を `source` に持つ記録の行にする (問いは答えの無い問いのまま。dashboard の
  worklist に知らせとして出さないため message にしない)。その問いだけへの人の答え
  (問いの今の行に応えた dashboard の答えの行・知らせ・session で受けた答え) がある問いと、元の行が番号を持たない問いには書かずに
  exit 1。一括の答えの行に `--reply-file` を付けると exit 1。
  元が問い 1 つへの dashboard の答えの行 (問いの今の行に応えた行) なら、その行から答えが決まらなかったときの問い直しの行だけを書く:
  `--unresolved` と、人の文への返事の file `--reply-file` (空は exit 1) が要り、`--option` は exit 1。問い直しの行が問いの
  今の行になるので、それより前の行に応えた答えと当てはめは問いへの答えに数えず、問いは答えの無い問いに戻る。知らせと session で
  受けた答えは元にしない。問いの今の行に、読んでいない人の答え (acknowledgement の無い行) がほかにあれば exit 1。同じ元と問いの読みが既にあれば、同じ読み (選択肢と返事) なら書かずにその行の番号を出し、違う読みなら exit 1
- `driver relay <db> <dashboard|dialog|driver>:<行の番号> --out <file> --question-out <file> [--ack]`: 問い 1 つへの人の答え
  (dashboard の答えの行・知らせ・session で受けた答え) か、選択肢を持つ答えの当てはめの本文 (当てはめなら選択肢の文) を、`--out` の
  file へ逐語で写し、答えた問いの選択肢と推奨を `--question-out` の file へ JSON (`options` と `recommendation` は記録にある問いの
  値の逐語) で写す (答えを運ぶ役が本文を打ち直さないため)。file が既にあれば上書きする。stdout には、写した答えの file の絶対 path
  `file` と、答えの出典 `source` (`goal` は記録の file の名前から拡張子を除いた goal の識別子・`question` は問いの番号・`row` は
  写した行・`question_file` は選択肢と推奨を写した file の絶対 path。当てはめなら `bulk` に元の一括の答えの行) を JSON で出す。
  写せる行でないとき (問い直しの行より前の行に応えた答えと当てはめを含む) と、どちらかの
  file に書けないときは exit 1。`--ack` を付けると、2 つの file を写し終えた後に同じ操作で
  写した行に acknowledgement を書く (どちらかの file に書けなければ書かず、行は `unread` に残る)。`--ack` が無ければ記録は読むだけで、行は `unread` に残る。
  goal を進めるセッションが自分で書いた行 (session で受けた答え・答えの当てはめ) と、acknowledgement の付いた行に `--ack` を付けると、写さずに exit 1
- `driver cancel <db> (--question Q<n> | --request <依頼の行の番号>) --reason-file <file>`: 待つ理由の無くなった問いか、人に宛てた依頼を 1 つ
  取り消し、行の番号を出す。問いは答えの無い問いから、依頼は dashboard の対応待ちから外れる。取り消したことと理由は、取り消しの行から起きたこと (`events`) に組み立てる。
  理由の文が空・対象が無い・答えか応える行が既に付いている・既に取り消しているなら exit 1。どちらも logbook の取り消しの行 (宛先は dashboard) に書き、問いは問いの今の行を、依頼は依頼の今の行を取り消す (`--request` は依頼の最初の行か問い直しの行の番号)
- `driver ack <db> <dashboard|dialog>:<行の番号>...`: 読んだ行に acknowledgement を書く (既に付いている行には書かずに成功にする)。宛てた行でない行と、
  Command Message (`driver apply-command` で扱う) と、応える行の無い direct message (`driver dm-reply` で返事を書いてから ack する) は exit 1
- `driver wait <db> --session-pid <pid> [--held <dashboard|dialog>:<行の番号>...] [--interval <秒>]`: goal を進めるセッションに宛てた行のうち、
  acknowledgement が無く `--held` に無いものが 1 つでもあれば、それを 1 行ずつ出して exit 0 で終わる。無い間は何も出さずに待つ
  (起動した時点で既にある行でも終わるので、待っていない間に書かれた行を落とさない)。`--held` は、読んだが扱い終えずに
  acknowledgement を書かないでいる行で、それでは終わらない (`--held` は繰り返しても 1 つに並べても積み上がる)。記録が読めなくなったら exit 1。
  `--session-pid` は goal を進めるセッションの process の pid で、その process が無くなったら何も出さずに exit 0 で終わる (理由を stderr)
- `driver wait-ack <db> <依頼の行の番号> --timeout <秒>`: 依頼の行に対話用のセッションの acknowledgement か応える行が付けば exit 0、
  付かないまま時間が切れたら exit 3
- `driver show <db> [--question Q<n>]`: 行から組み立てた記録の全体を JSON で出す。goal を進めた session の id は、今の id `session_id` (最後に書いた id) と、
  記録が持つ id すべてを書かれた順に並べた `session_ids` (同じ id の書き直しは最初の位置の 1 つ) で出す。`conditions` は最新の goal 契約の受け入れ条件の順に、
  条件ごとの `condition`・今の判定 `judgment` (確かめた時刻の最も新しい証拠の判定。同じ時刻なら後に書いた証拠。証拠が無ければ null で未確認)・
  その条件の証拠 `evidence` (確かめた時刻の新しい順)・`満たす道が無い` を `満たした` と同じに数えるか `proceed_unmet` (その条件を
  `condition` に持つ取り消されていない問いに、問い 1 つへの人の答えがあるか)・今の判定を決めた証拠が goal が最後に進行中へ入った状態の行
  より前に書かれていればその行の遷移 (`合意` か `差し戻し`)、そうでなければ null の `unchecked_since` を持つ。`--question` を付けると、その問い 1 件
  (問い・選択肢と推奨・問いを上げた作業・問いの行の番号 `rows` (最後が今の行)・問い 1 つへの人の答え `answers`・問い直しの行より前の
  行に応えたので数えない人の答え `set_aside`・その問いを含む一括の答え `bulk`・システムの読み `readings` (`kind` は、一括の答えの行を
  元にした答えの当てはめが `bulk`、問い直しの行が `reply`。問い直しの行は人の文への返事を `reply` に、選択肢を
  持つ当てはめは応えた問いの行の番号を `on` に持つ)・問いの行より後の人の答えの行と問い直しの行を書かれた順に並べた `thread` (行ごとに
  `kind` (`human` か `reply`)・`from`・`ref`・`at`・`text`)・答えの無い問いか `open`) だけを出す。人に宛てた依頼 (`human_requests`) は
  依頼ごとに 1 件で、今の行 `ref`・最初の行 `first`・今の行に応える行 `response`・同じ形の `thread`・今の行が応える行の無い問い直しの行か
  `replied` を持つ。受領した作業結果の報告 (`human_reports`) は、裁定と照合する報告の参照 `source` (`<goal の識別子>/<応える行>`)・`issue`・
  応えた依頼の版 `request` とその文 `request_text`・応える行 `reply` とその文 `text`・未処理か `pending`・`acknowledged` を持つ。
  対話用のセッションへの依頼 (`requests`) は、受けた対話の参照先 `dialog_session` (`source`・`session_id`・書いた時刻 `at`。
  参照先の行が無ければ null) を持つ。
  無い問いは exit 1
- `driver close <db>`: goal の logbook を閉じる行を書き、行の参照を出す (既に閉じていれば閉じた行の参照)。閉じた後は、どの書き手も
  記録に書けない (受け入れ済みか取り下げの後に、goal を進める手順の最後の event と依頼を書き終えてから呼ぶ)
- `driver list <置き場の root>`: root の下の database file (`.db`) の記録を 1 件 1 行の JSON で出す (`path`・`state`、読めない file は
  `unreadable` に理由)

対話用のセッション (`dialog`):

- `dialog read <db> <依頼の行の番号>`: 依頼の宛先と依頼文を出す
- `dialog ack <db> <依頼の行の番号> --source <記録元>`: 依頼を読んだ acknowledgement を書く。既に付いていれば書かずに exit 1 (理由に「既にある」。読み終えた依頼を 2 度扱わない)。
  続けて、この対話の transcript の参照先 (記録元の種類と session の id) を対話用のセッションの記録の行に残す。`--source` は transcript-query の
  入力元の名前 (`claude` / `codex` / `agy`) で、id はその実行環境の環境変数から読む。参照先を取れないか書けないときも exit 0 で、理由を stderr に出す
- `dialog notice <db> --request <依頼の行の番号> [--question Q<n>] --file <知らせの file>`: 知らせを書く。人の答えを運ぶ知らせは
  `--question` に問いの番号を付け、file に人の言葉を逐語で書く。この知らせは問いの今の行に応える行になり、受けた依頼は閉じない。
  `--question` の無い知らせは、受けた依頼に応える行になり、依頼を閉じる (依頼が挙げた問いをすべて決めた後に書く)
- `dialog human-notice <db> --request <依頼の行の番号> --file <知らせの file>`: 人に宛てた知らせの行 (人がこのセッションに打つ 1 行) を書き、
  行の番号を出す。受け手は dashboard で、人が確かめたと操作したときに acknowledgement が付く。応える行は付かない。
  `--request` は、このセッションが受けた依頼の行 (画面に出す書き手の名前を、その宛先の名前から引く。その依頼に応える行が付くと、dashboard は知らせを出さなくなる)。
  その依頼に応える行が既にあるか、その依頼についての知らせが既にあれば、書かずに exit 1

exit code: 0 = 成功 / 1 = 記録の規則に反する操作か、読めない記録 (理由を stderr) / 2 = 引数の誤り /
3 = `wait-ack` の時間切れ。logbook の CLI が無いか契約の版が違うときも exit 1。

invariant:

1. 版の違う記録・記録でない file (driver の最初の記録の行が形の版 VERSION の meta でない file) は、読みも書きもせず exit 1 (読めたものとして扱わない)
2. 合意前でない goal の契約は書かない (合意の後は契約を書き換えない)。受け入れ条件は、空白だけでない文の重ならない list だけを書く
3. 状態の遷移は TRANSITIONS の表にあるものだけで、人が決める遷移は人の言葉が無ければ書かない
4. acknowledgement は読み手に宛てた行にだけ、1 つの行に 1 つまで書く
5. dashboard の答えと問いの番号を付けた知らせは、ある問いにだけ書く。答えの付いた問いにも書き、その問いの 2 つ目の答えの行になる
   (人が答え直すことと、別の経路で付いた答えの後に人が送ることがあるので、1 つの問いに複数を許す)。dashboard の答えは、
   `logbook worklist answer` で書く。「推奨で答える」の答えの行は推奨の選択肢を選んだ答え
   (本文と header の `option` が記録にある推奨の label の逐語) にし、推奨の無い問いには書かない。
   「全部を推奨で答える」は、渡された問いのうち答えの無い問いにだけ書く
6. `unread` と `wait` が挙げるのは goal を進めるセッションに宛てた行 (答えと知らせ) のうち acknowledgement の無いものだけで、
   `wait` は起動した時点で既にある行でも終わる (起こし直す前後に書かれた行を落とさない)
7. `create` は前の goal の記録を消さない (違う label の file か違う meta の記録があれば拒み、同じなら書けた行を書き直さない)。作りかけの file を置き場に残さない
8. 知らせが応える行 (受けた依頼か、人の答えを運ぶ知らせなら問いの今の行) は message の応える先に置き、header に置かない
9. 一括の答えは問いごとに分けず、応える先を持たない 1 行で持ち、それだけでは問いを答えの無い問いから外さない。答えの無い問いは、
   問いの今の行に、応える行も取り消しの行も無い問い。答えの当てはめは人の答えの行と別の行にし、選択肢の文は問いの選択肢の逐語に
   する。問い 1 つへの人の答えがある問いには、一括の答えの当てはめを書かない。問い直しの行は、問いの今の行に応えた dashboard の
   答えの行だけを元にし、人の文への返事を持つ。問い直しの行より前の行に応えた答えと当てはめは、問いへの答えに数えない
   (数えない答えは問いを上げた作業へ写さない)
10. 人に宛てた依頼と知らせの acknowledgement と、依頼に応える行は、dashboard の書き込み先に、人が画面で操作したときにだけ書く。
    例外は、人が goal を進めるセッションで言った応えで、そのセッションが人の言葉の逐語で自分の書き込み先に応える行を書く
    (`driver session-reply`)。応える行は、どちらの書き手のものも合わせて依頼の今の行 1 つに 1 つまで (どの経路も `--first-reply` か
    `logbook worklist reply` で書き、確かめと書き込みを CLI の 1 つの操作に置く)。dashboard は、応える行を書くときに
    acknowledgement が無ければ一緒に書く。知らせには応える行を書かない。対話用のセッションへの依頼を読む操作は、人に宛てた依頼を受け取らない。
    依頼の問い直しの行は、依頼の今の行に応えた dashboard の人の応えだけを元にし、人の文への返事を持ち、依頼を 1 件のまま今の行を替える
    (人に宛てた依頼の数に、問い直しの行を別に数えない)
11. Command Message は、dashboard が、今の状態がその言葉の指す遷移の元の状態にあり (合意は goal 契約の案があるときだけ)、画面に出した後に状態も契約の案も証拠も書き換わって
    いず、その goal に acknowledgement の無い Command Message が無いときにだけ書く。本文は、合意と受け入れでは決まった文、差し戻しでは
    人が入力した文 (空なら書かない) にする。goal を進めるセッションは、書かれた後に状態も契約の案も証拠も書き換わっていない Command Message
    だけを当て、当てるか当てなかったことを `command_ref` を持つ行に残した後に acknowledgement を書く。`command_ref` を持つ行がある
    Command Message には、当てる行も当てなかった行も書き足さない
12. 取り消しは、goal を進めるセッションだけが、答えの無い問いか応える行の無い人に宛てた依頼の 1 つの今の行に、理由の文を添えて 1 回だけ書く。
    取り消した問いは答えの無い問いから、取り消した依頼は dashboard の対応待ちから外れる。取り消した問いには、問い 1 つへの dashboard の
    答えと答えの当てはめを、取り消した依頼には応える行を書かない。一括の答えの行は取り消した問いの番号を持てるが、その問いには当てない。持つ問いがどれも取り消されていれば、行を書かない
13. direct message は、dashboard が進んでいる goal にだけ、応える先を持たない依頼として書く。goal を進めるセッションは、1 つの direct message に
    応える行を 1 つまで書き、acknowledgement は応える行を書いた後にだけ書く
14. 証拠は、判定を持ち、最新の goal 契約の受け入れ条件の 1 つを逐語で指し、時差を持つ確かめた時刻を持つものだけを書く。証拠は書き換えず、
    条件の今の判定は確かめた時刻の最も新しい証拠から組み立てる
15. 進行中から受け入れ待ちへは、受け入れ条件ごとの今の判定がすべて満たしたで、どの条件も今の判定を決めた証拠が、goal が最後に
    進行中へ入った状態の行 (合意か差し戻し) より後に書かれたときだけ進める。満たす道が無いの条件は、その条件を condition に持つ
    取り消されていない問いに、問い 1 つへの人の答えがあるときだけ満たしたと同じに数え、一括の答えと答えの当てはめは数えない。
    script が確かめるのは人の答えがあることだけで、答えの文が未達のまま進むことを述べているかは呼ぶ側が答えを読んでから保証する。
    goal が引く issue がすべて片付いたかと、片付いた後の確かめの証拠かも呼ぶ側が保証する。受け入れ条件の無い契約は拒まない
16. goal が引く issue の足し引きは、空白だけでない理由を持つものだけを書く
17. 書き直しで重ねてはならない行 (meta と初めの状態・問い・一括の答え・答えの当てはめ・問い直し) は冪等の鍵を渡して書き、同じ鍵の
    書き直しは新しい行を書かずに同じ行の番号を返す
18. 作業結果の報告は、issue を指す人に宛てた依頼の今の行に応えた人の応えだけを、応えた依頼の版と一緒に 1 回だけ保存する。
    acknowledgement は保存の後に書き、処理済みは保存した報告にだけ、確かめた証拠の文を添えて書く
19. 対話の参照先は、対話用のセッションが依頼に acknowledgement を新しく付けたときにだけ、依頼 1 つに 1 行まで `dialog` の記録の行に書く。
    goal を進めるセッションの `session_ids` には混ぜない。参照先を残せなくても、付けた acknowledgement は成功のまま返す
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, NamedTuple

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


session_pid = _load("swat_session_pid", HERE / "session-pid.py")

VERSION = "6"
# この script が読める logbook の CLI の契約の版 (`logbook version` の `contract`)
CONTRACT = 1
LOGBOOK_INSTALL = ("契約の版 1 の logbook の CLI が要る (https://github.com/swat9013/logbook の release のうち、"
                   "logbook version の contract が 1 のものを入れる)")
# goal の logbook の書き手 (書き込み先は書き手ごと)。driver と dialog は worklist の出し手、dashboard は worklist handler
ASKERS = ("driver", "dialog")
WORKLIST_HANDLER = "dashboard"
WRITERS = (*ASKERS, WORKLIST_HANDLER)
STATES = ("合意前", "進行中", "受け入れ待ち", "受け入れ済み", "取り下げ")
# (今の状態, 次の状態) → 遷移の名前と、人の言葉が要るか
TRANSITIONS = {
    ("合意前", "進行中"): ("合意", True),
    ("進行中", "受け入れ待ち"): ("証拠がそろった", False),
    ("受け入れ待ち", "受け入れ済み"): ("受け入れ", True),
    ("受け入れ待ち", "進行中"): ("差し戻し", True),
    ("合意前", "取り下げ"): ("取り下げ", True),
    ("進行中", "取り下げ"): ("取り下げ", True),
    ("受け入れ待ち", "取り下げ"): ("取り下げ", True),
}
# 進んでいる goal の状態 (遷移の元になる状態)。受け入れ済みと取り下げは終わった goal で、対応待ちを持たない
ACTIVE_STATES = tuple(s for s in STATES if any(src == s for src, _ in TRANSITIONS))
TRACKERS = ("gh", "glab", "other")
CONTRACT_KEYS = ("result", "acceptance", "invariants", "out_of_scope")
QUESTION_KEYS = ("question", "options", "recommendation", "raised_by")
# 問いの任意の鍵 condition (満たす道が無い受け入れ条件の扱いを問う問いの、その条件の文)
QUESTION_CONDITION = "condition"
# 問いの行の header に置く、問いの中身 (JSON の正規化) の sha256 (同じ問いの呼び直しを見分ける)
QUESTION_DIGEST = "digest"
# 問いの任意の鍵 item (CL の人が判断する件から積んだ問いの、CL の URL と件の番号) の鍵
ITEM_KEYS = ("cl", "number")
CL_URL_RE = re.compile(r"https?://\S+")
EVIDENCE_KEYS = ("condition", "target", "checked_at", "fact", "judgment")
# 証拠の判定。受け入れ条件の今の判定は、確かめた時刻の最も新しい証拠の判定 (証拠の無い条件は未確認)
MET = "満たした"
NOT_YET_MET = "まだ満たしていない"
NO_WAY_TO_MEET = "満たす道が無い"
JUDGMENTS = (MET, NOT_YET_MET, NO_WAY_TO_MEET)
# 証拠の無い条件の今の判定を人に示す語 (記録の値には None で持つ)
UNCHECKED = "未確認"
# logbook の message の種類 → この script の出力での行の kind (dashboard が書く人の答えは返答の message)
ROW_KIND = {"reply": "answer"}
# Command Message の言葉 → (遷移の元の状態, 先の状態, 本文の決まった文。差し戻しは人が入力した文なので None)
COMMANDS = {
    "合意": ("合意前", "進行中", "goal 契約に合意する"),
    "受け入れ": ("受け入れ待ち", "受け入れ済み", "goal を受け入れる"),
    "差し戻し": ("受け入れ待ち", "進行中", None),
}
assert all((src, dst) in TRANSITIONS for src, dst, _ in COMMANDS.values()), "Command Message の言葉は TRANSITIONS の遷移を指す"
# 人の合意と受け入れを待つ状態 → dashboard が出す待ちの種類 (差し戻しは受け入れの待ちの操作)
DECISION_WAITS = {"合意前": "合意", "受け入れ待ち": "受け入れ"}
assert all(COMMANDS[word][0] == src for src, word in DECISION_WAITS.items()), "待ちの種類は、その状態から送れる言葉"
# 記録の版に数える行: 人が合意か受け入れを決める材料 (状態・goal 契約の案・証拠)
WORK_KINDS = ("issue", "issue_plan", "issue_plan_ref")
BASIS_KINDS = ("state", "contract", "contract_withdrawn", "evidence", *WORK_KINDS)
# 版が変わったことを人に示す句 (拒否の理由と、当てなかった理由が使う)
CHANGED = "、goal の状態・契約の案・対象の作業・証拠のどれかが書き換わった"
ISSUE_REF_RE = re.compile(r"[^\s#]+#[0-9]+")
QUESTION_ID_RE = re.compile(r"Q([0-9]+)")
# 問いの行の header に置く鍵 (本文は問いの文。問いの番号 qid と、任意の item も header に置く)
QUESTION_HEADER_KEYS = ("options", "recommendation", "raised_by")
DECISION_BASIS = "decision_basis"
# この script の出力での、システムの読みの種類: 一括の答えの行を問い 1 つに当てた答えの当てはめ / 問い 1 つへの答えから決まらず書いた問い直しの行 (人の文への返事)
READING_BULK = "bulk"
READING_REPLY = "reply"
# thread (問いか人に宛てた依頼の、最初の行より後の行の列) の行の種類: 人の答えか応えの行 / 問い直しの行 (人の文への返事)
THREAD_HUMAN = "human"
THREAD_REPLY = "reply"
# direct message の行の header の印 (dashboard が人の自由な文を goal を進める役に宛てて書いた依頼の行)
DIRECT_MESSAGE = "direct_message"
# 決まらなかったことを記した答えの当てはめの本文
BULK_UNDECIDED = "一括の答えから、問い {} の選択肢が 1 つに決まらなかった"


class RecordError(Exception):
    """記録の規則に反する操作か、読めない記録。message が理由。logbook の CLI の拒否 (exit 1) も同じ型で受け、`code` に CLI の
    error の名前 (`key_conflict` など) を持つ。遷移の拒否を呼び出し元で扱う場合も code を付ける。"""

    def __init__(self, message: str = "", code: str | None = None):
        super().__init__(message)
        self.code = code


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_logbook_checked = False


def _run(argv: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(argv, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise RecordError(f"logbook の CLI が無い。{LOGBOOK_INSTALL}") from None


def check_logbook() -> None:
    """`logbook version` で CLI の有無と契約の版を、呼ぶたびに確かめる (長く動く dashboard が、起動後に CLI が消えたか替わったかを読み直すため)。
    無いか版が CONTRACT でなければ、導入を案内して RecordError。"""
    done = _run(["logbook", "version"])
    try:
        contract = json.loads(done.stdout).get("contract") if done.returncode == 0 else None
    except (json.JSONDecodeError, AttributeError):
        contract = None
    if contract != CONTRACT:
        raise RecordError(f"logbook の CLI の契約の版が {CONTRACT} でない (今の版: {contract})。{LOGBOOK_INSTALL}")


def _require_logbook() -> None:
    """check_logbook を process ごとに 1 回だけ行う (subcommand ごとに 1 回起動する script の口)。"""
    global _logbook_checked
    if _logbook_checked:
        return
    check_logbook()
    _logbook_checked = True


def _cli(*args: object, files: dict[str, str] | None = None, header: dict | None = None, timeout_ok: bool = False) -> dict | None:
    """logbook の CLI を 1 回呼び、stdout の JSON を返す。

    files は option (`--file` など) → 中身で、中身を一時 file に書いて path を渡す。header は `--header-file` に渡す object。
    exit 1 と 2 は stderr の最後の行 (exit 1 は `{"error", "message"}` の JSON) の理由で RecordError にする。timeout_ok なら、
    exit 3 (待つ操作の時間切れ) に None を返す。"""
    _require_logbook()
    argv = ["logbook", *map(str, args)]
    with tempfile.TemporaryDirectory(prefix="goal-record-") as tmp:
        given = {**(files or {}), **({"--header-file": json.dumps(header, ensure_ascii=False)} if header else {})}
        for i, (option, text) in enumerate(given.items()):
            path = Path(tmp) / str(i)
            path.write_text(text, encoding="utf-8")
            argv += [option, str(path)]
        done = _run(argv)
    if done.returncode == 0:
        return json.loads(done.stdout)
    if done.returncode == 3 and timeout_ok:
        return None
    last = (done.stderr.strip().splitlines() or [f"logbook が exit {done.returncode} で終わった"])[-1]
    try:
        failed = json.loads(last)
        reason, code = failed["message"], failed.get("error")
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
        reason, code = last, None
    raise RecordError(reason, code)


class Record:
    """開いた goal の記録 (logbook の file) の handle。`logbook rows` の読みを 1 回分持ち、書いた後に読むときだけ読み直す。"""

    def __init__(self, db: Path):
        self.db = db
        self._rows: list[dict] | None = None

    def close(self) -> None:
        """dashboard が contextlib.closing で包むための口 (開いたままの資源は持たない)。"""

    @property
    def rows(self) -> list[dict]:
        """logbook の行の JSON (CLI の契約の「行の JSON」) を、書き手の名前の順・書き込み先の中の番号の順に。"""
        if self._rows is None:
            self._rows = sorted(_cli("rows", self.db)["rows"], key=lambda r: (r["writer"], r["id"]))
        return self._rows

    def write(self, *args: object, **kwargs) -> dict:
        """書く subcommand を呼び、次の読みで読み直す。"""
        try:
            return _cli(*args, **kwargs)
        finally:
            self._rows = None


MESSAGE_KINDS = ("request", "notice", "reply", "cancel")


def _pair(ref: str) -> tuple[str, int]:
    writer, _, number = ref.rpartition(":")
    return writer, int(number)


def _ref_of(target: tuple[str, int]) -> str:
    return f"{target[0]}:{target[1]}"


def _messages(conn: Record, writer: str | None = None, recipient: str | None = None) -> list[dict]:
    """message と取り消しの行 (書き手の名前の順、番号の順)。writer・recipient で書き手・宛先を絞る。"""
    return [r for r in conn.rows if r["kind"] in MESSAGE_KINDS
            and (writer is None or r["writer"] == writer) and (recipient is None or r["to"] == recipient)]


def _acknowledged(conn: Record, reader: str) -> set[tuple[str, int]]:
    """reader が acknowledgement を書いた行。"""
    return {_pair(r["acks"]) for r in conn.rows if r["kind"] == "ack" and r["writer"] == reader}


def _replied(conn: Record) -> set[tuple[str, int]]:
    """応える行を持つ行。"""
    return {_pair(r["reply_to"]) for r in conn.rows if r["kind"] in ("request", "notice", "reply") and r["reply_to"]}


def _unread(conn: Record, reader: str) -> list[dict]:
    """reader に宛てた message のうち、reader の acknowledgement の無いもの。"""
    done = _acknowledged(conn, reader)
    return [m for m in _messages(conn, recipient=reader) if m["kind"] != "cancel" and (m["writer"], m["id"]) not in done]


def _key(args: list, key: str | None) -> list:
    return [*args, "--key", key] if key else args


def _post(conn: Record, writer: str, to: str, kind: str, text: str, header: dict | None = None,
          reply_to: tuple[str, int] | None = None, *, first_reply: bool = False, key: str | None = None) -> int:
    """`logbook post` で message を書き、書き込み先の中の番号を返す。宛先が書き手自身なら、CLI が acknowledgement も書く。"""
    args = ["post", conn.db, "--from", writer, "--to", to, "--kind", kind]
    if reply_to is not None:
        args += ["--reply-to", _ref_of(reply_to)]
    if first_reply:
        args.append("--first-reply")
    return _pair(conn.write(*_key(args, key), files={"--file": text}, header=header)["ref"])[1]


def _ack(conn: Record, reader: str, targets: list[tuple[str, int]]) -> list[str]:
    """reader の acknowledgement を書き、既に付いていた行の ref を返す (CLI の `ack` の冪等。既に付いた行には書かない)。"""
    return conn.write("ack", conn.db, *map(_ref_of, targets), "--reader", reader)["already"]


def _handler_ack(conn: Record, targets: list[tuple[str, int]]) -> None:
    """dashboard (worklist handler) の acknowledgement を `logbook worklist ack` で書く。既に付いた行には書かない。"""
    conn.write("worklist", "ack", conn.db, *map(_ref_of, targets))


def _cancel(conn: Record, target: tuple[str, int], reason: str) -> int:
    """goal を進めるセッションが、自分の依頼 target を取り消しの行で閉じる。"""
    return _pair(conn.write("cancel", conn.db, _ref_of(target), "--from", "driver", files={"--file": reason})["ref"])[1]


def _worklist(conn: Record, op: str, *args: object, files: dict[str, str], header: dict | None = None, key: str | None = None) -> int:
    """`logbook worklist <op>` で書き、書いた行の番号を返す。"""
    return _pair(conn.write(*_key(["worklist", op, conn.db, *args], key), files=files, header=header)["ref"])[1]


def connect(db: Path) -> Record:
    """版を確かめた記録を開く (`logbook rows` を 1 回読む)。logbook として読めない・driver の最初の記録の行が形の版 6 の meta でない
    file と、作りかけの記録 (driver の記録の行が無いか、meta の後に状態の行が無い。`create` を同じ引数で呼び直せば続きを書く) は RecordError。
    形の版 5 以前の記録 (logbook でない SQLite の file) は CLI が `not_logbook` で拒むので、その理由を「記録の形の版が違うか、goal の記録でない」と読む。"""
    if not db.is_file():
        raise RecordError(f"記録の file が無い: {db}")
    conn = Record(db)
    try:
        read = rows(conn)
    except RecordError as e:
        if e.code == "not_logbook":
            raise RecordError(f"記録の形の版が違うか、goal の記録でない ({db}: logbook として読めない: {e}。読める版は {VERSION})") from e
        raise RecordError(f"goal の記録として読めない ({db}: {e})") from e
    resume = "driver create を同じ引数で呼び直すと続きを書く"
    if not read:
        raise RecordError(f"作りかけの記録 ({db}: driver の記録の行が 1 つも無い。{resume})")
    first = read[0]
    if first.get("kind") != "meta" or first.get("version") != VERSION:
        raise RecordError(f"記録の形の版が違う ({db}: {first.get('version', '版なし')}。読める版は {VERSION})")
    if not any(r.get("kind") == "state" for r in read):
        raise RecordError(f"作りかけの記録 ({db}: meta の後に goal の状態の行が無い。{resume})")
    return conn


def create(db: Path, issue_repo: str, cl_repo: str, tracker: str) -> None:
    """goal の記録を worklist の logbook として作り (出し手は driver と dialog、handler は dashboard、label は goal の識別子)、
    driver の最初の記録の行に meta を、続けて初めの状態の行を書く。どの行も冪等の鍵を持つので、同じ引数で呼び直せば、書けた分を飛ばして
    残りを書く (作りかけの file を置き場に残さないのは logbook の CLI が持つ)。違う出し手・label の file か、違う meta の記録が既にあれば RecordError。"""
    _cli("worklist", "create", db, *(a for w in ASKERS for a in ("--asker", w)), "--handler", WORKLIST_HANDLER, "--label", db.stem)
    conn = Record(db)
    _record(conn, "meta", {"version": VERSION, "issue_repo": issue_repo, "cl_repo": cl_repo, "tracker": tracker}, key="meta")
    _record(conn, "state", {"state": "合意前"}, key="create")


def _record(conn: Record, kind: str, body: dict, key: str | None = None, *, writer: str = "driver") -> int:
    """writer の記録の行 (header に kind と欄、本文は kind の名前) を書く。goal の状態の行は driver が書く。"""
    args = _key(["record", conn.db, "--from", writer], key)
    return _pair(conn.write(*args, files={"--file": kind}, header={"kind": kind, **body})["ref"])[1]


def append(conn: Record, kind: str, body: dict) -> int:
    """goal の状態の行を書く (goal を進めるセッションだけ)。"""
    return _record(conn, kind, body)


def rows(conn: Record, kind: str | None = None) -> list[dict]:
    """goal の状態の行 (driver の記録の行) を、header の欄を開いた形 `{id, at, kind, ...}` で書いた順に。kind で種類を絞る。"""
    read = [{"id": r["id"], "at": r["at"], **r["header"]} for r in conn.rows if r["writer"] == "driver" and r["kind"] == "record"]
    return [r for r in read if kind is None or r.get("kind") == kind]


def _row(m: dict, row_qid: dict[int, str] | None = None) -> dict:
    """logbook の message を、この script が出す行の形 (書き手・番号・header の欄・文面の `text`) にする。

    header の `qid`・`to` が文字列でない行は、header を捨てて `malformed` に理由を付けて返す (行は残り、読み手が扱いを決める)。
    row_qid (問いの行の番号 → 問いの番号) を渡すと、問いの行に応える行に、その問いの番号を `qid` として足す。"""
    header = m["header"]
    qids = header.get("qids", [])
    if not all(isinstance(header.get(k, ""), str) for k in ("qid", "to")) or not (
            isinstance(qids, list) and all(isinstance(q, str) for q in qids)) or (
            "command" in header and not _is_command(m)):
        header = {"malformed": "header が goal の記録の形でない"}
    kind = "command" if _is_command(m) else "direct_message" if _is_direct_message(m) else ROW_KIND.get(m["kind"], m["kind"])
    out = {
        **header, "text": m["body"],
        "table": m["writer"], "id": m["id"], "at": m["at"], "kind": kind, "reply_to": m["reply_to"],
    }
    target = _question_target(m, row_qid) if row_qid else None
    if target is not None:
        out["qid"] = row_qid[target]
    return out


def _is_question_row(m: dict) -> bool:
    """goal を進めるセッションが dashboard に宛てて書いた問いの行 (問いの行か、問い直しの行) か。"""
    return (m["writer"] == "driver" and m["to"] == "dashboard" and m["kind"] == "request"
            and isinstance(m["header"].get("qid"), str))


def _question_rows(conn: Record) -> dict[str, list[dict]]:
    """問いの番号 → その問いの行 (問いの行と、その後の問い直しの行) を書いた順に。最後が問いの今の行。"""
    out: dict[str, list[dict]] = {}
    for m in _messages(conn, writer="driver", recipient="dashboard"):
        if _is_question_row(m):
            out.setdefault(m["header"]["qid"], []).append(m)
    return out


def _row_qid(conn: Record) -> dict[int, str]:
    """問いの行の番号 → 問いの番号。"""
    return {m["id"]: qid for qid, ms in _question_rows(conn).items() for m in ms}


def _question_target(m: dict, row_qid: dict[int, str]) -> int | None:
    """行 m が応える問いの行の番号。問いの行に応えていなければ None。"""
    if not m["reply_to"]:
        return None
    writer, _, number = m["reply_to"].partition(":")
    return int(number) if writer == "driver" and int(number) in row_qid else None


def _current_row(conn: Record, qid: str) -> tuple[str, int]:
    """問い qid の今の行 (問い直しの行があれば最後の問い直しの行)。問いが無ければ RecordError。"""
    found = _question_rows(conn).get(qid)
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return "driver", found[-1]["id"]


def _question_defs(conn: Record) -> list[dict]:
    """問いごとに、問いの文・選択肢と推奨・問いを上げた作業と、その問いの行の番号 (`rows`。最後が今の行)。"""
    out = []
    for qid, ms in _question_rows(conn).items():
        first = ms[0]
        q = {"id": first["id"], "at": first["at"], "kind": "question", "qid": qid, "question": first["body"],
             **{k: first["header"].get(k) for k in QUESTION_HEADER_KEYS}, "rows": [m["id"] for m in ms]}
        for key in ("item", "merge", DECISION_BASIS):
            if key in first["header"]:
                q[key] = first["header"][key]
        q[QUESTION_CONDITION] = first["header"].get(QUESTION_CONDITION)
        out.append(q)
    return out


def _is_command(m: dict) -> bool:
    """dashboard が goal を進めるセッションに宛てて書いた Command Message か (header の言葉と記録の版が形どおりか)。"""
    h = m["header"]
    return (m["writer"] == "dashboard" and m["to"] == "driver" and m["kind"] == "reply" and h.get("command") in COMMANDS
            and isinstance(h.get("basis"), int) and not isinstance(h.get("basis"), bool))


def current_state(conn: Record) -> str:
    return _state_of(rows(conn))


def _changes_work(row: dict) -> bool:
    return row["kind"] in WORK_KINDS and (row["kind"] != "issue_plan" or bool(row["issue_plan"]))


def _state_of(read: list[dict]) -> str:
    last = next(r for r in reversed(read) if r["kind"] == "state" or _changes_work(r))
    # 作業を記録する一行で前の待ちを失効させる。途中で止まっても待ちに戻らない。
    state = next(r["state"] for r in reversed(read) if r["kind"] == "state")
    return "進行中" if state == "受け入れ待ち" and _changes_work(last) else state


def _require_keys(body: object, keys: tuple[str, ...], what: str) -> dict:
    if not isinstance(body, dict) or any(k not in body for k in keys):
        raise RecordError(f"{what} の JSON は鍵 {', '.join(keys)} を持つ object にする")
    return {k: body[k] for k in keys}


def set_contract(conn: Record, contract: object, plan: list[dict] | None = None) -> None:
    """goal 契約の案を書く。受け入れ条件 (acceptance) が、空白だけでない文の重ならない (前後の空白を除いて比べる) list でなければ
    書かずに RecordError (証拠と問いは条件を文の逐語で指すので、文でない要素・重なる文があると条件を 1 つに決められない)。"""
    body = _require_keys(contract, CONTRACT_KEYS, "goal 契約")
    acceptance = body["acceptance"]
    if (not isinstance(acceptance, list) or not all(isinstance(c, str) and c.strip() for c in acceptance)
            or len({c.strip() for c in acceptance}) != len(acceptance)):
        raise RecordError(f"goal 契約の受け入れ条件 (acceptance) は、空白だけでない文の重ならない list にする: {acceptance!r}")
    state = current_state(conn)
    if state != "合意前":
        raise RecordError(f"goal 契約は合意前の間だけ書ける (今の状態: {state})。欄を変えるなら取り下げて新しい goal にする")
    if plan is not None:
        _check_outside_refs(plan, rows(conn))
        body["issue_plan"] = plan
    _record(conn, "contract", body)


def withdraw_contract(conn: Record) -> None:
    """合意前の案を合意の対象から外す。既に案が無ければ追記しない。"""
    if current_state(conn) != "合意前":
        raise RecordError("goal 契約の案を引っ込められるのは合意前だけ")
    if _current_contract(rows(conn)) is not None:
        _record(conn, "contract_withdrawn", {})


def _current_contract(read: list[dict]) -> dict | None:
    last = next((r for r in reversed(read) if r["kind"] in ("contract", "contract_withdrawn")), None)
    return last if last is not None and last["kind"] == "contract" else None


def _acceptance_of(read: list[dict]) -> list[str] | None:
    """読んだ行のうち最新の goal 契約の受け入れ条件。契約が無ければ None。"""
    contract = _current_contract(read)
    return contract["acceptance"] if contract is not None else None


def _acceptance_condition(read: list[dict], condition: object, what: str) -> str:
    """condition が最新の goal 契約の受け入れ条件の 1 つと逐語で一致すれば、それを返す。契約が無いか一致しなければ RecordError。"""
    acceptance = _acceptance_of(read)
    if acceptance is None:
        raise RecordError(f"goal 契約が無いので、{what}を受け入れ条件に照らせない")
    if not isinstance(condition, str) or condition not in acceptance:
        raise RecordError(f"{what}が、goal 契約の受け入れ条件のどれとも逐語で一致しない: {condition}")
    return condition


def _checked_at(value: object) -> datetime:
    """証拠の確かめた時刻を、時差を持つ ISO 8601 の時刻として読む。読めないか時差が無ければ RecordError。"""
    try:
        at = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        at = None
    if at is None:
        raise RecordError(f"証拠の確かめた時刻 (checked_at) を ISO 8601 の時刻として読めない: {value}")
    if at.utcoffset() is None:
        raise RecordError(f"証拠の確かめた時刻 (checked_at) が時差を持たない (例: 2026-12-02T10:00:00+09:00): {value}")
    return at


def add_evidence(conn: Record, evidence: object) -> int:
    """受け入れ条件の証拠を書く。鍵がそろわない・判定が JUDGMENTS のどれでもない・条件が最新の goal 契約の受け入れ条件と
    逐語で一致しない (契約が無いときも)・確かめた時刻が時差を持つ ISO 8601 の時刻でなければ、書かずに RecordError。"""
    body = _require_keys(evidence, EVIDENCE_KEYS, "証拠")
    if body["judgment"] not in JUDGMENTS:
        raise RecordError(f"証拠の判定 (judgment) が、{'・'.join(JUDGMENTS)} のどれでもない: {body['judgment']}")
    _checked_at(body["checked_at"])
    _acceptance_condition(rows(conn), body["condition"], "証拠の条件 (condition)")
    return _record(conn, "evidence", body)


def change_issue(conn: Record, op: str, ref: str, reason: str) -> int:
    """goal が引く issue を足し引きした行を書く。理由が空白だけなら書かずに RecordError。"""
    if not reason.strip():
        raise RecordError("issue を足し引きする理由が空。分かった事実と、事実が分かった issue か CL の ID を書く")
    read = rows(conn)
    if _state_of(read) not in ("進行中", "受け入れ待ち"):
        raise RecordError("issue の登録は合意後の進行中か受け入れ待ちに変える")
    if op == "add" and any(e["ref"] is not None and issue_key(e["ref"]) == issue_key(ref)
                           for p in _issue_plans(read) for e in p["entries"] if e["op"] == "outside"):
        raise RecordError(f"{ref} は goal の外で追う参照")
    return append(conn, "issue", {"op": op, "ref": ref, "reason": reason})


def issue_key(ref: str) -> str:
    repo, _, number = ref.rpartition("#")
    return f"{repo}#{number.lstrip('0') or '0'}"


def _latest_issue_changes(read: list[dict]) -> dict[str, dict]:
    return {issue_key(r["ref"]): r for r in read if r["kind"] == "issue"}


def _plan_entries(value: object) -> list[dict]:
    """起票・登録の予定。参照の無い項目は、理由に起票する作業を書く。"""
    if not isinstance(value, list):
        raise RecordError("issue 登録予定は JSON の list にする")
    entries = []
    for item in value:
        entry = _require_keys(item, ("op", "reason"), "issue 登録予定")
        ref = item.get("ref")
        if (entry["op"] not in ("add", "remove", "outside")
                or not isinstance(entry["reason"], str) or not entry["reason"].strip()
                or (ref is None and entry["op"] == "remove")
                or (ref is not None and (not isinstance(ref, str) or not ISSUE_REF_RE.fullmatch(ref)))):
            raise RecordError(f"issue 登録予定の操作・理由・参照が不正: {item}")
        entries.append({**entry, "ref": ref})
    refs = [issue_key(e["ref"]) for e in entries if e["ref"] is not None]
    if len(set(refs)) != len(refs):
        raise RecordError("同じ issue を複数の予定に使えない")
    return entries


def _issue_plans(read: list[dict]) -> list[dict]:
    """合意された案と合意後の予定を、起票済みの参照と照合の結果と一緒に復元する。"""
    states = [r for r in read if r["kind"] == "state"]
    contract = _current_contract(read)
    sources = [r for r in read if r["kind"] == "issue_plan"]
    if contract and contract.get("issue_plan") and any(r.get("transition") == "合意" for r in states):
        sources.insert(0, contract)
    bound = {}
    for r in read:
        if r["kind"] == "issue_plan_ref":
            bound[r["plan"], r["item"]] = r["ref"]
            if "swap_with" in r:
                bound[r["plan"], r["swap_with"]] = r["previous_ref"]
    completed = {r["plan"] for r in read if r["kind"] == "issue_plan_done"}
    return [
        {"id": r["id"], "complete": not r["issue_plan"] or r["id"] in completed,
         **({"send_back": r["send_back"]} if "send_back" in r else {}),
         "entries": [{**entry, "ref": bound.get((r["id"], n), entry["ref"])}
                     for n, entry in enumerate(r["issue_plan"], 1)]}
        for r in sources
    ]


def _check_outside_refs(entries: list[dict], read: list[dict]) -> None:
    latest = _latest_issue_changes(read)
    inside = {ref for ref, r in latest.items() if r["op"] == "add"}
    inside.update(issue_key(e["ref"]) for e in entries if e["op"] == "add" and e["ref"] is not None)
    for e in entries:
        if e["op"] == "outside" and e["ref"] is not None and issue_key(e["ref"]) in inside:
            raise RecordError(f"{e['ref']} は goal 内の作業を持つ。外で追う確認には独立した issue が要る")


def _pending_send_back(read: list[dict]) -> dict | None:
    state = next(r for r in reversed(read) if r["kind"] == "state")
    if state.get("transition") != "差し戻し":
        return None
    if any(r["kind"] == "issue_plan" and r.get("send_back") == state["id"] for r in read):
        return None
    return state


def change_issue_plan(conn: Record, plan_file: str | None, bind: list[int] | None,
                      ref: str | None, complete: int | None, *,
                      replace_ref: str | None = None, send_back: int | None = None,
                      swap_with: int | None = None) -> int:
    if (bind is None) != (ref is None):
        raise RecordError("--bind と --ref は一緒に使う")
    if replace_ref is not None and bind is None:
        raise RecordError("--replace-ref は --bind と一緒に使う")
    if swap_with is not None and replace_ref is None:
        raise RecordError("--swap-with は --replace-ref と一緒に使う")
    if send_back is not None and plan_file is None:
        raise RecordError("--send-back は --file と一緒に使う")
    read = rows(conn)
    if _state_of(read) not in ("進行中", "受け入れ待ち"):
        raise RecordError("issue 登録予定は合意後の進行中か受け入れ待ちに扱う")
    plans = _issue_plans(read)
    entries = [e for p in plans for e in p["entries"] if not p["complete"] or e["op"] == "outside"]
    if plan_file is not None:
        new = _plan_entries(_read_json(plan_file))
        if not new and send_back is None:
            raise RecordError("issue 登録予定が空")
        if send_back is not None:
            existing = next((r for r in read if r["kind"] == "issue_plan" and r.get("send_back") == send_back), None)
            if existing and existing["issue_plan"] == new:
                return existing["id"]
            pending = _pending_send_back(read)
            if pending is None or pending["id"] != send_back:
                raise RecordError("その差し戻しは予定の保存を待っていない")
        else:
            existing = next((p for p in read if p["kind"] == "issue_plan" and p["issue_plan"] == new
                             and any(q["id"] == p["id"] and not q["complete"] for q in plans)), None)
            if existing:
                return existing["id"]
        _check_outside_refs(entries + new, read)
        body = {"issue_plan": new}
        if send_back is not None:
            body["send_back"] = send_back
        key = f"issue-plan-send-back:{send_back}" if send_back is not None else None
        return _record(conn, "issue_plan", body, key=key)

    plan_id = bind[0] if bind else complete
    plan = next((p for p in plans if p["id"] == plan_id), None)
    if plan is None:
        raise RecordError(f"issue 登録予定 {plan_id} が無い")
    if bind:
        item = bind[1]
        if not 1 <= item <= len(plan["entries"]):
            raise RecordError("予定にその項目番号が無い")
        entry = plan["entries"][item - 1]
        target = issue_key(ref)
        previous = issue_key(replace_ref) if replace_ref is not None else None
        current = issue_key(entry["ref"]) if entry["ref"] is not None else None
        if swap_with is not None and (swap_with == item or not 1 <= swap_with <= len(plan["entries"])):
            raise RecordError("--swap-with には同じ予定内の別の項目番号を指定する")
        other = plan["entries"][swap_with - 1] if swap_with is not None else None
        other_ref = issue_key(other["ref"]) if other and other["ref"] is not None else None
        if current == target and (other is None or other_ref == previous):
            return plan["id"]
        if plan["complete"]:
            raise RecordError("照合済みの予定の参照は変えられない")
        if current != previous:
            raise RecordError("予定の参照は既に決まっている" if previous is None else
                              "--replace-ref が現在の結び付けと一致しない")
        if other is not None and other_ref != target:
            raise RecordError("--ref が交換相手の現在の参照と一致しない")
        replacements = {item: ref}
        if other is not None:
            replacements[swap_with] = entry["ref"]
        latest = _latest_issue_changes(read)
        proposed = []
        for n, old_entry in enumerate(plan["entries"], 1):
            if n not in replacements:
                proposed.append(old_entry)
                continue
            old_ref = old_entry["ref"]
            change = latest.get(issue_key(old_ref)) if old_ref is not None else None
            binding_id = next((r["id"] for r in reversed(read) if r["kind"] == "issue_plan_ref"
                               and r["plan"] == plan_id and n in (r["item"], r.get("swap_with"))), plan_id)
            if change and change["id"] > binding_id and change["op"] == old_entry["op"]:
                raise RecordError("旧参照への登録を取り消してから結び付けを訂正する")
            proposed.append({**old_entry, "ref": replacements[n]})
        retained = [e for p in plans if p["id"] != plan_id for e in p["entries"]
                    if not p["complete"] or e["op"] == "outside"]
        _check_outside_refs(retained + proposed, read)
        _plan_entries(proposed)
        body = {"plan": plan_id, "item": item, "ref": ref}
        if other is not None:
            body.update(swap_with=swap_with, previous_ref=entry["ref"])
        return _record(conn, "issue_plan_ref", body)
    if plan["complete"]:
        return plan["id"]
    latest = _latest_issue_changes(read)
    _plan_entries(plan["entries"])
    _check_outside_refs(entries, read)
    for item, entry in enumerate(plan["entries"], 1):
        change = latest.get(issue_key(entry["ref"])) if entry["ref"] is not None else None
        if entry["ref"] is None or (entry["op"] != "outside" and
                (change is None or any(change[k] != entry[k] for k in ("op", "reason")))):
            raise RecordError(f"issue 登録予定 {plan_id} の {item} 件目が未反映: {entry['reason']}")
    return _record(conn, "issue_plan_done", {"plan": plan_id})


def acceptance_status(read: list[dict], questions: list[dict]) -> list[dict]:
    """最新の goal 契約の受け入れ条件の順に、条件ごとの今の判定を組み立てる (契約が無ければ空)。

    `judgment` は確かめた時刻 (時刻として比べる) が最も新しい証拠の判定で、同じ時刻なら後に書いた証拠の判定。証拠が無ければ
    None (未確認)。`evidence` はその条件の証拠を確かめた時刻の新しい順に。`proceed_unmet` は、今の判定が満たす道が無いで、
    その条件を condition に持つ取り消されていない問いに、問い 1 つへの人の答え (問いの今の行に応えた dashboard の答え・知らせ・
    session で受けた答え) があるか (受け入れ待ちへ進む判定で、満たしたと同じに数える)。一括の答えと答えの当てはめは人の答えに数えない。
    `unchecked_since` は、今の判定を決めた証拠が、最後に進行中へ入った遷移か、それ以降の対象作業の変更より前なら、その理由。
    証拠が無い・進行中へ入った状態の行が無い・証拠が後に書かれたなら None。"""
    entered = next((r for r in reversed(read) if r["kind"] == "state" and r["state"] == "進行中"), None)
    work = next((r for r in reversed(read) if _changes_work(r)), None)
    if entered is not None and work is not None and work["id"] > entered["id"]:
        entered = {**work, "transition": "対象作業の変更"}
    by_condition: dict[str, list[dict]] = {}
    for r in read:
        if r["kind"] == "evidence":
            by_condition.setdefault(r["condition"], []).append(r)
    settled = {q[QUESTION_CONDITION] for q in questions if q.get(QUESTION_CONDITION) and q["answers"] and not q["canceled"]}
    out = []
    for condition in _acceptance_of(read) or []:
        evidence = sorted(by_condition.get(condition, []), key=lambda e: (_checked_at(e["checked_at"]), e["id"]), reverse=True)
        judgment = evidence[0]["judgment"] if evidence else None
        stale = bool(evidence) and entered is not None and evidence[0]["id"] < entered["id"]
        out.append({"condition": condition, "judgment": judgment, "evidence": evidence,
                    "proceed_unmet": judgment == NO_WAY_TO_MEET and condition in settled,
                    "unchecked_since": entered["transition"] if stale else None})
    return out


def _unmet_conditions(conn: Record) -> list[str]:
    """受け入れ待ちへ進めない条件を、条件と今の判定の文で。進めないのは、今の判定が満たしたでなく満たしたと同じにも数えない条件と、
    `unchecked_since` を持つ条件 (その遷移の後に確かめていない)。"""
    read = rows(conn)
    out = []
    for c in acceptance_status(read, _questions(conn)):
        why = c["judgment"] or UNCHECKED
        if c["unchecked_since"]:
            why += f"。{c['unchecked_since']}の後に確かめていない"
        elif c["judgment"] == MET or c["proceed_unmet"]:
            continue
        elif c["judgment"] == NO_WAY_TO_MEET:
            why += "。この条件を condition に持つ取り消されていない問いに、問い 1 つへの人の答えが無い"
        out.append(f"「{c['condition']}」({why})")
    return out


def _decision_answer(conn: Record, ref: str, seen: int) -> str:
    """今の問いに応えた人の答えを、その問いで提示した版を照合して逐語で読む。"""
    for q in _questions(conn):
        for answer in q["answers"]:
            if answer["ref"] != ref:
                continue
            if q["canceled"] or q.get(DECISION_BASIS) != seen:
                raise RecordError(f"{ref} が答えた問い {q['qid']} は取り消されたか、提示した版 {seen} と一致する版を持たない")
            return answer["text"]
    raise RecordError(f"{ref} は今の問いに応えた人の答えではない")


def set_state(conn: Record, new: str, words: HumanWords | None, reason: str | None, *,
              seen: int | None = None, answer_ref: str | None = None) -> None:
    """goal の状態を進める。合意・受け入れ・差し戻しは提示した版を照合して言葉を当てる。"""
    text, source = _human_words(conn, words, "state") if words is not None else (None, {})
    if source and new != "取り下げ":
        raise RecordError("direct message から写せる goal の状態の言葉は取り下げだけ (合意・受け入れ・差し戻しは提示した版と人の言葉を driver state に渡す)")
    read = rows(conn)
    old = _state_of(read)
    transition = TRANSITIONS.get((old, new))
    decision = transition is not None and transition[1] and new != "取り下げ"
    if answer_ref is not None:
        if any(r.get("answer_ref") == answer_ref for r in read if r["kind"] == "state"):
            raise RecordError(f"{answer_ref} は状態の行に採用済み")
        if not decision or seen is None:
            raise RecordError("--from-answer は合意・受け入れ・差し戻しで --seen とともに渡す")
        text = _decision_answer(conn, answer_ref, seen)
        source["answer_ref"] = answer_ref
    if seen is not None:
        if seen != basis_of(read):
            refused = f"人の言葉を当てなかった: 提示した版 {seen} の後に{CHANGED}"
            _record(conn, "event", {"text": refused})
            raise RecordError(refused)
        source["seen_basis"] = seen
    missing_draft = transition == ("合意", True) and _current_contract(read) is None
    if not (text and text.strip()) or (transition and not missing_draft):
        if decision and text and text.strip() and seen is None:
            raise RecordError(f"{transition[0]} には人に提示した版 (--seen) が要る")
        _set_state(conn, new, text, reason, source)
        return
    why = ("goal 契約の案が無いまま合意にできない" if missing_draft else
           f"{old} から {new} へは進めない (今の状態は、言葉の指す遷移の元の状態に無い)")
    refused = f"人の言葉を当てなかった: {why}"
    _record(conn, "event", {"text": refused})
    raise RecordError(refused)


def _set_state(conn: Record, new: str, words: str | None, reason: str | None, source: dict) -> None:
    """source は状態の行に足す提示版と、言葉の元の ref。"""
    words = words if words and words.strip() else None
    reason = reason if reason and reason.strip() else None
    old = current_state(conn)
    step = TRANSITIONS.get((old, new))
    if step is None:
        raise RecordError(f"{old} から {new} へは進めない")
    name, needs_words = step
    if needs_words and not words:
        raise RecordError(f"{name} には人の言葉 (--words-file) が要る")
    if name == "差し戻し" and not reason:
        raise RecordError("差し戻しには理由 (--reason) が要る")
    if name == "合意" and _current_contract(rows(conn)) is None:
        raise RecordError("goal 契約の案が無いまま合意にできない")
    if new in ("受け入れ待ち", "受け入れ済み"):
        read = rows(conn)
        if returned := _pending_send_back(read):
            raise RecordError(f"差し戻し {returned['id']} に対応する issue 登録予定が無い", code="unmet_acceptance")
        if pending := [str(p["id"]) for p in _issue_plans(read) if not p["complete"]]:
            raise RecordError(f"issue 登録予定の照合が済んでいない: {', '.join(pending)}", code="unmet_acceptance")
        if unmet := _unmet_conditions(conn):
            raise RecordError(f"受け入れ条件の今の判定または確かめた時点が条件を満たさないので、{new}へ進めない: {'、'.join(unmet)}",
                              code="unmet_acceptance")
    body: dict = {"state": new, "transition": name, **source}
    if words:
        body["words"] = words
    if reason:
        body["reason"] = reason
    if new not in ACTIVE_STATES:
        _cancel_open_human_items(conn, new)
    _record(conn, "state", body)


def _cancel_open_human_items(conn: Record, state: str) -> None:
    """goal を終える (受け入れ済みか取り下げにする) 前に、答えの無い問いと応える行の無い人に宛てた依頼を取り消す。

    logbook は手順の最後まで開いたままなので、残せば worklist の対応待ち (`logbook worklist pending`) に出続け、人が終わった goal に
    答えを書けてしまう。状態の行より前に書くので、途中で止まっても呼び直せば (状態の行がまだ無いので) 残りを取り消す。
    読みの後に人の答えか応え (か別の取り消し) が付いた問い・依頼は、CLI が拒むので飛ばす (goal を終えることは止めない)。"""
    conn._rows = None  # 読みを捨て、今の行から開いている問いと依頼を組み立てる
    reason = f"goal が{state}になったので、人の画面から外す"
    targets = [("driver", q["rows"][-1]) for q in _questions(conn) if q["open"]]
    targets += [human_request_target(r["ref"]) for r in human_requests(conn) if r["kind"] == "request" and r["open"]]
    for target in targets:
        try:
            _cancel(conn, target, reason)
        except RecordError as e:
            if e.code not in ("already_replied", "already_canceled"):
                raise


def basis(conn: Record) -> int:
    """記録の版: 人が決める材料 (BASIS_KINDS の行) を書くたびに大きくなる (材料が書き換わったかを、この値の違いで見る)。"""
    return basis_of(rows(conn))


def basis_of(read: list[dict]) -> int:
    """読んだ行から記録の版を出す (同じ読みから材料と版を出し、読む間に書かれた行の版を古い材料に付けない)。"""
    return max((r["id"] for r in read if r["kind"] in BASIS_KINDS), default=0)


def _commands(conn: Record) -> list[dict]:
    return [m for m in _messages(conn, writer="dashboard", recipient="driver") if _is_command(m)]


def command(conn: Record, word: str, seen: int, text: str | None = None) -> int:
    """dashboard が、人が画面で送った合意・受け入れ・差し戻しを Command Message として goal を進めるセッションに宛てて書く。

    seen は画面に出した記録の版 (basis)。今の状態が言葉の指す遷移の元の状態に無い・画面に出した後に状態か契約の案か証拠が書き換わった・
    その goal に acknowledgement の無い Command Message がある・差し戻しの理由が空なら、書かずに RecordError。"""
    if word not in COMMANDS:
        raise RecordError(f"Command Message の言葉が、{'・'.join(COMMANDS)} のどれでもない")
    src, _, fixed = COMMANDS[word]
    body = fixed if fixed is not None else (text or "")
    if not body.strip():
        raise RecordError("差し戻しの理由が空")
    state = current_state(conn)
    if state != src:
        raise RecordError(f"今の状態 ({state}) では {word} を送れない")
    if word == "合意" and _current_contract(rows(conn)) is None:
        raise RecordError("goal 契約の案が無いまま合意を送れない")
    if basis(conn) != seen:
        raise RecordError(f"画面に出した後に{CHANGED}。読み直してから送る")
    acks = _acknowledged(conn, "driver")
    for m in _commands(conn):
        if ("dashboard", m["id"]) not in acks:
            raise RecordError(f"届くのを待っている Command Message がある (dashboard:{m['id']})")
    # 鍵は画面に出した記録の版: 上の確かめと書き込みの間に同じ版で別の操作が書けば、鍵の食い違いで CLI が拒む (同じ中身なら同じ行)
    try:
        return _post(conn, "dashboard", "driver", "reply", body, {"command": word, "basis": seen}, key=f"command:{seen}")
    except RecordError as e:
        if e.code == "key_conflict":
            raise RecordError(f"届くのを待っている Command Message がある (記録の版 {seen} に別の Command Message が書かれた)") from e
        raise


def apply_command(conn: Record, mid: int) -> dict:
    """goal を進めるセッションが Command Message を読み、当てた状態の行か当てなかった起きたことの行 (どちらも header の `command_ref` に
    Command Message を持つ) を残してから、acknowledgement を書く。起動し直したときに `command_ref` を持つ行が既にあれば、その行から
    結果を組み立てて acknowledgement だけを書く。"""
    ref = f"dashboard:{mid}"
    found = [m for m in _commands(conn) if m["id"] == mid]
    if not found:
        raise RecordError(f"{ref} は Command Message の行でない")
    m = found[0]
    if ("dashboard", mid) in _acknowledged(conn, "driver"):
        raise RecordError(f"{ref} は扱い終えている (acknowledgement が既にある)")
    word = m["header"]["command"]
    _, dst, _ = COMMANDS[word]
    done = [r for r in rows(conn) if r.get("command_ref") == ref]
    if not done:
        reason = None
        if m["header"]["basis"] != basis(conn):
            reason = f"送った後に{CHANGED}"
        else:
            try:
                _set_state(conn, dst, m["body"], m["body"] if word == "差し戻し" else None, {"command_ref": ref})
            except RecordError as e:
                if e.code != "unmet_acceptance":
                    raise
                reason = str(e)
        if reason is not None:
            _record(conn, "event", {"text": f"{ref} の {word} の Command Message を当てなかった: {reason}",
                                    "command_ref": ref, "reason": reason})
        done = [r for r in rows(conn) if r.get("command_ref") == ref]
    _ack(conn, "driver", [("dashboard", mid)])
    applied = done[0]["kind"] == "state"
    return {"applied": applied, "state": current_state(conn), "reason": None if applied else done[0].get("reason")}


def _item(item: object) -> dict:
    """問いの item を確かめる。鍵が cl と number だけで、cl が http(s) の URL、number が 1 以上の整数でなければ RecordError。"""
    if not (isinstance(item, dict) and set(item) == set(ITEM_KEYS) and isinstance(item["cl"], str)
            and CL_URL_RE.fullmatch(item["cl"]) and isinstance(item["number"], int)
            and not isinstance(item["number"], bool) and item["number"] >= 1):
        raise RecordError('問いの item は {"cl": <CL の http(s) の URL>, "number": <1 以上の整数>} の object にする')
    return {k: item[k] for k in ITEM_KEYS}


def _reusable_merge_question(defs: list[dict], canceled: set[str], merge: dict) -> str | None:
    return next((q["qid"] for q in defs if q.get("merge") == merge and q["qid"] not in canceled), None)


def add_question(conn: Record, question: object) -> str:
    """問いを、worklist の口から dashboard に宛てた依頼の行として積む (選択肢は {label, description}、推奨は選択肢の label か null)。item のある問いは、同じ item の問いが答えの有無によらず既にあれば RecordError (同じ件を重ねて積まない)。
    condition のある問いは、condition が最新の goal 契約の受け入れ条件のどれとも逐語で一致しなければ RecordError。

    取り消した問いは数えない (close で取り消した CL が reopen されたら、同じ件を積み直せる)。"""
    body = _require_keys(question, QUESTION_KEYS, "問い")
    if not isinstance(body["question"], str) or not body["question"].strip():
        raise RecordError("問いの文 (question) は空でない文字列にする")
    extra = {}
    if "item" in question:
        extra["item"] = _item(question["item"])
    merge = None
    if "merge" in question:
        merge = question["merge"]
        if not (isinstance(merge, dict) and set(merge) == {"cl", "head"}
                and isinstance(merge["cl"], str) and CL_URL_RE.fullmatch(merge["cl"])
                and isinstance(merge["head"], str) and re.fullmatch(r"[0-9a-f]{40}", merge["head"])):
            raise RecordError('問いの merge は {"cl": <CL の http(s) の URL>, "head": <40 桁の小文字 SHA>} にする')
        extra["merge"] = merge
    if DECISION_BASIS in question:
        presented = question[DECISION_BASIS]
        if type(presented) is not int or presented < 0:
            raise RecordError("問いの decision_basis は提示した版 (0 以上の整数) にする")
        if presented != basis(conn):
            raise RecordError(f"問いを積まなかった: 提示した版 {presented} の後に{CHANGED}")
        extra[DECISION_BASIS] = presented
    if QUESTION_CONDITION in question:
        extra[QUESTION_CONDITION] = _acceptance_condition(rows(conn), question[QUESTION_CONDITION], "問いの条件 (condition)")
    canceled = canceled_questions(conn)
    defs = _question_defs(conn)
    if merge is not None and (qid := _reusable_merge_question(defs, canceled, merge)) is not None:
        return qid
    for q in defs:
        if "item" in extra and q.get("item") == extra["item"] and q["qid"] not in canceled:
            raise RecordError(f"CL {extra['item']['cl']} の件 {extra['item']['number']} の問いは既にある ({q['qid']})")
    # 中身の digest: 書けたかが分からないまま呼び直したら、取り消されていない同じ中身の問いの番号を返して重ねない
    content = json.dumps({**body, **extra}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    for found, ms in _question_rows(conn).items():
        if ms[0]["header"].get(QUESTION_DIGEST) == digest and found not in canceled:
            return found
    qid = f"Q{len(defs) + 1}"
    # 鍵は問いの番号: 並べて積んだ中身の違う問いが同じ番号を取れば、CLI が鍵の食い違いで拒む
    try:
        _worklist(conn, "ask", "--from", "driver", key=f"question:{qid}", files={
            "--file": body["question"], "--question-file": json.dumps({k: body[k] for k in QUESTION_HEADER_KEYS}, ensure_ascii=False)},
            header={"qid": qid, QUESTION_DIGEST: digest, **extra})
    except RecordError as e:
        if e.code == "key_conflict":
            if merge is not None:
                existing = _reusable_merge_question(_question_defs(conn), canceled_questions(conn), merge)
                if existing is not None:
                    return existing
            raise RecordError(f"問いの番号 {qid} が、並べて積んだ別の問いと重なった。呼び直す") from e
        raise
    return qid


def answer(conn: Record, qid: str, text: str) -> int:
    """dashboard が人の答えを書く。答えの付いた問いへの答えは、その問いの 2 つ目の答えの行になる。"""
    if not text.strip():
        raise RecordError("答えが空")
    _question(conn, qid)
    return _post_answer(conn, qid, text=text)


def answer_with_recommendation(conn: Record, qid: str) -> int:
    """dashboard が、人が「推奨で答える」を押した問いに、推奨の選択肢を選んだ答えの行 (本文は推奨の label の逐語) を書く。"""
    question = _question(conn, qid)
    if not has_recommendation(question):
        raise RecordError(f"問い {qid} には推奨が無い")
    return _post_answer(conn, qid, option=question["recommendation"])


def _canceled(conn: Record) -> dict[str, dict]:
    """取り消した対象 (`Q<n>` か `driver:<n>`) → 取り消した時刻と理由。どちらも logbook の取り消しの行から引く。"""
    row_qid = _row_qid(conn)
    out = {}
    for m in _messages(conn, writer="driver"):
        if m["cancels"]:
            number = int(m["cancels"].partition(":")[2])
            out[row_qid.get(number, m["cancels"])] = {"at": m["at"], "reason": m["body"]}
    return out


def canceled_questions(conn: Record) -> set[str]:
    """取り消した問いの番号。"""
    return {target for target in _canceled(conn) if QUESTION_ID_RE.fullmatch(target)}


def _canceled_refusal(conn: Record, target: str, what: str, e: RecordError) -> RecordError:
    """CLI が取り消し済みの問いか依頼への書き込みを `already_canceled` で拒んだときの理由 (_not_canceled と同じ文)。"""
    found = _canceled(conn).get(target)
    return RecordError(f"{what} {target} は取り消されている: {found['reason'] if found else e}", e.code)


def _not_canceled(conn: Record, target: str, what: str) -> None:
    """取り消した問いには問い 1 つへの dashboard の答えと答えの当てはめを、取り消した依頼には応える行を書かない。

    読み直す前の画面から送られた行が、渡す先の無い行にならないようにする。一括の答えの行は、取り消した問いの番号を持っていても
    書く (ほかの問いへの人の言葉を落とさない)。その問いには当てはめを書かないので、答えにはならない。"""
    found = _canceled(conn).get(target)
    if found:
        raise RecordError(f"{what} {target} は取り消されている: {found['reason']}")


def has_recommendation(question: dict) -> bool:
    """問いが「推奨で答える」で答えられるか。dashboard の画面もこの判定でボタンを出す。
    推奨が選択肢 {label, description} の label の 1 つと逐語で同じか。"""
    recommendation = question.get("recommendation")
    options = question.get("options")
    return isinstance(recommendation, str) and isinstance(options, list) and any(
        isinstance(o, dict) and o.get("label") == recommendation for o in options)


def _post_answer(conn: Record, qid: str, *, option: str | None = None, text: str | None = None) -> int:
    """dashboard が、問い 1 つへの人の答えを、問いの今の行に応える行として `logbook worklist answer` で書く (選択肢の label か人の文)。
    答えた人は問いを読んでいるので、acknowledgement は CLI が同じ操作で書く。取り消した問いへの答えは、CLI が書き込みと同じ
    transaction で確かめて `already_canceled` で拒む。"""
    target = _ref_of(_current_row(conn, qid))
    try:
        if option is not None:
            return _pair(conn.write("worklist", "answer", conn.db, target, "--option", option)["ref"])[1]
        return _worklist(conn, "answer", target, files={"--file": text})
    except RecordError as e:
        if e.code == "already_canceled":
            raise _canceled_refusal(conn, qid, "問い", e) from e
        raise


def _seen_by_human(conn: Record, targets: list[tuple[str, int]]) -> None:
    """dashboard が、人が答えた問いの行に acknowledgement を書く (既に付いた行には CLI が書かない)。"""
    _handler_ack(conn, list(dict.fromkeys(targets)))


def answer_all_with_recommendation(conn: Record, qids: list[str]) -> list[str]:
    """dashboard が「全部を推奨で答える」を受け、渡された問いのうち答えが無く推奨のある問いごとに、推奨の文を逐語で答えの行として書く。

    書いた問いの番号を返す。渡す問いは、人が押した時点で画面に出ていた問い (人が読んでいない問いに答えを付けない)。"""
    questions = {q["qid"]: q for q in _questions(conn)}
    for qid in qids:
        if qid not in questions:
            raise RecordError(f"問い {qid} が無い")
    written = [qid for qid in dict.fromkeys(qids) if questions[qid]["open"] and has_recommendation(questions[qid])]
    for qid in written:
        _post_answer(conn, qid, option=questions[qid]["recommendation"])
    return written


def bulk_answer(conn: Record, qids: list[str], text: str) -> int:
    """dashboard が、人が答えの無い判断待ちの全体へ入力した文を、逐語で一括の答えの行として 1 行書く。

    行は、渡された問い (送った時点で画面に出ていた、その goal の答えの無い問い) の番号をすべて持つ。同じ問いの組と同じ文の
    一括の答えの行がまだ goal を進めるセッションに読まれていなければ、書かずにその行の番号を返す (一部の goal だけ書けて
    送り直したときに 2 行にしない。読まれた後に送り直した文は、新しい行として届ける)。冪等の鍵は問いの組と文と、同じ組と文の
    読まれた一括の答えの数から作る (並べて送られた同じ文も 1 行にし、読まれた後の送り直しは新しい鍵になる)。"""
    if not text.strip():
        raise RecordError("答えが空")
    if not qids:
        raise RecordError("一括の答えを向ける問いが無い")
    numbers = list(dict.fromkeys(qids))
    for qid in numbers:
        _question(conn, qid)
    acks = _acknowledged(conn, "driver")
    read = 0
    for m in _messages(conn, writer="dashboard"):
        if m["header"].get("qids") == numbers and m["body"] == text:
            if ("dashboard", m["id"]) not in acks:
                return m["id"]
            read += 1
    live = [qid for qid in numbers if qid not in canceled_questions(conn)]
    if not live:
        raise RecordError("一括の答えを向ける問いが、どれも取り消されている")
    _seen_by_human(conn, [_current_row(conn, qid) for qid in live])
    digest = hashlib.sha256(json.dumps([numbers, text], ensure_ascii=False).encode()).hexdigest()[:16]
    return _post(conn, "dashboard", "driver", "reply", text, {"qids": numbers}, key=f"bulk:{digest}:{read}")


def session_answer(conn: Record, qids: list[str], words: HumanWords) -> int:
    """goal を進めるセッションが、人がそのセッションで言った答えを逐語で書く (問いの番号が 2 つ以上なら一括の答え)。

    問い 1 つへの答えは問いの今の行に応える行に、一括の答えは応える先を持たない行にする。自分に宛てた行なので、
    acknowledgement は CLI が同じ操作で書く (close_request の応える行と同じ形)。言葉が direct message で届いたなら、その文を写し、header の
    `from_direct_message` に元の direct message を持つ。"""
    numbers = list(dict.fromkeys(qids))
    text, source = _human_words(conn, words, "answer")
    if not text.strip():
        raise RecordError("答えが空")
    targets = [_current_row(conn, qid) for qid in numbers]
    header = {"via": "session", **source}
    # 同じ問いの版と逐語の本文で呼び直しても、同じ答えの行を返す。
    content = json.dumps([targets, header, text], ensure_ascii=False)
    key = f"session-answer:{hashlib.sha256(content.encode('utf-8')).hexdigest()}"
    if len(numbers) == 1:
        _not_canceled(conn, numbers[0], "問い")
        return _post(conn, "driver", "driver", "notice", text, header, targets[0], key=key)
    return _post(conn, "driver", "driver", "notice", text, {**header, "qids": numbers}, key=key)


def _answer_rows(conn: Record) -> list[tuple[dict, list[str], bool, int | None]]:
    """人の答えの行と、その行が答える問いの番号の列と、一括の答えかと、応えた問いの行の番号 (一括の答えは None)。

    問い 1 つへの答えは、問いの行に応える行 (dashboard の答え・対話用のセッションの知らせ・session で受けた答え)。一括の答えは、
    応える先を持たず `qids` に番号を持つ行 (dashboard が書いた行は番号の数によらない。session で受けた答えは番号が 2 つ以上)。"""
    acks = _acknowledged(conn, "driver")
    row_qid = _row_qid(conn)
    out = []
    for m in _messages(conn, recipient="driver"):
        session = m["writer"] == "driver" and m["header"].get("via") == "session"
        if (m["writer"] == "driver" and not session) or _is_command(m):
            continue  # goal を進めるセッションが書く答えの当てはめと依頼を閉じる行、Command Message は人の答えでない
        entry = {"via": "session" if session else m["writer"], "row": m["id"], "ref": f"{m['writer']}:{m['id']}",
                 "at": m["at"], "text": m["body"]}
        if not session:
            entry["acknowledged"] = (m["writer"], m["id"]) in acks
        target = _question_target(m, row_qid)
        qids = _row(m).get("qids")
        if target is not None:
            out.append((entry, [row_qid[target]], False, target))
        elif qids and m["writer"] != "dialog":
            out.append((entry, qids, True, None))
    return out


def _readings(conn: Record, row_qid: dict[int, str]) -> dict[str, list[dict]]:
    """問いの番号 → システムの読みの行 (答えの当てはめと問い直しの行)。

    `kind` は、一括の答えを元にした答えの当てはめが bulk、問い 1 つへの答えから決まらず書いた問い直しの行が reply (本文の返事の文を
    `reply` に持つ)。選択肢を持つ当てはめは、応えた問いの行の番号を `on` に持つ。"""
    out: dict[str, list[dict]] = {}
    for m in _messages(conn, writer="driver"):
        header, entry = m["header"], {"row": m["id"], "at": m["at"]}
        if _is_question_row(m) and isinstance(header.get("unresolved"), str):
            out.setdefault(header["qid"], []).append(
                {**entry, "option": None, "source": header["unresolved"], "reply": m["body"], "kind": READING_REPLY})
        elif m["kind"] == "notice" and isinstance(header.get("reading"), str):
            target = _question_target(m, row_qid)
            if target is not None:
                out.setdefault(row_qid[target], []).append(
                    {**entry, "option": m["body"], "source": header["reading"], "reply": None, "kind": READING_BULK, "on": target})
    for r in rows(conn, "reading"):  # 決まらなかった当てはめは、元の一括の答えの行を source に持つ driver の記録の行
        out.setdefault(r["undecided"], []).append(
            {"row": r["id"], "at": r["at"], "option": None, "source": r["source"], "reply": None, "kind": READING_BULK})
    for found in out.values():
        found.sort(key=lambda r: r["row"])
    return out


def _questions(conn: Record) -> list[dict]:
    """問いごとに、問い 1 つへの人の答え・その問いを含む一括の答え・システムの読みと、答えの無い問いかを組み立てる。

    数える答えは、問いの今の行に応えた行。前の行 (問い直しの行より前の行) に応えた人の答えは数えず、`set_aside` に置く。
    答えの無い問いは、今の行に、応える行も取り消しの行も無い問い。`thread` は、問いの行より後の行 (問い 1 つへの人の答えの行と
    問い直しの行) を書かれた順に並べた列 (問いの行ごとに、その行 (問い直しの行) と、その行に応えた人の答えを時刻の順に)。"""
    defs = _question_defs(conn)
    current = {q["qid"]: q["rows"][-1] for q in defs}
    answers: dict[str, list[dict]] = {}
    set_aside: dict[str, list[dict]] = {}
    bulk: dict[str, list[dict]] = {}
    on_row: dict[int, list[dict]] = {}  # 問いの行の番号 → その行に応えた問い 1 つへの人の答え
    for entry, numbers, is_bulk, target in _answer_rows(conn):
        for qid in numbers:
            if qid not in current:
                continue
            if is_bulk:
                bulk.setdefault(qid, []).append({**entry, "qids": numbers})
            else:
                (answers if target == current[qid] else set_aside).setdefault(qid, []).append(entry)
                on_row.setdefault(target, []).append(entry)
    readings = _readings(conn, {row: q["qid"] for q in defs for row in q["rows"]})
    replies = {r["row"]: r for rs in readings.values() for r in rs if r["kind"] == READING_REPLY}
    canceled = _canceled(conn)
    replied = _replied(conn)
    out = []
    for q in defs:
        qid = q["qid"]
        answered = ("driver", current[qid]) in replied
        thread = []
        for i, row in enumerate(q["rows"]):
            if i:
                thread.append(_thread_row(THREAD_REPLY, "driver", f"driver:{row}", replies[row]["at"], replies[row]["reply"]))
            for a in sorted(on_row.get(row, []), key=lambda a: a["at"]):
                thread.append(_thread_row(THREAD_HUMAN, a["via"], a["ref"], a["at"], a["text"]))
        out.append({**q, "answers": answers.get(qid, []), "set_aside": set_aside.get(qid, []), "bulk": bulk.get(qid, []),
                    "readings": readings.get(qid, []), "thread": thread, "canceled": canceled.get(qid), "answered": answered,
                    "open": not answered and qid not in canceled})
    return out


def _thread_row(kind: str, writer: str, ref: str, at: str, text: str) -> dict:
    """thread の 1 行: 種類 (人の答えか応え / 問い直しの行)・書き手 (dashboard・dialog・session・driver)・行の参照・時刻・文。"""
    return {"kind": kind, "from": writer, "ref": ref, "at": at, "text": text}


def cancel_question(conn: Record, qid: str, reason: str) -> int:
    """goal を進めるセッションが、待つ理由の無くなった問いを、問いの今の行への取り消しの行で取り消す。

    理由の文が空・問いが無い・答えが既に付いている・既に取り消しているなら RecordError。取り消したことと理由は、取り消しの行から
    「起きたこと」に組み立てる (写しの行を書かない)。人の言葉ではないので、答えの行にしない。"""
    if not reason.strip():
        raise RecordError("取り消した理由が空")
    question = next((q for q in _questions(conn) if q["qid"] == qid), None)
    if question is None:
        raise RecordError(f"問い {qid} が無い")
    _not_canceled(conn, qid, "問い")
    if question["answered"]:
        raise RecordError(f"問い {qid} には答えが付いているので取り消さない")
    return _cancel(conn, ("driver", question["rows"][-1]), reason)


def cancel_request(conn: Record, rid: int, reason: str) -> int:
    """goal を進めるセッションが、待つ理由の無くなった人に宛てた依頼を、行の番号 rid (最初の依頼の行か問い直しの行) で指し、
    依頼の今の行への取り消しの行で取り消す。

    理由の文が空・依頼が無い・応える行が既に付いている・既に取り消しているなら RecordError。取り消したことと理由は、取り消しの行から
    「起きたこと」に組み立てる (写しの行を書かない)。人の言葉ではないので、応える行にしない。"""
    if not reason.strip():
        raise RecordError("取り消した理由が空")
    found = _human_request_of_row(conn, rid)
    ref = found["ref"]
    _not_canceled(conn, ref, "人に宛てた依頼")
    if found["response"] is not None:
        raise RecordError(f"人に宛てた依頼 {ref} には応える行が付いているので取り消さない")
    return _cancel(conn, human_request_target(ref), reason)


def add_reading(conn: Record, source: tuple[str, int], qid: str, option: int | None, reply: str | None = None) -> int:
    """人の答えの行を問い 1 つに当てた読みを書く。option は選択肢の何番目 (1 から) か、決まらなければ None。

    元が一括の答えの行 (返事を持たない) なら答えの当てはめを書く: 選択肢を持つ当てはめは問いの今の行に応える行、決まらなかった
    当てはめは元の一括の答えの行を source に持つ driver の記録の行。元が、問いの今の行に応えた dashboard の答えの行なら、答えが決まらなかったときだけ、
    人の文への返事 reply を本文にした問い直しの行 (同じ問いの番号を持つ、`logbook worklist reask` の行) を書く。
    同じ元と問いの読みが既にあれば、問いを取り消していても、書かずにその行の番号を返す。どの行も、問いと元の行から作る冪等の鍵を渡す。"""
    ref = f"{source[0]}:{source[1]}"
    question = next((q for q in _questions(conn) if q["qid"] == qid), None)
    if question is None:
        raise RecordError(f"問い {qid} が無い")
    written = [r for r in question["readings"] if r["source"] == ref]
    if not written:  # 書いた読みの再実行は、その後に問いを取り消していても同じ行の番号を返す
        _not_canceled(conn, qid, "問い")
    if any(b["ref"] == ref for b in question["bulk"]):
        if reply is not None:
            raise RecordError(f"{ref} は一括の答えの行で、一括の答えの当てはめは返事を持たない。--reply-file を付けずに書く")
        if question["answers"]:
            raise RecordError(f"問い {qid} には問い 1 つへの人の答えがあるので、答えの当てはめを書かない")
    # 元にできるのは数える答え。数えない答え (set_aside) は、その行から既に書いた問い直しの行を書き直すときだけ通す
    elif source[0] == "dashboard" and (any(a["ref"] == ref for a in question["answers"]) or written):
        if option is not None:
            raise RecordError(f"{ref} は問い {qid} への dashboard の答えの行で、選択肢を当てずにそのまま渡す。"
                              "答えが決まらないときだけ --unresolved と --reply-file で書く")
        if reply is None or not reply.strip():
            raise RecordError(f"{ref} の文への返事 (--reply-file) が要る。人の文に応え、人が何を答え直せばよいかが分かる文にする")
        # 問い直しの行は、今の行に応えた答えをすべて数えなくする。読んでいない答えを、読まないまま数えなくしない
        unread_others = [a["ref"] for a in question["answers"] if a["ref"] != ref and a.get("acknowledged") is False]
        if unread_others and not written:
            raise RecordError(f"問い {qid} には、読んでいない人の答え ({', '.join(unread_others)}) がほかにある。先にその答えを読み、"
                              f"その答えで決まるなら問い直しの行を書かずに {ref} へ driver ack を書く。その答えからも決まらなければ、"
                              "その答えに driver ack を書いてから、最後に届いた答えの行で問い直しの行を書く")
    else:
        raise RecordError(f"{ref} は問い {qid} を含む一括の答えの行でも、問い {qid} への答えに数える dashboard の答えの行でもない")
    text = None
    if option is not None:
        options = question.get("options")
        chosen = options[option - 1] if isinstance(options, list) and 1 <= option <= len(options) else None
        text = chosen.get("label") if isinstance(chosen, dict) else None
        if not isinstance(text, str):
            raise RecordError(f"問い {qid} に {option} 番目の選択肢の文が無い")
    for r in written:
        if (r["option"], r["reply"]) != (text, reply):
            raise RecordError(f"{ref} を問い {qid} に当てた読みは既にあり、違う読みになっている (行 {r['row']})")
        return r["row"]
    key = f"reading:{qid}:{ref}"
    if reply is not None:
        return _worklist(conn, "reask", ref, "--from", "driver", key=key, files={"--file": reply}, header={"qid": qid})
    if text is None:  # 宛先 (dashboard) の worklist に知らせとして出さないよう、message にせず記録の行にする
        return _record(conn, "reading", {"undecided": qid, "source": ref, "text": BULK_UNDECIDED.format(qid)}, key=key)
    # 自分に宛てた行なので、acknowledgement は CLI が同じ操作で書く
    return _post(conn, "driver", "driver", "notice", text, {"reading": ref}, ("driver", question["rows"][-1]), key=key)


def _question(conn: Record, qid: str) -> dict:
    found = [q for q in _question_defs(conn) if q["qid"] == qid]
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return found[0]


def unread(conn: Record) -> list[dict]:
    row_qid = _row_qid(conn)
    return [_row(m, row_qid) for m in _unread(conn, "driver")]


def open_requests(conn: Record) -> list[dict]:
    closed = _replied(conn) | {_pair(m["cancels"]) for m in _messages(conn) if m["cancels"]}
    return [_row(m) for m in _messages(conn, recipient="dialog") if m["kind"] == "request" and (m["writer"], m["id"]) not in closed]


def _takes_driver_acknowledgement(target: tuple[str, int]) -> bool:
    """goal を進めるセッションが読んで acknowledgement を書く行 (dashboard か dialog の行) か。session で受けた答えと
    答えの当てはめは自分で書いた行で、書いたときに acknowledgement が付いている。"""
    return target[0] in ("dashboard", "dialog")


def relay(conn: Record, goal: str, target: tuple[str, int], out: Path, question_out: Path, acknowledge: bool) -> dict:
    """問い 1 つへの人の答えか選択肢を持つ答えの当てはめの本文を out へ逐語で写し、答えた問いの選択肢と推奨を question_out へ
    JSON で写して、答えの file の path と出典 (選択肢と推奨を写した file の path を含む) を返す。

    acknowledge なら、2 つの file を写し終えた後に、写した行に acknowledgement を書く。goal を進めるセッションが
    自分で書いた行 (session で受けた答え・答えの当てはめ) と acknowledgement の付いた行は file を写す前に RecordError、どちらかの
    file に書けなければ acknowledgement を書かない。acknowledge でなければ記録を読むだけにする。"""
    ref = f"{target[0]}:{target[1]}"
    if acknowledge and not _takes_driver_acknowledgement(target):
        raise RecordError(f"{ref} は goal を進めるセッションが自分で書いた行 (session で受けた答え・答えの当てはめ) で、"
                          "acknowledgement は書いたときに付いている。--ack を付けずに写す")
    found = None
    for q in _questions(conn):
        asked = {"options": q["options"], "recommendation": q["recommendation"]}
        stale = (f"{ref} は問い {q['qid']} の問い直しの行 driver:{q['rows'][-1]} より前の行に応えた行で、答えに数えないので写さない。"
                 "人が答え直した行を渡す")
        for a in q["answers"]:
            if a["ref"] == ref:
                found = (q["qid"], a["text"], (asked, {}))
        if any(a["ref"] == ref for a in q["set_aside"]):
            raise RecordError(stale)
        for r in q["readings"]:
            if target[0] == "driver" and r["row"] == target[1] and r["option"] is not None:
                if r["on"] != q["rows"][-1]:
                    raise RecordError(stale)
                if q["answers"]:
                    raise RecordError(f"{ref} の問い {q['qid']} には問い 1 つへの人の答えがあり、人の答えが答えの当てはめに勝つので写さない")
                found = (q["qid"], r["option"], (asked, {"bulk": r["source"]}))
    if found is None:
        raise RecordError(f"{ref} は問い 1 つへの人の答えの行でも、選択肢を持つ答えの当てはめでもない")
    qid, body, (asked, extra) = found
    if acknowledge and target in _acknowledged(conn, "driver"):
        raise RecordError(f"{ref} には acknowledgement が既にある。--ack を付けずに写す")
    for path, text in ((out, body), (question_out, json.dumps(asked, ensure_ascii=False))):
        try:
            path.write_text(text, encoding="utf-8")
        except OSError as e:
            raise RecordError(f"写す先に書けない ({path}: {e})") from e
    if acknowledge:
        _ack(conn, "driver", [target])
    return {"file": str(out.resolve()),
            "source": {"goal": goal, "question": qid, "row": ref, **extra, "question_file": str(question_out.resolve())}}


HUMAN_DONE = "済んだ"


def human_request(conn: Record, text: str, header: dict) -> int:
    """goal を進めるセッションが、worklist の口から人に宛てた依頼の行を書く (受け手は dashboard)。header は依頼の印に足す欄。"""
    if not text.strip():
        raise RecordError("依頼が空")
    return _worklist(conn, "request", "--from", "driver", files={"--file": text}, header=header)


def human_notice(conn: Record, text: str, header: dict) -> int:
    """対話用のセッションが、worklist の口から人に宛てた知らせの行を書く (受け手は dashboard)。応える行は付かない。header は知らせに足す欄。"""
    if not text.strip():
        raise RecordError("知らせが空")
    return _worklist(conn, "notify", "--from", "dialog", files={"--file": text}, header=header)


def dialog_human_notice(conn: Record, rid: int, text: str) -> int:
    """依頼 rid を受けた対話用のセッションが、人に宛てた知らせを書く。

    rid に応える行が既にあるか、rid についての知らせが既にあれば RecordError (書いても対応待ちに出ないか、同じ用件で重なる)。"""
    to = readable_request(conn, rid).get("to")
    if ("driver", rid) in _replied(conn):
        raise RecordError(f"依頼 {rid} には応える行が既にあり、人に宛てた知らせは対応待ちに出ない")
    for m in _messages(conn, writer="dialog", recipient="dashboard"):
        if m["kind"] == "notice" and m["header"].get("dialog_request") == rid:
            raise RecordError(f"依頼 {rid} についての人に宛てた知らせが既にある (dialog:{m['id']})")
    # 受けた依頼は `dialog_request` に置く (`request` は worklist が予約する header の鍵)
    return human_notice(conn, text, {"session": to, "dialog_request": rid})


def _require_active_goal(conn: Record) -> None:
    """goal が終わっていれば RecordError (dashboard は終わった goal の対応待ちを出さないので、人に宛てて書いた行は人に届かない)。"""
    state = current_state(conn)
    if state not in ACTIVE_STATES:
        raise RecordError(f"goal は {state} で、受け入れ済み・取り下げの goal には人に宛てた依頼を書かない (dashboard が対応待ちに出さず、"
                          "人に届かない)。同じ中身を goal を進めるセッションの発話で人に伝える")


def driver_human_request(conn: Record, text: str, issue: str | None = None) -> int:
    """goal を進めるセッションが人に宛てた依頼を書く。同じ issue への依頼に応える行の無いものがあれば RecordError (依頼を重ねない)。
    goal が終わっていれば RecordError (dashboard は終わった goal の対応待ちを出さないので、書いた依頼は人に届かない)。"""
    _require_active_goal(conn)
    if issue is not None:
        for r in human_requests(conn):
            if r["kind"] == "request" and r["issue"] == issue and r["open"]:
                raise RecordError(f"issue {issue} には、応える行の無い人に宛てた依頼が既にある ({r['ref']})")
    return human_request(conn, text, {"issue": issue} if issue is not None else {})


def human_request_reply(conn: Record, source: tuple[str, int], text: str) -> int:
    """goal を進めるセッションが、dashboard の人の応えの行 source から人に宛てた依頼の扱いが決まらないとき、人の文への返事 text を
    本文にした問い直しの行を、その依頼に書く。

    問い直しの行は `logbook worklist reask` で書く dashboard に宛てた依頼の行で、header の `unresolved` に source を、元の依頼が issue を指せば同じ `issue` を持つ。
    問い直しの行が依頼の今の行になり、依頼は応える行の無い依頼に戻る。source が依頼の今の行に応えた dashboard の人の応えで
    なければ RecordError。同じ source の問い直しの行が既にあれば、同じ返事なら書かずにその行の番号を返し (goal が終わった後でも)、違う返事なら
    RecordError。新しい行を書くときに goal が終わっていれば RecordError。"""
    if not text.strip():
        raise RecordError("返事が空。人の文に応え、人が何をすればよいかが分かる文にする")
    ref = f"{source[0]}:{source[1]}"
    # 同じ行を返す確認を先に置く (goal が終わった後の再実行でも、書いた行の番号を返す)
    for m in _messages(conn, writer="driver", recipient="dashboard"):
        if _is_human_request_reply(m) and m["header"]["unresolved"] == ref:
            if m["body"] != text:
                raise RecordError(f"{ref} への問い直しの行は既にあり、違う返事になっている (driver:{m['id']})")
            return m["id"]
    _require_active_goal(conn)
    found = next((r for r in human_requests(conn)
                  if r["kind"] == "request" and r["response"] is not None and r["response"]["ref"] == ref), None)
    if source[0] != "dashboard" or found is None:
        raise RecordError(f"{ref} は、人に宛てた依頼の今の行に応えた dashboard の人の応えの行でない")
    extra = {"issue": found["issue"]} if found["issue"] is not None else {}
    return _worklist(conn, "reask", ref, "--from", "driver", key=f"reask:{ref}", files={"--file": text}, header=extra)


HUMAN_REPORT = "human_report"
HUMAN_REPORT_HANDLED = "human_report_handled"


def human_reports(conn: Record) -> list[dict]:
    """受領した人の作業結果の報告を受領した順に。文と依頼の版の文は logbook の行から引く。

    `source` は再判定の裁定に残して照合する報告の参照で、goal の識別子と応える行の ref の組。"""
    messages = {_ref(m): m for m in _messages(conn)}
    handled = {r["reply"] for r in rows(conn, HUMAN_REPORT_HANDLED)}
    acks = _acknowledged(conn, "driver")
    return [{"source": f"{conn.db.stem}/{r['reply']}", "issue": r["issue"],
             "request": r["request"], "request_text": messages[r["request"]]["body"],
             "reply": r["reply"], "text": messages[r["reply"]]["body"], "at": r["at"],
             "pending": r["reply"] not in handled, "acknowledged": _pair(r["reply"]) in acks}
            for r in rows(conn, HUMAN_REPORT)]


def _human_report(conn: Record, ref: str) -> dict | None:
    return next((r for r in human_reports(conn) if r["reply"] == ref), None)


def receive_human_report(conn: Record, reply: tuple[str, int]) -> dict:
    """人の応えの行 reply を、issue の再判定へ渡す報告として未処理で保存し、保存した後に acknowledgement を書く。

    呼び直すと、保存済みなら保存せず、欠けた acknowledgement だけを書く。"""
    ref = _ref_of(reply)
    if _human_report(conn, ref) is None:
        request = next((r for r in human_requests(conn) if r["kind"] == "request" and r["issue"] is not None
                        and r["response"] is not None and r["response"]["ref"] == ref), None)
        if request is None:
            raise RecordError(f"{ref} は、issue を指す人に宛てた依頼の今の行に応えた人の応えでない")
        _record(conn, HUMAN_REPORT, {"issue": request["issue"], "request": request["ref"], "reply": ref}, key=f"{HUMAN_REPORT}:{ref}")
    if reply not in _acknowledged(conn, "driver"):
        _ack(conn, "driver", [reply])
    return _human_report(conn, ref)


def handle_human_report(conn: Record, reply: tuple[str, int], evidence: str) -> None:
    """受領した報告を、確かめた証拠の文を添えて処理済みにする。処理済みなら書かない。"""
    if not evidence.strip():
        raise RecordError("処理済みと確かめた証拠が空")
    ref = _ref_of(reply)
    report = _human_report(conn, ref)
    if report is None:
        raise RecordError(f"{ref} は受領した報告でない。先に driver human-report で保存する")
    if report["pending"]:
        _record(conn, HUMAN_REPORT_HANDLED, {"reply": ref, "text": evidence}, key=f"{HUMAN_REPORT_HANDLED}:{ref}")


HUMAN_REQUEST_REF_RE = re.compile(r"(driver|dialog):([0-9]+)")


def human_request_target(ref: str) -> tuple[str, int]:
    """人に宛てた依頼か知らせの参照 (`<書き手>:<行の番号>`) を、書き手と番号にする。形が違えば RecordError。"""
    m = HUMAN_REQUEST_REF_RE.fullmatch(ref)
    if not m:
        raise RecordError(f"人に宛てた行の参照として読めない: {ref}")
    return m.group(1), int(m.group(2))


HUMAN_KINDS = ("request", "notice")


def _ref(m: dict) -> str:
    return f"{m['writer']}:{m['id']}"


def _is_human_request_reply(m: dict) -> bool:
    """人に宛てた依頼の問い直しの行 (人の応えから依頼の扱いが決まらず書いた、人の文への返事の行) か。"""
    return (m["writer"] == "driver" and m["to"] == "dashboard" and m["kind"] == "request" and not _is_question_row(m)
            and isinstance(m["header"].get("unresolved"), str))


def _is_human_row(m: dict) -> bool:
    """dashboard に宛てた行のうち、人に宛てた依頼か知らせの最初の行か (問いの行と問い直しの行と、決まらなかったことを記した答えの当てはめは除く)。"""
    return (m["to"] == "dashboard" and m["kind"] in HUMAN_KINDS and not _is_question_row(m)
            and "undecided" not in m["header"] and not _is_human_request_reply(m))


def _rows_of(r: dict) -> list[str]:
    """人に宛てた依頼か知らせの行の参照 (最初の行と、問い直しの行を書いた順に。最後が今の行)。"""
    return [r["first"]] + [t["ref"] for t in r["thread"] if t["kind"] == THREAD_REPLY]


def _human_entry(conn: Record, target: tuple[str, int], kinds: tuple[str, ...]) -> dict:
    """target を今の行に持つ、人に宛てた依頼か知らせ。前の行を指したら今の行を名指して、どれでもなければ RecordError。"""
    ref = f"{target[0]}:{target[1]}"
    for r in human_requests(conn):
        if r["kind"] in kinds and ref in _rows_of(r):
            if r["ref"] != ref:
                raise RecordError(f"{ref} は人に宛てた依頼 {r['first']} の前の行で、応える行が付いている。依頼の今の行 {r['ref']} に書く")
            return r
    what = "人に宛てた依頼" if kinds == ("request",) else "人に宛てた依頼か知らせ"
    raise RecordError(f"{ref} は{what}の行でない")


def _human_request_of_row(conn: Record, rid: int) -> dict:
    """goal を進めるセッションが行の番号 (最初の依頼の行か問い直しの行) で指す、人に宛てた依頼。無ければ RecordError。"""
    ref = f"driver:{rid}"
    found = next((r for r in human_requests(conn) if r["kind"] == "request" and ref in _rows_of(r)), None)
    if found is None:
        raise RecordError(f"{ref} は人に宛てた依頼の行でない")
    return found


def human_ack(conn: Record, target: tuple[str, int]) -> None:
    """dashboard が、人が確かめたと操作した依頼か知らせの今の行に acknowledgement を書く。"""
    _human_entry(conn, target, HUMAN_KINDS)
    _handler_ack(conn, [target])


def _unanswered_human_request(conn: Record, target: tuple[str, int], text: str) -> dict:
    """応える行を書ける依頼の今の行かを確かめて、その依頼を返す: 文が空でなく、人に宛てた依頼の今の行で、応える行がまだ無い。違えば RecordError。
    取り消しは確かめない (応える行を書く CLI の操作が、書き込みと同じ transaction で確かめて `already_canceled` で拒む。_reply_refusing_canceled)。"""
    if not text.strip():
        raise RecordError("応えが空")
    r = _human_entry(conn, target, ("request",))
    if r["response"] is not None:
        raise RecordError(f"人に宛てた依頼 {r['ref']} には応える行が既にある")
    return r


def human_reply(conn: Record, target: tuple[str, int], text: str) -> int:
    """dashboard が、人が応えた依頼の今の行 target に、人の言葉を逐語で本文にした応える行を依頼の書き手に宛てて書く。知らせには書かない。
    `logbook worklist reply` で書くので、応える行が既にあれば (goal を進めるセッションが先に書いた応えも) CLI が拒む。

    応えた人は依頼を読んでいるので、acknowledgement が無ければ CLI が同じ操作で書く。"""
    _unanswered_human_request(conn, target, text)
    return _reply_refusing_canceled(conn, target, lambda: _worklist(conn, "reply", _ref_of(target), files={"--file": text}))


def _reply_refusing_canceled(conn: Record, target: tuple[str, int], write) -> int:
    """依頼の今の行 target に応える行を書く write を呼び、CLI の `already_canceled` を取り消しの理由の RecordError に読み替える。"""
    try:
        return write()
    except RecordError as e:
        if e.code == "already_canceled":
            raise _canceled_refusal(conn, _ref_of(target), "人に宛てた依頼", e) from e
        raise


def session_human_reply(conn: Record, rid: int, words: HumanWords) -> int:
    """goal を進めるセッションが、人がこのセッションで言った応えを、行の番号 rid (最初の依頼の行か問い直しの行) で指す人に宛てた
    依頼の今の行に応える行として書く。

    `--first-reply` で書くので、dashboard の応えが先に書かれていれば CLI が拒む。自分に宛てた行なので、acknowledgement は CLI が
    同じ操作で書く (close_request の応える行と同じ形)。direct message で届いた言葉は session_answer と同じ。"""
    text, source = _human_words(conn, words, "reply")
    target = human_request_target(_human_request_of_row(conn, rid)["ref"])
    _unanswered_human_request(conn, target, text)
    return _reply_refusing_canceled(conn, target, lambda: _post(conn, "driver", "driver", "notice", text, source, target, first_reply=True))


def human_requests(conn: Record) -> list[dict]:
    """人に宛てた依頼と知らせごとに 1 件、種類・書き手・文・人が確かめたか・人の応え・thread を組み立てる。

    依頼の行は、最初の依頼の行と、その後の問い直しの行の連なり (問い直しの行は、前の行に応えた dashboard の人の応えを header の
    `unresolved` に持つ)。今の行 `ref` は最後の問い直しの行か、無ければ依頼の行で、最初の行は `first` に持つ (知らせは同じ行)。
    文 `text`・issue・時刻 `at` は最初の行の値、acknowledgement・応える行 `response`・取り消しは今の行の値。`thread` は最初の行より
    後の行 (人の応えの行と問い直しの行) を書かれた順に並べた列。`replied` は、今の行が応える行の無い問い直しの行か。"""
    acks = _acknowledged(conn, "dashboard")
    answered = _replied(conn)
    # 応える行は、dashboard が書く人の応えか、goal を進めるセッションが書く session で受けた応え
    responses = {m["reply_to"]: m for w in ("dashboard", "driver") for m in _messages(conn, writer=w) if m["reply_to"]}
    to_dashboard = _messages(conn, recipient="dashboard")
    reasks = {m["header"]["unresolved"]: m for m in to_dashboard if _is_human_request_reply(m)}
    canceled = _canceled(conn)
    out = []
    for m in to_dashboard:
        if not _is_human_row(m):
            continue
        current, thread = m, []
        while (response := responses.get(_ref(current))) is not None:
            thread.append(_thread_row(THREAD_HUMAN, "dashboard" if response["writer"] == "dashboard" else "session",
                                      _ref(response), response["at"], response["body"]))
            reask = reasks.get(_ref(response))
            if reask is None:
                break
            thread.append(_thread_row(THREAD_REPLY, "driver", _ref(reask), reask["at"], reask["body"]))
            current = reask
        ref = _ref(current)
        session, issue, response = m["header"].get("session"), m["header"].get("issue"), responses.get(ref)
        entry = {
            "ref": ref, "first": _ref(m), "kind": m["kind"], "from": m["writer"],
            "session": session if isinstance(session, str) else None,
            "issue": issue if isinstance(issue, str) else None, "at": m["at"],
            "text": m["body"], "acknowledged": (current["writer"], current["id"]) in acks,
            "response": {"ref": _ref(response), "at": response["at"], "text": response["body"]} if response else None,
            "thread": thread,
            "canceled": canceled.get(ref),
            # 知らせは、書いたセッションが受けた依頼に応える行が付いたら、用が済んでいる
            "settled": m["kind"] == "notice" and isinstance(m["header"].get("dialog_request"), int)
            and ("driver", m["header"]["dialog_request"]) in answered,
        }
        # dashboard が対応待ちに出すのは、今の行に人の応えも取り消しも無い依頼と、用の済んでいない知らせ
        entry["open"] = not entry["settled"] if m["kind"] == "notice" else response is None and ref not in canceled
        entry["replied"] = entry["open"] and current is not m
        out.append(entry)
    return out


def open_human_requests(conn: Record) -> list[dict]:
    """dashboard が対応待ちに出している人に宛てた依頼と知らせ。終わった goal は対応待ちを持たないので、空にする。"""
    if current_state(conn) not in ACTIVE_STATES:
        return []
    return [r for r in human_requests(conn) if r["open"]]


def undelivered(conn: Record) -> list[dict]:
    """dashboard が goal を進めるセッションに宛てて書いた行 (人の答え・人の応え・Command Message) のうち、acknowledgement の無いもの。

    `what` は行の種類 (答え・応え・Command Message の言葉)。どれだけ待ったら未達とするかは、読む側 (dashboard) が `at` から決める。"""
    acks = _acknowledged(conn, "driver")
    row_qid = _row_qid(conn)
    out = []
    for m in _messages(conn, writer="dashboard", recipient="driver"):
        if ("dashboard", m["id"]) in acks:
            continue
        answers_question = not m["reply_to"] or _question_target(m, row_qid) is not None
        what = (m["header"]["command"] if _is_command(m) else "direct message" if _is_direct_message(m)
                else "答え" if answers_question else "応え")
        out.append({"ref": f"dashboard:{m['id']}", "at": m["at"], "what": what})
    return out


def driver_ack(conn: Record, targets: list[tuple[str, int]]) -> None:
    """読んだ行に acknowledgement を書く。Command Message は当てるか当てなかったことを残してから書くので、apply_command だけが書く。
    direct message には、応える行 (dm_reply) を書いた後にだけ書く。"""
    commands = {("dashboard", m["id"]) for m in _commands(conn)}
    dms = {("dashboard", m["id"]) for m in _messages(conn, writer="dashboard") if _is_direct_message(m)}
    replied = _replied(conn)
    for t in targets:
        if t in commands:
            raise RecordError(f"{t[0]}:{t[1]} は Command Message なので、driver apply-command で扱う")
        if t in dms and t not in replied:
            raise RecordError(f"{t[0]}:{t[1]} は応える行の無い direct message なので、driver dm-reply で返事を書いてから ack する")
    _ack(conn, "driver", targets)


def request_row(conn: Record, rid: int) -> dict:
    found = [m for m in _messages(conn, writer="driver") if m["id"] == rid]
    if not found:
        raise RecordError(f"依頼の行 {rid} が無い")
    if found[0]["kind"] != "request" or found[0]["to"] != "dialog":
        raise RecordError(f"行 {rid} は依頼の行でない")
    return _row(found[0])


def readable_request(conn: Record, rid: int) -> dict:
    """対話用のセッションが受け取れる依頼の行。header の形が違う依頼は RecordError (読んだことにも、応えたことにもしない)。"""
    r = request_row(conn, rid)
    if "malformed" in r:
        raise RecordError(f"依頼の行 {rid} は受け取れない ({r['malformed']})")
    return r


# 記録元 (transcript-query の入力元の名前) → その実行環境が今の session の id を入れる環境変数
DIALOG_SESSION_ENV = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID", "agy": "ANTIGRAVITY_CONVERSATION_ID"}
DIALOG_SESSION = "dialog_session"


def dialog_ack(conn: Record, rid: int, source: str) -> None:
    """依頼 rid に acknowledgement を付け、新しく付いたときだけ対話の参照先を残す。

    参照先を残せない失敗は stderr に出して成功のまま返す (依頼に acknowledgement を 2 度付けられないので、失敗にすると対話が始まらない)。"""
    readable_request(conn, rid)
    if _ack(conn, "dialog", [("driver", rid)]):
        raise RecordError(f"依頼 driver:{rid} の acknowledgement が既にある (読み終えた依頼)")
    try:
        _record_dialog_session(conn, rid, source)
    except (RecordError, OSError) as e:
        print(f"warning: 依頼 driver:{rid} は受け取ったが、対話の参照先を残せなかった ({e})。対話はそのまま始める", file=sys.stderr)


def _record_dialog_session(conn: Record, rid: int, source: str) -> None:
    if source not in DIALOG_SESSION_ENV:
        raise RecordError(f"記録元 {source!r} の session の id の取り方が無い")
    session = os.environ.get(DIALOG_SESSION_ENV[source], "")
    if not SESSION_ID_RE.fullmatch(session):
        raise RecordError(f"環境変数 {DIALOG_SESSION_ENV[source]} を session の id として読めない: {session!r}")
    _record(conn, DIALOG_SESSION, {"request": rid, "source": source, "session_id": session}, writer="dialog")


def _dialog_sessions(conn: Record) -> dict[int, dict]:
    """依頼の行の番号 → 受けた対話の参照先。"""
    return {r["header"]["request"]: {"source": r["header"]["source"], "session_id": r["header"]["session_id"], "at": r["at"]}
            for r in conn.rows if r["writer"] == "dialog" and r["kind"] == "record" and r["header"].get("kind") == DIALOG_SESSION}


def notice(conn: Record, rid: int, qid: str | None, text: str) -> int:
    """対話用のセッションが知らせを書く。人の答えを運ぶ知らせ (qid あり) は問いの今の行に、ほかの知らせは受けた依頼 rid に応える行にする。"""
    if not text.strip():
        raise RecordError("知らせが空")
    readable_request(conn, rid)
    target = _current_row(conn, qid) if qid else ("driver", rid)
    return _post(conn, "dialog", "driver", "notice", text, {}, target)


CLOSED_BY_RELAYED_NOTICE = "対話用のセッションが知らせの行を書けず、人が知らせの全文を goal を進めるセッションに伝えた"
CLOSED_WITH_QUESTIONS_SETTLED = "宛先の対話用のセッションが残っておらず、依頼が挙げた問いに答えの無い問いが残っていない"
REHANDED = "宛先の対話用のセッションが残っていないので、依頼の行 {} へ渡し直した"


def close_request(conn: Record, rid: int, rehanded_to: int | None = None, settled: list[str] | None = None) -> int:
    """goal を進めるセッションが依頼に応える行を `--first-reply` で書く (自分に宛てた行なので、acknowledgement は CLI が同じ操作で書く)。

    rehanded_to があれば、宛先が残っていない依頼を渡し直した先を記す行。settled (依頼が挙げた問いの番号) があれば、宛先が残っておらず、
    挙げた問いに答えの無い問いが残っていない依頼を閉じる行 (header の `settled` に番号を持つ)。答えの無い問いが 1 つでもあれば
    RecordError。どちらでもなければ、人が知らせの全文を伝えた依頼を閉じる行。"""
    readable_request(conn, rid)
    if ("driver", rid) in _replied(conn):
        raise RecordError(f"依頼の行 {rid} には応える行が既にある")
    if settled:
        questions = {q["qid"]: q for q in _questions(conn)}
        for qid in settled:
            if qid not in questions:
                raise RecordError(f"問い {qid} が無い")
            if questions[qid]["open"]:
                raise RecordError(f"問い {qid} は答えの無い問いなので、依頼の行 {rid} を閉じない。次の対話用のセッションへ渡し直す")
        text, header = CLOSED_WITH_QUESTIONS_SETTLED, {"settled": list(dict.fromkeys(settled))}
    elif rehanded_to is None:
        text, header = CLOSED_BY_RELAYED_NOTICE, {}
    else:
        if rehanded_to == rid:
            raise RecordError(f"依頼の行 {rid} を自分自身へ渡し直したとは書けない")
        readable_request(conn, rehanded_to)
        text, header = REHANDED.format(rehanded_to), {"rehanded_to": rehanded_to}
    return _post(conn, "driver", "driver", "notice", text, header, ("driver", rid), first_reply=True)


# goal を進める session の id (Claude Code の session の id)。dashboard が transcript の file の名前に使うので、path にならない字だけにする
SESSION_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def set_session_id(conn: Record, session: str) -> None:
    """goal を進める session の id を書く。記録が持つのは最後に書いた 1 つで、書くたびに前の id と置き換わる。"""
    if not SESSION_ID_RE.fullmatch(session):
        raise RecordError(f"session の id として読めない: {session!r}")
    append(conn, "session", {"id": session})


def session_id(conn: Record) -> str | None:
    """goal を進める session の今の id (最後に書いた id)。書かれていなければ None。"""
    found = rows(conn, "session")
    return found[-1]["id"] if found else None


def session_ids(conn: Record) -> list[str]:
    """goal を進めた session の id すべて (書かれた順。同じ id を書き直したものは最初に書いた位置の 1 つ)。"""
    return list(dict.fromkeys(r["id"] for r in rows(conn, "session")))


def _is_direct_message(m: dict) -> bool:
    """dashboard が goal を進める役に宛てて書いた direct message (種類は依頼、応える先を持たない) か。"""
    return (m["writer"] == "dashboard" and m["to"] == "driver" and m["kind"] == "request" and not m["reply_to"]
            and m["header"].get(DIRECT_MESSAGE) is True)


def _direct_message_row(conn: Record, mid: int) -> dict:
    """dashboard の行 mid の direct message。direct message でなければ RecordError。"""
    found = [m for m in _messages(conn, writer="dashboard") if m["id"] == mid and _is_direct_message(m)]
    if not found:
        raise RecordError(f"dashboard:{mid} は direct message でない")
    return found[0]


def direct_message(conn: Record, text: str) -> int:
    """dashboard が、人が画面で送った文を逐語で本文にした direct message を、goal を進める役に宛てて書く。

    終わった goal (受け入れ済み・取り下げ) には書かない (読む役がいない)。"""
    if not text.strip():
        raise RecordError("direct message が空")
    state = current_state(conn)
    if state not in ACTIVE_STATES:
        raise RecordError(f"goal は {state} で、終わった goal には direct message を書かない")
    return _post(conn, "dashboard", "driver", "request", text, {DIRECT_MESSAGE: True})


def dm_reply(conn: Record, mid: int, text: str) -> int:
    """goal を進める役が、direct message mid への返事の文を本文にした応える行を書く。応える行は 1 つの direct message に 1 つまで。"""
    if not text.strip():
        raise RecordError("返事が空")
    _direct_message_row(conn, mid)
    if ("dashboard", mid) in _replied(conn):
        raise RecordError(f"direct message dashboard:{mid} には応える行が既にある")
    return _post(conn, "driver", "dashboard", "reply", text, {}, ("dashboard", mid), first_reply=True)


class FromDirectMessage(NamedTuple):
    """人の言葉が direct message で届いたこと。言葉は、dashboard の行 row の direct message の文を逐語で写す。"""
    row: int


# 人の言葉: 人が goal を進めるセッションで言った文の逐語か、言葉が届いた direct message
HumanWords = str | FromDirectMessage


# 人の言葉を写す行の種類: session で受けた答え (header に `via: session` を持つ)・session で受けた応え・状態の行
WordsKind = Literal["answer", "reply", "state"]


def _copied_direct_messages(conn: Record, kind: WordsKind) -> set[str]:
    """kind の行に言葉を写した direct message の参照 (答えと応えは行の header、状態は状態の行が持つ元)。"""
    if kind == "state":
        return {r["from_direct_message"] for r in rows(conn, "state") if "from_direct_message" in r}
    return {m["header"]["from_direct_message"] for m in _messages(conn, writer="driver")
            if "from_direct_message" in m["header"] and (m["header"].get("via") == "session") == (kind == "answer")}


def _human_words(conn: Record, words: HumanWords, kind: WordsKind) -> tuple[str, dict]:
    """kind の行に書く人の言葉の本文と、その行に足す元 (direct message から写したときは `from_direct_message`。それ以外は空)。

    direct message でない行・同じ種類の行に言葉を既に写した direct message・acknowledgement の付いた (扱い終えた) direct message
    は RecordError (同じ人の言葉を同じ種類の行に 2 度当てない。1 つの direct message が答えと応えを兼ねるのは受ける)。"""
    if isinstance(words, str):
        return words, {}
    ref = f"dashboard:{words.row}"
    body = _direct_message_row(conn, words.row)["body"]
    if ("dashboard", words.row) in _acknowledged(conn, "driver") or ref in _copied_direct_messages(conn, kind):
        raise RecordError(f"{ref} は扱った direct message (同じ種類の行に言葉を写したか、acknowledgement が付いている) なので、言葉を写さない")
    return body, {"from_direct_message": ref}


def direct_messages(conn: Record) -> list[dict]:
    """direct message ごとに、行の参照 `ref`・文 `text`・時刻 `at`・goal を進める役が受け取ったか `acknowledged`・
    返事 `reply` (応える行の `ref`・`at`・`text`。無ければ None) を、書かれた順に組み立てる。"""
    acks = _acknowledged(conn, "driver")
    replies = {m["reply_to"]: m for m in _messages(conn, writer="driver", recipient="dashboard") if m["reply_to"]}
    out = []
    for m in _messages(conn, writer="dashboard", recipient="driver"):
        if not _is_direct_message(m):
            continue
        ref, reply = _ref(m), replies.get(_ref(m))
        out.append({"ref": ref, "at": m["at"], "text": m["body"], "acknowledged": ("dashboard", m["id"]) in acks,
                     "reply": {"ref": _ref(reply), "at": reply["at"], "text": reply["body"]} if reply else None})
    return out


def events(conn: Record, row_qid: dict[int, str]) -> list[dict]:
    """起きたこと: driver の起きたことの行と、取り消しの行から組み立てる行 (`{id, at, kind: event, text}`) を、driver の番号の順に。"""
    canceled = [{"id": m["id"], "at": m["at"], "kind": "event",
                 "text": (f"問い {row_qid[_pair(m['cancels'])[1]]} を取り消した: {m['body']}" if _pair(m["cancels"])[1] in row_qid
                          else f"人に宛てた依頼 {_first_of(conn, m['cancels'])} を取り消した: {m['body']}")}
                for m in _messages(conn, writer="driver") if m["cancels"]]
    return sorted(_event_history(conn) + canceled, key=lambda r: r["id"])


def _event_history(conn: Record) -> list[dict]:
    history = rows(conn, "event")
    handled = {r["handled_report"] for r in history if "handled_report" in r}
    settled = {r["settled_triage_stop"] for r in history if "settled_triage_stop" in r}
    for event in history:
        if "report_file" in event or "report_agent" in event:
            event["report_pending"] = event["id"] not in handled
        if "triage_stop" in event:
            event["triage_pending"] = event["id"] not in settled
    return history


def _triage_stop_event(conn: Record, proposal_file: str | None, settles: int | None) -> dict:
    fields = {}
    if proposal_file is not None:
        proposal = _read_json(proposal_file)
        required = {"issue", "base", "patch", "follow_up"}
        if (not isinstance(proposal, dict) or not required <= proposal.keys()
                or proposal.keys() - required - {"report", "application", "reselect"}
                or not all(isinstance(proposal[key], str) for key in ("issue", "base", "patch"))
                or not isinstance(proposal["follow_up"], bool)
                or not ISSUE_REF_RE.fullmatch(proposal["issue"])):
            raise RecordError("停止案の JSON には issue・base・patch の文字列と follow_up の真偽値が要る")
        if "report" in proposal:
            _check_triage_report(conn, proposal["issue"], proposal["report"])
        if "application" in proposal and (not isinstance(proposal["application"], dict)
                                          or not proposal["application"]):
            raise RecordError("反映予定と証拠を application の JSON object に置く")
        if "reselect" in proposal and (proposal["reselect"] is not True or settles is None):
            raise RecordError("現行版の選び直しは未解決の停止案を置き換えて記録する")
        fields["triage_stop"] = proposal
    if settles is not None:
        previous = next((r for r in _event_history(conn)
                         if r["id"] == settles and r.get("triage_pending")), None)
        if previous is None:
            raise RecordError("未解決の triage の停止行の番号が要る")
        if proposal_file is not None and fields["triage_stop"]["issue"] != previous["triage_stop"]["issue"]:
            raise RecordError("置き換える案の issue が停止行と異なる")
        fields["settled_triage_stop"] = settles
    return fields


def _check_triage_report(conn: Record, issue: str, report: object) -> None:
    if not isinstance(report, dict) or set(report) != {"request", "reply"}:
        raise RecordError("停止案の report には request と reply の行参照が要る")
    response = next((r for r in _messages(conn) if _ref(r) == report["reply"]), None)
    if (response is None or response["reply_to"] != report["request"]
            or not any(r["kind"] == "request" and r["issue"] == issue and report["request"] in _rows_of(r)
                       and any(t["ref"] == report["reply"] and t["kind"] == THREAD_HUMAN for t in r["thread"])
                       for r in human_requests(conn))):
        raise RecordError("停止案の issue・報告・応えた依頼の版が一致しない")


def _first_of(conn: Record, ref: str) -> str:
    """人に宛てた依頼の今の行 ref の、最初の行の参照 (問い直しの行でなければ ref のまま)。"""
    return next((r["first"] for r in human_requests(conn) if r["ref"] == ref), ref)


def summarize(conn: Record) -> dict:
    """行から記録の今の姿を組み立てる (dashboard と `driver show` が使う)。"""
    meta = rows(conn, "meta")[0]
    driver_acks = _acknowledged(conn, "driver")
    dialog_acks = _acknowledged(conn, "dialog")
    dialog_sessions = _dialog_sessions(conn)
    answered = _replied(conn)
    read = rows(conn)
    issues = _latest_issue_changes(read)
    states = [r for r in read if r["kind"] == "state"]
    row_qid = _row_qid(conn)
    questions = _questions(conn)
    return {
        "version": meta["version"],
        "issue_repo": meta["issue_repo"],
        "cl_repo": meta["cl_repo"],
        "tracker": meta["tracker"],
        "state": _state_of(read),
        "state_history": states,
        "session_id": session_id(conn),
        "session_ids": session_ids(conn),
        "contract": _current_contract(read),
        "issues": [r["ref"] for r in issues.values() if r["op"] == "add"],
        "issue_changes": rows(conn, "issue"),
        "issue_plans": _issue_plans(read),
        "pending_send_back": _pending_send_back(read),
        "questions": questions,
        "requests": [
            {**_row(m), "acknowledged": ("driver", m["id"]) in dialog_acks, "replied": ("driver", m["id"]) in answered,
             "dialog_session": dialog_sessions.get(m["id"])}
            for m in _messages(conn, writer="driver", recipient="dialog") if m["kind"] == "request"
        ],
        "human_requests": human_requests(conn),
        "human_reports": human_reports(conn),
        "notices": [
            {**_row(m, row_qid), "acknowledged": (m["writer"], m["id"]) in driver_acks}
            for m in _messages(conn, recipient="driver")
            # session で受けた答えと答えの当てはめは、問いの欄 (questions) に出す
            if m["kind"] == "notice" and not {"via", "reading", "undecided"} & set(m["header"])
        ],
        "evidence": [r for r in read if r["kind"] == "evidence"],
        "conditions": acceptance_status(read, questions),
        "events": events(conn, row_qid),
        "undelivered": undelivered(conn),
        "direct_messages": direct_messages(conn),
        "basis": basis_of(read),
        "commands": [
            {"ref": f"dashboard:{m['id']}", "at": m["at"], "command": m["header"]["command"], "basis": m["header"]["basis"],
             "text": m["body"], "acknowledged": ("dashboard", m["id"]) in driver_acks,
             "applied": any(s.get("command_ref") == f"dashboard:{m['id']}" for s in states)}
            for m in _commands(conn)
        ],
    }


def list_records(root: Path) -> list[dict]:
    """置き場の `*/*.db` の記録ごとに、`path` と今の状態 `state` か、読めない記録なら理由 `unreadable`。"""
    _require_logbook()  # CLI が無ければ、記録ごとの「読めない」に化けさせずに止める
    out = []
    for path in sorted(root.glob("*/*.db")):
        try:
            out.append({"path": str(path), "state": current_state(connect(path))})
        except (RecordError, OSError, IndexError) as e:
            out.append({"path": str(path), "unreadable": str(e)})
    return out


def _signal_text(m: dict, row_qid: dict[int, str]) -> str:
    r = _row(m, row_qid)
    if r.get("qid"):
        return f"{r['qid']} への答え"
    if r.get("qids"):
        return f"{'・'.join(r['qids'])} への一括の答え"
    if r["kind"] == "command":
        return f"{r['command']} の Command Message"
    if r["kind"] == "direct_message":
        return "direct message"
    if m["writer"] == "dashboard" and m["reply_to"]:
        return f"人に宛てた依頼 {m['reply_to']} への応え"
    return "知らせ"


def question_summary(conn: Record, qid: str) -> dict:
    found = [q for q in summarize(conn)["questions"] if q["qid"] == qid]
    if not found:
        raise RecordError(f"問い {qid} が無い")
    return found[0]


def wait(db: Path, held: list[tuple[str, int]], interval: float, session: int) -> int:
    """宛てた行のうち acknowledgement が無く held に無いものが出るまで、何も出さずに待つ (`logbook unread` を間隔ごとに呼ぶ)。
    出たらそれを 1 行ずつ出して終わる。pid が session の process が無くなったら、何も出さずに終わる。"""
    connect(db)
    while True:
        if not session_pid.alive(session):
            session_pid.announce_gone(session)
            return 0
        pending = [m for m in _cli("unread", db, "--reader", "driver")["rows"] if (m["writer"], m["id"]) not in held]
        if pending:
            row_qid = _row_qid(Record(db))
            for m in pending:
                print(f"未読の行 {m['writer']}:{m['id']} ({_signal_text(m, row_qid)})", flush=True)
            return 0
        time.sleep(interval)


def wait_ack(db: Path, rid: int, timeout: float) -> bool:
    """依頼の行 rid に acknowledgement か応える行が付けば真、付かないまま時間が切れたら偽 (`logbook wait-ack`)。"""
    connect(db)
    return _cli("wait-ack", db, f"driver:{rid}", "--timeout", timeout, timeout_ok=True) is not None


def close(conn: Record) -> str:
    """goal を進めるセッションが、goal の logbook を閉じる行を書き、その行の参照を返す (既に閉じていれば閉じた行の参照)。
    閉じた後は、どの書き手も書けない。"""
    return conn.write("close", conn.db, "--by", "driver")["ref"]


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise RecordError(f"JSON の file を読めない ({path}: {e})") from e


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise RecordError(f"file を読めない ({path}: {e})") from e


def _human_words_arg(a: argparse.Namespace) -> HumanWords | None:
    """`--from-dm` か `--words-file` で渡された人の言葉 (どちらも無ければ None)。"""
    if a.from_dm:
        return FromDirectMessage(a.from_dm[1])
    return _read_text(a.words_file) if a.words_file else None


def _row_ref(kinds: str):
    def parse(s: str) -> tuple[str, int]:
        m = re.fullmatch(rf"({kinds}):([0-9]+)", s)
        if not m:
            raise argparse.ArgumentTypeError(f"<{kinds}>:<行の番号> の形にする: {s}")
        return m.group(1), int(m.group(2))
    return parse


def _issue_ref(s: str) -> str:
    if not ISSUE_REF_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"<置き場>#<N> の形にする: {s}")
    return s


def _qid(s: str) -> str:
    if not QUESTION_ID_RE.fullmatch(s):
        raise argparse.ArgumentTypeError(f"Q<n> の形にする: {s}")
    return s


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    roles = p.add_subparsers(dest="role", required=True)

    d = roles.add_parser("driver").add_subparsers(dest="cmd", required=True)
    c = d.add_parser("create")
    c.add_argument("db", type=Path)
    c.add_argument("--issue-repo", required=True)
    c.add_argument("--cl-repo", required=True)
    c.add_argument("--tracker", required=True, choices=TRACKERS)
    s = d.add_parser("contract")
    s.add_argument("db", type=Path)
    proposal = s.add_mutually_exclusive_group(required=True)
    proposal.add_argument("--file")
    proposal.add_argument("--withdraw-draft", action="store_true", help="合意前の案を合意の対象から外す")
    s.add_argument("--plan-file", help="契約の案と一緒に記録する issue 登録予定の JSON")
    for name in ("question", "evidence"):
        s = d.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("--file", required=True)
    s = d.add_parser("state", description="合意・受け入れ・差し戻しには --seen と人の明示の言葉が必要")
    s.add_argument("db", type=Path)
    s.add_argument("state", choices=STATES)
    words = s.add_mutually_exclusive_group()
    words.add_argument("--words-file", help="会話で受けた人の言葉の逐語")
    words.add_argument("--from-answer", type=_row_ref("dashboard|driver|dialog"), help="版を持つ問いに応えた人の答えの ref")
    words.add_argument("--from-dm", type=_row_ref("dashboard"))
    s.add_argument("--reason")
    s.add_argument("--seen", type=int, help="人に提示した記録の版 (driver show の basis)")
    s = d.add_parser("issue")
    s.add_argument("op", choices=("add", "remove"))
    s.add_argument("--db", type=Path, required=True)
    s.add_argument("--ref", type=_issue_ref, required=True)
    s.add_argument("--reason", required=True)
    s = d.add_parser("issue-plan")
    s.add_argument("db", type=Path)
    plan = s.add_mutually_exclusive_group(required=True)
    plan.add_argument("--file")
    plan.add_argument("--bind", type=int, nargs=2, metavar=("PLAN", "ITEM"))
    plan.add_argument("--complete", type=int, metavar="PLAN")
    s.add_argument("--ref", type=_issue_ref)
    s.add_argument("--replace-ref", type=_issue_ref, metavar="OLD_REF")
    s.add_argument("--send-back", type=int, metavar="STATE_ID")
    s.add_argument("--swap-with", type=int, metavar="ITEM")
    s = d.add_parser("request")
    s.add_argument("db", type=Path)
    s.add_argument("--to", required=True)
    s.add_argument("--file", required=True)
    s = d.add_parser("human-request")
    s.add_argument("db", type=Path)
    s.add_argument("--issue", type=_issue_ref)
    s.add_argument("--file", required=True)
    s = d.add_parser("human-request-reply")
    s.add_argument("db", type=Path)
    s.add_argument("source", type=_row_ref("dashboard"))
    s.add_argument("--reply-file", required=True)
    s = d.add_parser("human-report")
    s.add_argument("db", type=Path)
    s.add_argument("reply", type=_row_ref("dashboard|driver"))
    s = d.add_parser("human-report-handled")
    s.add_argument("db", type=Path)
    s.add_argument("reply", type=_row_ref("dashboard|driver"))
    s.add_argument("--file", required=True)
    s = d.add_parser("event")
    s.add_argument("db", type=Path)
    text = s.add_mutually_exclusive_group(required=True)
    text.add_argument("--text")
    text.add_argument("--file")
    report = s.add_mutually_exclusive_group()
    report.add_argument("--report-file", type=Path)
    report.add_argument("--report-agent")
    report.add_argument("--handled-report", type=int)
    s.add_argument("--triage-stop-file")
    settlement = s.add_mutually_exclusive_group()
    settlement.add_argument("--settles-triage-stop", type=int)
    settlement.add_argument("--withdraws-triage-stop", type=int, metavar="ID")
    for name in ("unread", "open-requests", "open-human-requests", "close"):
        d.add_parser(name).add_argument("db", type=Path)
    s = d.add_parser("show")
    s.add_argument("db", type=Path)
    s.add_argument("--question", type=_qid)
    s = d.add_parser("close-request")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    how = s.add_mutually_exclusive_group()
    how.add_argument("--rehanded-to", type=int)
    how.add_argument("--questions-settled", nargs="+", type=_qid)
    s = d.add_parser("cancel")
    s.add_argument("db", type=Path)
    which = s.add_mutually_exclusive_group(required=True)
    which.add_argument("--question", type=_qid)
    which.add_argument("--request", type=int)
    s.add_argument("--reason-file", required=True)
    s = d.add_parser("ack")
    s.add_argument("db", type=Path)
    s.add_argument("targets", nargs="+", type=_row_ref("dashboard|dialog"))
    s = d.add_parser("session-reply")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    words = s.add_mutually_exclusive_group(required=True)
    words.add_argument("--words-file")
    words.add_argument("--from-dm", type=_row_ref("dashboard"))
    s = d.add_parser("session-answer")
    s.add_argument("db", type=Path)
    s.add_argument("--question", nargs="+", required=True, type=_qid)
    words = s.add_mutually_exclusive_group(required=True)
    words.add_argument("--words-file")
    words.add_argument("--from-dm", type=_row_ref("dashboard"))
    s = d.add_parser("session-id")
    s.add_argument("db", type=Path)
    s.add_argument("--id", required=True)
    s = d.add_parser("dm-reply")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_row_ref("dashboard"))
    s.add_argument("--reply-file", required=True)
    s = d.add_parser("reading")
    s.add_argument("db", type=Path)
    s.add_argument("source", type=_row_ref("dashboard|driver"))
    s.add_argument("--question", required=True, type=_qid)
    how = s.add_mutually_exclusive_group(required=True)
    how.add_argument("--option", type=int)
    how.add_argument("--unresolved", action="store_true")
    s.add_argument("--reply-file")
    s = d.add_parser("relay")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_row_ref("dashboard|dialog|driver"))
    s.add_argument("--out", required=True, type=Path)
    s.add_argument("--question-out", required=True, type=Path)
    s.add_argument("--ack", action="store_true")
    s = d.add_parser("apply-command")
    s.add_argument("db", type=Path)
    s.add_argument("target", type=_row_ref("dashboard"))
    s = d.add_parser("wait")
    s.add_argument("db", type=Path)
    s.add_argument("--held", nargs="+", action="extend", default=[], type=_row_ref("dashboard|dialog"))
    s.add_argument("--interval", type=float, default=2.0)
    s.add_argument("--session-pid", type=int, required=True)
    s = d.add_parser("wait-ack")
    s.add_argument("db", type=Path)
    s.add_argument("request", type=int)
    s.add_argument("--timeout", type=float, required=True)
    d.add_parser("list").add_argument("root", type=Path)

    g = roles.add_parser("dialog").add_subparsers(dest="cmd", required=True)
    for name in ("read", "ack"):
        s = g.add_parser(name)
        s.add_argument("db", type=Path)
        s.add_argument("request", type=int)
        if name == "ack":
            s.add_argument("--source", required=True)
    s = g.add_parser("human-notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--file", required=True)
    s = g.add_parser("notice")
    s.add_argument("db", type=Path)
    s.add_argument("--request", type=int, required=True)
    s.add_argument("--question", type=_qid)
    s.add_argument("--file", required=True)

    return p.parse_args(argv)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run(a: argparse.Namespace) -> int:
    if a.role == "driver" and a.cmd == "create":
        create(a.db, a.issue_repo, a.cl_repo, a.tracker)
        return 0
    if a.role == "driver" and a.cmd == "list":
        for r in list_records(a.root):
            print(json.dumps(r, ensure_ascii=False))
        return 0
    if a.role == "driver" and a.cmd == "wait":
        return wait(a.db, a.held, a.interval, a.session_pid)
    if a.role == "driver" and a.cmd == "wait-ack":
        return 0 if wait_ack(a.db, a.request, a.timeout) else 3
    conn = connect(a.db)
    if a.role == "dialog":
        if a.cmd == "read":
            r = readable_request(conn, a.request)
            _print_json({"to": r.get("to"), "text": r["text"]})
        elif a.cmd == "ack":
            dialog_ack(conn, a.request, a.source)
        elif a.cmd == "human-notice":
            print(dialog_human_notice(conn, a.request, _read_text(a.file)))
        else:
            print(notice(conn, a.request, a.question, _read_text(a.file)))
        return 0
    if a.cmd == "contract":
        if a.withdraw_draft:
            if a.plan_file:
                raise RecordError("--plan-file は契約の案を公開するときに使う")
            withdraw_contract(conn)
        else:
            plan = _plan_entries(_read_json(a.plan_file)) if a.plan_file else None
            set_contract(conn, _read_json(a.file), plan)
    elif a.cmd == "state":
        set_state(conn, a.state, _human_words_arg(a), a.reason, seen=a.seen,
                  answer_ref=_ref_of(a.from_answer) if a.from_answer else None)
    elif a.cmd == "issue":
        change_issue(conn, a.op, a.ref, a.reason)
    elif a.cmd == "issue-plan":
        print(change_issue_plan(conn, a.file, a.bind, a.ref, a.complete,
                                replace_ref=a.replace_ref, send_back=a.send_back, swap_with=a.swap_with))
    elif a.cmd == "question":
        print(add_question(conn, _read_json(a.file)))
    elif a.cmd == "request":
        print(_post(conn, "driver", "dialog", "request", _read_text(a.file), {"to": a.to}))
    elif a.cmd == "human-request":
        print(driver_human_request(conn, _read_text(a.file), a.issue))
    elif a.cmd == "human-request-reply":
        print(human_request_reply(conn, a.source, _read_text(a.reply_file)))
    elif a.cmd == "human-report":
        _print_json(receive_human_report(conn, a.reply))
    elif a.cmd == "human-report-handled":
        handle_human_report(conn, a.reply, _read_text(a.file))
    elif a.cmd == "evidence":
        add_evidence(conn, _read_json(a.file))
    elif a.cmd == "event":
        event = {"text": a.text if a.file is None else _read_text(a.file)}
        if a.withdraws_triage_stop is not None:
            if a.triage_stop_file is not None or not event["text"].strip():
                raise RecordError("取り下げには理由が要る。置き換えの案は同時に指定できない")
            event.update(_triage_stop_event(conn, None, a.withdraws_triage_stop))
            event["triage_stop_withdrawn"] = True
        if a.triage_stop_file is not None or a.settles_triage_stop is not None:
            event.update(_triage_stop_event(conn, a.triage_stop_file, a.settles_triage_stop))
        if a.report_file is not None:
            if not a.report_file.is_absolute() or a.report_file.exists():
                raise RecordError("報告には未使用の絶対 path が要る")
            path = str(a.report_file.resolve())
            if any(r.get("report_file") == path for r in rows(conn, "event")):
                raise RecordError("報告の path は起動ごとに分ける")
            event["report_file"] = path
        elif a.report_agent is not None:
            if not a.report_agent.strip():
                raise RecordError("agent id が空")
            event["report_agent"] = a.report_agent
        elif a.handled_report is not None:
            if not any(r["id"] == a.handled_report and r.get("report_pending") for r in _event_history(conn)):
                raise RecordError("未処理の起動の番号が要る")
            event["handled_report"] = a.handled_report
        number = append(conn, "event", event)
        if a.report_file is not None or a.report_agent is not None or a.triage_stop_file is not None:
            print(number)
    elif a.cmd == "unread":
        _print_json(unread(conn))
    elif a.cmd == "open-human-requests":
        _print_json([{k: r[k] for k in ("ref", "first", "issue", "at", "acknowledged")} for r in open_human_requests(conn)])
    elif a.cmd == "open-requests":
        _print_json(open_requests(conn))
    elif a.cmd == "close-request":
        print(close_request(conn, a.request, a.rehanded_to, a.questions_settled))
    elif a.cmd == "cancel":
        reason = _read_text(a.reason_file)
        print(cancel_question(conn, a.question, reason) if a.question else cancel_request(conn, a.request, reason))
    elif a.cmd == "ack":
        driver_ack(conn, a.targets)
    elif a.cmd == "apply-command":
        _print_json(apply_command(conn, a.target[1]))
    elif a.cmd == "session-reply":
        print(session_human_reply(conn, a.request, _human_words_arg(a)))
    elif a.cmd == "session-answer":
        print(session_answer(conn, a.question, _human_words_arg(a)))
    elif a.cmd == "session-id":
        set_session_id(conn, a.id)
    elif a.cmd == "dm-reply":
        print(dm_reply(conn, a.target[1], _read_text(a.reply_file)))
    elif a.cmd == "reading":
        reply = _read_text(a.reply_file) if a.reply_file else None
        print(add_reading(conn, a.source, a.question, None if a.unresolved else a.option, reply))
    elif a.cmd == "relay":
        _print_json(relay(conn, a.db.stem, a.target, a.out, a.question_out, a.ack))
    elif a.cmd == "show":
        _print_json(question_summary(conn, a.question) if a.question else summarize(conn))
    elif a.cmd == "close":
        print(close(conn))
    return 0


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        return run(a)
    except RecordError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
