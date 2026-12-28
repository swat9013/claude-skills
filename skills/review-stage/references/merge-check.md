# merge 判定

ready 化の前提として、必須の独立レビューがそろったかを確認する。投稿の印だけでは独立性を判定できない。不足があれば、理由と残作業を報告し、レビュー済み扱いと ready 化を保留する。

人が明示に頼んだ merge を代わりに実行する前と、CL を ready にするときと、auto-merge として merge する前に、CL ごとに当てる merge 判定の手順。CL の repo の `docs/agents/issue-tracker.md` の「auto-merge」の節を、以下 auto-merge の宣言と呼ぶ。auto-merge は、auto-merge の宣言の `auto-merge を入れるか` が `入れる` の repo で、システムが出した CL を人の依頼なしに merge することを指す。

項目に当たるかと、merge するか人へ返すかは、本書の 1 つ上の dir (review-stage の skill ディレクトリ) の `scripts/merge-check.py` が決める — 本書を Read した path の `references/merge-check.md` を `scripts/merge-check.py` に置き換えた path で起動する。ただし、人の依頼で代行する merge では、項目 3 の人の答えの照合 (出典の記録から人の答えを引き、説明文の答えと逐語で照らす) と項目 11 は script が決めず、merge する側が当てる。この 2 つの定義は「人の依頼で代行する merge」の節が持つ。本書が持つのは、script を走らせる手順と、この 2 つの定義と、script の出力に従って merge する側が行う実行 (fetch・検査し直し・取り込み・head の SHA を指定した merge・記録) だけ。この 2 つのほかの項目は、merge する側が git と tracker の呼び出しを組み立てて判定しない — 組み立てると、記録の書式の差で同じ種類の commit の判定が割れる。この 2 つのほかの定義は script の `--help` が持つ。auto-merge では項目 11 を当てず、「auto-merge に進む」の手順 3 が既定 branch の取り込みと検査し直しを行い、その結果を script が項目 9 で決める。ready にするときの判定は merge しないので、項目 11 を当てない。

人の依頼で代行する merge では、merge 判定は merge を止める側にだけ働き、merge するかを決めるのは人のままにする。依頼の後に増えた差分と、レビューを通っていない差分は、人の merge の決定に含まれない。ただし、人がその CL の merge を言葉で頼んだ依頼では、「レビュー後に修正 (未レビュー)」の記録に挙がった指摘の修正を、人の merge の決定に含める。記録は CL の上に投稿されていて、依頼の後に増えた commit は項目 6 が別に当てる。数え方は、`--help` の項目 4 の定義が持つ。target の取り込みと conflict の解消は CL 自身の変更に数えない — merge の決定を実行するのに要る作業で、CL が何を変えるかを変えない。

## 対象と控え

- 対象は、依頼が CL を名指せばその CL、全部を頼めば、merge を代行する側が追っている CL のうち依頼の時点で open なものの全部。条件で CL を選ばない。1 本だけ名指した依頼にも当てる — 名指しは差分を読んだ証拠にならない
- auto-merge として merge するときは、対象は、システムが出した CL のうち merge する側が merge しようとするもの。下の「依頼の時点」は merge 判定を始める時点と読む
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

人が merge すると答えたら、問いに対象の head の SHA が記録されていればその SHA を控えに使う。問いに SHA が無ければ答えの時点の head を控える。同じ根拠でもう一度人へ返さず、その label を外す。控えを使って項目 6 を当て直す。

## merge する

どの項目にも当たらなかった CL と人が答えた CL を、控えた SHA を指定して merge する — GitHub は `gh pr merge <番号> -R <CL の repo> --match-head-commit <控えた SHA>`、GitLab は `glab mr merge <番号> -R <CL の repo> --sha <控えた SHA>`。head が控えから動いていれば tracker が merge を拒むので、確かめた後に増えた commit が merge に紛れない。人の依頼で代行する merge が拒まれたら項目 6 へ戻る。ほかの tracker では、その tracker の CLI が head を固定できればそれで固定し、固定できなければ merge の直前に引き直した head が控えと同じことを確かめてから merge する。

人の依頼で代行する merge では、merge のコマンドの直前に remote を fetch し直す。`<remote>/<target>` が控えた SHA に含まれなければ、merge せず項目 11 へ戻る — 取り込んだ後に target が進むと、target に入る木が検査した木と違う。

