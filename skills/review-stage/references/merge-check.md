# merge 判定

ready 化の前提として、必須の独立レビューがそろったかを確認する。投稿の印だけでは独立性を判定できない。不足があれば、理由と残作業を報告し、レビュー済み扱いと ready 化を保留する。

人が明示に頼んだ merge を代わりに実行する前と、CL を ready にするときと、auto-merge として merge する前に、CL ごとに当てる merge 判定の手順。CL の repo の `docs/agents/issue-tracker.md` の「auto-merge」の節を、以下 auto-merge の宣言と呼ぶ。宣言は方針を表す。auto-merge では、CL を書いた session とその呼び出し元は依頼までを担う。対象 repo が別に merge 権限を渡した「auto-merge の実行先」だけが、依頼を受けて merge する。

項目に当たるかは `scripts/merge-check.py` が決める。本書の path の `references/merge-check.md` を `scripts/merge-check.py` に置き換えて起動する。人の依頼で代行する merge には例外が 2 つある。項目 3 の人の答えの照合と項目 11 は、merge する側が当てる。この 2 つの定義は「人の依頼で代行する merge」の節が持つ。GitHub と GitLab では、この 2 つのほかの項目は、merge する側が git と tracker の呼び出しを組み立てて判定しない。組み立てると、記録の書式の差で同じ種類の commit の判定が割れる。この 2 つのほかの定義は script の `--help` が持つ。auto-merge では項目 11 を当てず、「auto-merge に進む」の手順 3 が既定 branch の取り込みと検査し直しを行い、その結果を script が項目 9 で決める。ready にするときの判定は merge しないので、項目 11 を当てない。

人の依頼で代行する merge では、merge 判定は merge を止める側にだけ働き、merge するかを決めるのは人のままにする。依頼の後に増えた差分と、レビューを通っていない差分は、人の merge の決定に含まれない。ただし、人がその CL の merge を言葉で頼んだ依頼では、「レビュー後に修正 (未レビュー)」の記録に挙がった指摘の修正を、人の merge の決定に含める。記録は CL の上に投稿されていて、依頼の後に増えた commit は項目 6 が別に当てる。数え方は、`--help` の項目 4 の定義が持つ。target の取り込みと conflict の解消は CL 自身の変更に数えない — merge の決定を実行するのに要る作業で、CL が何を変えるかを変えない。

## 対象と控え

- 対象は、依頼が CL を名指せばその CL、全部を頼めば、merge を代行する側が追っている CL のうち依頼の時点で open なものの全部。条件で CL を選ばない。1 本だけ名指した依頼にも当てる — 名指しは差分を読んだ証拠にならない
- auto-merge の対象は依頼コメントが指すシステムの CL。実行先は、以下の「依頼の時点」の控えにコメントの head の完全な SHA を使う。受信時の head で置き換えない
- 依頼の時点で、CL ごとに head の SHA を控える。GitHub では [JSON 取得](../../issue-tracker-operations/references/json-fetch.md) の「個別 CL の照会」の `cl-head.json`、GitLab では `glab mr view <番号> -R <CL の repo>` の SHA を使う。取得に失敗した CL は、コマンド・終了コード・stderr を人に返し、merge 判定を保留する
- 確かめる前に、CL の repo の remote を fetch し、`git remote set-head <remote> --auto` で既定 branch を引き直す — script は fetch しないので、漏らすと古い履歴と古い宣言で判定する

## script の走らせ方

- **CL の file**: [JSON 取得](../../issue-tracker-operations/references/json-fetch.md) の「CL の取得」に従う。成功した file を `lint`・`check` の `--cl` に渡す。取得に失敗したら判定を止める。GitHub・GitLab のほかの tracker では script を通さず、その tracker の CLI で取得した CL の状態と git の履歴に、script の `--help` が挙げる語と項目の定義を当てる
- **判定**: CL の repo を cwd にして `merge-check.py --help` の形で `check` を走らせ、stdout の JSON を読む。引数は `merge-check.py check --help` で引く。`--human-label` には「人の判断を待つ CL の label」の綴りを渡す
- **script の失敗**: exit code が 0 でなければ判定せず、その CL を merge しない。実行したコマンドと stderr を根拠に「人へ返す」で返す — 投稿の印を読めないとき・head か target が repo に無いとき・宣言を読めないときもここに当たる

## merge 判定の項目

