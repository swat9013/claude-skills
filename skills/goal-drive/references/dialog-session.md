# 長い対話を別の pane のセッションに渡す

SKILL.md の手順 4 で、深掘りか、人が対話を求めた問いを別のセッションに渡すとき、開いている依頼を確かめるとき、手順 7 で振り返りを起動するときの手順。語は SKILL.md の「references の語」に従う。

## 何を 1 つの依頼にするか

- **問いへの答え**: 対話で決める答えの無い問いをまとめて 1 つの依頼にする。pane は、深掘りとは別に、goal ごとに同時に 1 つまでにする。開いている間に増えた問いは、閉じた後に次の pane で渡す
- **深掘り**: 同じ判断を必要とする issue を 1 つの束にまとめ、ほかは 1 件で 1 つの束にする。束 1 つを依頼 1 つにする。ほかの束か問いの決定が前提になる束は、その決定を待たせる
- **深掘りの上限**: 同時に開くのは、記録の「深掘りの束と上限」の数までにする (指定が無ければ 3)。人が指定するたびに、その数を書き換える。上限は契約に入れない。下げても開いている対話は閉じず、下回るまで次を起動しない
- 空きがあり、着手できる束がある間は、人の指示を待たずに起動する。確かめるのは、深掘りを始めるとき・閉じたとき・答えか決定が届いたとき・issue を足したとき・goal を続けるとき

## 依頼の file を書く

付属 file の置き場の `<名前>-request.md` に書く。名前は `${CLAUDE_SKILL_DIR}/scripts/dialog-name.sh <goal の識別子> <n>` の出力をそのまま使う (`<n>` は、記録の「対話の session」の行数に 1 を足した数)。どの依頼にも次を書く。

- 依頼を読んだらすぐ、自分の入力元の名前 (`claude` など、`swat-skills:transcript-query` の呼び方) と session の id を `<名前>-session.txt` に 1 行で書くこと。取れなくても対話は進めること
- 終えたら報告を `<名前>-report.md` に書き、`hc send <親の address> '報告 <報告の path>'` で知らせること。path は絶対 path で書く
- 報告の file を書けないか `hc send` が失敗したら、報告の全文か path を人に示し、goal を進めるセッションに伝えるよう頼むこと
- goal の記録には書かないこと

**深掘り**の依頼に足すもの:

- 束の issue すべて (`<issue 置き場>#<N>`)。共通の判断は人に 1 度だけ問い、違う点は issue ごとに決め、決定を各 issue の本文に書くこと
- 依頼を読んだ turn の中で、Skill tool で `swat-skills:design-grilling` を、束の issue を空白で並べた args で invoke すること。同じ依頼を 2 度読んでも、invoke は 1 度だけにすること
- invoke できなければ、人が打てば始められる 1 行 (`/swat-skills:design-grilling <issue 置き場>#<N>`) を会話に示して turn を終えること
- 報告には、決定を書いた issue と、決められなかった issue を書くこと

**問いへの答え**の依頼に足すもの:

- 問いごとに、問いの message の id と key・問い・選択肢と推奨・読む先 (issue と CL)。問い直しなら、確定済みの判断と出典、残る点
- 報告には、問いごとに、決めた答え、それを決めた人の言葉の `ref` (`swat-skills:transcript-query` の named query `human-words` の行) と逐語を書くこと。要約に替えないこと
- issue の実装に効く答えは、`swat-skills:issue-tracker-operations` の本文の書き換えの手順で issue の本文に書くこと。依頼が実装中と示した issue の本文は書き換えないこと (状態の label が動き、同じ issue がもう一度割り当てられる)
- 代行を問う問いでは、答えだけを報告し、tracker を操作しないこと

## 起動する

