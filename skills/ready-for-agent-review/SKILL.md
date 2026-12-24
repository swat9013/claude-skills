---
name: ready-for-agent-review
description: issue 本文と triage コメントを対象 repo の規範と照らし、規範違反の指定・本文の要素の未閉鎖・規範同士の衝突を反証済みの修正提案として issue ごとに返す (issue を N 件まとめて受け、tracker へは書き込まない). Use when「着手可 (`ready-for-agent`) にする前に issue を規範と照合する」「深掘りした issue を着手可 (`ready-for-agent`) にする」「issue 番号を渡して本文を再レビューする」.
user-invocable: true
---

# ready-for-agent-review

最初の工程の前に `${CLAUDE_SKILL_DIR}/../agent-routing/SKILL.md` を Read し、委譲の要否と各役の担当を決める。

issue N 件 (1 件以上) の本文と triage コメントを、対象 repo の規範と照らして検査する。反証を通った指摘だけを、issue ごとの markdown の提案として返す。AFK (away from keyboard — 人が張り付かずに進める) agent は issue を正として実装し、実装後のレビューも issue を正として照合する。そのため issue 自体が規範に反していると、欠陥は着手前のこの時点でしか捕まらない。

- **自分の保証**: tracker への書き込み (label 操作・コメント投稿・本文編集) はゼロ。提案をどう反映するか (本文を書き換えるか、label を動かすか) は呼び出し元の手順が決める — 人間の承認を通す呼び出し元も、AFK 境界の内側で自分で反映する呼び出し元もある。follow-up issue の文案を起票するかとその手順も呼び出し元が決める
- **やらないこと**: 深掘り対話に回す判断 (裁定しない衝突・設計 doc の変更が要る指定・design drift) の裁定と修正案、triage の分類そのもの、実装差分のレビュー
- 入口は 3 つ: triage 手順からの invoke、深掘り (対話) で論点を確定した後・`ready-for-agent` にする前の invoke、人が issue 番号を渡して行う再レビュー。どの入口でも手順は同じで、triage 以外の入口は N=1 で呼んでよい。同じ会話で書き換え案を検査し直す再 invoke も手順 1〜5 を実行し (各手順の中で何を省けるかは、その手順が書く条件だけで決まる)、手順 5 のブロックを返して終える — 再 invoke ではこの SKILL.md が再掲されないので、結論だけを自由文で返すと、検査を通っていない書き換え案が指摘 0 件として反映される
- **対象 repo** とは、issue の変更が入る repo (cwd の repo) を指す。issue 置き場とは別の repo のことがある。規範は対象 repo から読み、issue 置き場は issue の取得だけに使う

## 呼び出し元が検査の実行を照合する

照合を求める呼び出し元は、issue 見出しの前に `検査記録の dir: <一時 dir の絶対 path>` を 1 行置く。呼び出し元が invoke ごとに作った新しい dir を使う。次の成果物をその dir に残す。

- **検査者の入力**。手順 1 で実際に検査に使う本文を `<N>.body` に置く。案の file があればそのバイト列を複製し、案がなければこの回で保存した正規化結果から `jq -j '.body'` で書き出す。この回の絶対 path を指定して `jq -Rs . <本文の file>` を Bash で実行し、その出力を本文として検査する。JSON の文字列を読み戻せば末尾の改行も比較できる。手順 2〜4 に渡す本文も同じものを使う。
- **規範の確認と反証の振り分け**。手順 2 の確認に渡す prepared file と手順 4 の manifest は今回の dir 内に作る。それぞれ絶対 path を引数にして Bash の別の呼出しで実行し、その stdout を tool の結果に出す。file にも残す場合は `set -o pipefail` の下で `tee` を使う。再照合や振り分けのやり直しでは、最後に有効になった各結果を使う。手順 4 は空の候補一覧でも同じ。
- **返答**。手順 5 の issue 別ブロックは既存の書式で返す。判定役は受け取った返答を逐語で保存する。

