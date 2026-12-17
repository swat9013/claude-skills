---
name: worklist
user-invocable: false
description: 人に宛てた問いと依頼を、会話の画面が流れた後も人が見つけて答えられる work item として logbook に積み、知らせを書き、人の答えと応えを受ける呼び出し口と、人に見せる本文の書き方。Use when「人に問う設問を、会話に加えて worklist にも出す」「人に手作業を頼む依頼や知らせを書く」「積んだ問いや依頼への答えを待つ・受ける」「人に見せる本文を組み立てる」.
---

# worklist

人に宛てた問いと依頼 (work item)、人に宛てた知らせ (notification) を logbook の行として積み、人は worklist handler (問いと依頼を表示し、人の答えと応えを行にして返す画面) で答える。何を問い・頼み・知らせるかは使う側の仕組みが決める。読み書きは、host に入れた `logbook` の CLI の `logbook worklist` の subcommand で行う。

1. `${CLAUDE_SKILL_DIR}/../logbook/SKILL.md` を Read し、その手順 1 のとおり `logbook` の CLI を確かめる。止まったら、同手順が返すとしたもの (導入が要ることと導入先) を呼び出し元へ返して止まる
2. `logbook guide worklist` の出力を読み、その手順で問い・頼み・知らせ、答えと応えを受ける。行の運び (届いたか・逐語か・依頼が閉じたか) は、`logbook guide logbook` も読んで、その手順で扱う
3. 人に見せる本文 (問いの文など) を組み立てる前に、`${CLAUDE_SKILL_DIR}/references/body-writing.md` を Read する (会話の圧縮や再開の後は読み直す)