1. SKILL.md の「手元の既定 branch を進める」を行う (進められなくても先へ進む)
2. 記録に、「対話の session」の行 (session の id は「未取得」) と、「待っている相手」の行 (address は空) を足す
3. `herdr-app ls` の出力から、`terminal` が自分の address である要素の space の id (`spaces[].id`) と tab の id (`spaces[].tabs[].id`) を引く。人が pane を移すので、起動のたびに引く
4. 次で起動する。担当の起動引数は SKILL.md の冒頭の手順で決めた model と effort に合わせる。最初の合図は起動の引数に載せる (起動中の agent への `hc send` は落ちることがある)

   ```bash
   hc run --bg --parent <自分の address> --outlive-parent --no-notify --label herdr.space=<space の id> --label herdr.tab=<tab の id> --name <名前> --cwd <対象 repo の絶対 path> -- claude --name <名前> --model opus --effort medium '<合図>'
   ```

   合図は「`<依頼の file の絶対 path>` を Read し、書いてあるとおりに進めよ」の 1 文にする。文中の `'` は `'\''` と書く
5. `hc run --bg -- hc wait <出力の address> --output 'end-of-<名前>' --timeout 3600` で、対話の終わりを待つ仕掛けを並べる。`--output` の文字列は対話の画面に出ないものにする。付けないと、対話の turn が終わるたびに戻る。対話と仕掛けの address を「待っている相手」に書く
6. `herdr-app ls` から `terminal` が対話の address の要素の `pane` を引き、`herdr-app do pane.rename --pane <pane> --name '↳ 問い'` で名前を付ける。深掘りなら `'↳ 深掘り #<issue の番号>'` にし、束の番号を並べる
7. `<名前>-session.txt` が書かれたら、中身を「対話の session」の行に写す。閉じるときまでに無ければ「参照先なし」と書く

`hc run` が失敗したら、失敗したコマンドと出力を人に伝え、その決定に依る作業だけを待たせる。`herdr-app` のコマンドの失敗では止めない。pane の場所を引けなければ 2 つの `--label` を付けずに起動し、セッションの名前と、herdr app の agent の一覧から開けることを人に伝える。

## 終わったかを確かめる

依頼ごとに、報告の file の有無と、`hc get <名前>` を見る。exit 3 (`not_found`) か、`state` が `finished` か、`address` が記録と違えば、セッションは終わっている。

| 報告 | セッション | 扱い |
|---|---|---|
| ある | どちらでも | 報告を扱い、pane を閉じ、記録の「待っている相手」から消す |
| 無い | 動いている | 待つ。待つ仕掛けが許可の待ちか error で戻っていたら、対話の名前と止まった理由を人に伝える。ほかの理由で仕掛けが動いていなければ (時間切れ・前のセッションの終わり)、「起動する」の 5 の形で並べ直す。依頼の file にある親の address が今の自分のものと違えば、file を書き直し、新しい address を `hc send` で対話に知らせる。渡した問いの答えがすべて会話か Inbox で付いていれば、pane を閉じて依頼を終える |
| 無い | 終わっている | 残りがあれば渡し直し、無ければ依頼を終える |

- **報告を扱う**: 深掘りは、決定を issue の本文から読んで手順 3 を当て直す。問いへの答えは、報告が挙げた session の id と `ref` で、SKILL.md の「会話の言葉を引く」の `session_id` を、報告が挙げた id に (入力元が `claude` でなければ、その入力元も) 替えて人の言葉を写し、「受ける」を通す。写した言葉が報告の逐語と違えば、人に確かめる
- **残り**: 問いの依頼では、答えの無い問い。深掘りの依頼では、依頼を書いた後の決定が本文に書かれたと確かめられない issue (closed の issue と goal から外した issue は除く)。書かれた時刻は、本文の書き換えが残す「旧本文の記録」のコメントで見る
- **渡し直す**: 残りだけを挙げた新しい依頼を書いて起動する。同じ依頼の渡し直しの起動も失敗したら、それ以上渡し直さない。問いなら会話か Inbox で答えてほしいと、深掘りなら `claude --model opus --effort medium '/swat-skills:design-grilling <issue 置き場>#<N>'` で始められると、人に伝える
- **人が報告を伝えてきた**: 全文か path を、報告の file と同じに扱う。人の答えの言葉は、対話の session の transcript から写せなければ、会話か Inbox で答え直してもらう
- **pane を閉じる**: `hc get <名前>` の `address` が記録の address と同じときだけ、待つ仕掛けを止めてから、`hc kill <address>` に続けて `hc rm <address>` を呼ぶ。名前は別の goal の対話も使うので、違えば閉じない