取りまとめ役は `swat-skills:transcript-query` の named query `review-execution` に、判定役を起こした親 session の id、起動時の skill 名、その回に割り当てた dir の絶対 path を渡す。判定役が置いた成果物だけで実行を判断しない。出力の `transcript` がこの判定役の実行先を指し、`invocation` が一つに決まることを確かめる。実行記録上の Skill 引数から置き場・番号・入力参照を確認する。同じ起動の後に、当該 issue の本文を読んだ Bash の成功出力、規範確認と振り分けを実際に起動した Bash の成功出力がこの順で揃うことを確認する。コマンドには今回の入力の絶対 path が必要。本文は実行出力の JSON 文字列から `jq -j .` で復元し、その回の実入力として返す。規範の未確認項目が空であり、振り分けの件数・節が実際に受けた返答と対応することを確かめる。伏せ字、切り詰め、記録の欠落や読み取り失敗で照合できない場合は、回・issue・照合できない箇所を返す。

## 1. issue を読む

入力は issue 番号の列 (1 件以上。件数の上限は置かない)。issue 置き場は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md` を Read して決め、取得コマンドには同書のとおり `-R` で明示する。同書が止まるとしたときは、issue ごとに手順 5 の停止の形で、同書が渡すとしたものを停止理由に書いて返す。

issue ごとに番号・題名・本文・label・全コメントを逐語で読む。取得結果は次のとおり得て読む。先に tracker を、`fetch-result-keys.md` (下の 4 番目の項の path) を Read して同書の決め方で決める。gh / glab なら 1〜3 番目の項に、それ以外なら 4 番目の項に従う。

- 呼び出し元が見出しの直下の 1 行に `取得結果: <path>` を置いた issue は、その file (呼び出し元が取得の JSON 出力をそのまま保存したもの) を `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/issue-fetch.py read <path> --number <N>` に通す — `--number` で見出しと file の対応を確かめないと、別の issue の本文を検査したまま見出しの issue へ結果を返す。この行は書き換え案に含めない
- この行が無い issue と、`read` が exit 2 で `取り直す:` を返した issue は [JSON 取得](../issue-tracker-operations/references/json-fetch.md) の「issue の取得」に従って取得し、成功した file を `read` に通す
- 以降は `read` の出力 (共通の鍵の JSON) を読む。出力は手順 4 で使うので、作業ツリーの外の file に保存する。旧本文を残したコメントは `read` が `comments` から外し、`old_body_records` に分けてある
- tracker が gh / glab のどちらでもなければ、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/fetch-result-keys.md` を Read し、`取得結果:` の file があればそれを、無ければ同書のとおりに取得して、同書の表の鍵で読む (script には通さない)。file を使うのは、番号の鍵が見出しの `<N>` と一致し、同書の表の鍵がそろうときだけで、外れたら同書のとおりに取得し直す。1 行目が `旧本文の記録 (現行の仕様ではない)` のコメントは読まない。手順 4 の `--issue` には、読んだ値を JSON に書いて渡す。鍵は `read` の出力と同じ共通の鍵 (`issue-fetch.py --help` が並べる鍵のうち `title`・`labels`・`body`・`comments`) にする

検査対象は本文と triage コメント。triage コメントとは、分類・置き場・範囲・選択肢の採否を決めたり絞ったりしたコメントを指す。それ以外の議論コメントは、文脈として読むだけにする。旧本文を残したコメントは検査対象にも文脈にもしない — 現行の仕様は本文だけが持つ。

本文の末尾に、上の本文より優先すると宣言した追記の節 (`## 確定事項` 等) があれば、その宣言どおりに読む。その節が上の本文を絞った箇所は、食い違いではなく決定として読む。呼び出し元は issue ごとに `#<N>` の見出しを置き、書き換え案を添える issue は見出しの下 (取得結果の行があればその行の下) に書き換え後の本文全体の逐語を置く。書き換え案が添えられたら、tracker 上の本文の代わりにその文面を検査対象にする — tracker へ反映する前に検査するための入力で、tracker 上の本文はまだ変わっていない。取得に失敗した issue (取り直した file も `read` が `取り直す:` を返したものを含む) は手順 5 の停止の形で返し、残りの issue の検査を続ける。

呼び出し元は、本文の逐語を file で渡す場合、取得結果の行の次 (取得結果の行がなければ見出しの直下) に `書き換え案の file: <絶対 path>` の 1 行を置く。この場合は見出しの下に本文を併記しない。空の file も本文全体の書き換え案として扱う。逐語を読み出せない issue は手順 5 の停止で返す。

## 2. 規範を揃える

