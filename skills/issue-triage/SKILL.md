---
name: issue-triage
description: issue を 1 件以上受けて AFK 境界で振り分け、境界の内側 (ready-for-agent・close・wontfix・前提待ち (依存先の記録と needs-triage)) は tracker へ反映し、外側の判定 (規範の文案・深掘り・人手の作業・報告者への質問) と止まったものを呼び出し元へ返す. Use when「issue を着手可 (`ready-for-agent`)・close・人待ち (`ready-for-human`) へ振り分けて tracker に反映する」「triage 待ち (`needs-triage`) の issue を処理する」.
user-invocable: true
---

# issue-triage

issue を N 件 (1 件以上) 受け、AFK 境界 (agent が人に問わず自分で決めてよい判断と、人に返す判断の境目) に従って振り分ける。境界の内側と判定したもの (前提待ちと裁いたものを含む) は承認を待たずに tracker へ反映し、外側の判定と止まったものは呼び出し元へ返す — 内側の判断は人が事後に覆せるので、承認で止めずに進めて、人が見る判断を外側に絞る。書き込む先は tracker と、§1 が置き場を決める一時 file に限る。人へどう届けるか (label で待たせるか、その場で問うか) は呼び出し元が決める。

args は issue 置き場 (省けば下の解決順で決める) と、issue ごとの `#<N>` の見出し。見出しの下に本文の書き換え案が逐語で添えられていたら、tracker 上の本文の代わりにそれを振り分けの対象にする。書き換え案には、案の元にした本文を保存した file の path (基準) も添えてもらう — 基準が無いと、案を作った後に入った他の書き手の編集を検知できない。基準の無い書き換え案は振り分けには使うが、tracker へは書き戻さずに返す。args の先頭が `番号を名指さない triage` の 1 行なら、番号を名指さない呼び出しとして §1 の `judge_unnamed` で裁く issue を絞る。この行が無ければ、渡された issue を全件裁く。

