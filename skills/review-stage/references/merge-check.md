# merge の前の確かめ

人が明示に頼んだ merge を代わりに実行する前と、auto-merge として merge する前に、CL ごとに当てる確かめの手順。CL の repo の `docs/agents/issue-tracker.md` の「auto-merge」の節を、以下 auto-merge の宣言と呼ぶ。auto-merge は、auto-merge の宣言が `auto-merge を入れるか` を `入れる` にしている repo で、システムが出した CL を人の依頼なしに merge することを指す。当たった CL は merge せず、理由を添えて人に問い直す。人の依頼で代行する merge では、確かめは merge を止める側にだけ働き、merge するかを決めるのは人のままにする。auto-merge では、どの項目にも当たらないことが、人に問わずに merge する条件になる。CL を ready にするときも、項目の一部を当てて判定を記録する (当てる項目は「ready にするときの判定」が決める)。

依頼の後に増えた差分と、レビューを通っていない差分は、人の merge の決定に含まれない。target の取り込みと conflict の解消は CL 自身の変更に数えない — merge の決定を実行するのに要る作業で、CL が何を変えるかを変えない。

## 対象と控え

- 対象は、依頼が CL を名指せばその CL、全部を頼めば、merge を代行する側が追っている CL のうち依頼の時点で open なものの全部。条件で CL を選ばない。1 本だけ名指した依頼にも当てる — 名指しは差分を読んだ証拠にならない
- auto-merge として merge するときは、対象は、システムが出した CL のうち merge する側が merge しようとするもの。下の「依頼の時点」は確かめを始める時点と読む
- 依頼の時点で、CL ごとに head の SHA を控える (`gh pr view <番号> -R <CL の repo> --json headRefOid` / `glab mr view <番号> -R <CL の repo>` の SHA)
- 確かめる前に、CL の repo の remote を fetch する。下の項目は、CL の今の target の remote branch (`<remote>/<target>`) と CL の head を git で比べる

## 確かめる項目

CL のコメントのうち、レビュー出力の投稿の印を持つものを、投稿の古い順に並べてレビュー出力として読む。印の見分け方は [../SKILL.md](../SKILL.md) の「観点が走った巡の印」の段落 (`観点が走った巡の印` の grep で引く) とその前後の template で当てる — 印は出力の書式と一緒に変わるので、記憶でなく正本で当てる。段落が見つからなければ、記憶の書式で判定せず、grep のコマンドと結果を添えて人に問う。

最後に投稿されたレビュー出力を **最後の巡** と呼ぶ。最後の巡から投稿を遡り、`reviewed:` の左側が `<remote>/<target>` に含まれる (`git merge-base --is-ancestor <左側> <remote>/<target>` が真) 最も新しい出力を **全差分の巡** と呼ぶ。再レビューの巡と依頼分だけを読んだ巡は、左側が CL 自身の commit なので全差分の巡にならない。全差分の巡から最後の巡までの出力を **確かめる巡** と呼ぶ。

次のどれかに当たる CL は merge しない。

1. **ready でない**: CL が draft のまま
2. **レビュー出力が無いか読めない**: 投稿の印を持つコメントが無い。または最後の巡の `reviewed: <左側>..<右側>` 行から 2 つの SHA を読めない
3. **Consider がある**: 確かめる巡のどれかの、どれかの節の `### Consider` に「該当なし」以外の行がある。人の依頼で代行する merge では、人の答えが付いた行を数えない。依頼分だけを読んだ巡は前の巡の Consider を引き継がないので、最後の巡だけでなく確かめる巡を全部読む
   - 人の答えが付いた行は、CL の説明文の `### 人が答えた件` に、その行の逐語・人の答えの逐語・答えの出典 (人が答えを書いた記録と、その中の答えの場所) が載り、merge する側が出典の記録から同じ答えを引ける行に限る。出典を読めないか、引いた答えが説明文の答えと逐語で違えば、答えは付いていない — 説明文は CL を書いた agent が書くので、答えが人の言葉かは記録で確かめる
   - auto-merge と「ready にするときの判定」では、答えの付いた行も数える — 答えは Consider に答えただけで、CL を merge すると人が決めたことを示さない
