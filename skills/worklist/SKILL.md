---
name: worklist
user-invocable: false
description: 人に宛てた問いと依頼を、会話の画面が流れた後も人が見つけて答えられる work item として logbook に積み、知らせを書き、人の答えと応えを受ける呼び出し口と、人に見せる本文の書き方。Use when「人に問う設問を、会話に加えて worklist にも出す」「人に手作業を頼む依頼や知らせを書く」「積んだ問いや依頼への答えを待つ・受ける」「人に見せる本文を組み立てる」.
---

# worklist

人に宛てた問いと依頼 (work item)、人に宛てた知らせ (notification) を logbook の行として積み、人は worklist handler (問いと依頼を表示し、人の答えと応えを行にして返す画面) で答える。会話の画面が流れても、端末を離れても、人は問いを見つけて答えられる。この skill が持つのは、出し手 (問い・依頼・知らせを書く agent) の手順・worklist handler が守る規則・人に見せる本文の書き方。何を問い・頼み・知らせるかは使う側の仕組みが決める。

問いは選択肢か自由な文で答える。依頼は人が手作業で済ませて応える。知らせには応える行が付かない。worklist handler が行を書く書き込み先の名前は、使う側が `--handler <名前>` で渡す (既定は `handler`)。使う側は、問い・依頼・知らせ・問い直しの header に自分の欄を `--header-file <JSON object の file>` で足せる。

行の運び (届いたか・逐語か・依頼が閉じたか) は logbook が持つ。出し手と worklist handler は、先に `${CLAUDE_SKILL_DIR}/../logbook/SKILL.md` を Read して従う。

人に見せる本文 (問いの文など) を組み立てる前に、`${CLAUDE_SKILL_DIR}/references/body-writing.md` を Read する (会話の圧縮や再開の後は読み直す)。

読み書きは `${CLAUDE_SKILL_DIR}/scripts/worklist.py` で行う (subcommand・入出力・exit code は `--help` が正本)。`uv` が前提で、Python の標準ライブラリだけで動く。起動に失敗したら、その理由を呼び出し元へ返す。続けるかは使う側が決める。`uv` が無いときは、`uv` の導入が要ることを添える。exit 1 で終えたら、stderr の理由を読んで操作を直す。`ack`・`cancel`・`unread` は `${CLAUDE_SKILL_DIR}/../logbook/scripts/logbook.py` を同じ file に使う。どの host の agent も、この script の CLI だけで同じ手順で書ける。

## 出し手の手順

問いと依頼の今の行は、問い直しが無ければ `ask`・`request` が出した番号、あれば最後の `reask` が出した番号。出し手は work item ごとに今の行の番号を持つ。

1. **作る**: `create <db> --asker <出し手> [--handler <名前>]`。file の path と、いつ消すかは使う側が決める。path は作業ツリーの外にする。出し手の名前は logbook の書き手の名前の形で、worklist handler の書き込み先の名前 (`--handler`) は使えない。以降の subcommand には同じ `--handler` を渡す。
2. **問う**: 問い 1 つにつき work item を 1 つ `ask` で書く。本文 (問いの文) と問いの JSON を作業ツリーの外の file に書いて渡す。JSON は `{"options": [{"label": ..., "description": ...}], "recommendation": <label の 1 つか null>, "raised_by": <問いを上げた作業>}`。出力の `<出し手>:<n>` が問いの最初の今の行の番号。
   - 選択肢は選択肢ごとに説明を持つ。選択肢を持たない問いも書ける。人はどの問いにも選択肢を選ぶか自由な文で答えられるので、「その他」の選択肢は足さない
   - 複数の選択肢を選ぶ答えと、複数の問いへの一括の答えは、worklist が保証しない。受けるかは使う側が決める
   - 人に手作業を頼むときは、問いと同じ形の `request <db> --from <出し手> --file <本文の file>` で依頼を書く。出力の番号が依頼の最初の今の行。人に知らせるだけなら `notify` (引数は `request` と同じ) で、応える行は付かない
   - 使う側の欄は header の JSON object の file として `--header-file` で渡す (`ask`・`request`・`notify`・`reask`)。worklist が header に置く鍵と重なる欄は、知らせを除いて拒まれる (鍵は `--help` が挙げる)