項目の名前は、判定の行と人へ返す根拠に逐語で使う。script が決めず merge する側が当てる範囲は、本書の冒頭で script の役を述べる段落が持つ。

1. **ready でない**
2. **レビュー出力が無いか読めない**
3. **Consider がある**
4. **レビューした範囲の外の commit**
5. **target との分岐点がずれている**
6. **依頼の後に増えた差分**
7. **保護 path に触れる**
8. **repo の外へ出る変更を含む**
9. **検査し直しが通らない**
10. **人が判断する件が残る**
11. **取り込んだ木で検査が通らない**

## 人の依頼で代行する merge

代行に入る前に「auto-merge の依頼を取り下げる」を当てる。

`--purpose delegated` で走らせ、項目 1〜6 に当たる CL は merge しない。項目 1・2・4〜6 は `hit` が true なら当たり、項目 3 は次の箇条で当たるかを決める。`--recorded-head` には控えた SHA を渡す。人がその CL の merge を言葉で頼んだ依頼 (CL を名指すか、全部と言った依頼) では `--explicit-request` を足す (`delegated` だけの option で、`--recorded-head` が要る)。人の言葉が merge を頼んでいない代行 (人が判断する件への答えを merge の依頼として扱うときなど) では足さない — 件への答えは、人が記録を読んだことを示さない。

- 項目 3 は、人の答えが付いた行を数えない。人の答えが付いた行は、`listed_as_answered` が true (CL の説明文の `### 人が答えた件` に行の逐語が載る) で、そこに人の答えの逐語・答えの出典 (人が答えを書いた記録と、その中の答えの場所。goal の判断待ちの答えなら goal の識別子と、Inbox の返信の message の id か session の id と発話の ref、CL の上の答えならそのコメント) が載り、merge する側が出典の記録から同じ答えを引ける行に限る。出典を読めないか、引いた答えが説明文の答えと逐語で違えば、答えは付いていない — 説明文は CL を書いた agent が書くので、答えが人の言葉かは記録で確かめる
- 項目 6 は初回と merge の直前に当てる。直前は remote を fetch し直し、CL の file を取り直して script を走らせ直す。今の head が控えた head を含まない履歴の巻き戻しや書き換えでも当たる。当たらなければ、控えを項目 6 の `recorded_head` へ更新する
- 項目 11 は、項目 6 の後に当てる。remote を fetch し直し、CL の head が target の先頭を含まなければ (`git merge-base --is-ancestor <remote>/<target> <今の head>` が偽)、target を CL の branch へ取り込み、CL の repo の commit と push の検査を通して push する。検査が落ちれば当たる。依頼で最初に merge する CL にも当てる — git が conflict を出さない CL の組み合わせでも、取り込んだ木で検査が落ちうる
  - 取り込みは `git merge --no-commit <remote>/<target>` に続けて `git commit --no-edit` で commit する — conflict の無い `git merge` は commit の hook を走らせない。commit と push に hook を飛ばす option (`--no-verify` など) を付けない。conflict したら解消してから commit する
  - 検査が落ちたら push しない。秘密が branch に乗りうるので、検査を通すために ignore 済みの file を作業ツリーへ写さない。push したら、控えを push した head へ更新する。この merge commit は、target を取り込む merge commit として項目 4 と 6 に数えない
  - 取り込みの後にレビューを通し直さない。全差分のレビューを通し直すのは、項目 5 に当たるときだけ
  - 検査の外の操作 (fetch・取り込み・push) のどれかが失敗したときと、CL の repo の commit にも push にも検査が無い (hook が走らない) ときは、検査を通さずに当たったとする

## 人へ返す

当たった CL は merge せず、CL ごとに、当たった項目と根拠を添えて人に返し、同じ根拠を CL へのコメントで残し (「ready の後に足す変更」が、label が人へ返して付いたかをこのコメントで見分ける)、「人の判断を待つ CL の label」の label を付ける。根拠は、script の出力のその項目の `evidence` (項目 3 は人の答えが付いた行を除く) にする。script が exit 0 で終わらなければ、実行したコマンドと stderr。項目 9 と 11 は、実行したコマンドと exit code と出力の末尾か、失敗した操作のコマンドと出力の末尾。

当たった CL の branch を target にしている CL は、答えが届くまで merge しない。依存しない残りの CL は merge 判定を続ける。