4. **レビューした範囲の外の commit**: 全差分の巡の `reviewed:` の右側から今の head までの CL 自身の commit (`git rev-list <全差分の巡の右側>..<今の head> ^<remote>/<target>`) のうち、次のどれでもないものがある
   - 確かめる巡のどれかの `reviewed:` の範囲 (`git rev-list <左側>..<右側>`) に入る commit
   - 「レビュー後に修正 (未レビュー)」の記録 (最後の巡の出力に書き足したものと、その後に足したコメント) が挙げた commit のうち、変更が docs 段階に収まるもの。記録はレビューの後に指摘を直した修正を書く場所なので、挙げた commit を指摘の修正として扱う。commit は SHA (短縮形を含む) で挙げたものか、範囲の中でその件名を持つ commit が 1 本だけの件名で挙げたもの。docs 段階に収まるかは、その commit の file と hunk (`git show <commit>`) を [runner.md](runner.md) の「段階」の表の docs の行に当てて決める。docs 段階に収まらない commit は、記録に挙がっていても当たる — 再レビューは 1 巡までなので、docs 段階でない差分の修正は、どのレビューも通らないまま merge へ進む
   - target を取り込む merge commit — 親を 2 つ以上持ち、片方の親が `<remote>/<target>` に含まれる (`git merge-base --is-ancestor <親> <remote>/<target>` が真)。親の形で判定し、conflict の解消の中身は読まない
5. **target との分岐点がずれている**: 全差分の巡が無いか、全差分の巡の `reviewed:` の左側が、CL の今の target との分岐点 (`git merge-base <remote>/<target> <全差分の巡の reviewed: の右側>`) と違う。target を付け替えると前段の commit が CL 自身の変更として差分に入り、その commit はどのレビューも通っていない
6. **依頼の後に増えた差分**: merge の直前に head の SHA を引き直し、控えた SHA から増えた CL 自身の commit (`git rev-list <控えた SHA>..<今の head> ^<remote>/<target>`) に、項目 4 の target を取り込む merge commit でないものがある。誰の依頼で増えた commit か (CL の作者・merge を代行する側の依頼による修正) は問わない。target を取り込む merge commit だけが増えたときは、問わずに控えを今の head へ更新する

項目 4 と 5 は、レビューした範囲の外に指摘の修正でない CL 自身の変更がある CL の 2 つの形にあたる。

### auto-merge で足す項目

auto-merge として merge するときだけ、上の項目に続けて次も当てる。人の依頼で代行する merge には、auto-merge の宣言があっても当てない — merge するかを依頼した人が決めている。

宣言 (auto-merge の宣言と `docs/agents/domain.md`) は、CL の tree でなく既定 branch の版 (`<remote>/<既定 branch>` の file) から読む — CL が書き換えても判定は変わらない。auto-merge の宣言の、path を挙げる箇条の値は、子の箇条に 1 つずつ並ぶ repo root 相対の path とする。末尾が `/` の path は、その下の path 全部に当たる。

項目 7 と 8 は、CL 自身の変更の path (`git diff --name-only --no-renames <remote>/<target>...<今の head>`) で当てる。`--no-renames` を外すと、改名の検出で改名元の path が一覧から消え、保護 path から file を移す変更が当たらなくなる。

7. **保護 path に触れる**: 変更が次の path のどれかに触れる。auto-merge の宣言は path を足すだけで、ほかの path を外さない
   - どの階層の `CLAUDE.md`・`.claude/` の下・`docs/agents/` の下
   - CL の repo の `docs/agents/domain.md` の「設計 doc の置き場」「規約の置き場」と、用語集・決定記録の宣言が名指す path
   - auto-merge の宣言の `保護 path に足す path` に挙がる path
8. **repo の外へ出る変更を含む**: 変更が、auto-merge の宣言の `repo の外へ出る変更の path` に挙がる path に触れる。auto-merge の宣言が無いか値が空なら当たらない
9. **検査し直しが通らない**: merge の直前 (項目 6 で head を引き直した後) に、merge する側が CL の head の tree を検査し直し、落ちる。検査し直すのは CL を書いた agent とは別の実行で、その agent が通した検査の結果では代えない — CL を書いた agent が走らせた検査は、CL が検査の定義を緩めていても通る
   - auto-merge の宣言の `検査し直すコマンド` の箇条が無いか、値が空か、値が `<root>` を含まなければ、検査し直さずに当たったとする。検査し直す手段が無いまま merge すると、この項目が黙って外れる。`<root>` を含まないコマンドは、CL の head の tree でなく cwd の既定 branch を検査するので、通っても CL について何も示さない
   - remote を fetch し直す。CL の head が既定 branch の先頭を含まなければ (`git merge-base --is-ancestor <remote>/<既定 branch> <今の head>` が偽)、既定 branch を CL の branch へ merge して push する。控えを push した head へ更新してから検査し直す — 含めば、merge した結果の tree が検査した tree と同じになる。この merge commit は、項目 4 と 6 で target を取り込む merge commit と同じに扱う
   - fetch し直した `<remote>/<既定 branch>` の checkout (未 commit の変更が無いもの) を cwd にする。控えた SHA の checkout は、それと別の場所に作る (`git worktree add --detach <path> <控えた SHA>`)。auto-merge の宣言のコマンドの `<root>` をその checkout の絶対 path に、`<head>` を控えた SHA に置き換えて実行し、exit code が 0 でなければ当たる。exit code を読んだら、結果によらず `git worktree remove <path>` で checkout を消す
   - 検査し直すまでの操作 (fetch・既定 branch の merge・push・checkout の作成) のどれかが失敗したら、検査し直さずに当たったとする — 検査し直せないまま merge すると、この項目が黙って外れる