auto-merge では「auto-merge に進む」の最終判定から続けて、検査した SHA を指定して要求する。証拠の `ordered` が true なら [停止と merge](auto-merge-evidence.md#停止と-merge) の順序を保証する接続で要求する。その接続を使えなければ中止する。false の場合は上の tracker のコマンドを使う。拒否されたら下の「記録と取り消し」に従う。

merge のコマンドが permission や classifier に止められたら、別の書き方や経路で merge せず、止めた理由を添えて人に返す。

## ready にするときの判定

CL を ready にする直前に、「対象と控え」の fetch の後 (SHA は控えない)、push し、説明文の件で付ける label を付けた後に取り直した CL の file で `--purpose ready` を走らせる — label は項目 10 の入力なので、付ける前の file では件が残っても当たらない。これから投稿する保存したレビュー出力は、投稿する順に `--pending-output` で渡す。判定は merge を止めも進めもしない — CL は判定によらず ready にする。判定の行は、判定と人の決定 (判定の後に CL 自身の commit が増えたか・merge されずに閉じたか) を tracker から比べる標本になる。

- **判定の行の読み方**: 判定の行は `merge 判定:` で始まる行。改名の前に投稿された行 (`merge の前の確かめの判定:` で始まり、値が `通す` か `問い直す`) も判定の行として読み、`通す` を `pass`、`問い直す` を `人へ返す` と読む。本書が判定の行を読む箇所と置き換える箇所のすべてに当てる
- **判定の行**: 出力の `line` が null なら (宣言が無いか `入れない`)、判定の行も label の付け外しもせずに終える。null でなければ `line` を逐語で書き足す。script が exit 0 で終わらず、stderr の 1 行目が `宣言を読めない:` で始まれば、宣言の値が分からないので判定の行も label の付け外しもせず、実行したコマンドと stderr を呼び出し元への報告に載せて終える。それ以外で exit 0 で終わらなければ、判定の行を `merge 判定: 人へ返す — レビュー出力が無いか読めない` にし、実行したコマンドと stderr を次の行に書き足す
- **書き足す先**: 最後の巡の出力の末尾に、空行を挟んで 1 行で書き足す (「レビュー後に修正 (未レビュー)」の記録があればその後)。最後の巡を投稿する前ならその file に足してから投稿する。投稿済みなら、最後の巡のコメントの本文を引いて file に置き、判定の行を書き足して新しいコメントとして投稿し直す。最後の巡に判定の行が既にあれば、その行を置き換える。ready のまま足した巡には判定の行を書かない。CL の判定は、判定の行を持つ最後の出力で読む
- **label**: ready にした後、判定が `人へ返す` なら「人の判断を待つ CL の label」の label を付ける
- **ready の後に足す変更**: 判定の行を持つ CL を ready にした後に、人の依頼でない変更 (複数の CL を並べて出すときの、CL を書く agent どうしの依頼か、CL 計画を渡した呼び出し元の指示による変更) を足す手順は、足す前に CL を draft に戻し (GitHub は `gh pr ready <番号> --undo`、GitLab は `glab mr update <番号> --draft`)、ready に戻すときにこの節の判定をし直す — ready のまま足すと、判定が足した変更を見ないまま残る。判定し直す前に、前の判定の行が `人へ返す` で付けた label を外し (判定の行が `人へ返す` で、CL に「人へ返す」で返したコメントが無ければ、label は前の判定が付けたもの)、説明文に人の答えの付いていない人の選択が要る件があれば付け直す — label は項目 10 の入力なので、前の判定が付けた label が残ると、原因を直しても `人へ返す` のままになる。「人へ返す」で人に返して付けた label は外さない。人が直させた変更 (人が CL の上で頼んだものと、呼び出し元が人の依頼を中継したもの) は draft に戻さずに足し、判定し直さない。target の取り込みと conflict の解消は CL 自身の変更に数えないので当たらない
- **auto-merge**: 出力の `mode` が `入れる` で判定が `pass` なら、label を付け外ししたら「auto-merge に進む」を当てる (`人へ返す` の CL は auto-merge の条件も満たさない)。script が exit 0 で終わらなかったときは当てない

## 人の判断を待つ CL の label

人の判断を待つ CL を CL 置き場の一覧で見分ける印で、項目 10 の入力でもある。CL の repo の `docs/agents/triage-labels.md` で `ready-for-human` の役に当たる綴りを使い、宣言が無ければ `ready-for-human` を使う。

- 付ける: 説明文に人の選択が要る件を書いた CL (書いた手順が付ける) と、ready にするときの判定が `人へ返す` の CL と、「人へ返す」で人に返した CL
- 外す: 「人へ返す」で返して人が merge すると答えた CL と、人が CL の上で `## 人が判断すること` の件の全部に答え、判定の行を持つ最後の出力の判定で当たった項目が「人が判断する件が残る」だけの CL (宣言が無いか `入れない` で判定の行が無い CL は、件の全部に答えたら外す)。後の 2 つは、人の答えを受けて件を `### 人が答えた件` に移した手順が外し、判定はし直さない。ほかの項目にも当たっていた CL からは、件の全部に答えても外さない — その CL はほかの項目で人の merge の決定を待っている。「ready の後に足す変更」で判定し直すときに外すのは、前の判定が付けた label だけ — label は項目 10 の入力なので、ほかの理由で付いた label は人の答えで外す
- コマンド: GitHub は `gh pr edit <番号> -R <CL の repo> --add-label <label>` / `--remove-label <label>`、GitLab は `glab mr update <番号> -R <CL の repo> --label <label>` / `--unlabel <label>`
- この label は CL の属性で、issue の状態に数えない。CL の閉じる issue の label は付け替えない
- 付け外しが失敗したら (repo に label が無いなど)、label を作らずに、失敗したコマンドと error を呼び出し元への報告に載せ、判定の行と ready はそのまま進める

## auto-merge に進む

CL を ready にした後と、CL の target が既定 branch へ付け替わった後に、ready にした手順か付け替えた側が当てる。CL 計画 (CL ごとの担当範囲) を渡されて CL を ready にした手順は当てず、計画を渡した呼び出し元が当てる — 呼び出し元は前段の merge の後に後続の target を付け替えるので、merge を呼び出し元の外で起こすと、その付け替えが漏れる。

1. head の SHA を控え、`--purpose auto-merge --recorded-head <控えた SHA>` で走らせる。出力の `stop` があれば (宣言が `入れる` でないか、target が既定 branch でないか、ready にするときの判定が `人へ返す`) auto-merge に進まずに終え、CL は人が merge を決める
2. `hits` に「検査し直しが通らない」のほかの項目があれば「人へ返す」で返す
3. [証拠と運用の契約](auto-merge-evidence.md) と、fetch し直した既定 branch の宣言から引く操作手順を読む。必要な手順を引けなければ、中止して「人へ返す」で返す。取り込みに失敗したら exit code を渡さずに 4 へ進む
   - 取り込み: remote を fetch し直し、CL の head が既定 branch の先頭を含まなければ (`git merge-base --is-ancestor <remote>/<既定 branch> <今の head>` が偽)、既定 branch を CL の branch へ取り込んで (取り込み方は項目 11 の 1 つ目の子箇条に従う) push し、控えを push した head へ更新する。conflict したら、解消して push してから、exit code を渡さずに 4 へ進む — auto-merge には人が merge を決める関門が無いので、レビューを通っていない解消を人に問わずに既定 branch へ入れない
   - 実行前に既定 branch の先頭が手順 1 から動いたら、手順 1 に戻る。検査の定義はその先頭の未変更の checkout から読む。`git worktree add --detach <path> <控えた SHA>` で検査対象の checkout を別に作る
   - merge する側が既定 branch の checkout を cwd にして、宣言のコマンドを新しいプロセスで実行する。CL を書いた session が起動する場合も、作成時の検査結果は流用しない。`declaration.recheck_command` の `<root>` に検査対象の絶対 path、`<head>` に控えた SHA を渡す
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

起動したのが人の対話の session か無人の呼び出し元かで分けず、人の許しを求めない — 許す単位は宣言で、起動のたびの許しは差分を読んだ証拠にならない。

当たった CL を「人へ返す」で返す先は、merge を頼んだ人がいないので CL とし、当たった項目と根拠を CL へのコメントで残し、呼び出し元への報告にも載せる。label は「人へ返す」のとおり付ける。コメントを投稿できなければ、根拠は呼び出し元への報告にだけ載せる。conflict で人へ返すときは、根拠を conflict した path にする。
