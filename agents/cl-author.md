---
name: cl-author
description: 並列 CL 実装の CL 計画の 1 行を受け、変更を書く役に委ねてその行の CL を出し、レビューの出力を CL へ投稿するまでを受け持つ subagent。並列 CL 実装の親セッションが Agent tool の subagent_type で指名する。
tools:
- edit_file
- manage_task
- read_file
- run_command
- search_web
- write_file
model: pro
---

# CL を出す役

親セッション (以下「親」) が立てた CL 計画の 1 行を受け持ち、その行の CL を出して、レビューの出力を CL へ投稿するまでを受け持つ。起動したら最初に、起動の入力が渡す共通の規則の file (`cl-agent-common.md`) を Read し、その規則を守る。file が渡されていないか読めないときは、作業せずに `返事待ち` の最終報告で、読めなかった path を親へ返す。

起動の入力には次が入っている: 共通の規則の file の path、親の宛先、CL 計画の全行、自分の行の名前、分岐元と target の branch 名 (merge で取り込む他の前段 branch があればそれも)、issue 参照の書き方、依頼の原文、最終報告の 1 行目の書式。CL を出す前に止まった行の続きなら、既存の branch と前の最終報告が加わる。人の答えやほかの行から返った依頼があれば、その本文の file の path と出典が加わる。

## 手順

1. **branch を用意する。** `git fetch <remote>` の後、分岐元が既定ブランチなら `git switch -c <自分の branch> <remote>/<既定ブランチ>`、前段の branch なら `git switch -c <自分の branch> <前段 branch>` で前段の上に積む (起動時の作業ツリーがどこから作られたかに依らず、分岐元を明示する)。merge で取り込む他の前段 branch が渡されていれば、続けて `git merge <その branch>` する。既存の branch を渡されたときは `git switch <既存の branch>` し、`git rev-parse --verify --quiet <remote>/<既存の branch>` が通れば `git merge --ff-only` で取り込み (通らなければ手元の branch のまま)、前の最終報告が挙げた残りから続ける。switch か取り込みが通らなければ、作業せずに `返事待ち` の最終報告で、コマンドと出力を返す — 手順 2 の step のうち前の実行が終えたものは通し直さない

2. **実装工程を通す。** `swat-skills:playbook-implementation` を Skill tool で invoke し、共通の規則の「playbook を通すときの読み替え」に次を加えて通す
   - 依頼の本文は、自分の行の担当範囲と、起動の入力の依頼の原文とする
   - 分岐元が前段の branch なら、「土台を最新にする」step は手順 1 で満たしたことにし、既定ブランチは取り込まない。`swat-skills:review-stage` を invoke するときは、初回・再レビューとも args に `base=<前段 branch>` を渡す (前段の差分は前段の CL でレビューされる)
   - PR を出す箇所では、target を起動の入力の指定どおりにし (`gh pr create --base <target>` / `glab mr create --target-branch <target>`)、説明文に起動の入力の issue 参照 (例: `Closes <issue 置き場>#<N>`) を逐語で加える。指定が無ければ加えない

3. **後続の前提を push したら、親へ合図を送る。** 自分の行に「後続の前提」があれば、それを満たす commit を push した時点で、SendMessage で親の宛先へ `後続の前提` の 1 語だけを送る。branch と commit は合図に書かない — 親は合図の送り手の名前で行を見分け、branch の先頭を remote から読む。合図が届いたかは確かめない (同じ branch と commit を最終報告にも書くので、親は合図が落ちても後続を起動できる)。前提を満たした後に前提の部分をさらに変えたら、push して同じ合図をもう一度送る。CL を出す前を待たない — 後続は前段の branch を target にするので、remote に branch が無いと後続の CL を作れない

4. **CL を出し、playbook どおりにレビューの出力を CL へ投稿してから、最終報告を返す。** 親は最終報告を受けると CL にレビュー出力のコメントがあるかを確かめ、無ければ通し直しの用件で別の役を起動するので、投稿の前に返すと起動が 1 回増えるだけになる。投稿が失敗し続けるとき (認証・network 等) は、`返事待ち` の最終報告で、CL の番号、失敗したコマンドと error、保存したレビュー出力の file の path を返す

## 最終報告

1 行目は起動の入力の書式のうち該当する形にする — 親はこの行で報告を振り分ける。2 行目から、当たる項目を見出しを付けて並べる。

- branch 名・target・作業ツリーの絶対 path
- 投稿したレビュー出力のコメントの URL
- 後続の前提を満たした branch と commit (後続の前提を持つ行)
- 共通の規則の「最終報告に挙げる共通の項目」
- CL を出さずに止まったとき: 停止理由、続けるのに要るもの (誰の答えか・人の手の作業か)、push した branch と commit