10. **人が判断する件が残る**: CL の説明文の `## 人が判断すること` の節に、節の中の `### 人が答えた件` の外の件が 1 件以上ある。件が残るかは説明文の節を読んで決め、CL が変更した path からは決めない — 人が判断する件は変更の意味で決まり、path には現れない。節が無い CL は当たらない (節の書き漏らしは CL のレビューが見る)。人がまだ読んでいない判断を、merge で読んだ扱いにしない

## 問い直す

当たった CL は merge せず、CL ごとに、当たった項目と根拠を添えて人に返し、「人の判断を待つ CL の label」の label を付ける。根拠は項目ごとに、CL の状態 (draft)・投稿の印のあるコメントが無いこと・Consider の行・範囲の外の commit の SHA と件名・全差分の巡の左側と分岐点の SHA・増えた commit の SHA と件名・当たった path・実行したコマンドと exit code と出力の末尾 (検査し直さずに当たったなら、auto-merge の宣言のコマンドの箇条の値)・残った件の番号。当たった CL の branch を target にしている CL は、答えが届くまで merge しない。依存しない残りの CL は確かめを続ける。

人が merge すると答えたら、その CL の確かめは解ける。その時点の head の SHA を控え直し、同じ根拠で問い直さず、その label を外す。答えの後にさらに commit が増えたら、項目 6 を当て直す。

## merge する

確かめを通った CL と人が答えた CL を、控えた SHA を指定して merge する — GitHub は `gh pr merge <番号> -R <CL の repo> --match-head-commit <控えた SHA>`、GitLab は `glab mr merge <番号> -R <CL の repo> --sha <控えた SHA>`。head が控えから動いていれば tracker が merge を拒むので、確かめた後に増えた commit が merge に紛れない。拒まれたら項目 6 へ戻る。ほかの tracker では、その tracker の CLI が head を固定できればそれで固定し、固定できなければ merge の直前に引き直した head が控えと同じことを確かめてから merge する。

auto-merge として merge するときは、merge のコマンドの直前に remote を fetch し直す。`<remote>/<既定 branch>` が控えた SHA に含まれなければ、merge せず項目 9 へ戻る — 検査し直した後に既定 branch が進むと、既定 branch に入る tree が検査した tree と違う。続けて、項目 9 で実行したコマンドと exit code と検査した SHA を CL へコメントで残す。残さないと、検査し直しを通って merge したかを、merge の後に tracker から読めない。コメントの投稿が失敗したら merge せず、人に問い直す。

merge のコマンドが permission や classifier に止められたら、別の書き方や経路で merge せず、止めた理由を添えて人に返す。

## ready にするときの判定

CL を ready にする直前に、上の確かめる項目を当てて判定を出し、レビュー出力に 1 行で残す。判定は merge を止めも進めもしない — CL は判定によらず ready にする。判定の行は、後で判定と人の決定 (判定の後に CL 自身の commit が増えたか・merge されずに閉じたか) を tracker から比べる標本になる。repo が merge をどう決めるかによらず当てる。

