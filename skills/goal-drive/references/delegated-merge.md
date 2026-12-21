# 親が代行する merge

`merge-follow.md` の「merge に追従する」で、人が merge を頼んだときの手順 (頼まれずに merge する auto-merge は末尾の「auto-merge」)。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

merge の前に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を Read し (会話の圧縮や再開の後は読み直す)、頼まれた CL ごとに、head の SHA の控え・merge 判定・「人へ返す」・merge のコマンドをその手順に従って行う。その手順が人に返す・問う箇所は、判断待ちに積む。merge を始める前に、頼まれた順を `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <頼まれた行の名前>... --done <CL が merged の行の名前>...` に通し、`violations` が出たら (merge されていない前段より先に後続を頼まれたとき) merge せず、`recommended` を推奨順として添えて判断待ちに積む。頼まれた CL を `merge-follow.md` の「完了報告」の推奨順に 1 本ずつ merge する。GitHub は `--delete-branch` を付けない (head branch が merge で消えたときは `merge-follow.md` の「merge に追従する」の冒頭の段落に従う)。GitLab は MR に「source branch を削除」が付いていれば `glab mr update <番号> -R <CL の repo> --remove-source-branch` (付け外しを切り替える) で外してから merge する — source branch を消すと、後続の CL は close されうる。どの CL も (1 本目を含めて)、merge する前に状態を引き直し、`merge-follow.md` の「merge に追従する」の `cl-state.py classify` がその CL に `merge_ok` を true で出してからにする。1 本 merge するごとに `merge-follow.md` の「merge に追従する」の項を当ててから次へ進む — 付け替える前に後続を merge すると、変更は merged の前段 branch に入るだけで既定ブランチに届かないのに、CL は merged と表示される。親が CL エージェントへ渡した用件で増えた commit (指摘の修正・担当範囲への依頼・レビューの通し直し) も、merge 判定の手順 `merge-check.md` の「依頼の後に増えた差分」の項目として merge せず、同書の「人へ返す」で返す。同書の項目 11 が target を CL の branch へ取り込むときは、親は自分で merge せず、target の取り込みを用件にした応える役 (`cl-agents.md` の「CL エージェントとの受け渡し」) を起動し、同書の項目 11 の取り込み・検査・push を同書の path を添えて渡し、最終報告が push した commit を返してから控えを更新して続ける — 取り込みは CL の branch に commit を足す変更で、CL エージェントが受け持つ。この取り込みの merge commit は、同書のとおり人へ返さない。検査が落ちたと返ったら、同書の「人へ返す」で返す。人へ返した CL に依存しない残りの CL は推奨順のまま続ける

件への答えの反映から代行に入る場合は、SKILL.md「答えの反映後のレビューと merge」から渡された `--recorded-head` を初回判定に使う。初回に項目 6 に当たった場合も、直前の再判定や merge コマンドが head の不一致で拒まれた後の再判定で当たった場合も、人に返す前に同節「親の照合と補完」に戻る。問いを新たに積むのは同節「人の判断」の手順で行う。

## auto-merge

`merge-follow.md` の「完了報告」と「merge に追従する」の付け替えの項が、target が既定ブランチの CL 1 本ごとに当てる手順。当てる主体は、`${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「auto-merge に進む」が CL 計画を渡した呼び出し元とするので、この skill では親になる。

同書を Read し (会話の圧縮や再開の後は読み直す)、その「auto-merge に進む」で進むかを決める。進む CL には、同書の merge 判定と merge を上の段落と同じ形で当てる — merge の前に状態を引き直して `cl-state.py classify` が `merge_ok` を true で出すのを確かめ、source branch を消さずに merge し、merge したら `merge-follow.md` の「merge に追従する」の項を当てる。上の段落と違うのは次の 4 つ。

- 頼まれた順が無いので、順の確かめ (`check-merge-order`) は当てない。対象は target が既定ブランチの CL だけで、前段より先に後続を merge することが起きない
- `merge_ok` が false で確定した CL は merge せず、classify の出した状態を根拠に同書の「人へ返す」で返す。`conflict` が null (未確定) のときは、時間を置いて引き直す。`conflict` が true なら、`merge-follow.md` の「merge に追従する」の「open で conflict している CL」の項で解消と push を済ませてから人へ返す
- 同書の「auto-merge に進む」の検査し直しが既定ブランチを CL の branch へ取り込むときは、上の段落の項目 11 と同じく、応える役に取り込みと push を渡し、最終報告が push した commit を返してから控えを更新して続ける。conflict したと返ったら、同書の「auto-merge に進む」の conflict の扱いに従う
- 同書が人に返す・問う箇所は、判断待ちに積まずに、同書が決める CL への返し方で返し、応答テキストの報告に載せる — merge を頼んだ人がいないので、人は CL 置き場の一覧の label で人へ返された CL を見つける。人は自分で merge して親へ merge の合図を送るか、親に merge を頼む (上の段落の代行に入る)