issue 置き場と CL 置き場は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md` を Read して決め、コマンドには同書のとおり `-R` で明示する。同書が止まるとしたときは、どの issue も読まず書かずに、issue ごとに §6 の停止として同書が渡すとしたものを返す。CLI 規約・label 語彙は対象 repo の `docs/agents/issue-tracker.md` / `docs/agents/triage-labels.md` を Read して決め、前提を書く先は §6 の末尾の行にする。本文は label を `needs-triage`・`needs-info`・`needs-grilling`・`ready-for-agent`・`ready-for-human`・`wontfix` の名前で書き、`triage-labels.md` が別の綴りを宣言していればその綴りで付け外しする (コマンドに書いた label と、label で絞る検索も同じ)。外の仕組みが issue に付ける印 (作業中の印など) はそのまま残し、区分と反映の条件に数えない — 外の仕組みの作業と triage を重ねないのは、issue を渡す前の呼び出し元の役割で、閉じた issue に印が残るのも意図した振る舞いになる。コマンド例は GitHub (`gh`) の綴りで、他の tracker なら読み替える。

## 1. 読む

- 原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-ai-delegation-boundary.md` を Read する — AFK 境界の中身 (人に返す判断の種類) の正本。AFK 境界に要るのはこの leaf 1 本なので、索引を経ずに path を直接開く
- issue ごとに本文と全コメントを、各コメントの中身を末尾まで省かずに読む (件数や先頭の数文字に縮めると、§2 の過去の triage のコメントの区分と、その後の新しい情報の有無を決められない)。番号を名指さない呼び出しでは、取得結果を file に受けて下の `facts` を先に出し、据え置きとした issue の本文とコメントは読まない。取得コマンドは `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/issue-fetch.py command --tracker <gh|glab> --repo <issue 置き場> <N>...` が出す。gh では `--with-blocked-by` も付ける — §5 の前提待ちの反映が、依存先が記録済みかをこの取得で読む。この取得が、gh が `blockedBy` を知らない旨のエラーで落ちたら (古い gh)、付けずに取り直す。`--tracker` の値は下の `fetch-result-keys.md` を Read して同書の決め方で決める。1 回で引ける `gh issue list` は番号で絞れず、受けた N 件のために使うと読まない issue の本文まで context に載る。出力は issue ごとに一時 file へそのまま受け (取得結果の file。§3 で `ready-for-agent-review` に渡し、同じ issue を取り直させない)、`issue-fetch.py read <file> --number <N>` に通して、以降の手順でも `read` の出力 (共通の鍵の JSON) で読む。旧本文の記録のコメントは `comments` から外れて `old_body_records` にある。`read` が exit 2 で `取り直す:` を返したら取り直し、また返れば §6 の停止として返す。tracker が gh / glab のどちらでもなければ、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/fetch-result-keys.md` を Read してそのとおりに取得し、同書の表の鍵で読む。本文は書き換えうるので、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-rewrite.md` を Read し、その「基準の保存」に従う。取得結果の file は、同書の言う「呼び出し元が先に保存した本文」に当たる。基準は issue ごとに (書き換え案の有無によらず)、取得結果の file から本文を切り出して作る (gh / glab では `issue-fetch.py body <取得結果の file> --number <N> --out <基準の file>`、ほかの tracker では表の本文の鍵)。こうすると、書き換え案の元と §5 で比べる基準が、同じ 1 回の取得に揃う。取得結果の file も基準の file も、呼び出し元が置き場を決めていなければ `mktemp` で作業ツリーの外に作る。呼び出し元が書き換え案と基準を添えた issue は、添えられた基準を使う
- open issue の題名を `gh issue list -R <issue 置き場> --state open --limit 1000 --json number,title` で 1 回だけ引いて file に受け (gh の形の一覧なら `${CLAUDE_SKILL_DIR}/scripts/issue-list.py limit <file> --limit 1000` で確かめ、exit 2 の stderr の理由が件数なら `--limit` を上げ、ほかの理由なら同じコマンドで 1 回引き直し、また返れば close の確かめと重複探しをせずに §6 の停止として返す。ほかの tracker では件数を file から数える)、下の `facts` の `--open-issues`・close の確かめ・§5 の follow-up issue の重複探しで使い回す
- issue ごとに上の `read` の出力を file に受け、`${CLAUDE_SKILL_DIR}/scripts/triage-facts.py <受けた file> --open-issues <上の一覧の file>` (cwd は対象 repo) で label とコメントの事実 (以降 `facts` と呼ぶ) を出す。§2・§5・§6 が label の有無とコメントの 1 行目で決める条件は、`facts` の値で読む。`overturned_comments` のコメントは `created_at` と `author` で引く (`index` は `read` の出力の `comments` の位置)。triage-facts.py が exit 2 で終えたら、stderr の理由を添えてその issue を §6 の停止として返す。`read` の出力が無い tracker (gh / glab のどちらでもないもの) では、script を通さずに取得結果の label とコメントを同じ条件で読む。番号を名指さない呼び出しで `judge_unnamed` が false の issue (最後の裁定の後に変化が無い) は、以降の §1 の項 (open CL・close の確かめ) にも §2 以降にも進めず、本文とコメントを読まず、tracker に何も書かない。結果は `据え置き (変化なし)` とし、`last_verdict` の `created_at` と `state` を理由に添えて返す
- issue を閉じる open CL を控える。数える CL も見つけ方も `body-rewrite.md` の「open CL の確かめ」に従い、同節の script で列挙する (gh の閉じる関連は上の取得結果の file を script に渡して引く。`read` の出力の `closed_by` が null の tracker では同書のとおり別に引く)
- close の 3 種 (重複・既に直っている・前提が変わった) は、この題名の一覧と、`git fetch` 後の `origin/<既定 branch>` で本文が名指す file・識別子を `git show` / `git grep` した結果の 2 つだけで確かめる。どちらにも当たらなければ、3 種のどれでもない (未着手) とみなす — 決定記録や過去 PR を広く読みに行くと、1 件の triage の費用が上限なく増える (この限りは close の確かめに当てる。close 以外の区分の判定では、§2 が定義する規範 (決定記録を含む) をこの限りに縛らずに読む。決定記録は対象 repo の `docs/agents/domain.md` が案内する置き場から引き、案内が無ければ読まない — 規約の path や既定の名前で探すと、置き場を宣言で入れ替えた repo では別の場所を読む)。cwd は人の checkout でありうるので HEAD は動かさない
- 未着手とみなす前に、本文が課題とする対象 (file・識別子・番号で挙げた規則や節。番号で挙げたものは番号ごとに 1 つ) を全部、`git show origin/<既定 branch>:<path>` で読み、本文が課題とする状態を示す今の文を file:line つきで引用する。今は無いものを足す対象は、足す先の file と、`git grep` で当たらなかった語を引用の代わりにする。挙げた対象の一部しか引用しないと、起票の前に直った対象を未着手と書き、直す所の無い対象に worker が着手する。引用できない対象 (既に直っている・無くなった) が全部なら close にし、一部なら §2 の引用できない対象の項に従う。本文が前提とする変更 (別の issue の実装や open CL がこれから足す file・規範) に当たる対象は、どちらにも数えずに §2 の前提の項で扱う
- `wontfix` は、本文の中身を `docs/agents/issue-tracker.md` の「follow-up issue の起票」節の「単位の外」の箇条と、その節に repo が足した補足に照らして決め、`wontfix` の判定の基準に当てるのはその節だけにする — 補足を外すと、起票する側だけが補足を当て、閉じる判定と起票の判定の基準が割れる。「単位の外」の箇条は、cwd を対象 repo にして `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/follow-up-criteria.py --defaults ${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/filing-criteria-defaults.md` で引く。節に箇条が欠けていれば script は既定の値の箇条を `出典: 既定の値` の印つきで返す — skill の手順で起票する側も同じ既定の値を読むので、その起票と判定が割れない。exit 3 (節なし) と exit 2 (読めない) なら基準が無いので `wontfix` にせず、exit 2 はその旨を §6 の末尾に 1 行添える。本文の「説明する軽微な不適合」節 (`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/minor-nonconformity.md` の「上流の課題の issue で挙げる形」) が 2 件以上を挙げる issue には、「単位の外」の箇条を `wontfix` の判定に当てない — issue-restructure が承認を経て起こした上流の課題で、起票の宣言が issue にするとした種類に数える
- 同じ session で呼ばれ直したとき、この skill の手順で Read する plugin 内の file (`${CLAUDE_SKILL_DIR}` から辿る leaf と `references/`) は、前の実行で読んだ結果が context に見えていれば読み直さない (compaction で要約されていれば読み直す) — plugin 内の file は実行の間で変わらない。対象 repo の宣言 (`docs/agents/*.md`)・tracker の状態 (本文・コメント・label・open CL・題名の一覧)・`git fetch` は実行ごとに引き直す — 前の実行の後に、人や呼び出し元が cwd を更新し、issue を起票し、label を付け替え、CL を出しうるので、前の結果を使うと古い状態で振り分ける。基準は `body-rewrite.md` の「基準の保存」に従って実行ごとに決める。前の実行で会話へ返した文面も持ち越さない — §6 のブロックには同じ文面でも逐語で書き直し、§6 の「既にある」コメントにも数えない (呼び出し元が投稿するのは今回返したブロックの文面で、会話へ返しただけの文面は tracker に無い)