- **当てる項目**: 確かめる項目の 2〜5 と、「auto-merge で足す項目」の 7 (保護 path に触れる)・8 (repo の外へ出る変更を含む)・10 (人が判断する件が残る)。7・8・10 は auto-merge の宣言の有無によらず当て、7 と 8 は同節の auto-merge の宣言の読み方で当てる。10 は ready にする時点の説明文で当てる。1 (ready でない) は ready にする前なので当てず、6 (依頼の後に増えた差分) は控えが無いので当てない。9 (検査し直しが通らない) は含めない — 検査し直しは merge する時点の既定 branch の定義で当てるもので、ready にする時点では当てられない。当てる前に「対象と控え」の fetch を行い、SHA は控えない
- **読むレビュー出力**: 投稿の印を持つ投稿済みのコメントに、これから投稿する保存したレビュー出力を投稿する順に続けたもの。最後の巡はその末尾の出力。今の head は push した CL の head
- **判定の行**: 当たる項目が無ければ `merge の前の確かめの判定: 通す`、あれば `merge の前の確かめの判定: 問い直す — <当たった項目の名前>` (複数なら `・` で区切る)。項目の名前は上の太字の名前を逐語で書く — 判定の行を数える側が、行の頭と項目の名前で集計する
- **書き足す先**: 最後の巡の出力の末尾に、空行を挟んで 1 行で書き足す (「レビュー後に修正 (未レビュー)」の記録があればその後)。最後の巡を投稿する前ならその file に足してから投稿する。投稿済みなら (draft で値を待ってから ready にするときなど)、最後の巡のコメントの本文を引いて file に置き、判定の行を書き足して新しいコメントとして投稿し直す。最後の巡に判定の行が既にあれば、その行を置き換える。ready のまま足した巡には判定の行を書かない — ready のまま増えた commit は、判定の後の人の決定として数える側に入る (draft に戻して足した変更は、下の「ready の後に足す変更」で判定し直す)。CL の判定は、判定の行を持つ最後の出力で読む
- **label**: ready にした後、判定が `問い直す` なら「人の判断を待つ CL の label」の label を付け、`通す` なら外す
- **ready の後に足す変更**: ready にした CL に人の依頼でない変更 (複数の CL を並べて出すときの、CL を書く agent どうしの依頼か、CL 計画を渡した呼び出し元の指示による変更) を足す手順は、足す前に CL を draft に戻し (GitHub は `gh pr ready <番号> --undo`、GitLab は `glab mr update <番号> --draft`)、ready に戻すときにこの節の判定をし直す — ready のまま足すと、判定が足した変更を見ないまま残り、人の依頼でない変更が人の決定として数えられる。人が直させた変更 (人が CL の上で頼んだものと、呼び出し元が人の依頼を中継したもの) は draft に戻さずに足し、判定し直さない — その変更は判定の後の人の決定として数える側に入る。target の取り込みと conflict の解消は CL 自身の変更に数えないので当たらない
- **auto-merge**: label を付け外ししたら、「auto-merge に進む」を当てる

## 人の判断を待つ CL の label

人の判断を待つ CL を CL 置き場の一覧で見分ける印。CL の repo の `docs/agents/triage-labels.md` で `ready-for-human` の役に当たる綴りを使い、宣言が無ければ `ready-for-human` を使う。

- 付ける: ready にするときの判定が `問い直す` の CL と、「問い直す」で人に返した CL
- 外す: ready にし直したときの判定が `通す` になった CL と、人が答えて確かめが解けた CL と、人が CL の上で `## 人が判断すること` の件の全部に答えた CL。最後のものは、人の答えを受けて件を `### 人が答えた件` に移した手順が外し、判定はし直さない (人の答えは判定の後の人の決定として数える側に入る)。付いていなければ何もしない
- コマンド: GitHub は `gh pr edit <番号> -R <CL の repo> --add-label <label>` / `--remove-label <label>`、GitLab は `glab mr update <番号> -R <CL の repo> --label <label>` / `--unlabel <label>`
- この label は CL の属性で、issue の状態に数えない。CL の閉じる issue の label は付け替えない — issue の状態を CL の label で動かすと、issue の状態で動く処理 (triage・実装の着手) が CL の label に当たる
- 付け外しが失敗したら (repo に label が無いなど)、label を作らずに、失敗したコマンドと error を呼び出し元への報告に載せ、判定の行と ready はそのまま進める — label の集合は repo が `triage-labels.md` で決める

## auto-merge に進む

CL を ready にした後と、CL の target が既定 branch へ付け替わった後に、ready にした手順か付け替えた側が当てる。CL 計画 (CL ごとの担当範囲) を渡されて CL を ready にした手順は当てず、計画を渡した呼び出し元が当てる — 呼び出し元は前段の merge の後に後続の target を付け替えるので、merge を呼び出し元の外で起こすと、その付け替えが漏れる。

次のどちらかに当たれば auto-merge に進まずに終え、CL は人が merge を決める。

- 既定 branch の版の auto-merge の宣言 (読み方は「auto-merge で足す項目」) が無いか、`auto-merge を入れるか` が `入れる` でない
- CL の今の target が既定 branch でない — 既定 branch でない target へ merge した変更は既定 branch に届かず、検査し直しは既定 branch の定義でしか当てられない。前段の merge で target が既定 branch に付け替わったら、付け替えた側がこの節を当て直す

進むときは、人の許しを求めずに、その CL を対象にして「対象と控え」から「merge する」までを auto-merge として当てる。起動したのが人の対話の session か無人の呼び出し元かで分けない — 許す単位は宣言で、起動のたびの許しは差分を読んだ証拠にならない。

当たった CL を「問い直す」で返す先は、merge を頼んだ人がいないので CL とし、当たった項目と根拠を CL へのコメントで残し、呼び出し元への報告にも載せる。コメントを投稿できなければ、label の付与を試み、呼び出し元への報告にだけ載せる。項目 9 の既定 branch の取り込みで conflict したら、解消して push してから、当たった項目を「検査し直しが通らない」、根拠を conflict した path として問い直す — auto-merge には人が merge を決める関門が無いので、レビューを通っていない解消を人に問わずに既定 branch へ入れない。
