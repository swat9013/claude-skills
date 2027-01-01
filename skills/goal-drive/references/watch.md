# 見張り・待つ仕掛け・手元の既定 branch を扱う

## turn の始め

取り下げ済みなら [取り下げ](close.md#取り下げ)に従う。

1. 計画があれば [merge に追従する](merge-follow.md#merge-に追従する)で、出した全 CL を merged・closed も含め引き直す。1 件でも引けなければ失敗したコマンドと出力を伝え、この turn の起動の入力と報告には CL の状態を書かない。
   - 全件引けたら同節の各項を当てる。応える役の用件は集めるだけにし、起動は知らせを扱ってからにする。merged・closed の後片付けは `git worktree list` か `git branch --list <branch>` に残る間だけ行う。前提待ちはどちらも消えていても扱う。
   - 停止未確認の open CL は `cl-agents.md` の「計画の修正」で取り下げを再確認する。停止を確かめたら印と起動待ちの停止条件を消す。
2. [CL の見張り](#cl-の見張り)で番号を合わせる。
3. [答えを待たずに閉じる](ask-answer.md#答えを待たずに閉じる)を通す。対話の依頼が開いていれば [終わったかを確かめる](dialog-session.md#終わったかを確かめる)を通す。

起動の入力と報告にはこの turn に引いた状態だけを使い、記録には証拠・足し引きの理由・報告の引き渡し以外で状態を写さない。進捗を問われたら記録の状態と次の一手も会話で示す。記録や transcript が読めなければその旨を伝える。

届いた知らせを全部読み、人の言葉・裁定や停止を要する知らせ・後続の前提を先に扱う。応える役の用件を CL ごとに集めてから [同時に動かす数](cl-agents.md#同時に動かす数)に従い起動する。知らせと件への答えを扱い終えたら [merge するかの問いを積むとき](cl-items.md#merge-するかの問いを積むとき)を通す。

## CL の見張り

進行中・受け入れ待ち・受け入れ済みで open の CL がある間だけ 1 つ動かす。open が無ければ止める。取り下げ時は [取り下げ](close.md#取り下げ)の順で止める。gh・glab 以外では起こさず turn の始めに引く。

```bash
hc run --bg -- ${CLAUDE_SKILL_DIR}/scripts/cl-watch.py --tracker <gh|glab> --repo <CL 置き場> --session-pid $PPID <open の CL の番号>...
```

`--tracker` には turn の始めの引きに使ったのと同じ値を渡す。見張りは、merged か closed の CL を見たら番号と状態を出して終わる。同じ CL を続けて上限の回数 (`cl-watch.py` の `MAX_CONSECUTIVE_FAILURES`) 引けなかったときも終わる。Monitor tool にしない (期限で切れる)。

**番号を合わせる**

- 取得失敗時は動いている見張りを残す。止まっていれば、計画のうち merged・closed と分かった CL を除く番号で起こす。
- 動いている見張りに渡した番号は `hc get <address>` の `argv` で読む。全件取得時に open だった CL の番号と同じなら残す。違えば止めてから、open だった CL の番号で起こす。動いていなければ起こす。
- その turn の最終報告で CL が増えたときは、全報告を扱った後に全件をもう一度だけ引き、見張りを合わせる。

**終わって起きたとき**

- **exit 0**: CL の状態は turn の始めに引き直したものを使う。stderr に引けなかった理由があれば、人に伝える
- **exit 1** (同じ CL を続けて上限の回数引けなかった): 引けなかったことと stderr の理由を人に伝え、作業を続ける
  - gh か glab の認証か接続の失敗なら、理由を添えて復旧を人に頼む。[依頼を書く](human-work.md#依頼を書く)に従い、同じ理由の未回答の依頼は重ねない。
  - goal が受け入れ済みの間は、依頼に代えて、同じ内容をこのセッションの発話で人に伝える

## 仕掛けの動かし方

`hc run --bg -- <コマンド>` で、このセッションの terminal の子の terminal に起こす。Bash の `run_in_background` は待機中も作業中と出るので使わない。

- **止まり方**: `$PPID` は Bash tool の中ではこのセッションの claude の process の pid。`--session-pid` に渡した見張りは、その process が無くなったら自ら終わる
- **address**: `hc run --bg` が出す JSON の `address` は、英字も含む文字列全体 (`t5b` など) を記録に書く。記入先は、CL の見張りは「CL の見張り」、対話を待つ仕掛けは「待っている相手」。
- **知らせ**: 仕掛けが終わると、hc が exit の知らせをこのセッションに打ち込み、turn を起こす。`--no-notify` と `--rm` は付けない。自分で `hc kill` した仕掛けの知らせには応じない
- **出力**: tool の結果に返らないので `hc read <address>` で読む (終わった後も読める)
- **状態**: 動いているかと exit code は `hc get <address>` の `state` (`live` か `finished`) と `exit_code` で読む
- **止める**: `hc kill <address>` を呼ぶ

## 手元の既定 branch を進める

対話と振り返りの起動前、merged の CL が増えたときに行う。後者で goal が進行中なら、更新に失敗しても `observe.md` の merge 時の観測を行う。

1. 対象 repo で `git fetch <remote>` を呼ぶ。`<remote>` は CL 置き場を指す remote。`<既定 branch>` は `git symbolic-ref --short refs/remotes/<remote>/HEAD` の出力から `<remote>/` を除いた名前 (この ref が無ければ、`git remote set-head <remote> --auto` で作ってから引き直す)
2. `git worktree list` で既定 branch を checkout している作業ツリーを引く。あれば `git -C <その作業ツリー> merge --ff-only <remote>/<既定 branch>` で、無ければ `git fetch <remote> <既定 branch>:<既定 branch>` で進める。
3. 次のどれかなら、失敗したコマンドか食い違った値を人に伝え、そのまま作業を続ける。
   - どれかのコマンドが失敗した
   - `git rev-parse <既定 branch>` と `git rev-parse <remote>/<既定 branch>` が違う commit を指す
   - 対話用のセッションの `--cwd` に渡す checkout が既定 branch の上にない
4. 進めた先に、この skill の script (`${CLAUDE_SKILL_DIR}/scripts/`) を変える CL の merge が入っていたら、使う script の形を `--help` で読み直してから続ける。