## 2. 振り分ける

issue ごとに 1 つの区分に決める。規範とは対象 repo の CLAUDE.md・rules・決定記録・原則 leaf・docs を指す。

| 区分 | 当てはまるもの | 境界 |
|---|---|---|
| 1 | 判断が要らない、または既存の規範で決まる | 内側 |
| 3 | 規範はまだ決めていないが、判断がこの issue の中で閉じる。自分で決め、決めたことと退けた案を本文に書く | 内側 |
| close | 重複している・既に直っている・前提が変わった | 内側 (reopen で戻せる) |
| 前提待ち | 本文が前提とする open の issue の実装が、既定 branch にまだ無い (下の前提の項) | 内側 (依存先の記録を消し、label を裁定の前の label へ戻せば戻る) |
| `wontfix` | §1 の `wontfix` の項が決める基準が起票しないとした種類 (欠陥を伴わない改善など) に当たる。起票元のレビューが付けた区分ではなく、本文の中身で決める | 内側 (reopen で戻せる) |
| 2 | 判断がこの issue の外へ一般化する (同じ種類の判断が次の issue でも来る) のに、決めるための一般則が規範に無い。一般則を決めることは規範を作ることなので、人に返す | 外側 |
| 4 (判断) | 原則 leaf が人に返すとした種類の判断 (人と決める論点) が残る。人手でしか進まない作業も残っていてよい — 論点が決まれば、作業は本文に残る | 外側 |
| 4 (人手) | 決める論点は残らず、人手でしか進まない作業 (権限で塞がれた操作・人の資格情報が要る操作・物理的な手作業) だけが残る | 外側 |
| `needs-info` | 報告者しか持たない事実が要る | 外側 |