3. **待つ**: `wait <db> --reader <出し手>` は、出し手に宛てた acknowledgement の無い行があれば出して終わる。session を起こす経路を持つ host なら、その経路で background に起動し、終わった知らせで起きる。持たない host は、`wait` を session の中で回す。worklist handler へ合図は送らず、読まれなくても送り直さない — worklist handler は logbook を直接読む。
4. **受ける**: 出た行の `reply_to` が答えた行の番号。`reply_to` が問いの今の行の番号と同じで、問いを取り消しておらず、先に別の答えを採っていないときだけ、問いへの答えとして使う。header に `option` があれば選択肢の答えで、本文はその label。無ければ本文が人の言葉の逐語で、そのまま使う。依頼への応えも本文が人の言葉の逐語で、依頼の今の行に応える行が付けば依頼は閉じる。使わない行 (問い直しより前の行への答え・取り消した問いへの答え・先に別の答えを採った問いへの答え) も含め、読んだ行には `ack` を書く。
5. **会話にも示した問い**: 会話と worklist のうち先に来た答えを採る。書き手をまたぐ時刻は比べない。会話で答えを受けたら、問いの今の行へ `cancel` を書く (理由: 会話で答えを受けた)。`cancel` が exit 1 で、応える行が既にあるなら、その答えの行を会話の答えより前に出し手が読んでいた (`wait` か `unread` の出力で受けていた) ときだけ、worklist の答えを先に来た答えとして採る。読んでいなかった答えは採らず、`ack` だけ書いて会話の答えを採る。
   会話の答えから問いごとの答えが決まらないとき (複数の問いへの一括の答え・複数の選択肢を選ぶ答えなど) は、worklist の問いを取り消さず答えを待つまま開いておき、会話で問い直す。会話の答えで決まった時点で `cancel` を書く。
6. **問い直す**: worklist の答えから問いへの答えが決まらないとき、`reask <db> --from <出し手> <答えの行の番号> --file <返事の file>` で、同じ問いに問い直す (新しい問いは積まない)。依頼への応えから扱いが決まらないときも、応えの行で同じ形に問い直す。出力が work item の新しい今の行の番号で、以降はその行に応える答えと応えだけを採る。会話にも示した問いは、会話でも問い直し、先に来た答えを手順 5 で採る。
7. **終える**: 答えの無い問いと応えの無い依頼を `cancel` で取り消し、動いている `wait` を止める。

## worklist handler の規則

人の画面は、次の規則で読み書きする。

- `pending <db> [--handler <名前>]` で、答えを待つ問いと、応える行の無い依頼を読む (item の鍵と `thread`・`header` の形は `--help` が正本)。取り消した work item と、今の行に応える行が (書き手によらず) ある work item は出ない。問い直しは元の work item と同じ thread に並べて表示する。知らせは `logbook.py` の `unread` で読み、表示する
- 人が依頼に応えたら `reply <db> <依頼の今の行の番号> --file <応えの file>` で書く。人の言葉は打ち直さず、逐語で file にして渡す。`reply` は依頼に acknowledgement を同時に書く。知らせには応える行を書かない
- 人が問いに答えたら `answer <db> <問いの今の行の番号> (--option <label> | --file <答えの file>)` で書く。人の言葉は打ち直さず、逐語で file にして渡す。`answer` は問いに acknowledgement を同時に書く。すでに別の行が応えた問いに答えたときも `answer` で書き (後の答えは 2 つ目の答えの行として残る)、人の言葉を残す。取り消された問いへの答えと取り消された依頼への応えも、`answer`・`reply` は行として書ける。書くか拒むかは使う側が決め、決めていなければ書いて人の言葉を残す
- 問いを表示しただけでは acknowledgement を書かない
- 人の言葉を除く本文は markdown として描く。人の言葉は markdown として描かず、素の文字で出す
