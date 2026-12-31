# 完了報告と merge への追従

`cl-agents.md` で CL 計画の全行が CL 到達か見送りになった後の完了報告と、CL の merge への追従の手順。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

親は `delegated-merge.md` の「auto-merge」に従って auto-merge の実行先に依頼する。人が merge を頼んだときは、親が「完了報告」の推奨順で代行する。いずれも merged を確認してから後始末に進む。merge で自動的に閉じない issue の close は人が決める。

## 完了報告

CL の repo が GitHub なら [JSON 取得](../../issue-tracker-operations/references/json-fetch.md) の「CL の取得」に従って自動削除設定を引く。取得に成功したら `${CLAUDE_SKILL_DIR}/scripts/cl-state.py auto-delete <dir>/auto-delete.json` で読む。失敗時は標準エラーと終了コードを控えて `確かめられなかった` とする — `確かめられなかった` は有効として扱う (無効と扱うと、実際は有効な repo で人に守れない指示を出す)。GitLab は設定を引かない (project の設定は MR ごとの既定を変えるだけで、MR ごとに外せる)。引いた結果 (有効 / 無効 / 確かめられなかった) を応答テキストに書く。会話の圧縮や再開の後に要るときは、同じ手順で引き直す。全行が揃ったら、CL に到達した行に `delegated-merge.md` の「auto-merge」を当てる。先に依頼すると、未作成の後続 CL の target が merged の前段 branch のまま残る。次を人に報告し、SKILL.md の手順「証拠をそろえる」へ進む。

- CL に到達した行を `CL <名前> → <参照> <URL>` の形で列挙し、stack 構造 (どの CL がどの branch を target にしているか) を添える。依頼中の CL、merged を確認した CL、人へ返した CL (理由付き) は分けて挙げる。ready 時の判定を含め、人へ返った CL の承認は、親が [cl-items.md](cl-items.md) の「merge するかの問いを積むとき」を Read してまとめて問う
- merge の推奨順: `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <CL に到達した行の名前>... --done <CL が merged の行の名前>...` が出す `recommended` (ここでは `violations` と exit 1 は見ない)
- 見送った行とその理由。報告の 2 行目以降があれば、そのまま添える
- 人に残る作業: 人が merge を決める CL を自分で merge したら、親へ「<CL> を merge した」と一言伝える。親に merge を頼んでもよい (親が推奨順で代行する)。merge を伴わない branch 削除はしない。merge で source branch を消すかは、上で引いた自動削除の設定で分ける:
  - 自動削除が無効な GitHub の repo と GitLab: CL は source branch を消さずに merge する (`gh pr merge` に `--delete-branch` を付けない・GitLab は MR の「source branch を削除」を外す)。branch は「merge に追従する」で親が後続の target を付け替えてから消す — 付け替えより先に消すと、後続の CL は close されうる
  - 自動削除が有効な GitHub の repo: merge の時点で GitHub が source branch を消すので、消さずに merge するよう求めない (後続の扱いは「merge に追従する」)

## merge に追従する

人から merge の合図が届くたびと、代行か実行先の merge を確認するたびに通す。SKILL.md の「turn を始めるたびに」の 1 でこの節の項が当たる CL を見たときも通す。同書の「CL の取得」に従って repo ごとに CL の状態を引く。1 件でも失敗したら区分けは全件を取得できるまで保留する。依存する CL が欠けると、branch を片付けてよいかを判定できない。全件成功したら `<dir>/cl-<番号>.json` を `${CLAUDE_SKILL_DIR}/scripts/cl-state.py classify <計画の記録> <file>...` で区分に分ける (区分の鍵と判定は `--help` が正本)。CL の tracker が gh でも glab でもないときは、cl-state.py を使わず、tracker の取得の出力を読み、`cl-state.py --help` の `classify` の項が挙げる鍵をすべて、同じ判定で CL ごとに決める。下の各項は、その項の鍵が true か値を持つ CL に当てる。`conflict` が null (未確定) の CL は、時間を置いて引き直し、確定するまで conflict の項にも merge の判断にも進めない。merge で source branch が消えたとき (GitHub の自動削除が有効な repo、GitLab で「source branch を削除」が付いたまま merge された MR) は、後続の付け替えを tracker の自動の付け替えに任せる — 自動の付け替えが届くのは、GitHub では同じ repo の open の PR、GitLab では merge と同時に消した source branch を target にしていた open の MR の 4 本までに限る。`auto_retargeted_to` が出た CL は、計画の記録のその行の `target` をその値へ直し、付け替えの後の確かめと auto-merge の依頼を当てる (直し方と確かめ方と理由は下の「merged の CL を target にしている open の CL」の項と同じ)。付け替わらなかった CL には `retarget_to` か `recover` が出るので、その項で扱う。merged の CL が増えたのを見たら、SKILL.md の「手元の既定 branch を進める」を行う。その CL を `merge_in` に持ち依頼を保留した後続に、`delegated-merge.md` の「auto-merge」を当て直す。