- `facts` の `tracking_issue` が true の issue (`tracking-issue` に当たる label が付いている) は区分せず、§3〜§5 に進めずに tracker へ何も書かず、結果を `対象外 (tracking-issue)` として返す — 親は直接実装しないので、`ready-for-agent` にも close にもしない
- 再現や計測の実行が要る issue は自分で実行せず、再現確認を受け入れ条件に足して区分 1 にする (再現や計測は 4 (人手) の作業に数えない)
- close の 3 種の確かめで close にならなかった issue は、本文が前提とする変更 (別の issue の実装や open CL が足す file・規範) が既定 branch にまだ無いかを、残りの区分より先に確かめる — 前提の無い本文を `ready-for-agent` にすると、worker が実在しない file・規範を相手に作業する。§1 で引用できない対象のうち本文が前提とする変更に当たるものは、close の 3 種に数えずにこの項で扱う。有無は、本文が名指す file・識別子を close の確かめと同じ `origin/<既定 branch>` への `git show` / `git grep` で見て、名指された issue / CL は state だけを引く — それより広く読むと 1 件の費用が上限なく増える。無いときは待つ相手で分ける:
  - 待つ相手が open の issue (本文が名指す issue の実装が足す file・規範が無い) なら、区分を前提待ちにし、§3 に進めず §5 で反映する。待つ相手は依存先として tracker に残り、閉じれば tracker の側で解けるので、人が覚えて triage へ戻す手順が要らない
  - 待つ相手が issue の番号を持たない open CL だけのときと、名指された issue が closed なのに変更が無いときは、区分を決めても §3・§5 に進めず、停止 (原因は issue の中) として返す。停止理由に前提の CL の番号か issue の番号 (番号が無ければ既定 branch に無い file・規範の名) を書き、人が次にやることは「前提が既定 branch に入ったら triage をやり直す」とする
  - 前提待ちは、下の過去の triage の外側の判定の項より先に当てる — 前提が既定 branch に届くまで、外側の論点が決まっても着手できない。`overturned_comments` が前提待ちの反映を覆した記録を挙げていれば、下の覆した判断の項に従う