検査者は、同じ invoke の中で [規範の適用範囲と読み取りの確認](references/norm-collection.md) に従い、issue ごとの必須規範を列挙し、共通する読み取りを共有する。規範の候補を開く前に参照先の `read-mode` を実行する。停止条件に達したら、未確認の規範の影響を排除できない issue だけを手順 5 の停止の形で返す。残る issue は手順 3 へ進める。

指摘の根拠にできる出典は、対象 repo の規範と、この手順が名指しで読む plugin 同梱の基準 (principle leaf・component reference・本文の要素) の file:line に限る。

同じ会話で再 invoke されたときは、[再 invoke の手順](references/reinvoke.md) を開く。

**毎回読むもの**:

- 対象 repo の `CLAUDE.md`。加えて、そこから索引されている構成の正本 (アーキテクチャ doc 等) のうち、カテゴリ分けと配置規則を定める節
- 依存方向・層の規則: 構成の正本のうち依存の向きを定める節と、それを検査する gate (`scripts/` 等の gate / lint 置き場にある script)。層の順位が gate の中にしか書かれていないこともあるので、doc だけで探し終えない
- 本文の要素 `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-elements.md` (軸 ① と軸 ② の判定基準)
- 原則の索引 `${CLAUDE_SKILL_DIR}/../principle-index/SKILL.md` を Read し、索引が示す path から `principle-ai-delegation-boundary` (軸 ③ の AFK 境界) と `principle-norm-precedence` (軸 ③ の優先順位) と `principle-design-conformance` (軸 ① で設計 doc に照らすときの検査・区分と、設計 doc の置き場の引き方) を Read する

**issue の変更対象から引くもの**:`required` には、毎回読むもののうち `CLAUDE.md` と plugin 同梱の file に加えて、次が入る。

- path に適用される `.claude/rules/**/*.md`
- harness の指示文の component の reference (各 component の責務定義は、issue が置き場を指定するときの適合基準になる)
- path が適用範囲に当たる設計 doc の置き場の索引
- `docs/agents/domain.md` が案内する ADR のうち、path か変更対象の component の名前を本文に含み、status が Superseded / Deprecated でないもの

script が決めるのは機械で決まる分だけで、次は読んで決める。

- `notes` が挙げた読み: hook の file (中身を読み、Claude へ届ける注入文を持つなら同じ置き場の `hook-inject.md` を読む)、`paths` を読めなかった rules、glob で書けない適用範囲の除外・適用範囲が空・索引が無い設計 doc の行 (読んで当たるかを決める)、一覧から外した path (root 相対で渡し直す)
- 設計 doc: 索引から当たる設計 doc を、「毎回読むもの」で読んだ `principle-design-conformance` の「設計 doc の置き場の引き方」で決めて読む (当たる設計 doc が無ければ読まない)
- ADR: `docs/agents/domain.md` が案内する ADR の置き場を、issue の主題語で grep して当たった ADR。status が Superseded / Deprecated でないものに限る
- 構成の正本のうちカテゴリ分けと配置規則・依存の向きを定める節と、それを検査する gate

## 3. 3 軸で候補を出す

手順 1・2 を通った issue ごとに、3 軸すべてを、検査対象の本文 (書き換え案が添えられていればその文面) と triage コメントの全体に当て、当たったもののうち手順 2 の出典 (file:line) を示せるものを、重要度で絞らずに全件候補にする (示せない指摘は推測)。出した候補を落とす段は手順 4 の反証だけ。

