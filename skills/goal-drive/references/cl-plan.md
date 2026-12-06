# CL 計画を組む

SKILL.md の手順「goal 契約を合意する」で関わる issue を読むときと、手順「issue を進める」の `ready-for-agent` の項で名指しの集合を CL 計画にして提示するまでの手順。語 (`${CLAUDE_SKILL_DIR}`・「親」・「判断待ちに積む」) は SKILL.md の「references の語」に従う。

本書の手順が保存する file (取得結果・行の組・計画の記録・CL の状態) は作業ツリーの外に置く — 中に置くと、未追跡の file として commit に混ざりうる。除外した issue と計画は、次の作業の最初の tool 呼び出しと同じメッセージに書く。

## 入力を読む

issue 置き場は、goal の記録の「置き場」の欄の値にする。記録を作る前 (SKILL.md の手順「goal 契約を合意する」) は、`${CLAUDE_SKILL_DIR}/../issue-tracker-operations/references/placement.md` を Read して決める。同書の呼び出し元の指定は、起動時の依頼文 (args) による置き場の repo の名指しを指す。同書が止まるとしたときは、同書が渡すとしたものを挙げて置き場を人に問う — 記録はこの置き場で作るので、この問いは判断待ちに積まず、契約の案と同じくこのセッションで問う。

issue は、置き場を常に明示して `${CLAUDE_SKILL_DIR}/../issue-tracker-operations/scripts/issue-fetch.py` の `command --tracker <gh|glab> --repo <issue 置き場> <N>...` (gh は `--with-blocked-by` を付ける。`--tracker` は issue 置き場の tracker) が出すコマンドで引く — cwd 推論に任せると、cwd と置き場が別 repo の構成で同じ番号の別 issue を読む。取得結果は issue ごとに file へ保存し、同じ script の `read <取得結果の file> --number <N>` の stdout を別の file に保存する (取得に失敗したか `read` が exit 2 で終えた issue は空の file になる)。その file を `${CLAUDE_SKILL_DIR}/scripts/read-issues.py classify --repo <issue 置き場> <N>=<file>...` で分ける。`target` 以外 (`closed`・`pr`・`unreadable`) は対象から外し、どれに当たるかを付けて報告へ載せる。

tracker が gh でも glab でもないときは、これらの script (issue-fetch.py と、classify・下の deps) を使わず、対象 repo の issue の規範が決める取得の出力を読んで、同じ区分と依存先を決める — issue-fetch.py は gh と glab の出力の形しか読めない。区分の順と依存先の抜き出し方は `read-issues.py --help` の `classify` と `deps` の項に従う。決めた依存先と状態は、`read-issues.py deps` の出力の形 (`issues`・`states`) の file に書いて「計画を組む」の `--deps` に渡す。

この skill の script の `--repo` と行の組の `repo` には、placement.md の「置き場をまたぐ参照の書き方」で綴った issue 置き場を渡す — その値を casefold したもの (大文字小文字をそろえた綴り) が issue 参照の接頭辞になる。

## 依存を判定する

判定は次の順で、上が勝つ:

- tracker の依存関係か本文の明示参照が正。`${CLAUDE_SKILL_DIR}/scripts/read-issues.py deps --repo <issue 置き場> --targets <対象の N,...> <参照>=<file>...` が、「入力を読む」の取得結果から依存先を置き場付きの参照で抜き出す (抜き出す形は `--help` が正本)。出力の `unknown` に挙がった参照は、その置き場を `--repo` に、その置き場の tracker を `--tracker` に渡して「入力を読む」と同じく issue-fetch.py の `command` で引いて `read` に通し、file を `<置き場>#<N>=<file>` で足して呼び直す (`unknown` が空になるまで)。`unknown` が空になった出力を file に保存する (「計画を組む」で使う)。置き場付きの参照を issue 置き場で引くと、同じ番号の無関係な issue の状態で依存を判定する
- 明示が無くても、後の CL が前の CL の成果 (書き換え後の file の内容・同じ振る舞い) を前提にすると読めたら依存にする。前の CL が他の CL に制約を課す (gate の追加・言語や依存の版上げ) なら、制約を受ける CL をその後続にする — 後続がその制約の上で作られ、CI でも検査される
- どちらとも読めなければ独立とする

依存先が複数ある CL は、1 つを分岐元と target にし (行の組の `base`)、残りは merge で取り込む (target 以外の前段の差分がその CL に混ざることを計画に書く)。依存先が対象の外にある CL・まとめた行の依存先・まとめた結果の循環は、「計画を組む」の `cl-plan.py build` が扱う。

## CL 計画の欄

CL 計画の 1 行は次の欄を持つ。CL エージェントは自分の行だけでなく全行を受け取り、担当範囲の外に要る変更がどの行に載るかを全行から決める。