- §1 で引用できない対象 (既に直っている・無くなった) が一部だけの issue は、本文を書き換えず、`ready-for-agent` にもせずに停止 (原因は issue の中) として返す。停止理由には、引用できなかった対象ごとに、そう判じた今の文の file:line と引用を挙げる。人が次にやることは「直っている対象を本文から外すか close してから triage をやり直す」とする。直っている対象を本文に残したまま着手可にすると、worker が直っている対象だけに手を入れて issue を閉じ、残りの対象の未達が閉じた後まで見えない。引用できない対象が本文の前提に当たる変更なら、上の前提の項で扱う
- 受け入れ条件を変えるときは、書き換え後の本文全体を書き換え案にする — 無人で実装する側は本文しか読まない。元の本文に、前の本文より優先すると宣言した追記の節 (`## 確定事項` 等) があれば、その内容を本文の該当箇所へ溶かし込んで節を消す (書き換えた本文に優先順位の規則を残さない)
- §1 で控えた open CL がある issue は、区分を決めても tracker に書かない — CL は書き換える前の本文を実装している。判定と書き換え案を添えて呼び出し元へ返す (CL を差し戻すかは人が決める)
- 自分で下した判断を残す先は、§5 で反映する本文と根拠のコメントまでにする。codify (規範へ書き起こすこと) は人の決定を規範にするもので、承認する人がいない場で文案を積まない
- 過去の triage のコメントが外側 (`needs-grilling`・`ready-for-human`・`needs-info`) と判定した issue は、label が `needs-triage` に戻っていても、そのコメント以降に新しい情報 (報告者・人の回答、人手の作業を終えた旨の人のコメント、決定を書き込んだ本文の書き換え、論点を決めた規範の追加) が無ければ、前回と同じ外側の区分で返す。前回人に返すとした判断を、agent が後から自分で下さない (前回の判定の後に、重複・既に直っている・前提が変わったことを §1 の確かめ方で確かめた issue は close してよい)。前回のコメントが 4 を下位の区分なしで書いていれば、4 (判断) と 4 (人手) のどちらかに分けて返してよい (分けるのは区分の変更に数えない)
- `facts` の `overturned_comments` が挙げるコメント (1 行目が `覆した判断:` で、人が triage の反映を覆した記録) も前回の判定として同じに扱い、そのコメント以降に新しい情報が無ければ、覆された反映と同じ区分にしない。コメントの人の判断がほかの区分を決めていればその区分にし、決めていなければ 4 (判断) で返す

## 3. `ready-for-agent` にする前の検査 (区分 1・3)

`ready-for-agent-review` は候補のある issue で `transcript-query` を使い、その起動に network を要しうる。依存を取得できなければ、`ready-for-agent-review` が候補のある issue を停止で返す。

1. 区分 1・3 の issue をまとめて `swat-skills:ready-for-agent-review` を Skill tool で invoke する。args は issue 置き場と `#<N>` の見出しで、見出しの直下に §1 の取得結果の file の path を `取得結果: <path>` の 1 行で置き、書き換え案がある issue はその逐語を、`ready-for-agent-review` の手順 1 が定める並びで置く (下の手順 2 で invoke し直すときも同じ file を渡す — 検査した本文と `ready-for-agent` を付ける時点の本文の食い違いは、§5 の比較が検知する)
2. 返答を逐語で file に写し、`${CLAUDE_SKILL_DIR}/scripts/review-reply.py <返答の file> --invoked <N>=<その issue で invoke した回数> ...` で issue ごとの行き先を出す (手順 1 のまとめての invoke を 1 回目と数え、invoke は 1 issue につき 2 回まで) — 要約や自分の見立てで行き先を決めると、検査を通っていない本文に `ready-for-agent` が付く。行き先ごとに次のとおり扱う:

   - `invoke し直す`: 指摘の修正案を書き換え案に当て、その issue だけで invoke し直す。invoke し直すときも Skill tool で invoke する — Agent に手順を読ませて代わりに回すと、その回が上限に数えられない
   - `区分 4 (判断)`: `深掘り` の論点が決まるまで本文を `ready-for-agent` にできない。ほかの指摘の修正案も当てず、invoke し直さずに区分 4 (判断) へ振り直す
   - `振り直し`: 2 回目でも指摘が残った。残った論点に応じて区分 2・4 (判断)・4 (人手)・`needs-info` へ振り直す
   - `停止: ...`: `ready-for-agent-review` が返した停止は invoke し直さない (道具の起動の失敗や transcript を読めないことは、やり直しても変わらない)。`ready-for-agent` にせずに停止 (原因は環境・道具) として返し、script が写した停止理由と次の手順を §6 の停止に写す。次の手順が写っていない停止の、人が次にやることは triage をやり直すこととする。script が exit 2 で終えたら、その返答の issue をすべてこの停止として返す。2 回目の後も未反証が残った停止で、未反証の理由が報告の未着なら、人が次にやることは、呼び出し元がこの skill の実行を `name` なしで起動し直すこととする
3. 指摘が follow-up issue の文案 (規範の衝突を裁定したときの、負けた規範を直す issue) を含んでいたら、最後に返った文案を控える
4. 手順 2 の script が `ready-for-agent` と出した issue は、行き先を `ready-for-agent` に決める (label を付けるのは §5 の 4)

## 4. 規範の文案 (区分 2)

