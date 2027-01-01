# 設計対話と決定の記録

人に問う枝と対話の終了条件は呼び出し元が決める。相対 path はこの file から解決する。issue は本文を読んだ時点で「issue を深掘りする」の基準を保存する。

Skill tool で `swat-skills:grilling` と `swat-skills:domain-modeling` を呼び、両方の手順で対話を進める。用語の提案と収録は domain-modeling の本文と用語集の書式に優先して「用語の見出し語は term of art から選ぶ」に従う。

設問 (共有理解の確認を含む) は、Skill tool で `swat-skills:worklist` を呼び、その手順で会話と Plannotator Inbox の両方に示し、答えを受ける。Inbox が使えなければ会話だけで進む。複数の設問への一括の答えや複数の選択肢を選んだ答えで、どの判断が決まったか分からないときは、決まらなかった点だけを問い直す。

## 設計 doc から始める

初回の前に原則 leaf [principle-design-conformance.md](../../principle-index/references/leaves/principle-design-conformance.md) の「設計 doc の置き場の引き方」を Read する。対象 file の path に当たる設計 doc を読み、目的・Tenets (価値の優先順位)・Conceptual Model (概念モデル)・構造・Design Rationale (設計根拠) のどこに効くかで設問を立てる。

ADR や設計 doc の決定を変えないという推奨を出す前に、その回の案が触れる決定の該当文を開き、案の変更を一つずつ照合する。許される依存先が列挙で限定されていれば、列挙外の依存を足す案はその決定を変える枝として扱う。決定を変えない推奨には、照合した該当文を逐語で引き、出典 (file:line かリンクと見出し) と、案がその文を満たす理由を添える。該当文を確認できないときは、決定への影響が未確認だと示す。

## 原則を当てる

最初のラウンドの前に [原則の索引](../../principle-index/SKILL.md) を Read し、索引の読み方に従って問い詰める対象に当たる leaf を読む。以降のラウンドでも、設問がまだ読んでいない leaf の適用条件に当たれば、その leaf を読んでから推奨を出す。

leaf で推奨を決めたら、名前と当てた規則を 1 句で添える。挙げる leaf は対話で読んだものに限る。対象 repo の規範と食い違えば、repo の規範で推奨を決め、leaf 名と規範の path・見出しを添える。

## 動かして確かめられる枝は試作してから問う

user に問う枝のうち、動かせば答えの材料が出る枝 (状態の遷移・ロジック・画面の見え方など) は、設問に出す前に試作する。試作は Skill tool で `swat-skills:prototype` を起動して行い、結果を設問に添える。試作の結果だけで user に問う枝を閉じず、結果を添えた設問で user の決定を待つ。

本節は prototype の次の規則より優先する。

- 試作のコードを、使う先の module や画面の隣に置く規則 (`Locate the prototype code close to`)
- 終えたら、確かめた判断を本体のコードへ取り込み、試作を branch に残して issue から指す規則 (`Capture it when done`)
- prototype が Read させる `LOGIC.md` の、確かめたロジックを本体の module へ移す規則 (`lifts into the real module`)
- 同じく `UI.md` の、勝った案を本体のコードへ取り込み、残りを branch へ移す規則 (`Fold the winner into the real code`)

試作は対象 repo の外の一時ディレクトリに作る。repo 内でしか動かない場合だけ、repo に置いて commit せずに使う。どちらも人がその設問に答えたら消す。決まった判断の書き込み先は、節「決まった判断を規範へ codify する」と節「issue を深掘りする」に従う。

## 層を行き来する

問題への対処か、構造・前提を変える決定 (新しい領域・構成の階層・置き場・状態の追加を含む) を問うときに使う。最初の設問を立てる前に [iceberg model の原則](../../principle-index/references/leaves/principle-root-cause-and-hierarchy-of-controls.md) を Read する。対象の層を見て、層を行き来する。層の定義と、どこまで降りるか (直す層の既定) は同 leaf に従う。

- **降りる**: user の入力が events 層か patterns 層にある (起きたこと・繰り返すこと) なら、既存の構造か前提のどこが誤っていたかを言葉にする設問を先に立てる。言葉にできたら leaf の既定が求める層の設問へ進む
- **昇る**: structures 層か mental models 層を変えるなら、どの誤りや繰り返しが解消するかを設問で特定する。観測は規範かテスト、issue の受け入れ条件に置く。戻しにくい決定を記録するなら、測れる観測を見直し条件にする

## 用語の見出し語は term of art から選ぶ

用語を新設・改名するときは、正準の語を提案する前に、原則 leaf [principle-intention-revealing-names.md](../../principle-index/references/leaves/principle-intention-revealing-names.md) を Read し、その規則で語を選ぶ。語の聞き方・用語集への載せ方・設問での出し方は [term-of-art.md](term-of-art.md) を Read して従う。

## 決まった判断を規範へ codify する

判断が決まるたびに、次に同じ種類の判断を agent が下せる規範へ書き起こせるかを判定する。以下の相対 path はこの file が基点。