- **親が代行する merge** (人が merge を頼んだとき): merge の前に `delegated-merge.md` を Read し (会話の圧縮の後は読み直す)、その手順で頼まれた CL を 1 本ずつ merge する
- **open で conflict している CL** (`conflict`。人に merge を頼まれた CL のうち `delegated-merge.md` の「target の取り込み」まで進むものは除き、同節で解消する。進むかは同書の merge 判定で決まるので、頼まれた CL には決まるまでこの項を当てない): [merge-check.md の「conflict した CL」](../../review-stage/references/merge-check.md#conflict-した-cl) を当てる。用件の種類を `conflict の解消` にした応える役を `cl-agents.md` の「CL エージェントとの受け渡し」の形で起動する
- **merged の CL を target にしていて closed になった CL** (`recover`。付け替えより先に branch が消えた: 人が消したか、merge で消えて自動の付け替えが効かなかった): 下の片付けより先に当てる。`${CLAUDE_SKILL_DIR}/references/recover-closed-cl.md` を Read し (会話の圧縮の後は読み直す)、その手順で merged の CL の source branch を push し直して closed の CL を reopen し、次の項の付け替えに回す。失敗して判断待ちに積んだら、答えが届くまで、その CL と source branch に下の項を当てず、完了にも数えない
- **merged の CL を target にしている open の CL** (`retarget_to`): 親が `retarget_to` の branch へ付け替える (`gh pr edit <番号> -R <CL の repo> --base <付け替え先>` / `glab mr update <番号> -R <CL の repo> --target-branch <付け替え先>`)。CL エージェントは起動しない — 付け替えは 1 コマンドで済み、起動すると待ちと費用だけが増える。付け替えたら、計画の記録のその行の `target` を付け替え先へ直し (`base_branch` は起動時の値のまま残し、付け替えた後の target は依存先から導き直さない)、状態を引き直して、conflict していれば「open で conflict している CL」の項に回す。続けて `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` の「target との分岐点がずれている」の項目を、同書の fetch と script の走らせ方を含めてその CL に当て、当たれば (前段が squash で merge されたときなど、付け替えで差分が増えた)、CL を draft に戻し (`gh pr ready <番号> -R <CL の repo> --undo` / `glab mr update <番号> -R <CL の repo> --draft`)、レビューの通し直しを、保存したレビュー出力を使わずに全差分で走らせ直す用件にした応える役を起動する。script が exit 0 で終わらなければ、当たったとも当たらないともせず、実行したコマンドと stderr を添えて判断待ちに積む。その CL は、`cl-agents.md` の「最終報告」の項で付け替えの後のレビュー出力を確かめるまで CL 到達に数えず、merge の判断へ進めない。当たらず、conflict も無ければ、付け替え先を確認する。既定ブランチなら、`delegated-merge.md` の「auto-merge」をその CL に当てる。計画の修正で起動の入力に置く行は直した target を持つ — 古い target を置くと、応える役が merged の前段 branch へ付け替え直す
- **merged か closed の CL の後片付け** (remote の source branch・worktree・ローカルの branch): CL ごとに `${CLAUDE_SKILL_DIR}/scripts/cleanup-merged-cl.sh [--keep-remote-branch] <CL の branch> <記録の「CL の作業」か `git worktree list` にある worktree の絶対 path>` を、worktree の外の cwd (通常は main checkout) から呼ぶ。実行する規則 (消す順・`-d` が拒んだ branch の確かめ方・出力・exit code) は `--help` が正本で、ここには写さない。`--keep-remote-branch` なしで呼ぶのは `cleanable` が true の CL だけにする — script は既定で remote の source branch を消し、付け替えより先に消すと後続の CL は close されうる。merge の完了は script が remote で確かめ、既定ブランチに含まれない branch があれば何も消さずに exit 1 で返す。`open_dependents` か `recover_dependents` が残っていて付け替え前なら `--keep-remote-branch` を付けて呼び、付け替えてから状態を引き直し、`cleanable` が true になったら `--keep-remote-branch` なしでもう一度呼ぶ。merge されずに closed になった CL にも `--keep-remote-branch` を付ける。exit 1 で「残した」と報告された branch は、別のコマンドで消さずに残し、理由とともに人に伝える。exit 3 (worktree に未 commit の変更がある) は何も消えていないので、変更の内容を添えて扱いを判断待ちに積む
- **既定ブランチへ merged になった CL を前提に、triage で停止した follow-up issue** (記録の「前提待ち」): `cl-agents.md` の follow-up issue の項と同じく triage にかけ直す

goal の受け入れ後も、open な CL の件と merge の承認は追従に含める。問いを出す時点は SKILL.md の「turn を始めるたびに」に従う。

全 CL が merged か closed になり、triage の subagent が残っていなければ終える。