区分 2 の issue があるときだけ `${CLAUDE_SKILL_DIR}/references/norm-draft.md` を Read し、同書のとおりに、同じ規範の文案を待つ issue を探してから文案を書く。

## 5. 反映 (`ready-for-agent` にする issue・close・`wontfix`・前提待ち)

前提待ちの issue は、下の「前提待ちの反映」で反映する。§3 で `ready-for-agent` にすると決まった issue と close・`wontfix` の issue のうち、§1 で控えた open CL が無く、書き換え案があるなら基準もあるものだけ、次の順で反映する。停止・振り直しになった issue には何も書かない。文面は file に書いて `--body-file` で渡す。§5 の停止の原因はどれも環境・道具とする。

この skill と呼び出し元が裁定を tracker へ反映するときに残すコメントは、どれも次の形の裁定のコメントにする。

- **1 行目**: 固定の 1 行目を持つコメント (`前提待ち:`・`規範の文案:`・`覆した判断:`・深掘りの手順コメント) は 1 行目を変えない。それ以外のコメントは、文面を変えずに先頭へ `裁定: <区分か結果>` の 1 行を足す。根拠・論点・報告者への質問・人手の作業・停止と、本文を書き戻して `ready-for-human` にするときのコメントがこれに当たる
- **記録の 2 行**: その issue に最後に投稿する裁定のコメントの末尾に、`${CLAUDE_SKILL_DIR}/scripts/triage-facts.py --record <着けた状態の名前 (close・wontfix は closed)> <本文の file>` の出力を逐語で付ける。着けた状態の名前は、`triage-labels.md` が宣言する綴りでなく状態の label の名前 (`ready-for-agent` など) にする。script が exit 2 で終えたら、そのコメントを投稿せずに停止 (原因は環境・道具) として返す。本文の file は、本文を書き戻したなら書き戻した本文の file、書き戻さないなら §1 の基準の file。記録を手で書くと鍵の綴りが崩れうる。崩れた記録を次の triage は読めず、その issue を毎回裁き直す

次の番号を名指さない triage は、記録の 2 行を持つ最も新しい裁定のコメントを最後の裁定として読み、その後の変化で裁くかを決める。裁定のコメントを残さないのは、`facts` の `changes` から `判定できない` を除いたものが空で、`last_verdict` と同じ裁定を返すときだけにする。同じ裁定とは、着ける状態が同じで、前提待ちなら待つ依存先も同じ裁定を指す。`判定できない` は依存先の close を決められない間は毎回出るので、数えると triage のたびに同じコメントが増える。ほかの変化があるのに同じ裁定を返すときは、1 行目を `裁定: 前回と同じ` にした短いコメントに記録の 2 行を付けて残す (前提待ちは下の 1 の形で残す) — 残さないと、同じ変化が次の triage でも変化に数えられる。