- **① 規範違反の指定**: issue や triage コメントが示す選択肢・置き場・構造の指定のうち、その通りに実装すると手順 2 の規範に反するもの。たとえば、層規則で禁じた向きの参照を生む「双方向にする」という選択肢や、component の責務定義に反する置き場への絞り込み。issue に選択肢が並ぶ場合、1 つでも違反する選択肢があれば指摘する。worker はどれでも選びうるため。
  - **受け入れ条件に入った解き方**: 受け入れ条件が、解けたかの観測ではなく解き方 (書き込む節・文面の逐語) を指定している行。修正案は、その行を観測できる条件に言い直し、解き方を候補として受け入れ条件の外へ移す形にする。規範か設計 doc が解き方を決めていれば、受け入れ条件の外でその path と見出しを引く形にする — 受け入れ条件に残すと、実装とレビューがよりよい解き方を受け入れ条件への違反として退ける
  - **gate**: 手順 2 で開いた gate は走査対象を確かめ、gate が**見ていない範囲** (同じカテゴリ内の相互参照など) を重点的に見る
  - **設計 doc**: 手順 2 で読んだ設計 doc には、`principle-design-conformance` の 2 つの検査 (conformance と design drift) を当てる。issue が足す失敗時の振る舞いにも当てる — 作業項目の 1 行に見えても、実装の後に見つかると人の決定を待つことになる。同 leaf の「2 つの検査と区分」の表が人へ返すとする指定は、修正案を書かずに深掘り対話へ回し、conformance の側を「設計 doc の変更が要る」、design drift の側を「design drift」と呼ぶ。issue が設計 doc の書き換えを範囲に含めるときは、手順 4 の雛形の「設計 doc の書き換えを範囲に含む issue」の段落で区分と照らす版を決める。設計 doc が既定 branch で既に直っていれば (`git show <既定 branch>:<path>` で読む)、design drift の候補にしない
- **② 本文の要素の未閉鎖**: 解く課題が読み取れないか、受け入れ条件が完了を閉じていないもの。解けたと判断できる観測可能な条件が無い、撤去・置換の上限が無い、「必要に応じて」「適宜」のように worker の自律判断で作業が広がる語がある、などが該当する。worker が作業を広げうる具体的な箇所を引用して指摘する
- **③ 規範同士の衝突**: issue の要求を満たすと、手順 2 で読んだ 2 つの規範のどちらかに必ず反するもの。優先順位で決まる衝突は裁定し、決まらない衝突と AFK 境界の外の衝突は裁定せずに深掘り対話へ回す。
  - **優先順位**: 手順 2 で読んだ `principle-norm-precedence` で裁き、優先順位で決まるかどうかも同 leaf で判定する
  - **AFK 境界の外**: 裁定が、手順 2 で読んだ `principle-ai-delegation-boundary` のうち人間に返す判断の種類を定めた項に当たるとき (負ける規範が設計 doc のときを含む。揃えると設計 doc の変更になり、設計 doc の変更は `principle-design-conformance` が人へ返す) は、優先順位で決まっても裁定しない — ここに当たる衝突を裁定すると、人が見るべき判断が黙って agent に渡る
  - **裁定したとき**: 勝った規範に issue を合わせる修正案と、負けた規範を勝った規範に揃えて直す follow-up issue の文案 (タイトルと本文) を返す。負けた規範を残すと、次の issue で同じ衝突が出る。起票は呼び出し元が行う。本文には手順 5 の雛形の受け入れ条件を必ず埋める — 文案はそのまま起票されうるので、受け入れ条件の無い文案から起票した issue は、次の検査で軸 ② に当たって差し戻される

手順 2 で読んだ規範どうしが指定の論点ですでに食い違っているときは、片方だけに照らせば ① に見えても ③ として出す。① として修正案を書くと、食い違った片方の規範を優先順位の根拠も示さずに勝たせることになる。

## 4. 全候補に反証を当てる

反証の返答は、手順の後半で `swat-skills:transcript-query` が取り出す。手順 2 で規範の読み取りを確認できた issue の候補だけを反証に回す。

手順 3 で全 issue から出た候補すべてに、1 件につき独立した `refuter` に反証を頼む。対象 repo が許し、要求性能・読み取り専用の権限・定義の手順と出力を守る別の担当も使える。自身で代行しない。全件に当てるのは、提案がそのまま issue 本文へ反映されうるため。反証を経ない指摘が混ざると、誤った修正が本文に入るか、承認する人が指摘ごとに確からしさを確かめ直すことになる。

下記 1 の一時 dir を先に作る。agent id のない反証者は起動ごとにその dir の下で `mktemp -d` により専用 dir を作り、その basename を担当の識別子とする。起動側が担当・実行先と候補の対応をその dir に記録し、回答の原本もそこに保存する。当て直しでも新しい識別子を使う。

反証者を起動するごとに、返答を写す前に、起動した候補の manifest の行の `refuter` に反証者 (Agent tool が返した agent id か、上の識別子) を書く。`sort-refutations.py` は、返答の file の反証者をこの欄と照らして、返答の取り違えで止まる。値は起動の対応から書き、返答の file から写さない。

