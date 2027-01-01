# 検証 subagent と構造 reviewer の返答に JSON が無いとき

[返答の読み方](review.md#返答の読み方)で、`scripts/classify-review-reply.py` の `判定` が `得た` 以外のときに Read する。script が `unread_refs` の path 内の `${CLAUDE_SKILL_DIR}` を本 skill の絶対 path に置き換える。その path が実在するかで再試行を判定する。

- `やり直す`: その subagent だけを 1 回やり直す。[起動](review.md#起動) に戻り、同じ条件で prompt を組み立て直す。起動できたら [返答の読み方](review.md#返答の読み方) で `--retried` を付けて判定し直す
- `未実施`: やり直さない。その subagent の結果の位置に、出力の `未実施行` の文と `次の手順` の文を書く — 実在しない path は、起動し直しても同じ `unread_refs` が返るだけになる