1. **本文**: 書き換え案があれば、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-rewrite.md` の「書き戻し」の順で書き戻す。手順 1 で外す label は、`facts` の `state_labels` にあれば `ready-for-agent` だけにする。検査を通る前の本文に `ready-for-agent` を残さないためで、ほかの状態の label は下の 4 で外す。`state_labels` が `ready-for-agent` のほかの状態の label を含まなければ、同じ操作で `needs-triage` を付ける — 外すだけだと、手順 2 か 5 で止めたときに状態の無い issue が残る。手順 2 か 5 で止めたら、その issue の以降の操作をせず、同書「停止の扱い」の 4 項目を停止として返す。同書の「open CL の確かめ」か「書き換え案に残す行」の確かめで止めたときも以降の操作をせず、同書「停止の扱い」の先頭段落が渡すとしたものを停止として返す。旧本文の記録の投稿に失敗したら、基準の file の中身を逐語で添えて返す。書き換え案が無く `ready-for-agent` で終える issue は、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/state-label.md` の「本文を書き換えずに `ready-for-agent` で終えるとき」の比較を、§1 の基準の file を基準にしてここで当てる (付ける状態の label は `needs-triage`)。食い違えば以降の操作をせず、`body-rewrite.md`「停止の扱い」の 4 項目を停止として返す — 手順 2・3 の書き込みより前に比べないと、停止した issue に古い本文に対する起票と根拠のコメントが残る
2. **follow-up issue** (§3 で文案を控えたとき): `${CLAUDE_SKILL_DIR}/references/follow-up-from-review.md` を Read し、同書のとおりに起票するか、既にある issue へ発端をコメントで足す
3. **根拠**: 区分と根拠を、上の形の裁定のコメントにする。§1 で未着手とみなした issue (`ready-for-agent`・`wontfix` にするもの) には、§1 で対象ごとに引いた file:line と引用を載せる。そのうえで、区分 3 は決めたことと退けた案、close は重複先・直した変更・変わった前提、`wontfix` は当てた規範の path と見出し、起票しない種類と判定した理由を 1 行で書く (既定の値を当てたときは、節に箇条が無いので既定の値を当てた旨と当てた箇条の文面を書く — plugin の file の path は tracker の読み手に届かない) — label だけでは理由が次に読む人へ残らない。残さない条件と、`裁定: 前回と同じ` の短いコメントにする条件は上の段落に従う
4. **状態**: `ready-for-agent` は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/state-label.md` の付け替え方で付ける (外す label は付いている状態の label。本文を書き換えず、`facts` の `only_ready_for_agent` が true なら撃たない)。close と `wontfix` は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/close-reopen.md` の「close」の順で撃つ (理由のコメントは上の 3 で投稿済み)。どちらの正本でも、操作が失敗したら、その正本が渡すとしたものを停止として返す

### 前提待ちの反映

§1 で控えた open CL が無い前提待ちの issue に、次の順で反映する。open CL がある issue は、ほかの区分と同じく書き込まずに返す。書き換え案は書き戻さない — §3 の検査を通っていない。状態と依存先は既に済んでいれば撃たず、コメントは下の 1 の条件で投稿する。どれかの操作が失敗したら以降の操作をせず、停止として返す。返すものは、コメントの投稿なら投稿しようとした文面の逐語と label の現状、状態と依存先ならその操作の正本が渡すとしたもの。状態を依存先より先に変える — 依存先の記録で止まっても issue は `needs-triage` で残り、次の triage がかけ直して収束する。逆の順では、止まった issue に `ready-for-agent` が付いたまま残りうる。

1. **根拠**: 1 行目を `前提待ち: #<M>[, #<K>]` (前提の issue の番号。小さい順に並べ、置き場をまたぐ参照 `<issue 置き場>#<N>` は素の `#<N>` の後に、`<issue 置き場>` の綴りの辞書順・その中は番号の小さい順で続ける)、2 行目を `裁定の前の label: <label>` にしたコメントを投稿する。3 行目以降には、前提の issue ごとに §2 で既定 branch に無いと見た根拠 (`git grep` で当たらなかった語・`git show` で無かった path) を書き、末尾に記録の 2 行 (着けた状態は `needs-triage`) を置く。裁定の前の label は、人が裁定を覆して戻すときの戻し先になる。値は `facts` の `state_labels` で決める。`state_labels` が `needs-triage` だけなら、今の周期のコメント (`waiting_comments` のうち `index` が `overturned_comments` の最後の `index` より大きいもの。`overturned_comments` が空なら全部) から、`label_before` が null でない最も新しいものの値を引き継ぐ。無ければ `needs-triage` を書く。2 度目の裁定では issue は既に `needs-triage` なので、`state_labels` を書くと戻し先が `needs-triage` に化ける。覆した判断より前のコメントは前の周期の裁定なので、引き継ぐと人が覆した後の label でなく覆す前の label へ戻る。`state_labels` が `needs-triage` だけでなければ、`state_labels` を書く (状態の label が無ければ `なし`) — 覆されて別の状態に戻った後か、初めての裁定で、今の状態が戻し先になる。上の段落の残さない条件に当たれば投稿しない — 待つ依存先は 1 行目の文字列で比べるので、番号の順が揃わないと同じ前提でも別の裁定に数えて二重に投稿する
2. **状態**: `needs-triage` を `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/state-label.md` の付け替え方で付ける (外す label は付いている状態の label。`needs-triage` が既に唯一の状態の label なら撃たない)。裁定の前が `ready-for-agent` でも `needs-triage` にする — 前提が既定 branch に無い本文は検査を通せない
3. **依存先**: `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/dependency.md` を Read し、その手順で、前提の issue のうち記録済みでないものだけを依存先として記録する (止めたときの宛先は §6 の停止)。本文の `Blocked by:` 行で記録する tracker では、§1 の基準の file を基準にし、書き戻しでは label を変えない (状態は上の 2 で付けてある)