refuter を立てる前に、手順 3 の候補が出典に引く規範 (どの欄の出典も) のうち、作業ツリーの外の ref (`git show <ref>:` 等) から読んだものがあれば、その ref ごとに展開する。展開は、`mktemp -d` で作業ツリーの外に dir を作り、`set -o pipefail` の下で `git archive <ref> | tar -x -C <dir>` を行う。同じ ref は invoke の中で 1 回だけ展開し、その ref を引く全候補で使い回す。`git archive` か `tar` が 0 以外で終わった ref は、その ref を引く候補の refuter を立てず、manifest の `reply_error` を stderr の理由にする。展開 dir は invoke の後も消さない — 反証者が読んだ版を、invoke の後から確かめられるようにする。反証者は Read / Grep / Glob だけで git を撃てない。作業ツリーの同じ path は別の版なので、展開が無いと、同じ文書の別の節や別の文書からの反証が消える。

prompt は下の雛形の `- 軸:` から `- 対象 repo:` までの行の `<...>` を入力だけで埋め、`{{issue}}` 以降の行はそのまま残した文面を書く。この手順で作る file (この文面・書き換え案の逐語・`--out`) は、どれも `mktemp` で作業ツリーの外に作る。その file を `${CLAUDE_SKILL_DIR}/scripts/build-refuter-prompt.py <その file> --issue <手順 1 で保存した read の出力> [--rewrite <書き換え案の逐語の file>] --out <prompt の file>` に通す。起動の prompt には `--out` の file の絶対 path 1 行だけを書く。script は出典の欄の `<path>:<line>` に skill ディレクトリの変数が残っていれば絶対 path に展開し、`- 対象 repo:` の後の `{{issue}}` の行を `<issue>` ブロックに組む。script が exit 1 で終わったら、stderr の理由で直せる誤り (雛形の `{{issue}}` の欠け・`--issue` の鍵の欠け) を直して通し直す。直せなければ、その候補の refuter を立てずに manifest の `reply_error` を stderr の理由にする。