| 欄 | 中身 |
|---|---|
| 名前 | `cl-<識別子>` (字の規則は `cl-plan.py build` が検査する) — そのまま CL を出す役の Agent tool の `name` になり、親は後続の前提の合図の送り手の名前で行を見分ける |
| branch | この CL の branch 名。親が計画の段階で決める (後続の分岐元と target になるので、起動前に確定している必要がある) |
| 担当範囲 | この CL が何を変え、何を変えないかを文章で書く。ある変更をどの CL に載せるかは、この記述に照らして決まる |
| 依存先 | 前提にする CL の名前 (無ければ空) |
| 後続の前提 | この CL を依存先にする行が、この CL の何を前提にするか。前段の CL を出す役は、これを commit して push した時点で親へ合図を送る |
| 分岐元 / target | `cl-plan.py build` が依存先から導く (`base_branch` と `target`。取り込む残りの前段は `merge_in`) |
| issue 参照 | `cl-plan.py build` が組み立てる (`issue_refs`。1 issue を複数 CL に割ったときの `Refs` は、merge 順が読めないので close を人に任せる) |

## 計画を組む

名指しの集合のうち、本文の課題と受け入れ条件から見込んだ変更先が同じ file か、一緒に保守するまとまり (skill のディレクトリなど) の issue 同士は、合わせて 1 CL で直せる大きさ (規範か設計 doc の文面を変える issue は、下の人が判断する箇所の多さ) に収まる限り 1 CL にまとめ、残りは 1 issue = 1 CL にする — 実装の手順とレビュー工程の費用には差分の大きさによらず CL ごとにかかる固定分があるので、同じ変更先を直す issue を別々の CL にすると、その固定分を issue の数だけ払う。変更先を見込めない issue はまとめない。

issue 1 件を複数の CL に割るときは、親が CL への分割案を作り、各 CL が単独でレビューでき、単独で CI を通る単位に切る。issue をまとめるときも issue を割るときも、規範か設計 doc の文面を変える CL を分けるかは、差分の大きさでなく、人がその CL を merge するかを決めるときに判断する箇所の多さで決める — 人の読む手間は判断する箇所の数で決まり、判断する箇所が少ない CL を行数で分けると、同じ判断の文脈が 2 本に割れる。続けて、CL 同士が同じ file を触る見込みを洗い出す。依存の無い CL 同士が同じ箇所 (登録リスト・設定の列挙・共有の型定義など、各 CL が末尾に書き足す場所) を触るなら、その受け口を用意する作業を根の CL (分岐の起点になる CL) の担当範囲へ移し、他の CL をその後続にする — 各 CL が別々に書き足すと、merge が 1 本進むたびに残りの CL が conflict する。

決めた行の組 (名前・branch・担当範囲・後続の前提・まとめた issue・親が決めた依存先 (「依存を判定する」の暗黙の依存と、上の受け口のために足した依存)・`base`・触る見込みの file) を JSON の file に書く。1 issue を複数 CL に割るなら、その issue を割った全部の行に書く — 1 行だけに書くと `Closes` になり、残りの CL が merge される前に issue が閉じる。続けて `${CLAUDE_SKILL_DIR}/scripts/cl-plan.py build <行の組の file> --deps <「依存を判定する」の deps の出力の file>` で CL 計画を導く (入力の形・導く欄・exit code は `--help` が正本)。goal-drive の行の組は名指しの集合の issue を常に含むので、`--deps` は常に渡す (issue の無い行を足すときも、組の全体を build し直す)。出力に応じて次のとおり進める。

- `cycles`: `split` の行を 1 issue = 1 CL に戻して呼び直す。`split` が空の組は、親が足した依存が循環を作ったならその依存を外して呼び直し、issue の明示の依存どうしの循環なら、組を挙げて判断待ちに積む
- `errors` と exit 2: 挙がった理由どおりに入力を直して呼び直す
- `excluded` と `removed_rows`: 報告へ載せる。`excluded` の issue は、その issue が載っていた行の担当範囲と、CL エージェントの起動の入力に置く依頼の原文から外す
- `unresolved`: 未解決の依存として計画に載せる

出力を計画の記録として file に保存し、path を応答テキストに書き、`driver event` で「経過」にも書く (会話の圧縮の後と、止まった goal を続けるときに読めるように残す)。以後の計画の修正と target の付け替えは、この記録の行を直す。行を足すときは、行の組に足して build を呼び直し、出力の足した行だけを記録へ加える。外した行も記録から消さない — CL を出した行は `merge-follow.md` の「merge に追従する」でも引く。

## 計画を提示する

次を応答テキストに書き、同じメッセージで `cl-agents.md` の「起動と振り分け」の起動を始める。承認は待たない — CL エージェントが CL を出すのは実装とレビューを終えた後なので、人がそれまでに割り込めば、誤りは CL エージェントの branch (後続の前提として push した commit を含む) に止まり、CL にも既定ブランチにも出ない。提示はその割り込みのための唯一の面で、起動の tool 呼び出しと同じメッセージに置くことで書き落とさずに済む。

- CL 計画の全行 (表)
- 1 CL にまとめた issue の組と、まとめた根拠 (見込んだ変更先)
- 依存の判定根拠
- 同じ file を触る見込みと、「計画を組む」で受け口を根の CL へ移した箇所
- 本文が「前段の merge 後に着手」と求めているのに、stack に積んで先に着手する依存 (該当 issue 番号つき)
- 起動する CL エージェントの数と、`cl-agents.md` の「同時に動かす数」の上限 (この提示の前に求める) の値と、上限で起動を待たせる行