## 6. 返す

issue ごとに次の形で返す。呼び出し元が同じ agent で、あとで表などにまとめ直すときも、先にこのブロックを全 issue 分出す — まとめ直した表には基準や手順コメントの欄が無い。呼び出し元はこれを読んで人へ渡すので、操作の文面と文案は逐語で書く (同じ session で呼ばれ直したときは §1 の最後の項に従う)。区分 4 (判断) に `needs-grilling` を付けて人へ渡す呼び出し元は、返った手順コメントをそのまま投稿する。区分 4 (人手) に `ready-for-human` を付けて人へ渡す呼び出し元は、返った人手の作業のコメントを文面を変えずに投稿する — 4 (人手) には決める論点が無いので、深掘りの手順コメントを付けると、人を論点の無い深掘りへ誘導する。呼び出し元が外側の判定を tracker へ反映するときは、投稿するコメントを §5 の裁定のコメントの形にする (書き戻さない issue の本文の file は「基準」の行の file)。停止の原因は、§2・§3・§5 が原因を書いた停止はその値、ほか (§1 の取得・置き場・script の失敗) は環境・道具とする。

```
### #<N> <題名>
- 区分: <1 | 3 | close | wontfix | 前提待ち | 2 | 4 (判断) | 4 (人手) | needs-info | なし (対象外) | なし (据え置き)>
- 結果: <反映済み | 返却 (外側) | 停止 | 書き込まず (open CL #<M> / 基準なし) | 対象外 (tracking-issue) | 据え置き (変化なし)>
- 反映した操作: <本文の書き戻し・コメント・依存先の記録・起票した follow-up issue の番号・label。無ければ「なし」 (前提待ちで 3 つとも既に済んでいたときも、結果は反映済みでここは「なし」)>
- 根拠: <区分の根拠。§1 で対象ごとに引いた file:line と引用と、引用できなかった対象。区分 3 は決めたことと退けた案。前提待ちは前提の issue の番号と、既定 branch に無いと見た根拠。据え置きは最後の裁定の created_at と着けた状態>
- 基準: <この issue で保存した基準の file の path>
- 呼び出し元に渡すもの (下に当たる区分・結果が無ければ「なし」):
  <区分 2: 「規範の文案: <path>」の行と逐語の文面、または同じ規範を待つ issue の番号>
  <区分 4 (判断): 論点と選択肢 (推奨を 1 つ名指す)。続けて深掘りのセッションへの手順コメントを、`${CLAUDE_SKILL_DIR}/references/grilling-handoff.md` を Read して値まで埋めて逐語で書く。`facts` の `grilling_handoff_comment` が true (1 行目が同じコメントが既にある) なら、手順コメントは書かず「手順コメントあり」とする>
  <区分 4 (人手): 手順コメントは作らず、`ready-for-human` の issue へ投稿する人手の作業のコメントを、`${CLAUDE_SKILL_DIR}/references/human-work-comment.md` を Read して逐語で書く>
  <needs-info: 報告者へ聞くことの逐語>
  <前提待ち: 書き換え案が添えられていれば、書き戻していない案の逐語>
  <停止: `停止の原因: <issue の中 | 環境・道具>` の行・停止理由・label の現状・まだ反映していない操作・人が次にやること。旧本文の記録の投稿に失敗したときは基準の file の中身の逐語>
  <書き込まず: 判定と書き換え案の逐語、反映しなかった理由>
```

置き場を placement.md の既定で決めたときと、label を宣言から読めなかったとき (`facts` の `labels_declaration` が `読めず (既定の名前)`) は、その前提を末尾に 1 行添える。