- codify できるかは、原則 leaf [principle-ai-delegation-boundary.md](../../principle-index/references/leaves/principle-ai-delegation-boundary.md) の判断軸の項の線で決める。既存の規範が決めているかは、[原則の索引](../../principle-index/SKILL.md) から当たる leaf も読んで照らす。対象 repo の規範と leaf が食い違うときは、対象 repo の規範を既存の規範として照らす (user の判断がその規範と食い違えば、leaf の線どおり codify の対象になる)
- user が agent の推奨や、agent が自律で下して記録した判断 (CL の説明文などに残したもの) を覆したときも、その判断を導いた規範を同じ判定にかけ、規範を直す方針を設問に出す
- codify できるなら、その判断を問う設問では、方針 (どんな場面で・どう決めるか) と書き込む先までを推奨と並べて問い、規範の文面は設問に出さない。方針が決まったら文面を自分で書く。規則は対象 repo の中の指示文 (その領域を既に扱う file があればその file、無ければ新しい file) に書く。書き込む先の線 (共有の規範を書き換えない) は上の leaf の判断軸の項に従う。ADR にするのは、戻しにくく・文脈なしでは意外で・実際の代替案から選んだ決定だけにする
- 規範は、その規範を引く issue 本文の書き換えより先に書く。問い詰めの中では、その設問で方針が決まった時点で書く (用語集の更新と同じ)。指示文は [caller-contract.md](../../write-for-harness/references/caller-contract.md) を Read する。契約に従って `swat-skills:write-for-harness` を Skill tool で invoke する。文面は user が承認したものではないので `文面は承認済み` を宣言せず、返った指摘は契約のとおり扱う。ADR は write-for-harness が扱わないので、対象 repo の ADR の規約に従って書く (問い詰めの中なら domain-modeling の ADR の手順)。反映できなければ、その規範を引く issue 本文と label の変更を保留する。止まった操作と理由を人に伝える。write-for-harness が止まったときは契約に従って報告する
- user と決めた設計 doc の直しを issue の変更範囲に渡すときは、次の 2 項を省き、「issue を深掘りする」でその直しを本文に書く。issue を閉じる open CL があるときは渡さず、次の項で設計 doc に書く
- 設計に効く決定は [共通の様式](../../design-doc-conventions/references/common-form.md) を Read し、「直す先」で分ける。ドメインには [sud-design](../../sud-design/SKILL.md)、UI には [ui-design](../../ui-design/SKILL.md) を Read し、共通の「進め方」に従う。両方に効けば両方を使い、新様式は同じ置き場に 1 枚を書く。開いた本文の `${CLAUDE_SKILL_DIR}` は各 file のディレクトリと読み替える。問いには対話で得た答えを使う。決定をまとめて反映し、1 枚を書いたときは issue 本文の書き換えより先に予測を通す。細部は渡す先と一緒に呼び出し元へ返し、issue が引き継ぐ未実装の分は次項に従う。反映時点と保留の条件は上の規範と同じにする
- 対象が issue なら、規範や設計 doc にある決定は本文に path と見出しを引く。そこから引けない未実装の仕様は、決まり・渡す先・確かめ方を変更範囲に書く。参照の追加だけでも本文に反映する
- 書いた規範・設計 doc・ADR・用語集を CL で届けるなら、予測で分かった直しを反映した後、issue 本文の書き換えと commit より先に CL の差分をレビューへ通す。レビューが返した Act on は user に問わずに直す。レビューが返した Consider への答えは、user が merge を決めるときに CL の上で 1 度だけ受ける。そのために Consider は CL の上で人が判断する件として返し、対話の中では答えを取らない。user に代わって merge を進める agent は、対話で取った答えが user の言葉かを確かめられず、同じ Consider をもう一度問う。write-for-harness が返した Consider は CL のレビューの出力に残らないので、上の契約のとおり対話の中で扱う
- 終わりに、反映した規範と設計 doc の path、それを引く issue を挙げる。実装側から読めるのは既定 branch に届いてからと伝える。write-for-harness で書いた規範には契約の「返答を呼び出し元の報告へ運ぶ」の項目を添える。報告の置き場は、CL で届けるなら CL の説明文、呼び出し元が対話で受け取る形なら対話の返答にし、どちらの形でも同じ件を載せる。規範と設計 doc で変えた決定は、共通の様式の「判断の報告」に従って示す。予測の結果と仕様の引き渡し一覧を別に載せる

## issue を深掘りする

本文を読んだ時点で [body-rewrite.md](../../issue-tracker-operations/references/body-rewrite.md) の「基準の保存」に従って保存する。

設計 doc の直しを issue に渡すときは、下の `body-elements.md` の「人が決めた規範の直し」に従う。条件を満たす link 先が無ければ、人の決定を述べるコメントを、下の `decision-transcription.md` の手順で issue に投稿してその link を使う。label を決めるとき、直す先は本文が引く規範に数えない。

深掘りを終えるときは、[body-elements.md](../../issue-tracker-operations/references/body-elements.md) の要素で書き換え後の本文全体を作る。`body-rewrite.md` の「書き換えた後の状態」で label (`ready-for-human` ならコメントの文面も) を導く。続けて [decision-transcription.md](../../issue-tracker-operations/references/decision-transcription.md) を Read し、その手順で問うか書くかを決める。本文と label は `body-rewrite.md` の手順で書き込む。止めたときの宛先は user。
