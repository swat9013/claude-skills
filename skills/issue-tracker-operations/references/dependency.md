# 依存先の記録

issue に、その issue を塞ぐ issue (依存先) を記録する手順。どの issue を依存先にするか・止めたときの宛先は呼び出し元の手順が決め、本書は記録の仕方だけを持つ。コマンドは対象 repo の `docs/agents/issue-tracker.md` の CLI 規約に従い、規約が無ければ GitHub (`gh`) の綴りの例を tracker の綴りへ読み替える。`<issue 置き場>` は `placement.md` で決める。

tracker の依存の関連で記録した依存先は、閉じると tracker の側で解ける (open の依存先でなくなる)。本文の `Blocked by:` 行は依存先が閉じても残るが、行の issue がすべて閉じていれば塞がれていないと読む。どちらでも、前提が閉じたときに記録を消す担い手は要らない。

tracker が依存の関連を持つかは、対象 repo の CLI 規約に従う。規約に依存の関連の扱いが無ければ、GitHub は関連を持ち、ほかの tracker は持たないとして読む。依存先が issue 置き場の外にあるときは、`placement.md` の「置き場をまたぐ参照の書き方」で指す。

## 記録済みかの確かめ

記録する前に、依存先ごとに記録済みかを確かめ、記録済みの依存先は記録し直さない — 同じ手順をかけ直しても、tracker に何も書き足さないため。

- **gh**: 本 skill の dir の下の `scripts/issue-fetch.py command --with-blocked-by` が出すコマンドで取得し (呼び出し元がこの指定で取った取得結果があればそれを使う)、`read` の出力の `blocked_by` (node ごとの `url` と `state`) で読む。url が依存先の issue を指す node があれば記録済み。取得が落ちる古い gh (`fetch-result-keys.md`) では `--with-blocked-by` を付けずに取り直し、依存先は `gh api repos/<owner>/<repo>/issues/<N>/dependencies/blocked_by` の出力 (依存先の issue の一覧) で読む
- **依存の関連を持たない tracker**: 本文の先頭の `Blocked by: #<N>, #<N>` 行に依存先の番号があれば記録済み

## 記録の仕方

- **tracker の依存の関連で記録する。** GitHub の issue dependencies なら `gh issue edit <N> -R <issue 置き場> --add-blocked-by <依存先>` で記録する (複数なら `,` で区切る)。この flag を持たない古い gh では、依存先ごとに `gh api --method POST repos/<owner>/<repo>/issues/<N>/dependencies/blocked_by -F issue_id=<依存先の database id>` で記録する。database id は `gh api repos/<依存先の owner>/<依存先の repo>/issues/<依存先>` の `.id` で、`#` の番号でも `node_id` でもない
- **関連を持たない tracker では本文で記録する。** 本文の先頭に `Blocked by: #<N>` 行を置き、行が既にあれば未記録の依存先の番号を同じ行に足す (行を 2 本にしない)。本文の書き換えなので、`body-rewrite.md` の基準の保存・open CL の確かめ・書き戻しを、旧本文の記録まで含めて通す。issue を作る本文に初めから `Blocked by:` 行を入れるなら、書き換えにならない

## 消し方

依存先の記録を取り消すとき (人が前提待ちの裁定を覆して戻すときなど) は、記録した手段で消す。

- **tracker の依存の関連**: `gh issue edit <N> -R <issue 置き場> --remove-blocked-by <依存先>`。この flag を持たない古い gh では `gh api --method DELETE repos/<owner>/<repo>/issues/<N>/dependencies/blocked_by/<依存先の database id>`
- **本文の `Blocked by:` 行**: 消す依存先の番号を行から除き、番号が残らなければ行ごと消す。`body-rewrite.md` を通して書き換える

## 失敗したとき

記録か消去が失敗したら、issue と依存先の番号、記録 (消去) できた分とできなかった分を、呼び出し元の手順が決めた宛先へ渡す。本文の書き換えで止めたときの扱いは `body-rewrite.md` の「停止の扱い」に従う。
