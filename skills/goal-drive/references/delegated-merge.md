# 親が代行する merge

`merge-follow.md` の「merge に追従する」で、人が merge を頼んだときの手順 (頼まれずに merge する auto-merge は下の「auto-merge」)。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

merge の前に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を Read し (会話の圧縮や再開の後は読み直す)、頼まれた CL ごとに、head の SHA の控え・merge 判定・「人へ返す」・merge のコマンドをその手順に従って行う。その手順が人に返す・問う箇所は、判断待ちに積む。merge を始める前に、頼まれた順を `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <頼まれた行の名前>... --done <CL が merged の行の名前>...` に通し、`violations` が出たら (merge されていない前段より先に後続を頼まれたとき) merge せず、`recommended` を推奨順として添えて判断待ちに積む。頼まれた CL を `merge-follow.md` の「完了報告」の推奨順に 1 本ずつ merge する。GitHub は `--delete-branch` を付けない (head branch が merge で消えたときは `merge-follow.md` の「merge に追従する」の冒頭の段落に従う)。GitLab は MR に「source branch を削除」が付いていれば `glab mr update <番号> -R <CL の repo> --remove-source-branch` (付け外しを切り替える) で外してから merge する — source branch を消すと、後続の CL は close されうる。どの CL も (1 本目を含めて)、merge する前に状態を引き直し、`merge-follow.md` の「merge に追従する」の `cl-state.py classify` がその CL に `merge_ok` を true で出してからにする。1 本 merge するごとに `merge-follow.md` の「merge に追従する」の項を当ててから次へ進む — 付け替える前に後続を merge すると、変更は merged の前段 branch に入るだけで既定ブランチに届かないのに、CL は merged と表示される。親が CL エージェントへ渡した用件で増えた commit (指摘の修正・担当範囲への依頼・レビューの通し直し) も、merge 判定の手順 `merge-check.md` の「依頼の後に増えた差分」の項目として merge せず、同書の「人へ返す」で返す。同書の項目 11 は、下の「target の取り込み」で当てる。人へ返した CL に依存しない残りの CL は推奨順のまま続ける

件への答えの反映から代行に入る場合は、`cl-items.md`「答えの反映後のレビューと merge」から渡された `--recorded-head` を初回判定に使う。どの時点の判定で項目 6 に当たった場合も、人に返す前に同節「親の照合と補完」に戻る。問いを新たに積むのは同節「人の判断」の手順で行う。

## auto-merge

`merge-follow.md` の「完了報告」と「merge に追従する」の付け替えの項が、target が既定ブランチの CL 1 本ごとに当てる手順。当てる主体は、`${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「auto-merge に進む」が CL 計画を渡した呼び出し元とするので、この skill では親になる。

同書を Read し (会話の圧縮や再開の後は読み直す)、「auto-merge に進む」を当てる。手順 4 の記録の投稿前に状態を引き直し、`cl-state.py classify` が `merge_ok` を true で出すのを確かめる。source branch を残す設定も投稿前に済ませる。最終判定から merge の要求までに待ちや照会を挟まない。merge したら `merge-follow.md` の「merge に追従する」を当てる。代行との違いは次のとおり。

- 頼まれた順が無いので、順の確かめ (`check-merge-order`) は当てない。対象は target が既定ブランチの CL だけで、前段より先に後続を merge することが起きない
- `conflict` が null (未確定) なら、時間を置いて 1 回引き直す。なお未確定か `merge_ok` が false で確定したら、classify の状態を根拠に同書の「人へ返す」で返す。`conflict` が true なら、`merge-follow.md` の「open で conflict している CL」の項で解消と push を済ませてから人へ返す
- 投稿後に待ちが生じるか `merge_ok` が false と分かったら、要求前に同書の「記録と取り消し」に従って今回の記録を取り消す。待ちなら手順 1 へ戻る。false で確定したら前の箇条に従い人へ返す
- 同書の「auto-merge に進む」の検査し直しが既定ブランチを CL の branch へ取り込むときは、下の「target の取り込み」の script を使わず、target の取り込みを用件にした応える役 (`cl-agents.md` の「CL エージェントとの受け渡し」) に、同書の path と、取り込み方が項目 11 の 1 つ目の子箇条であることを添えて取り込みと push を渡し、最終報告が push した commit を返してから控えを更新して続ける。conflict したと返ったら、同書の「auto-merge に進む」の conflict の扱いに従う
- 同書が人に返す・問う箇所は、判断待ちに積まずに、同書が決める CL への返し方で返し、応答テキストの報告に載せる — merge を頼んだ人がいないので、人は CL 置き場の一覧の label で人へ返された CL を見つける。人は自分で merge して親へ merge の合図を送るか、親に merge を頼む (上の段落の代行に入る)

## target の取り込み

人に頼まれた merge の代行で、`merge-check.md` の項目 11 を当てる手順。項目 6 の後、`merge_ok` の確かめの前に行う。conflict している CL と、最新の target を含むことを tracker が求める repo で遅れている CL は、取り込むまで `merge_ok` が true にならない。頼まれた CL のうちこの節まで進むもの (項目 1〜6 で人へ返さない CL) の conflict は、`merge-follow.md` の「open で conflict している CL」の項を当てず、この節で解消する。`merge_ok` が true でも、遅れていないとは限らないので省かない。merge のコマンドの直前に target が進んでいて項目 11 へ戻ったときも、ここから通し直す。CL の repo の main checkout を cwd にして次を走らせる。commit と push の検査を待つので、Bash の timeout は 600000 ms にする。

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
