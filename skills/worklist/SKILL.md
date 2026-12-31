---
name: worklist
user-invocable: false
description: 人に宛てた問い・依頼・知らせを、会話の画面が流れた後も人が見つけて答えられるよう、会話に加えて Plannotator Inbox に出し、人の答えと応えを受ける呼び出し口と、人に見せる本文の書き方。Use when「人に問う設問を、会話に加えて Inbox にも出す」「人に手作業を頼む依頼や知らせを書く」「出した問いや依頼への答えを待つ・受ける」「人に見せる本文を組み立てる」.
---

# worklist

人に宛てた問い・依頼・知らせを会話と Plannotator Inbox (以下、Inbox) に出し、答えを受ける。何を問い・頼み・知らせるかは、使う側の手順が決める。

## 出す

1. 本文を組み立てる前に、`${CLAUDE_SKILL_DIR}/references/body-writing.md` を Read する (会話の圧縮や再開の後は読み直す)
2. 会話に、問い・依頼・知らせの全文を文で示す。答えるまで会話を止める tool (AskUserQuestion など) は使わない
3. 同じ内容を Inbox に送る。使うのは、tool `plannotator_inbox` か MCP server `plannotator-inbox` の `send_message`。tool の名前には prefix が付くことがあり、tool search で読み込むまで見えないこともある。引数と block の書式は tool の説明と `plannotator inbox --help` が正本
   - 問いは `:::question` (複数選択は `:::question-multi`)、人にしかできない作業の依頼は `:::action` の block にする。知らせは block の無い本文にする。手元の HTML などの資料は `attachments` で添え、問いの block の中でも同じ file を参照する
   - 1 つの作業の問いは 1 つの thread に集める。最初の message に `thread` で名前を付け、続きは `reply_to` で送る
   - 利用者の指示も問いを Inbox に出すよう求めているときは、ここで送った 1 件がそれを満たす。答え待ちの問いを言い直すときは、新しい block に `Replaces:` を書く
   - 結果に `message_id` が無ければ、message は載っていない。`kind: "repeat"` は、答え済みの問いと同じ文だったことを表す。前の答えを踏まえた文に変えて送る
4. 対話の session では、ほかに進める作業が無ければ turn を終える。返信は新しい turn で届く

**問うと決まっている設問は、必ず問う。** Inbox の tool は、推奨が明らかで取り消せる選択を agent が決めて `Decided:` で知らせるよう促すが、使う側の手順が問うと決めた設問には当てない。

**Inbox が使えなければ、会話だけで進む。** tool が無い・Inbox が off と返る・送信が権限で拒まれる、のどれでも同じ。導入や設定を人に求めず、別の経路で送り直さない。無人の実行は、送れなかった件数か読めなかったことと、その理由を報告に残す。引数の誤りで拒まれたときは、返った文に従って直して送る。

## 答えを受ける

- Inbox の返信は `Plannotator Inbox:` で始まる turn で届く。人の言葉と `Answers to your questions` の節を逐語で使う
- 会話か、Inbox の返信の文で答えか応えを受けた問いと依頼は、Inbox では答え待ちのまま残るので閉じる。`send_message` に `reply_to`・`body` (受けた答え)・`supersedes: ["<message id>/<key>"]`・`reason` を渡す。`key` は送ったときの結果か `read_thread` にある
- 人が card で選んだまま送っていない問いは、閉じるのを拒まれる。拒んだ文が示す `@<n>` 付きの id で閉じる
- 待つ理由の無くなった問いと依頼も、理由を添えて同じに閉じる
- 会話と Inbox の両方で答えが付いたら、送られた時刻を比べず、先に読んだ有効な答えを採る。ただし、一括の答えから agent が読み取った選択肢より、その問いだけへの人の答えを優先する。後から個別に答えたら、その答えに替える。後の答えが食い違えば、採った答えを人に伝える
- 答えがどの判断かを決められなければ、決まらない点だけを同じ thread と会話で問い直す

人の返信と選択を書く経路 (Inbox の画面が使う `/api/inbox/` の HTTP の経路) は、人の画面だけのもの。agent は呼ばず、agent の tool だけを使う。

## 次の実行で答えを読む

無人の実行 (対話の画面を持たない一度きりの起動) は、返信が付いても起こされない。問いを出したら、答えを待たずに実行を終える。`thread` の名前は、使う側の手順が実行をまたいで同じものに決める。次の実行は、自分の作業の前に次を行う。

1. `read_thread` で thread の一覧を引き、名前が一致する thread をすべて選ぶ。渡すのは `asked_by: "anyone"`・`include_resolved: true`・`limit: 100`。既定の一覧に出るのは、自分の session が送り、人が archive していない thread だけ
2. thread ごとに `thread_id` と `limit: 100` で `read_thread` を呼び、まだ扱っていない返信を読む。それは、`author.kind` が `person` の message のうち、`処理済み: <その message の id>` の行が thread に無いもの。card の答えも文だけの答えも、返信の本文にある
3. 返信を 1 件扱い終えるたびに、`処理済み: <返信の message id> — <答えごとの扱い>` の行を、`reply_to` で同じ thread に送る。答えを使ったときも、採らなかったときも、問い直したときも、返信が自分の turn に届いたときも送る。問い直す問いと、文で答えた問いを閉じる `supersedes` は、この行と同じ message に載せる
4. `open_questions` に残る問いは答え待ちなので、同じ問いを重ねて出さない
