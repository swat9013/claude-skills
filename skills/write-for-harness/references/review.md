# 検証の手順

[手順 4](../SKILL.md#4-文面と配置を検証する) の条件で起こす役ごとに使う。`scripts/` は SKILL.md のあるディレクトリを基点に絶対 path で書く。構造の起動条件には、書き換え・削除・統合も、報告だけの案 (分割を含む) も数えない。

## 設計 doc

検証役の起動前に main agent が決める。`設計 doc は後段` の宣言があれば、調べずに `--design-later` を使う。対象 file ごとに `設計 skip: <file>: 呼び出し元の宣言` と報告する。

宣言が無ければ、レビュー対象の file ごとに次を行う。

1. file を持つ git repo の `docs/agents/domain.md` に「設計 doc の置き場」節があれば、[設計への適合](../../principle-index/references/leaves/principle-design-conformance.md#設計-doc-の置き場の引き方) を読む。その引き方で当たる行をすべて選ぶ。1 行でも当たれば [規範の優先順位](../../principle-index/references/leaves/principle-norm-precedence.md) も読む。
2. 該当行ごとに `--design-doc` を付ける。置き場・索引列の file (空欄なら `''`)・その行の適用範囲に当たる対象だけ (複数ならカンマ区切り) を絶対 path で渡す。
3. 置き場か指定の索引が無い行は渡さず、その範囲の file ごとに `設計 skip: <file>: 設計 doc 不在: <path>` と報告する。
4. どの行にも当たらない file は `設計 skip: <file>: <理由>` と報告する。理由は git repo の外、`docs/agents/domain.md` か節が無い、節が設計 doc を案内しない、当たる行が無い、のいずれか。

## 起動

Agent tool で結果を受け取るだけの役には `name` を付けない。Agent tool が無いときは [担当が替わっても守る条件](../../agent-routing/SKILL.md#担当が替わっても守る条件) を確認し、agent-routing で決めた独立した担当に役の定義を渡す。提供元の指定が無ければ同じ提供元を使う。条件を満たす担当がいなければその役は未実施とする。

```bash
scripts/build-review-prompts.py verify --component <component> --target <対象 file>... --snapshot <控え file> --model-ref <対象モデルの差分 file>... [--agent-ref] [--range <file>=<行範囲>...] [--design-later | --design-doc <置き場> <索引> <照らす対象>...]
scripts/build-review-prompts.py structure --target <対象 file>...
```

- 検証には [控えと計測](write.md#控えと計測) の控えと、読んだモデルの差分 file を渡す。skill で agent の責務も読んだら `--agent-ref` を付ける。
- `--range` に診断した範囲を編集後の行番号で渡す (例 `<file>=64-68,81-86`、空白を含めるなら値ごと引用)。全体の見直しや新規作成で全行を診断した file には渡さない。
- 構造の一覧 (path と component) は script が埋める。手で足さず、作成した未追跡 file や git 管理外の `~/.claude/` 配下も `--target` に含める。

`build-review-prompts.py` が非 0 で終わったら、その役は起こさない。結果欄に `<検証|構造>レビュー未実施: prompt を作れなかった (<stderr の 1 行>)` と書く。次の手順は stderr の原因を直してからその役だけをやり直すこと。

## 返答の読み方

各役の最終メッセージ (非同期なら完了通知の本文) を作業ツリー外の file にそのまま書く。やり直した後の返答には `--retried` を付ける。

```bash
scripts/classify-review-reply.py <検証|構造> <最終メッセージの file> [--retried]
```

script は前後の文を除き、JSON の期待した鍵 (検証は `findings`、構造は `structural_proposals`) を確かめる。`判定` が `得た` 以外なら [再試行の手順](review-retry.md) を読み、やり直すか未実施行を書くか決める。ほかの出力行は [報告](reply.md#報告) に使う。

## 設計の指摘

範囲内で不採用宣言に当たらない `conformance` と `design drift` は、設計 doc を決めるときに読んだ 2 つの原則で分ける。

- 他の規範と食い違えば「規範の優先順位」で裁く。設計 doc が勝たなければ Consider とし、勝った規範の行か、優先順位で決まらないことを理由に添える。
- 設計への適合の原則が人へ返す design drift は Consider (方針の変更 — 人へ返す)。
- ほかは対象 file を直して沿わせられれば設計 doc の行を引いて Act on とし、[手順 5](../SKILL.md#5-指摘を分けて返す) の文面承認の制限も適用する。
- 設計 doc の直しが要るなら Consider。原則が人へ返す直しは「方針の変更 — 人へ返す」、agent が直すものは「設計 doc の直し — agent が決めてよい」を理由に添える。