```
- 軸: <① 規範違反の指定 / ② 本文の要素の未閉鎖 / ③ 規範同士の衝突>
- 指摘: <指摘の 1 文>
- issue 側の引用: <本文またはコメントの該当箇所の逐語>
- 規範の出典: <絶対 path:line と該当箇所の逐語。軸 ② では本文の要素の該当行。軸 ③ では衝突する 2 本をそれぞれ>
- 設計 doc の区分 (軸 ① で設計 doc に照らした候補だけ): <修正案で直す / 深掘り対話へ回す (設計 doc の変更が要る / design drift)> と、当てた `principle-design-conformance` の行 (絶対 path:line と該当箇所の逐語)
- 裁定 (軸 ③ だけ): <勝った規範 > 負けた規範 (当てた基準と、それを書いた `principle-norm-precedence` の絶対 path:line と該当箇所の逐語)、または「裁定しない (<優先順位で決まらない / AFK 境界の外 — 当たった条件>)」>
- ref の展開 (作業ツリーの外の ref から読んだ規範を引く候補だけ。出典の欄のどれでも、その規範は `<ref>:<repo 相対 path>:line` と該当箇所の逐語で書き、その ref をこの欄に挙げる。ref ごとに 1 行): <ref> → <展開した dir の絶対 path>。出典の `<ref>:<repo 相対 path>` は、その dir の下の同じ repo 相対 path で読み、見つけた具体物は `<ref>:<repo 相対 path>:line` で引く。ref から読んでいない規範は `- 対象 repo:` の作業ツリーで読む
- 対象 repo: <対象 repo の絶対 path>

{{issue}}

<issue> は指摘が出た issue の取得結果。本文の書き換え案 (未反映) があれば、それが本文を丸ごと置き換える。反映後の本文は書き換え案だけなので、issue 本文の引用は書き換え案から引き、旧本文からは引かない。

設計 doc の書き換えを範囲に含む issue: 本文から、人が決めた設計 doc の決定 (どの保証・設計規則・境界・状態を足す・変える・外すか) と、人の言葉の出どころ (コメントか issue の link) の両方が読めれば、design drift に当てず、conformance は本文が引いた決定を反映した後の設計 doc に照らす。worker が実装と同じ変更で設計 doc を直す — 人が発端で方針を決めた変更で、設計 doc の文面は人が変更を受け入れるかを決めるときに読む。出どころまで求めるのは、本文を書いたのが人とは限らないため。どちらかが読めない issue (設計 doc も直す、とだけ書いたものなど) は design drift に当てる — 構造を変える issue を `ready-for-agent` にすると、人が設計 doc を決める前に worker が実装を動かす。

この軸で具体物として認めるもの。
- 軸 ①: 指定が規範 (設計 doc を含む) に適合していることを示す規範本文の file:line (規範の適用範囲外であることを示す箇所と、設計 doc がその構造を既に記述している箇所を含む)、または issue 本文の別の節がその指定を規範どおりに限定している箇所の引用。設計 doc の区分を付けた候補では、付けた区分の代わりに `principle-design-conformance` の別の区分の行が当たることを示す file:line も、区分への反証として認める。design drift の区分を付けた候補では、本文が上の段落の決定と出どころを引いている箇所の引用も、適合の具体物として認める
- 軸 ②: 要素を閉じている issue 本文の節の引用
- 軸 ③: 2 つの規範が両立する読み方を示す、いずれかの規範本文の file:line。裁定したときは、裁定に当てた基準 (`principle-norm-precedence` の行) が逆を指すことを示す file:line、または裁定が AFK 境界の外に当たることを示す箇所の引用も認める

返す項目: `refuted` / 具体物 / 反証の種類 (軸 ③ と、設計 doc の区分を付けた軸 ① の候補だけ) / 説明 の順。反証の種類は、`refuted: true` のとき、具体物が示したものを、軸 ③ では「両立する読み方」「裁定の根拠」「AFK 境界」、軸 ① では「適合」「区分」のどれか 1 つで書く。`refuted: false` なら「なし」と書く。

返答は項目ごとに次の形の行で始め、`<...>` を値に替える。項目名と値に見出しの `#` や番号を付けず、`refuted` と `反証の種類` の行には値だけを置き、理由は `説明` に書く — 返答は script が行の形で読み、形の崩れた返答は反証の結果に数えない。反証の種類を返さない候補では `反証の種類` の行を書かない。

