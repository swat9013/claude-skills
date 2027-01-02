# 充足の判定

## 全項目

[本文](../SKILL.md) の手順 1 で、表の全行を調べる。右列は不足か人への確認が残る場合の行き先。質問は一覧を作った後に行う。再実行でも、未掲載の候補・未導入の群・任意でまだ無い節や label の採否を尋ねる。

| 項目 | 充足の条件 | 手順 |
|---|---|---|
| tracker 設定 | `docs/agents/issue-tracker.md` と `docs/agents/triage-labels.md` がある。[起票](follow-up-filing.md) の突き合わせで変更提案が無い。「follow-up issue の深さ」節も無い | 2-1・2-3 |
| 規約の置き場 | `docs/agents/domain.md` の [規約の置き場](rule-sources.md) の突き合わせで変更提案が無い。節が無くても提案ゼロとする。表に無い候補の採否は別に人に聞く | 2-4 |
| 設計 doc の置き場 | `domain.md` に [設計 doc の置き場](design-doc-placement.md) 節があり、突き合わせで変更提案が無い | 2-5 |
| 決定の履歴（任意） | 利用者が希望した場合か `domain.md` に「決定の履歴」の箇条がある場合だけ、[突き合わせ](adr-history.md#突き合わせ)で変更提案が無い。それ以外は何も尋ねずに進む | 2 |
| auto-merge の宣言 | `issue-tracker.md` に [auto-merge](auto-merge.md) 節があり、突き合わせで変更提案が無い | 2-6 |
| repo-local の label | `triage-labels.md` の「Repo-local labels」表に `needs-grilling` と `tracking-issue` の両方の行がある | 2-2 |
| worktree 設定 | 下の「worktree」の成果物と登録の条件を満たす | 3-1 |
| worktree 規範 | 下の「worktree」の規範と一致する | 3-2 |
| settings | [設定表](settings.md) と本文の手順 4 で照合する。3 群すべてが入り、アレンジも含め変更提案が無い | 4 |
| CONTRIBUTING.md | file がある | 5 |
| CLAUDE.local.md | 本文の制限に従い `CLAUDE.local.md` か project memory に隔離の記載を探す。隔離の有無は人に確かめる | 6 |
| secret 検査 | [hook manager の表](project.md#7-secret-検査) で検出する設定に gitleaks の呼び出しがある | 7 |

## worktree

**成果物と登録。** 次のどれかがあれば導入済みとする。

- `.claude/settings.json` の `worktree` キー
- `.worktreeinclude`（検討済みのコメントだけでもよい）
- 下表の初期化 script

ただし初期化 script と `.claude/settings.json` の hook 登録は対で見る。片方だけなら他の成果物があっても不足とする。

| 方式 | repo root からの script の場所 | 対になる登録 |
|---|---|---|
| 追加型 | `.claude/scripts/worktree-setup.sh` | `SessionStart` と `PostToolUse`（matcher `EnterWorktree`）の両方に script を呼ぶ entry |
| 置き換え型 | `scripts/worktree-setup.sh` | `hooks.WorktreeCreate` |

**規範。** project memory で次の見出しから次の同レベル以上の見出しの直前までを調べる。見出しと 2 行の箇条を逐語で含めば充足。空行と利用者の追記は差分に数えない。

節が無ければ手順 3-2 で採否を AskUserQuestion で尋ねる。見送ると subagent に任せる分を含め、差分の出る作業が main の作業ツリーで直接行われうることを添える。書くときは次の見出しと 2 行をそのまま使う。

```markdown
## Worktree 方式

- git diff に差分が出る作業は git worktree 上で行う (読み取りだけの作業は除く)
- 差分の出る作業を subagent に任せるときは、Agent tool に `isolation: "worktree"` を渡す
```
