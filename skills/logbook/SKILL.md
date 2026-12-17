---
name: logbook
user-invocable: false
description: agent どうしの依頼・知らせ・返答を、届いたかを確かめられる行として受け渡す呼び出し口。Use when「別の session や subagent へ、相手が逐語で使う依頼・知らせ・返答を渡す」「渡した message が読まれたかを確かめる」「自分に宛てた message を読む」.
---

# logbook

agent どうし (session どうし・親と subagent・並列に動く実装役) が依頼・知らせ・返答を受け渡す記録。読み書きは、host に入れた `logbook` の CLI で行う。

1. `logbook version` を呼ぶ。command が無いか、出力の `contract` が `1` でなければ、そこで止まる。止まったら、契約の版 1 の `logbook` の CLI の導入が要ることを呼び出し元へ返す。導入先は <https://github.com/swat9013/logbook> の release のうち、`logbook version` の `contract` が 1 のもの
2. `logbook guide logbook` の出力を読み、その手順で読み書きする。合図の経路は呼び出し元が選ぶ
