# GPT-6.2 Astra・Sol に向けて書くときの差分

[GPT-6 系共通](gpt-6.md) に次を加える。公式ガイドは両モデルに同じ書き方を勧めている。

## 長い作業で確認待ちになるとき

意図が曖昧だと、次の手順を提案して止まることがある。仮定を置いて進めてよい判断と、その仮定を報告するタイミングを書く。たとえば「テストの配置は既存の同種の機能に合わせて進め、採用した前提を最後に返す」。許可が要る操作は引き続き承認を待つ。

## 返答や成果物の指定

既定で簡潔に書く傾向がある。「簡潔に」を引き継ぐときは、必要な根拠や検証結果が落ちないかを確かめる。画面の意匠に要件があれば、使う画像や書体を具体的に示す。

## 出典 (2026-12-17 確認)

- <https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.2-astra> (Prompting best practices)
- <https://deploymentsafety.openai.com/gpt-6-2-astra-sol> (Respecting Warnings。評価は Codex のシステム指示を外した条件で、CLI での挙動とは区別する)
