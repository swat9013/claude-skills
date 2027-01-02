# 親が代行する merge

人の依頼は以下で代行する。実行先への依頼は「auto-merge」に従う。

最初に `${CLAUDE_SKILL_DIR}/../review-stage/references/merge-check.md` を読み、圧縮・再開後も読み直す。head の控え、判定、人へ返す手順と merge のコマンドは同書に従う。人へ返す問いは判断待ちに積む。

1. 頼まれた順を次で確かめる。
   - `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py check-merge-order <計画の記録> <頼まれた行の名前>... --done <CL が merged の行の名前>...`
   - `violations` が空でなければ merge せず、`recommended` を推奨順として判断待ちに積む。
2. `merge-follow.md` の「完了報告」の推奨順で 1 本ずつ扱う。最終規約判定を保留した CL と人へ返す CL は、その branch を target にする後続も止める。依存しない残りは続ける。
   - 親が頼んだ指摘修正・担当範囲への依頼・再レビューで増えた commit も「依頼の後に増えた差分」として人へ返す。項目 11 は下の「target の取り込み」で扱う。
   - GitHub では `--delete-branch` は付けない。GitLab で「source branch を削除」が付いている場合だけ `glab mr update <番号> -R <CL の repo> --remove-source-branch` で外す。
   - 毎回状態を引き直し、`cl-state.py classify` を走らせる。`merge_ok` が true で、かつ `merge-check.md` の「最終規約判定」の保留が無いときだけ、merge 直前の再照合へ進む。1 本ごとに `merge-follow.md` の「merge に追従する」を通す。後続の target を付け替えずに merge すると既定 branch に届かない。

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

人に頼まれた merge の代行で、`merge-check.md` の項目 11 を当てる手順。項目 6 の後、`merge_ok` の確かめの前に行う。頼まれた CL のうちこの節まで進むもの (項目 1〜6 で人へ返さない CL) の conflict は、`merge-follow.md` の「open で conflict している CL」の項を当てず、この節で解消する。`merge_ok` が true でも、遅れていないとは限らないので省かない。merge のコマンドの直前に target が進んでいて項目 11 へ戻ったときも、ここから通し直す。親は `take-in-target.py` を走らせる直前に、対象 CL に `merge-check.md` の「push の直前」を当てる。依頼の有無が分からないときや、依頼があって停止を確認できないときは、script を走らせず代行を保留する。CL の repo の main checkout を cwd にして次を走らせる。commit と push の検査を待つので、Bash の timeout は 600000 ms にする。

```bash
${CLAUDE_SKILL_DIR}/scripts/take-in-target.py --remote <remote> --branch <CL の branch> --target <CL の今の target> --head <控えた SHA>
```

script は隔離した作業ツリーで、取り込み・対象 repo の検査・CL の branch への push までを行う (出力の鍵は `--help` が正本)。`result` で次を決める。

- `taken_in`・`not_needed`: 控えを `head` へ更新し、「最終規約判定」を通してから状態を引き直し、`merge_ok` の確かめへ進む。push が失敗を返しても、remote の head が push した commit と同じなら `taken_in` になり、push の失敗に数えない
- `head_moved`: `merge-check.md` の項目 6 へ戻る。`head` が null なら CL の branch が消えているので、merge せず同書の「人へ返す」で返す
- `conflict`: target の取り込みを用件にした応える役 (`cl-agents.md` の「CL エージェントとの受け渡し」) を起動し、`merge-check.md` の path と `conflicts` を添えて、項目 11 の取り込み・検査・push を渡す。commit と push の検査それぞれの所要 (秒) を最終報告に書くことも用件に入れる。最終報告は `cl-agents.md` の最終報告の項で扱う。そのうえで、push した commit が返ったら、`merge-check.md` の項目 6 を、同書の merge の直前の手順 (fetch と CL の file の取り直し) で当てる。控えには取り込みを渡す前のものを使う。当たらないときだけ控えを更新し、「最終規約判定」を通してから `merge_ok` の確かめへ進む。当たるときと、検査か操作が失敗したと返ったときは、同書の「人へ返す」で返す
- `failed` か、JSON を出さずに終わったとき (exit 2 は引数の誤りなので、直して走らせ直す): 項目 11 に当たったとして、`merge-check.md` の「人へ返す」で返す。根拠は、`reason`・`command`・`exit`・`output_tail` のうち出力にあるものすべてにする。検査が落ちたなら、作業ツリーに ignore 済みの file が無いことが原因でありうることも添える

`kept_worktree` があれば、その path を人に伝える。

CL を merge したら、取り込みの `started_at`・`result`・`seconds` と、merge のコマンドが終わった時刻を応答テキストに書く (transcript に残り、後で時間を比べられる)。
