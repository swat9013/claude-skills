# GPT-6 系の Codex への依頼文

[writing.md](../writing.md) の共通原則に以下を優先して適用する。同書の対象モデルの行に追加の差分があれば続けて読む。モデル選択は [models.md](../models.md) を参照する。

## host の規約 file は読まれない前提で書く

codex CLI が読む規約は `AGENTS.md` で、host の規約 file (`CLAUDE.md`・rules・agent 定義) を読む保証は無い。依頼に要る規則は、依頼の本文に写して渡す。公式は、繰り返し許す安全な作業 (局所のテストの実行など) を明示して許すことと、どの文書・テストがいつ関わるかを書くことを勧める。

## 作業の仕方より、何を終えたら完了かを明示する

- 完了の定義に、実装・実行・結果の確かめ・失敗の修正まで含めて書く。部分で止めず、依頼が解決するまで続けると書く
- 一部が阻まれたときの扱いを書く: できる分を終え、できなかった分と理由を返す

## 自分で決めてよい範囲と、尋ねる場面を書く

公式は、無条件の「いつも尋ねる」ではなく、自分で決めてよい選択と入力を求める場面を書くよう勧める。

- 担当範囲と、範囲の外で変えてはいけないものを依頼に名指す。書き込める範囲そのものは、文面ではなく codex CLI の sandbox (作業ツリーに限った書き込み) で限る
- 範囲の外に要る変更は、書かずに最後の message で返すと書く

## 検証の指示は書く

writing.md は自己検証の指示を既定で足りるとして消すが、Codex への依頼では検証方法を明示する。

- 変更の後に lint と、関わる最小のテストを走らせ、走らせたコマンドと結果を返すと書く
- bug の修正では、直した後に再現の手順を走らせ直すと書く
- patch の適用が失敗しても成功に見えることがあるので、適用した差分を確かめさせる

## 返す形を書く

host が最後の message だけを読む使い方では、途中経過 (preamble・進捗の更新) の指示は書かない。最後の message の形を書く。

- 何を変えたか・何を確かめたか・何が残るか、の短い引き継ぎを返させる。受け入れ条件ごとの判定のように、読む側が形を前提にするなら、その形を名指す
- Markdown を使うかを明示する

## 出典 (2026-12-17 確認)

- <https://developers.openai.com/api/docs/guides/prompt-engineering> (agentic と coding の節)
- <https://learn.chatgpt.com/docs/prompting> (Codex の prompting。<https://developers.openai.com/codex/prompting> の転送先)
- <https://openai.com/index/practical-guide-building-gpt-6/> (GPT-6 family の model guide。2026-10-02 の記事で、6.3 より前の版の記述を含む)
- <https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6-astra> (GPT-6・6.1 の Prompting best practices)
