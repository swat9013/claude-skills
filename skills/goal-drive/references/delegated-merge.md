# 親が代行する merge

`merge-follow.md` の「merge に追従する」で、人が merge を頼んだときの手順 (親が auto-merge を依頼する手順は下の「auto-merge」)。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

merge の前に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を Read し (会話の圧縮や再開の後は読み直す)、頼まれた CL ごとに、head の SHA の控え・merge 判定・「人へ返す」・merge のコマンドをその手順に従って行う。その手順が人に返す・問う箇所は、判断待ちに積む。merge を始める前に、頼まれた順を `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <頼まれた行の名前>... --done <CL が merged の行の名前>...` に通し、`violations` が出たら (merge されていない前段より先に後続を頼まれたとき) merge せず、`recommended` を推奨順として添えて判断待ちに積む。頼まれた CL を `merge-follow.md` の「完了報告」の推奨順に 1 本ずつ merge する。GitHub は `--delete-branch` を付けない (head branch が merge で消えたときは `merge-follow.md` の「merge に追従する」の冒頭の段落に従う)。GitLab は MR に「source branch を削除」が付いていれば `glab mr update <番号> -R <CL の repo> --remove-source-branch` (付け外しを切り替える) で外してから merge する — source branch を消すと、後続の CL は close されうる。どの CL も (1 本目を含めて)、merge する前に状態を引き直し、`merge-follow.md` の「merge に追従する」の `cl-state.py classify` がその CL に `merge_ok` を true で出してからにする。1 本 merge するごとに `merge-follow.md` の「merge に追従する」の項を当ててから次へ進む — 付け替える前に後続を merge すると、変更は merged の前段 branch に入るだけで既定ブランチに届かないのに、CL は merged と表示される。親が CL エージェントへ渡した用件で増えた commit (指摘の修正・担当範囲への依頼・レビューの通し直し) も、merge 判定の手順 `merge-check.md` の「依頼の後に増えた差分」の項目として merge せず、同書の「人へ返す」で返す。同書の項目 11 は、下の「target の取り込み」で当てる。人へ返した CL に依存しない残りの CL は推奨順のまま続ける

件への答えの反映から代行に入る場合は、`cl-items.md`「答えの反映後のレビューと merge」から渡された `--recorded-head` を初回判定に使う。全件回答だけで代行し、問いの控えがある場合に限り、直前にも最初の問いの SHA で `merge-check.md` の「件への答えで代行するとき」を当てる。項目 7・8 で人へ返す CL は target を取り込む前に止める。別に明示の依頼を受けたら、初回も直前もその依頼の控えと `--explicit-request` を使う。どの時点の判定で項目 6 に当たった場合も、人に返す前に同節「親の照合と補完」に戻る。問いを新たに積むのは同節「人の判断」の手順で行う。

## auto-merge

`merge-follow.md` の「完了報告」と付け替え後の確認を終えたときに、親が既定ブランチ宛ての CL ごとに行う。積んだ後続は既定ブランチへ付け替えてから扱う。レビューの通し直しが要れば `cl-agents.md` の「最終報告」で確認するまで待つ。人から merge を頼まれた CL は上の代行だけを通す。

`${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を Read する。圧縮や再開の後は読み直す。親も CL エージェントも auto-merge を実行しない。頼まれた順が無いので `check-merge-order` は使わない。

- `follow-up-issue.md` の「個別の許可」に従い、失効で判断待ちの行は保留する。ほかの行は状態を引き直し、計画の `merge_in` に未 merge の前段があれば、その merge を確認するまで保留する
- `cl-state.py classify` の `conflict` が null なら時間を置いて 1 回引き直す。なお未確定ならその状態を根拠に人へ返す。true なら `merge-follow.md` の「open で conflict している CL」に従う
- `conflict` が false で target が既定ブランチなら、`merge-check.md` の「auto-merge を依頼する」を当てる。既定ブランチに遅れて `merge_ok` が false でも同じ
- 同節の手順 3 で新たに依頼を投稿する直前に限り、上の代行と同じく source branch を残す設定にする。状態を引き直し、head や依頼の条件が変われば投稿せず最初から判定する
- 依頼した後は tracker で merged を確認したときに `merge-follow.md` の「merge に追従する」を当てる
- 人へ返すときは、その場で `merge-check.md` の「人へ返す」に従ってコメントと label を残し、応答テキストにも理由を載せる。merge の承認は [cl-items.md](cl-items.md) の「merge するかの問いを積むとき」でまとめて問う。人が自分で merge したら合図を受け、親に頼んだら上の代行に進む

## target の取り込み

人に頼まれた merge の代行で、`merge-check.md` の項目 11 を当てる手順。項目 6 の後、`merge_ok` の確かめの前に行う。conflict している CL と、最新の target を含むことを tracker が求める repo で遅れている CL は、取り込むまで `merge_ok` が true にならない。頼まれた CL のうちこの節まで進むもの (項目 1〜6 で人へ返さない CL) の conflict は、`merge-follow.md` の「open で conflict している CL」の項を当てず、この節で解消する。`merge_ok` が true でも、遅れていないとは限らないので省かない。merge のコマンドの直前に target が進んでいて項目 11 へ戻ったときも、ここから通し直す。親は `take-in-target.py` を走らせる直前に、対象 CL に `merge-check.md` の「push の直前」を当てる。依頼の有無が分からないときや、依頼があって停止を確認できないときは、script を走らせず代行を保留する。CL の repo の main checkout を cwd にして次を走らせる。commit と push の検査を待つので、Bash の timeout は 600000 ms にする。

```bash
${CLAUDE_SKILL_DIR}/scripts/take-in-target.py --remote <remote> --branch <CL の branch> --target <CL の今の target> --head <控えた SHA>
```

script は隔離した作業ツリーで、取り込み・対象 repo の検査・CL の branch への push までを行う (出力の鍵は `--help` が正本)。`result` で次を決める。

- `taken_in`・`not_needed`: 控えを `head` へ更新し、状態を引き直して `merge_ok` の確かめへ進む。push が失敗を返しても、remote の head が push した commit と同じなら `taken_in` になり、push の失敗に数えない
- `head_moved`: `merge-check.md` の項目 6 へ戻る。`head` が null なら CL の branch が消えているので、merge せず同書の「人へ返す」で返す
- `conflict`: target の取り込みを用件にした応える役 (`cl-agents.md` の「CL エージェントとの受け渡し」) を起動し、`merge-check.md` の path と `conflicts` を添えて、項目 11 の取り込み・検査・push を渡す。commit と push の検査それぞれの所要 (秒) を最終報告に書くことも用件に入れる。最終報告は `cl-agents.md` の最終報告の項で扱う。そのうえで、push した commit が返ったら、`merge-check.md` の項目 6 を、同書の merge の直前の手順 (fetch と CL の file の取り直し) で当てる。控えには取り込みを渡す前のものを使う。当たらないときだけ控えを更新して続ける。当たるときと、検査か操作が失敗したと返ったときは、同書の「人へ返す」で返す
- `failed` か、JSON を出さずに終わったとき (exit 2 は引数の誤りなので、直して走らせ直す): 項目 11 に当たったとして、`merge-check.md` の「人へ返す」で返す。根拠は、`reason`・`command`・`exit`・`output_tail` のうち出力にあるものすべてにする。検査が落ちたなら、作業ツリーに ignore 済みの file が無いことが原因でありうることも添える

`kept_worktree` があれば、その path を人に伝える。

CL を merge したら、取り込みの `started_at`・`result`・`seconds` と、merge のコマンドが終わった時刻を応答テキストに書く (transcript に残り、後で時間を比べられる)。
