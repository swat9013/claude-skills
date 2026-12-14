---
name: grill-with-docs
user-invocable: true
description: 計画・設計を共有理解に至るまで問い詰め、決まった用語を用語集に、戻しにくい決定を ADR に、同じ種類の判断で再び使える決定を規範に、設計を変える決定を設計 doc に、issue の深掘りで決めた本文を issue に書き残す。用語は既知の語を優先して選ぶ。Use when「設計を詰めて決定を文書に残す」「深掘り待ち (`needs-grilling`) の issue を深掘りする」.
---

# grill-with-docs

Skill tool で `swat-skills:grilling` と `swat-skills:domain-modeling` を呼び、両方の手順で対話を進める。用語の提案と用語集への採否は、domain-modeling の本文と用語集の書式より「用語の見出し語は term of art から選ぶ」節 (と同節が Read させる `references/term-of-art.md`) を優先する。

## 設計 doc から始める

最初のラウンドの前に、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-design-conformance.md` の「設計 doc の置き場の引き方」を Read し、問い詰める対象が触れる file に適用される設計 doc を決める。決める根拠は、file の path を対象 repo の `docs/agents/domain.md` の節「設計 doc の置き場」の表の適用範囲に当てることにする。決定が触れる領域の語からは推測しない — 領域の語で選ぶと、適用範囲の外の設計 doc を読み、当たる設計 doc を読み落とす。当たる設計 doc があればそれを Read し、設問を設計 doc の保証・設計規則・境界・状態の変更として立てる — skill や規範の文面から始めると、設計 doc が既に決めた境界と食い違う案を出し、設問が設計の外で回る。

## 原則を当てる

最初のラウンドの前に `${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引の読み方に従って問い詰める対象に当たる leaf を読む。以降のラウンドでも、設問がまだ読んでいない leaf の適用条件に当たれば、その leaf を読んでから推奨を出す — 決定木が広がると当たる leaf も変わるので、最初の Read だけでは後から出た枝に届かない。

推奨を決めた leaf があれば、その leaf の名前と当てた規則を推奨に 1 句で添える。user が推奨の根拠をその場で確かめられ、推奨を覆したときに節「決まった判断を規範へ codify する」がどの規範と食い違う判断かを特定できる。leaf が答えを決める設問も、user に問う設問として出す — leaf は他の project とも共有する一般則で、この project が別の決め方を選ぶことがある。対象 repo の規範が leaf と違う決め方をしていれば、repo の規範で推奨を決め、推奨には leaf の名前と repo の規範の path と見出しを添える — 両方を添えると、一般則と違う決め方で推奨していることを user がその場で確かめられる。添える leaf は、この対話で Read したものに限る — 索引の 1 行だけで名前を添えると、leaf が決めていない規則を推奨の根拠として示すことになる。

## 動かして確かめられる枝は試作してから問う

user に問う枝のうち、動かせば答えの材料が出る枝 (状態の遷移・ロジック・画面の見え方など) は、設問に出す前に試作する。試作は Skill tool で `swat-skills:prototype` を起動して行い、結果を設問に添える。試作の結果だけで user に問う枝を閉じず、結果を添えた設問で user の決定を待つ。

本節は、prototype の次の規則より優先する。

- 試作のコードを、使う先の module や画面の隣に置く規則 (`Locate the prototype code close to`)
- 終えたら、確かめた判断を本体のコードへ取り込み、試作を branch に残して issue から指す規則 (`Capture it when done`)
- prototype が Read させる `LOGIC.md` の、確かめたロジックを本体の module へ移す規則 (`lifts into the real module`)
- 同じく `UI.md` の、勝った案を本体のコードへ取り込み、残りを branch へ移す規則 (`Fold the winner into the real code`)

試作は対象 repo の外の一時ディレクトリに作り、user がその設問に答えたら消す — 答える前に消すと、user が試作を動かして確かめられない。repo の中でしか動かない試作 (既存の画面に足す route など) は repo に置いて commit せず、同じく user が答えたら消す。repo に残すと、未 commit の試作が、決定を書き残す変更の差分に混ざる。決まった判断の書き込み先は、節「決まった判断を規範へ codify する」と節「issue を深掘りする」に従う。

## 設問を worklist にも出す

この起動が、goal を進める仕組みの対話用のセッションが受けた依頼 (goal の記録の依頼) によるものなら、本節を適用しない。それ以外の起動では、最初のラウンドの前に `${CLAUDE_SKILL_DIR}/../worklist/SKILL.md` を Read し (会話の圧縮や再開の後は読み直す)、その手順で人に問う設問を worklist にも出す。Read で開いた本文には展開されていない `${CLAUDE_SKILL_DIR}` が残るので、その file のディレクトリと読み替える。worklist の script が起動できないときは、失敗したコマンドと出力を人に示し、会話だけで問い詰めを続ける。

- logbook は起動 1 回につき 1 冊、`~/.local/state/swat-skills/worklist/<repo の語>/<起動の日時>-<skill 名>.db` に作る。`<起動の日時>` は `20261213-140500` の形 (年月日-時分秒)。`<repo の語>` は remote `origin` の `<owner>/<repo>` の `/` を `-` に替えたもので、`origin` が無ければ main checkout (`git rev-parse --path-format=absolute --git-common-dir` の親ディレクトリ) の root のディレクトリ名にする — worktree でも同じ repo は同じ語になる。同じ path の file が既にあれば、`.db` の前に `-2` から順に番号を足す。`<skill 名>` は起動された skill の名前。`~` は home の絶対 path に展開して渡す。出し手の名前は skill 名から作る (`-` を `_` に替える)。logbook は、起動を終えても消さない
- 設問を示す回ごとに、その回の設問をすべて会話に示すのと同じ回に、設問 1 問を work item 1 つとして書く。本文は会話に示す設問の文から選択肢の一覧と推奨を除いたもので、推奨に添える根拠の句は本文の末尾に置く。選択肢ごとに説明を付け、推奨は選択肢の label の 1 つにする (選択肢の無い設問は `options` を空に、推奨を `null` にする)。`raised_by` は skill 名と対象 (issue の番号など)
- turn を終える前に、答えの無い問いがあれば答えの待ちを起こす。待ちが既に動いていれば起こし直さない
- 会話で先に答えを受けた問いは、worklist の手順で取り消す。worklist の答えが先に来たら、会話で答えを受けたのと同じに扱って次へ進む。会話で受けた答えが複数の選択肢を選ぶ答えや複数の設問への一括の答えで、問いごとの答えが決まらなければ、worklist の問いは取り消さず開いたままにして会話で問い直し、会話の答えで決まった時点で取り消す。worklist の答えから決まらなければ、会話と worklist の同じ問いの thread の両方で問い直す
- 終えるときは、答えの無い問いを取り消し、動いている待ちを止める

## 層を行き来する

問題への対処か、構造・前提を変える決定 (新しい領域・構成の階層・置き場・状態の追加を含む) を問う設問では、最初のそうした設問を立てる前に原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-root-cause-and-hierarchy-of-controls.md` を Read し、問い詰める対象が iceberg model のどの層にあるかを見て、層を行き来する。層の定義と、どこまで降りるか (直す層の既定) は同 leaf に従う。

- **降りる**: user の入力が events 層か patterns 層にある (起きたこと・繰り返すこと) なら、既存の構造か前提のどこが誤っていたかを言葉にする設問を先に立て、言葉にできたら leaf の既定が求める層の設問へ進む — 誤りを言葉にできたのに入力の層で設問を閉じると、出来事ごとの手当てを決めて終わり、出来事を生んだ仕組みと前提が問われないまま残る
- **昇る**: 決定が structures 層か mental models 層を変えるなら、その決定で起きなくなるはずの、同じ誤りから出る出来事か繰り返しを設問で特定し、効いたかを確かめる観測として決定に添える。添えた観測は、節「決まった判断を規範へ codify する」の手順で書く規範か設計 doc の文面に含める。設計 doc の見直し条件に書くときは同節が Read させる見直し条件の規約に従い、その規約で観測できないものは issue の受け入れ条件に置く (受け入れ条件は解けたかを確かめる条件で、決定の書き直しには当たらない) — 観測を添えないと、変えた構造や前提が効いたかを後から確かめる手がかりが残らない

## 用語の見出し語は term of art から選ぶ

用語を新設・改名するときは、正準の語を提案する前に、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-intention-revealing-names.md` を Read し、その規則で語を選ぶ。語の聞き方・用語集への載せ方・設問での出し方は `${CLAUDE_SKILL_DIR}/references/term-of-art.md` を Read して従う。

## 決まった判断を規範へ codify する

判断が決まるたびに、その判断を codify できるかを判定する。codify とは、人の決定を、次に同じ種類の判断が来たとき agent が自分で下せる規範 (CLAUDE.md・rules・skill の指示文・ADR など、agent が次の判断で読むもの) へ書き起こすこと — 計画や issue に書いた決定はその 1 件にしか効かず、同じ種類の判断が次も人に回る。本節は backlog-triage skill からも Read される。Read で開いて本文の path に展開されていない変数が残っていれば、その変数を本 file のディレクトリと読み替える。

- codify できるかは、原則 leaf `${CLAUDE_SKILL_DIR}/../principle-index/references/leaves/principle-ai-delegation-boundary.md` の判断軸の項の線で決める。既存の規範が決めているかは、索引 `${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` から当たる leaf も読んで照らす。対象 repo の規範と leaf が食い違うときは、対象 repo の規範を既存の規範として照らす (user の判断がその規範と食い違えば、leaf の線どおり codify の対象になる)
- user が agent の推奨や、agent が自律で下して記録した判断 (CL の説明文などに残したもの) を覆したときも、その判断を導いた規範を同じ判定にかけ、規範を直す方針を設問に出す — 規範を直さないと、同じ種類の判断で同じ誤りが繰り返される
- codify できるなら、その判断を問う設問では、方針 (どんな場面で・どう決めるか) と書き込む先までを推奨と並べて問い、規範の文面は設問に出さない。方針が決まったら文面を自分で書く — user は文面を、その変更を受け入れるかを決めるときに読むので、設問で文面を問うと同じ文面を 2 度読ませる。規則は対象 repo の中の指示文 (その領域を既に扱う file があればその file、無ければ新しい file) に書く。書き込む先の線 (共有の規範を書き換えない) は上の leaf の判断軸の項に従う。ADR にするのは、戻しにくく・文脈なしでは意外で・実際の代替案から選んだ決定だけにする
- 規範は、その規範を引く issue 本文の書き換えより先に書く — 書けなかった規範を本文が引くと、実在しない規範を指す参照が残る。問い詰めの中では、その設問で方針が決まった時点で書く (用語集の更新と同じ)。指示文は `${CLAUDE_SKILL_DIR}/../write-for-harness/references/caller-contract.md` を Read し、その契約に従って `swat-skills:write-for-harness` を Skill tool で invoke する。文面は user が承認したものではないので `文面は承認済み` を宣言せず、返った指摘は契約のとおり扱う。ADR は write-for-harness が扱わないので、対象 repo の ADR の規約に従って書く (問い詰めの中なら domain-modeling の ADR の手順)。反映できなかったら、その規範を引く issue 本文の書き換えと label の変更を保留し、止まった操作と理由を user へ伝える (write-for-harness が止まったときに伝えるものは契約に従う)
- 設計 doc の記述 (保証・設計規則・境界・状態をはじめ、設計 doc が持つ構造) を変える決定は、codify できるかによらず設計 doc へ書く — 書かずに閉じると、設計 doc が決定と食い違ったまま残る。書く前に `${CLAUDE_SKILL_DIR}/../sud-design/SKILL.md` の「1. 置き場を決める」のうち設計 doc を束ねるディレクトリの README の規約を読む項目と「4. 既存設計を更新する」、`${CLAUDE_SKILL_DIR}/../sud-design/references/artifacts.md` の節「決定の見直し条件」・「読みやすさの基準」・「番号」・「rationale.md — 根拠と退けた案」・「observations/ — 観測の記録」と、書き込む先の成果物の節を Read し、その手順と書き方に従う。設問で問うのは決定の方針と、節「決定の見直し条件」が決定と一緒に決めるとするものまでにし、文面は設問に出さない。方針が決まったら、決定に根拠・退けた案と見直し条件を添えた文面 (rationale.md と observations/ の文面を含む) を、決定を述べる file と節と、根拠と退けた案を置く rationale.md の見出しに書く — 方針を user が決めていれば、文面は user が変更を受け入れるかを決めるときに、終わりの報告で示す件と差分を読んで正せる。「4.」が求める検証の段 4 (`${CLAUDE_SKILL_DIR}/../sud-design/references/verification.md`) は、決まった決定を全部書き終えた後、issue 本文の書き換えより先に 1 回通す — 決定ごとに通すと同じ file を決定の数だけ読ませ、本文の書き換えの後に通すと、本文が引いた見出しが直しで動く。反映の時点・issue 本文の書き換えより先に反映すること・反映できなかったときの保留は、上の規範の反映と同じにする
- 対象が issue なら、本文には決定を書き直さず、codify した規範・書いた設計 doc、または判断を決めた既存の規範の path と見出しを引く。本文に書き換える箇所が他に無くても、引く 1 行を足す書き換えにする
- 書いた規範・設計 doc・ADR・用語集を CL で届けるなら、検証の段 4 の直しを反映した後、issue 本文の書き換えと commit より先に CL の差分をレビューへ通す。レビューが返した Act on は user に問わずに直す — 文面は user が承認したものではない。レビューが返した Consider への答えは、user が merge を決めるときに CL の上で 1 度だけ受ける。そのために Consider は CL の上で人が判断する件として返し、対話の中では答えを取らない。user に代わって merge を進める agent は、対話で取った答えが user の言葉かを確かめられず、同じ Consider をもう一度問う。write-for-harness が返した Consider は CL のレビューの出力に残らないので、上の契約のとおり対話の中で扱う
- 終わりに、反映した規範と書いた設計 doc の path とそれを引く issue を挙げ (write-for-harness に書かせた規範は、契約の「返答を呼び出し元の報告へ運ぶ」節が載せさせるものも並べる)、それらが既定 branch に届くまでその issue を実装する側からは読めないことを user へ伝える。報告の置き場は、CL で届けるなら CL の説明文、呼び出し元が対話で受け取る形なら対話の返答にし、どちらの形でも同じ件を載せる。あわせて、書いた規範と設計 doc が足した・変えた決定 (設計 doc が扱わない領域では、前提としてきた考え方か繰り返しを生む仕組みの変化) を、人が判断する件として 1 件ずつ挙げる。件の書き方・並べ方と、件に挙げないもの (導いた文面の変更と、検証の段 4 の一覧) の扱いは `${CLAUDE_SKILL_DIR}/../sud-design/SKILL.md` の「3.」の手順 6 に従う — user は件ごとに変更を受け入れるかを決め、文面は差分で読める

## issue を深掘りする

対象が issue なら、本文を読んだ時点で `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-rewrite.md` の「基準の保存」に従って保存する — 後から保存すると、深掘りの間に入った他の書き手の編集を比較で検知できない。

深掘りを終えるときは、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-elements.md` の要素で書き換え後の本文全体を作り、`body-rewrite.md` の「書き換えた後の状態」で導いた label (`ready-for-human` ならコメントの文面も) と一緒に設問へ逐語で出す。承認された文面と label だけを、`body-rewrite.md` の手順で書き込む。止めたときの宛先は user。