refuted: <true / false>
具体物: <反証の根拠になった実物。無ければ なし>
反証の種類: <上の値のどれか 1 つ。refuted: false なら なし>
説明: <1〜3 行>
```

返答は、script が候補ごとの file へ逐語で写す。親は打ち直さない — 打ち直すと、script が読めない形の返答を読める形に直した保存物が反証の結果に混ざる。named query が返す返答は既知の形の秘密を `***` に伏せてあり、file の本文はその伏せ字のうえでの逐語になる。Agent tool の結果から伏せ字を戻すと、invoke の後も消さない file に秘密が残るので、戻さない。写し方は次のとおり。

1. 手順 4 の始めに (候補が 0 件でも)、この invoke 用の一時 dir を `mktemp -d` で作業ツリーの外に作り、その下に返答の dir `replies` を作る。invoke を終えても消さない — 反証者が何を返したかを後から確かめられるようにする。候補には、英数字で始まり英数字と `.` `_` `-` だけから成る id を、invoke の中で重ならないように付ける
2. agent id がない場合は起動側が候補ごとに完了済みの最終回答だけを作業ツリー外の非公開 dir に逐語で保存し、`redact-reply` にその原本を標準入力で渡す (`--consumer` は `ready-for-agent-review`)。agent id がある場合は named query `last-reply` を問う。条件 `agent_id` には返った refuter の agent id を、`--consumer` には `ready-for-agent-review` を渡す。`swat-skills:transcript-query` の本文を開き、同じ context では再利用する。以降は、その本文の起動の形で問う。invoke し直すのは、その本文を context で読めなくなったときだけにする
3. 返った成果物の path を `${CLAUDE_SKILL_DIR}/scripts/save-refuter-reply.py <返答の dir> --artifact <成果物の path> --candidate <候補の id>` に通す。`redact-reply` の成果物には必ず `--refuter-id <起動前に割り当てた担当の識別子>` を付ける。script は `<候補の id>.json` を書き、既にある file は上書きしない。呼び出しの誤り (file が既にある・候補の id の形・`--refuter-id` の過不足・返答の dir が無い) で exit 1 になったら、`reply_error` にせず、stderr の理由を直して保存し直す
4. 次のどれかに当たった候補は、返答を写さずに、manifest の `reply_error` に括弧の中の理由を書く — 返答の代わりを作らない
   - 担当が error を返したか、原本の取得・伏せ字処理が失敗した (実際の理由)
   - named query が `reply_unfinished` で止まった、または `transcript_unreadable` 以外の `cause` の `agent_transcript_unavailable` で止まった (`stopped` と、あれば `cause`)
   - named query が `stopped` の JSON なしに 0 以外で終えたか、保存の script が呼び出しの誤りでない理由で exit 1 になった (stderr)
   - named query がほかの `stopped` で止まり、transcript-query の返り値の読み方に従って直して問い直しても答えが無い (`stopped`)

named query が `agent_transcript_unavailable` で `cause` が `transcript_unreadable` (読めない transcript か dir がある。やり直しても変わらない) の候補は、`reply_error` の未反証にしない。その候補を持つ issue を手順 5 の停止の形で返し、未反証の節には手順 3 の候補一覧を置き、manifest の `issues` と `candidates` に含めない。その issue の候補のうち返答を写し終えたものは、id を manifest の `excluded` に挙げる。停止理由には `stopped` と `cause` を書き、次の手順は「transcript を読める状態にしてから invoke し直す」とする。

全候補の返答がそろったら、返答の dir の path と、止めた issue を除く入力の issue 番号の全件と、その全 issue の候補の一覧を作業ツリーの外の manifest に書いて `${CLAUDE_SKILL_DIR}/scripts/sort-refutations.py <manifest>` に通す (候補が 0 件でも通す)。manifest の形と振り分けの規則は `sort-refutations.py --help` (docstring) で確かめる。返答の file と候補が対応しなければ script は exit 1 で止まるので、stderr が挙げた候補の写し忘れか manifest の誤りを直して通し直す。別の候補へ写した file は、消してから正しい候補の id で写し直す。出力の `disposition` ごとに次へ置く (許可された代替も含めて反証者を確保できないときは通さず、手順 4 の末尾の段落の停止に従う)。

- `落とす`: 反証の具体物とともに `### 落とした候補` — 承認する人が、どの候補をどの具体物で落としたかを確かめられる
- `未反証`: `reason` を理由に、その issue のブロックの「未反証 — 承認材料にしない」の節 — 反証を経ない指摘が反証済みの指摘と並ぶと、承認する人がどれを確かめ直すべきか見分けられない
- `残す`: `### 指摘`。`裁定しない形へ替える` は深掘り対話へ回す形に、`区分を替える` は反証が示した区分の形に替えて `### 指摘`
- `軸 ① へ替える`: その読み方に照らした軸 ① の候補に替え、手順 4 の雛形で軸 ① として refuter を新しく立てて反証を当て直す。候補には新しい id を付け、返答を同じ手順で新しい file に写す。manifest のその候補の行は、`id` を新しい id、`refuter` を新しい反証者、`axis` を `"1"`、`ruled` と `from_norm_disagreement` を false、`design_division` を設計 doc に照らす候補なら true に書き替える。写せなかったときは上の 4 のとおり `reply_error` を足す。元の id は `excluded` に挙げ、全候補をもう一度通す — 衝突が消えても、指定がその読み方に反するかの問いは残る

許可された代替も含めて反証者を確保できないときは、どの issue にも提案を返さずに停止する。issue ごとに手順 5 の停止の形で、停止理由 (担当を確保できなかった理由)、その issue の候補一覧 (「未反証 — 承認材料にしない」と見出しに明記する)、次の手順 (再開条件を満たしてから再実行する) の 3 つを返す。

## 5. 提案を返す

入力の issue ごとに次の形のブロックを並べた markdown を返して終える。深掘り対話への回し先は、対象 repo の `docs/agents/triage-labels.md` の表 (Repo-local labels の表を含む) のうち、1 列目が役割の名前 (`needs-triage`・`needs-grilling` など) の行を label の宣言として読んで決める。宣言の行があれば、`needs-grilling` の行の 2 列目の綴りで書く。その行が無ければ (`needs-grilling` に当たる label が無い repo)、label を提案せず「深掘り対話が要る」と書く。ファイルが無いか開けないか、宣言の行が 1 つも無ければ (label の宣言が無い repo)、名前どおりの綴り `needs-grilling` で書く。1 列目が役割の名前なのに 2 列目の綴りを読み取れない行があれば、label を提案せず「深掘り対話が要る」と書き、「triage-labels.md の宣言を読み取れず」と添える。

