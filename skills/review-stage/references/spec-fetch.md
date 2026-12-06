# Spec 源の issue の置き場を決め、本文を取得する

issue 置き場は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md` を Read して ref ごとに決める — 置き場を決めずに番号だけで引くと、CLI が clone の remote から repo を推すので、置き場が別 repo のとき同じ番号の別 issue を読む。commit message と PR 本文の ref は、同 file の「置き場をまたぐ参照の書き方」の読み方で読む (commit message はレビュー対象 repo に、PR 本文はその PR が載った置き場に載った文面)。`issue=` の ref はどの置き場にも載らないので、置き場付きならその置き場、素の `#N` なら同 file の解決順で決めた issue 置き場の番号として読む。

本文は ref ごとに下の順で取得する。取得結果も、Spec の入力として渡す file も、[runner.md](runner.md)「範囲」の collect が返した `dir` に置く。渡す file には issue の body だけを置き (title・label・コメントを混ぜない)、`prepare-inputs.py prompts` の `--issue-file <ref>=<file>` で渡す — `prompts` は tracker を読まないので、渡した file だけが Spec の入力になる。

1. tracker は、レビュー対象 repo の `docs/agents/issue-tracker.md` の CLI 規約で決める。規約が無ければ issue 置き場の host で決め (GitHub なら gh、GitLab なら glab)、置き場が host を持たない (`owner/repo` の形) ときはレビュー対象 repo の remote の host で決める — すべての remote の host が同じ種類 (どれも `github` を含めば gh、どれも `gitlab` を含めば glab) を示すときだけ決める。remote の種類が食い違うか remote が無い ref は、CLI を推して撃たずに `--issue-missing '<ref>=tracker を決められない'` で渡す — 一方の remote から推すと、fork のように remote が別の tracker を指す repo で、別の tracker の同じ番号の issue を読む
2. gh / glab なら、次の順で取得する。script は `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/issue-fetch.py`
   1. `issue-fetch.py command --tracker <gh|glab> --repo <置き場> <番号>` が出したコマンドを撃ち、出力をそのまま `dir` の file に保存する
   2. 保存した file を `issue-fetch.py read <file> --number <番号>` で読み、`kind` で渡し方を分ける
      - `issue`: `issue-fetch.py body <file> --number <番号> --out <dir の file>` で本文を切り出し、`--issue-file` で渡す
      - `pull_request`: `--issue-excluded '<ref>=pull request を指す番号'` で渡す — pull request の説明文は issue の body ではなく、受け入れ条件として差分に当てると的外れの指摘になる
      - null: `--issue-missing '<ref>=番号が issue か pull request かを判別できない'` で渡す
   3. `read` / `body` が exit 2 (`取り直す:`) で終わったら、`command` のコマンドで 1 回だけ取り直す。取り直しても exit 2 のときと、`body` が exit 1 で終わったときは、`--issue-missing '<ref>=<stderr の 1 行目>'` で渡す。stderr が空なら `exit <終了コード>` を理由にする — 空の理由は `prompts` が拒んで止まる
3. gh / glab でない tracker は、CLI 規約にある issue を読むコマンドで取得する。応答が pull request を示せば `--issue-excluded '<ref>=pull request を指す番号'`、merge request を示せば `--issue-excluded '<ref>=merge request を指す番号'` で渡す
4. 取得できなかった ref は `--issue-missing '<ref>=<理由>'` で渡す (注記は script が返す)
