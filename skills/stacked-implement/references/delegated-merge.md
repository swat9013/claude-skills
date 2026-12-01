# 親が代行する merge

SKILL.md 手順 7 で、ユーザーが merge を頼んだときの手順 (頼まれずに merge する auto-merge は末尾の「auto-merge」)。本書の `${CLAUDE_SKILL_DIR}` は SKILL.md と同じ skill ディレクトリを指す。

merge の前に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を Read し (会話の圧縮や再開の後は読み直す)、頼まれた CL ごとに、head の SHA の控え・確かめ・問い直し・merge のコマンドをその手順に従って行う。その手順が人に返す・問う箇所は、この skill がユーザーに問う箇所として扱う。merge を始める前に、頼まれた順を `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <頼まれた行の名前>... --done <CL が merged の行の名前>...` に通し、`violations` が出たら (merge されていない前段より先に後続を頼まれたとき) merge せず、`recommended` を推奨順として添えてユーザーに問う。頼まれた CL を SKILL.md 手順 6 の推奨順に 1 本ずつ merge する。GitHub は `--delete-branch` を付けない (head branch が merge で消えたときは SKILL.md 手順 7 の冒頭の段落に従う)。GitLab は MR に「source branch を削除」が付いていれば `glab mr update <番号> -R <CL の repo> --remove-source-branch` (付け外しを切り替える) で外してから merge する — source branch を消すと、後続の CL は close されうる。どの CL も (1 本目を含めて)、merge する前に状態を引き直し、SKILL.md 手順 7 の `cl-state.py classify` がその CL に `merge_ok` を true で出してからにする。1 本 merge するごとに SKILL.md 手順 7 の項を当ててから次へ進む — 付け替える前に後続を merge すると、変更は merged の前段 branch に入るだけで既定ブランチに届かないのに、CL は merged と表示される。親が CL エージェントへ頼んで増えた commit (指摘の修正・担当範囲への依頼・CL エージェント定義の手順 2 の通し直し) も、確かめの手順 `merge-check.md` の「依頼の後に増えた差分」の項目として merge せず問い直す。同書の項目 11 が target を CL の branch へ取り込むときは、親は自分で merge せず、その CL エージェントへ SendMessage で、同書の項目 11 の取り込み・検査・push を同書の path を添えて頼み、push した commit が返ってから控えを更新して続ける — branch は CL エージェントの worktree が checkout しており、親が別に push すると両者の push がぶつかる。この取り込みの merge commit は、同書のとおり問い直さない。検査が落ちたと返ったら、同書の「問い直す」で返す。問い直した CL に依存しない残りの CL は推奨順のまま続ける

## auto-merge

SKILL.md の手順 6「完了報告」と手順 7 の付け替えの項が、target が既定ブランチの CL 1 本ごとに当てる手順。当てる主体は、`${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「auto-merge に進む」が CL 計画を渡した呼び出し元とするので、この skill では親になる。

同書を Read し (会話の圧縮や再開の後は読み直す)、その「auto-merge に進む」で進むかを決める。進む CL には、同書の確かめと merge を上の段落と同じ形で当てる — merge の前に状態を引き直して `cl-state.py classify` が `merge_ok` を true で出すのを確かめ、source branch を消さずに merge し、merge したら SKILL.md 手順 7 の項を当てる。上の段落と違うのは次の 4 つ。

- 頼まれた順が無いので、順の確かめ (`check-merge-order`) は当てない。対象は target が既定ブランチの CL だけで、前段より先に後続を merge することが起きない
- `merge_ok` が false で確定した CL は merge せず、classify の出した状態を根拠に同書の「問い直す」で返す。`conflict` が null (未確定) のときは、時間を置いて引き直す。`conflict` が true なら、SKILL.md 手順 7 の「open で conflict している CL」の項で CL エージェントに解消と push をさせてから問い直す
- 同書の項目 9 が既定ブランチを CL の branch へ取り込むときは、親は自分で merge せず、その CL エージェントへ行で取り込みと push を頼み、push した commit が返ってから控えを更新して続ける — branch は CL エージェントの worktree が checkout しており、親が別に push すると両者の push がぶつかる。conflict したと返ったら、同書の「auto-merge に進む」の conflict の扱いに従う
- 同書が人に返す・問う箇所は、ユーザーに問わずに、同書が決める CL への返し方で返し、応答テキストの報告に載せる — merge を頼んだ人がいないので、人は CL 置き場の一覧の label で問い直された CL を見つける。人は自分で merge して親へ merge の合図を送るか、親に merge を頼む (上の段落の代行に入る)