人が merge すると答えたら、問いに対象の head の SHA が記録されていればその SHA を控えに使う。問いに SHA が無ければ答えの時点の head を控える。同じ根拠でもう一度人へ返さず、「人の判断を待つ CL の label」に従う。控えを使って項目 6 を当て直す。

## merge する

人の依頼で代行する対象は、代行の判定を通った CL と「人へ返す」で人が merge すると答えた CL に限る。控えた SHA を指定して merge する。GitHub は `gh pr merge <番号> -R <CL の repo> --match-head-commit <控えた SHA>`。GitLab は `glab mr merge <番号> -R <CL の repo> --sha <控えた SHA>`。ほかの tracker も CLI で head を固定する。固定できなければ merge の直前に引き直した head と控えの一致を確かめる。代行の merge が拒まれたら項目 6 に戻る。

人の依頼で代行する merge では、merge のコマンドの直前に remote を fetch し直す。`<remote>/<target>` が控えた SHA に含まれなければ、merge せず項目 11 へ戻る — 取り込んだ後に target が進むと、target に入る木が検査した木と違う。

auto-merge の実行先は「auto-merge に進む」の最終判定から続けて、検査した SHA を指定して要求する。証拠の `ordered` が true なら [停止と merge](auto-merge-evidence.md#停止と-merge) の順序を保証する接続で要求する。その接続を使えなければ中止する。false の場合は上の tracker のコマンドを使う。拒否されたら下の「記録と取り消し」に従う。

merge のコマンドが permission や classifier に止められたら、別の書き方や経路で merge せず、止めた理由を添えて人に返す。

## ready にするときの判定

CL を ready にする直前に、「対象と控え」の fetch の後 (SHA は控えない)、push し、説明文の件で付ける label を付けた後に取り直した CL の file で `--purpose ready` を走らせる — label は項目 10 の入力なので、付ける前の file では件が残っても当たらない。これから投稿する保存したレビュー出力は、投稿する順に `--pending-output` で渡す。判定は merge を止めも進めもしない — CL は判定によらず ready にする。判定の行は、判定と人の決定 (判定の後に CL 自身の commit が増えたか・merge されずに閉じたか) を tracker から比べる標本になる。

- **判定の行の読み方**: 判定の行は `merge 判定:` で始まる行。改名の前に投稿された行 (`merge の前の確かめの判定:` で始まり、値が `通す` か `問い直す`) も判定の行として読み、`通す` を `pass`、`問い直す` を `人へ返す` と読む。本書が判定の行を読む箇所と置き換える箇所のすべてに当てる
- **判定の行**: 出力の `line` が null なら (宣言が無いか `入れない`)、判定の行も label の付け外しもせずに終える。null でなければ `line` を逐語で書き足す。script が exit 0 で終わらず、stderr の 1 行目が `宣言を読めない:` で始まれば、宣言の値が分からないので判定の行も label の付け外しもせず、実行したコマンドと stderr を呼び出し元への報告に載せて終える。それ以外で exit 0 で終わらなければ、判定の行を `merge 判定: 人へ返す — レビュー出力が無いか読めない` にし、実行したコマンドと stderr を次の行に書き足す
- **書き足す先**: 最後の巡の出力の末尾に、空行を挟んで 1 行で書き足す (「レビュー後に修正 (未レビュー)」の記録があればその後)。最後の巡を投稿する前ならその file に足してから投稿する。投稿済みなら、最後の巡のコメントの本文を引いて file に置き、判定の行を書き足して新しいコメントとして投稿し直す。最後の巡に判定の行が既にあれば、その行を置き換える。ready のまま足した巡には判定の行を書かない。CL の判定は、判定の行を持つ最後の出力で読む
- **label**: ready にした後、判定が `人へ返す` なら「人の判断を待つ CL の label」の label を付ける
- **ready の後に足す変更**: 判定の行を持つ CL で、CL を書く agent どうしの依頼か CL 計画を渡した側の指示で変更するときは先に draft に戻す。GitHub は `gh pr ready <番号> --undo`、GitLab は `glab mr update <番号> --draft` を使う。ready に戻すときに「人の判断を待つ CL の label」の「再判定の前」を当て、この節の判定をし直す。人が CL の上で頼んだ修正と、呼び出し元が中継した人の依頼には、着手前に「auto-merge の依頼を取り下げる」を当てる。修正は draft に戻さずに足し、判定し直さない。target の取り込みと conflict の解消は CL 自身の変更に数えない。
- **auto-merge**: 判定が成功し、`mode` が `入れる` で `pass` のときだけ依頼の対象にする。レビュー出力の投稿・ready 化・label の処理を済ませて「auto-merge を依頼する」へ進む。CL 計画を渡された側は依頼せず、計画を渡した呼び出し元へ返す

## 人の判断を待つ CL の label

人の判断を待つ CL を CL 置き場の一覧で見分ける印で、項目 10 の入力でもある。CL の repo の `docs/agents/triage-labels.md` で `ready-for-human` の役に当たる綴りを使い、宣言が無ければ `ready-for-human` を使う。

- 付ける: 説明文に人の選択が要る件を書いた CL (書いた手順が付ける) と、ready にするときの判定が `人へ返す` の CL と、「人へ返す」で人に返した CL
- 外す: 「auto-merge の依頼を取り下げる」で label を保つ間は除く。「人へ返す」で返して人が merge すると答えた CL から外す。人が CL の上で `## 人が判断すること` の件の全部に答え、判定の行を持つ最後の出力の判定で当たった項目が「人が判断する件が残る」だけの CL からも外す。宣言が無いか `入れない` で判定の行が無い CL は、件の全部に答えたら外す。後の 2 つは、人の答えを受けて件を `### 人が答えた件` に移した手順が外し、判定はし直さない。ほかの項目にも当たっていた CL からは、件の全部に答えても外さない — その CL はほかの項目で人の merge の決定を待っている。
- **再判定の前**: 取り下げの確認中か、ほかに人の判断が残るか、付けた理由が分からない label は外さない。次の場合だけ外して CL の file を取り直す
  - 「ready の後に足す変更」で、前の ready 判定だけが付けた label (最後の判定が `人へ返す` で、人に返したコメントが無い)
  - 「auto-merge を依頼する」の手順 2 に挙げた理由だけで付けた label。解消を待たずに外す。理由が残っていれば手順 2 で付け直す
  - 取り下げだけで付けた label。停止を確認し、取り下げの理由が解消したときに外す
- コマンド: GitHub は `gh pr edit <番号> -R <CL の repo> --add-label <label>` / `--remove-label <label>`、GitLab は `glab mr update <番号> -R <CL の repo> --label <label>` / `--unlabel <label>`
- この label は CL の属性で、issue の状態に数えない。CL の閉じる issue の label は付け替えない
- 付け外しが失敗したら (repo に label が無いなど)、label を作らずに、失敗したコマンドと error を呼び出し元への報告に載せ、判定の行と ready はそのまま進める

## auto-merge を依頼する

対話でも無人でも、ready にした側が行う。CL 計画があるときは親だけが行う。積んだ後続の CL は、親が target の既定 branch への付け替えと必要なレビューの通し直しを終えるまで待つ。

1. 「対象と控え」の fetch を行い、投稿済みの全コメントを含む CL の file を取り直す。GitHub では [JSON 取得](../../issue-tracker-operations/references/json-fetch.md) の「個別 CL の照会」の `cl-metadata.json` で `state` を読む。対象は既定 branch 宛てで open かつ ready の CL。判定の行は書き換えない。
   - 最後の判定の行が `人へ返す` なら何も足さずに終える。「conflict した CL」の対象なら同節に従う。
   - 「人の判断を待つ CL の label」の「再判定の前」を当て、最新の file で `--purpose ready` を走らせる。`mode` が `入れる` 以外なら終える。
   - 最後の判定の行と再判定がともに `pass` のときだけ次へ進む。行が無いか読めない場合も含め、それ以外は理由を添えて人へ返す。
2. `declaration.executor` が空なら、欄が無い場合も含め「auto-merge の実行先が未指定」として人へ返す。「auto-merge の実行先が停止中」「auto-merge の実行先に権限が無い」と分かった場合もその理由で人へ返す。
3. 対象 CL のコメントに `/auto-merge <CL 番号> <head の完全な SHA>` の 1 行だけを投稿する。番号は十進数、SHA は手順 1 の CL のものを使う。同じ番号と SHA の依頼は、終了・取り下げ・人への返却のいずれもない間だけ重ねない。再依頼は新しいコメントの id で区別する。依頼した CL と SHA を報告して終える。投稿は merge の完了に数えない。未受理のまま残った CL も、対象 repo の[監視](auto-merge-evidence.md#監視と復旧)が期限を過ぎたら人へ返す。

取得・判定・投稿に失敗したときや、依頼を実行環境の審査が止めたときは、別の書き方や経路で試さず「人へ返す」。この節で人へ返すときは、CL 番号、取得できた head の完全な SHA、投稿の成否、理由、人に残る判断や操作を CL にコメントする。手順 2 の同じ理由で既に返していれば、コメントは重ねない。どちらの場合も人の判断を待つ label を付け、呼び出し元に同じ内容を報告する。依頼文は引用しない。コメントできなければ報告にその理由も残す。

## auto-merge の依頼を取り下げる

依頼が無いか、終了と保留中の merge 要求が無いことを確認済みなら何もしない。残る依頼ごとに CL に「人の判断を待つ CL の label」を付け、依頼コメントの id と取り下げる理由をコメントする。確認を再開するときは同じコメントを重ねない。

label を付けた後に CL を取り直し、open と label を確かめる。実行先の履歴にその依頼の実行が無いと確認できれば停止済みと扱う。実行があれば、終了か取り下げの受理と、保留中の merge 要求が無いことも確かめる。

停止を確認できない間は、履歴を読めない場合も含め、label を保つ。なお実行されうる依頼と確認できない理由を人に報告する。worktree での修正・検査・commit は進め、push と代行の merge だけを待たせる。

**push の直前**には、停止を確認済みでも対象 CL を取り直す。依頼があればこの節の手順で停止を確かめ直す。未確認なら push せず、作業ツリーの path と未送信の commit を呼び出し元に返す。

## conflict した CL

この節は宣言が `入れる` で ready の CL に限る。人から merge を頼まれていない既定 branch 宛ての CL が conflict したら、依頼の前後や解消した時期を問わず「人へ返す」で返す。実行先自身は「人へ返す」だけで中止し、自分の終了を待たない。実行先以外が依頼済みの CL を扱うときは「auto-merge の依頼を取り下げる」を当てる。同じ理由で既に返していれば重ねない。解消後も人が merge を決めるまで依頼しない。

## auto-merge に進む

ここから「記録と取り消し」までは auto-merge の実行先の手順。既定 branch の定義を使う。依頼の重複で同じ CL の有効な記録や merge を重ねない。

1. 「対象と控え」の fetch と CL の再取得を行う。コメント先の CL 番号と現在の head が依頼の番号と SHA に一致し、依頼が終了・取り下げ・返却済みでないことを確かめる。取り込み後のやり直しで現在の head と比べるのは、実行先自身が更新した控え。宣言が自分を指定し、merge 権限があることも確かめる。不一致・欠落・権限不足や判定の `stop` は理由を添えて「人へ返す」。
   - 手順 1・4・6 の判定ごとに、CL の作者、依頼者、投稿の印を持つ全コメントの投稿者の書き込み権限を対象 repo で引き直す。最後の巡の後に「レビュー後に修正 (未レビュー)」の記録を投稿した者も含める。
   - GitHub は `gh api repos/<owner>/<repo>/collaborators/<login>/permission` で引く。GitLab は `glab api projects/<project id>/members/all/<user id>` を使う。1 人ずつ今回の標準出力を別々の file に保存する。取得に失敗したら中止し、失敗したコマンドと理由を添えて人へ返す。記録の投稿後は「記録と取り消し」に従う。
   - `--purpose auto-merge --recorded-head <控えた SHA>` で判定する。`--request <依頼コメントの id> <依頼時の SHA>` と人数分の `--permission <file>` を付ける。取り込み後も `--request` は変えない。判定の行と権限の照合は script が行う。ほかの tracker でも全員の書き込み権限と最後の判定の行の `pass` を確かめる。
2. `hits` に「検査し直しが通らない」のほかの項目があれば「人へ返す」で返す
3. [証拠と運用の契約](auto-merge-evidence.md) と、fetch し直した既定 branch の宣言から引く操作手順を読む。必要な手順を引けなければ、中止して「人へ返す」で返す。取り込みに失敗したら exit code を渡さずに 4 へ進む
   - 取り込み: remote を fetch し直す。`git merge-base --is-ancestor <remote>/<既定 branch> <今の head>` が偽なら、既定 branch を CL の branch に取り込む。`git merge --no-commit <remote>/<既定 branch>` と `git commit --no-edit` を使う。commit と push の検査を通して push し、控えを push した head へ更新する。conflict したら解消も push もせず、衝突した path を添えて「conflict した CL」に従い、中止する。解消は CL の修正担当に戻す。担当がいなければ人に引き継ぐ。
   - 実行前に既定 branch の先頭が手順 1 から動いたら、手順 1 に戻る。検査の定義はその先頭の未変更の checkout から読む。`git worktree add --detach <path> <控えた SHA>` で検査対象の checkout を別に作る
   - merge する側が既定 branch の checkout を cwd にして、宣言のコマンドを新しいプロセスで実行する。CL 作成時の検査結果は流用しない。`declaration.recheck_command` の `<root>` に検査対象の絶対 path、`<head>` に控えた SHA を渡す
   - 標準出力だけを今回の証拠の file に保存し、exit code を控える。コマンドを実行できなければ、監視の記録も確認できないので、下の「記録と取り消し」の停止と知らせを行い、人へ返す
4. 全コメント込みで CL の file を取り直し、remote を fetch し直す。手順 1 の判定に、検査を実行したときだけ `--recheck-exit <exit code> --evidence <証拠の file>` を足して走らせる。以後、中止とやり直しは下の「記録と取り消し」に従う
   - 既定 branch の先頭が検査時から動いていれば手順 1 に戻る。それ以外で `record` が無ければ中止する
   - `record` の全文を CL のコメント 1 件として投稿する。CL を取り直し、投稿前に無かった本文の一致するコメントを探す。投稿の応答と照合し、今回のコメントの id を[契約の形式](auto-merge-evidence.md#記録と取り消し)で控える。投稿の成否が不明なときも同じ照会を行い、中止する。この場合も今回の記録を特定できたら取り消す。特定できなければ再投稿せず、未確認の記録を人へ報告して中止する
5. remote を fetch し直す。既定 branch の先頭が検査時から動いていれば、記録を取り消して手順 1 に戻る。CL の file を全コメント込みで取り直す。欠けがあれば中止する。契約の「停止と merge」に従い、監視と停止の記録を読み直して今回の状態の file に保存する。読み直しに失敗したら状態の file を渡さない
6. 判定の直前に remote をもう一度 fetch する。手順 5 の CL で手順 4 の判定に `--record-id <控えた id>` と、読み直せた場合の `--state <状態の file>` を足して走らせる。既定 branch の先頭が検査時から動いていれば、記録を取り消して手順 1 に戻る。`merge` が true のときだけ、直ちに「merge する」へ進む。ほかは中止する

## 記録と取り消し

記録と取り消しの書き方は[契約の「記録と取り消し」](auto-merge-evidence.md#記録と取り消し)に従う。

- 停止と知らせを求められたときと、手順 4・6 の `stop_and_notify` が true のときは、やり直しに優先して中止する。宣言から引いた手順で対象範囲の停止を共有の記録に残し、対応先に知らせる。停止を書けなくても知らせる。出せなければ、契約の「停止と merge」で決めた未送信分の保存先に残す
- merge の要求の成否が不明なら、再送も取り消しもせず tracker に結果を照会する。再照会は 1 回までとし、なお不明なら記録を残して人へ返す。拒否が確定したら、head が動いたことによる拒否だけ手順 1 に戻る。ほかの拒否は中止する
- 投稿後に中止またはやり直しが決まったら、今回の記録だけを取り消す。判定や取得の失敗も含む。別の未取り消しの記録があれば、やり直さずに人へ返す。ほかの実行が merge を要求中でも監視が照合できるよう、その記録は残す。放置された記録の取り消しは契約の「監視と復旧」に従う
- 保留や停止の解除を挟んだ要求も手順 1 からやり直す。投稿済みなら取り消しの成功を確かめてから戻る。手順 1 に戻るのは CL ごとに今回の実行で 1 回まで。取り消しを確認できないか、再び戻る条件に当たったら中止する
- 中止時は項目 9 の `evidence` も根拠に添え、「人へ返す」で返す。停止・通知・保存・取り消しの失敗も報告する。検査用の checkout は結果によらず `git worktree remove <path>` で片付ける

当たった CL を「人へ返す」で返す先は、merge を頼んだ人がいないので CL とし、当たった項目と根拠を CL へのコメントで残し、呼び出し元への報告にも載せる。label は「人へ返す」のとおり付ける。コメントを投稿できなければ、根拠は呼び出し元への報告にだけ載せる。conflict で人へ返すときは、根拠を conflict した path にする。