```markdown
## ready-for-agent-review: #<N>

反証対象: <候補数> 件 / 落とした件数: <件数> / 未反証: <件数>
issue 置き場: <置き場> (<呼び出し元の指定 / 宣言 / 宣言が指す正本 (<file>) / 宣言なし (既定)>)
読んだ規範: <手順 2 で読んだ file の一覧。該当が無かった項目は「<項目>: 該当なし」と書く>

### 指摘

#### <軸番号> <指摘の 1 文>
- issue 側: <出典 (本文 / コメントの author と日時 / 書き換え案 (未反映))> — 「<逐語引用>」
- 規範: <file:line。作業ツリーの外から読んだ規範は手順 4 の雛形と同じ `<ref>:<repo 相対 path>:line` (展開した dir の path は書かない)> — 「<逐語引用>」 (軸 ③ では衝突する 2 本をそれぞれ)
- 修正案: <issue 本文の書き換え案 (書き換える箇所と書き換え後の文面。指摘が書き換え案 (未反映) から出たときは、その書き換え案の差し替え文面)。軸 ③ を裁定したときは勝った規範に合わせる書き換え案 (issue がすでに勝った規範に沿っていれば「なし」)>
- 深掘り (軸 ③ を裁定しないときと、軸 ① で設計 doc に照らして深掘り対話へ回すとき、修正案の行の代わりに): <`needs-grilling` の綴り、または「深掘り対話が要る」> (<優先順位で決まらない / AFK 境界の外 / 設計 doc の変更が要る / design drift — 当たった条件>)
- 裁定 (軸 ③ を裁定したときだけ): <勝った規範の file:line> > <負けた規範の file:line> (<当てた `principle-norm-precedence` の基準>)
- follow-up issue の文案 (軸 ③ を裁定したときだけ): タイトル「<負けた規範をどう直すか>」/ 本文「<裁定とその根拠、負けた規範の file:line、解く課題 (負けた規範が勝った規範と食い違っていること)、受け入れ条件 (負けた規範が勝った規範に揃っていること)、候補の手段 (直し方)。独立した 1 行 `発端: #<この issue の番号>` を `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/body-rewrite.md` の「書き換え案に残す行」の置き方で含める>」

### 落とした候補

- <軸番号> <指摘の 1 文> — issue 側: <出典 (本文 / コメントの author と日時 / 書き換え案 (未反映))>「<逐語引用>」/ 規範 <file:line>「<逐語引用>」 (候補が引く行をすべて) / 反証: <具体物の出典 (規範の file:line、または issue 側と同じ区別の出典とその節)>「<逐語引用>」 — <1 句>

### 未反証 — 承認材料にしない

#### <軸番号> <指摘の 1 文>
- issue 側 / 規範: <指摘と同じ形>
- 反証の結果を得られなかった理由: <error の要旨、または返った形>
- 次の手順: 同じ issue でこの skill を invoke し直す (反証は全候補にやり直される)
```

ヘッダの 3 つの件数は `sort-refutations.py` の最後の出力の `counts` を写し、節は `sections` に並んだ見出しだけを置く。指摘が 0 件なら `### 指摘` に「該当なし」と書く。

提案を返さずに止まる issue は、上の形の代わりに次の形で返す。停止は issue ごとで、止まった issue の停止は他の issue のブロックに影響しない。返す前に入力の番号と照合し、停止した issue を含む全件に 1 ブロックずつあることを確かめる。

停止理由は `停止:` と同じ 1 行に収める。未確認の規範は path と理由を組にし、全件を ` / ` でつなぐ。stderr などの改行は `\n` と書いて、後続の行の内容も同じ行に残す。

```markdown
## ready-for-agent-review: #<N>

停止: <停止理由>

### 未反証 — 承認材料にしない

<手順 3 の候補一覧。候補を出す前に止まったなら「候補なし」>

次の手順: <停止を解く手順>
```
