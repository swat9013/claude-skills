# settings の照合と提案

## 群の確認

[手順 4](../SKILL.md#4-settings-適用) で、最小集合の 2 群と sandbox block を両方の project 設定と突き合わせる。不足する群だけ、次の影響を添えて AskUserQuestion（複数選択）で尋ねる。

- **skill script** を見送ると script を呼ぶたびに permission ask が出る。
- **deny** を見送ると、取り返しのつかない操作を permission 層で止める entry が無くなる。
- **sandbox** を見送ると、Bash が Claude Code 内蔵 sandbox の OS 境界なしで動く。選択時の前提も伝える。macOS は追加不要。Linux・WSL2 は `bubblewrap` と `socat` が要る。無いと `failIfUnavailable: true` で起動に失敗する。前提を満たすかは setup が検査せず、人が判断する。

## 最小集合

swat-skills を使う全環境に共通して推奨する entry を次に限る。

- **skill script** は手順 4-4 で列挙した script の allow。「path 解決」の表で組み立てる。
- **deny** は次の操作を止める。

| 操作 | entry |
|---|---|
| root の削除 | `Bash(rm -rf /)` `Bash(rm -rf /*)` |
| home の削除 | `Bash(rm -rf ~)` `Bash(rm -rf ~/)` `Bash(rm -rf $HOME)` |
| force push | `Bash(git push --force:*)` `Bash(git push -f:*)` |
| hard reset | `Bash(git reset --hard:*)` |
| pipe-to-shell | `Bash(curl * \| sh)` `Bash(curl * \| bash)` `Bash(wget * \| sh)` `Bash(wget * \| bash)` |

## sandbox block

内蔵 sandbox を選んだときに提案する。

| 項目 | entry |
|---|---|
| sandbox 本体 | `enabled: true` / `failIfUnavailable: true`。`autoAllowBashIfSandboxed: true` / `allowUnsandboxedCommands: false` |
| excludedCommands | `gh:*` / `glab:*` / `hc:*` / `herdr-app:*`。subprocess で gh・glab を起動する skill script の tilde path も入れる |
| filesystem.allowWrite | `~/.claude/metrics` / `~/.cache/uv` / `~/.local/state/swat-skills` |
| network.allowedDomains | `github.com` / `api.github.com` / `*.githubusercontent.com` / `codeload.github.com`。加えて `api.anthropic.com` / `statsig.anthropic.com` |

- 起動不能時の sandbox 外への fallback と `dangerouslyDisableSandbox` による脱出を禁止する。
- sandbox 内では gh・glab は credential を読めず、hc・herdr-app は socket に接続できない。除外すると sandbox の制約が外れ、permission 層だけが残る。破壊的な subcommand を含むものは deny と対で扱う。
- cwd 外への書き込みは順に permission 記録、uv の cache、goal-drive の記録に使う。
- 言語ごとの registry はこの表から外す。lock ファイルや manifest から分かる domain を手順 4-5 で `network.allowedDomains` に加える案を出す。

## path 解決

marketplace 形は毎回書く。手順 4-1 で in-place と判定したら in-place 形も併記する。同じ project でも起動経路が変わる。marketplace の版は glob で吸収できるが、in-place の path はその session でしか分からない。

| 環境 | 書き方 |
|---|---|
| in-place | `Bash(<plugin root>/skills/<name>/scripts/<script>:*)` |
| marketplace plugin | `Bash(~/.claude/plugins/cache/*/swat-skills/*/skills/<name>/scripts/<script>*)` |

- in-place の `<plugin root>` は手順 4-1 で得た path の先頭の `$HOME` を `~` に戻す。
- marketplace は script 名の末尾に `*` を直付けする。引数の有無を問わず一致する。`:*` で終えると prefix として先に解釈され、途中の `*` が文字通りになって一致しない。
- 先頭 wildcard はコマンド名までまたぐので使わない。版を吸収する `*` は固定した絶対 path の途中だけに置く。
- 照合では `~` が展開されない。plugin root や skill のディレクトリを展開した絶対 path で起動すると、表の entry でも ask が残ることがある。この症状が出たら `$HOME` を展開した絶対 path 版を足す。marketplace 形は版の部分だけ `*` にする。
- `sandbox.excludedCommands` も同じ規則で解釈する。script の除外は表と同じ形式で書き、literal な tilde path の単文で起動する。絶対 path への展開・変数間接・複合コマンド（ループや変数の前置）は照合されず、sandbox 内で subprocess の gh・glab が失敗する。

## entry の採否

手順 4-5 のアレンジ提案で、次の基準を使う。

- 共通の読み取り（`git log`・`rg`・`jq` など）と、その repo の issue 駆動フローで毎回使うコマンドを allow に足す。後者は git の commit・push 系や使用する tracker の読み取り、`pr create` など。
- tracker は使っている側だけ。issue の状態変更（`gh issue close`・`glab issue close`）は gh・glab に issue があり、PR が別 repo に出る場合だけ足す。別 repo では closing reference が届かず、同じ repo なら merge 時の auto-close で足りる。
- 探索には `rg --files`・`ls`・Glob tool を使う。`find` は足さない。global の `Bash(find:*)` deny があれば allow は効かない。
- 履歴を書き換える操作（`git rebase` など）や作業ツリーを破棄する操作（`git restore` など）のための allow は足さず、ask に残す。`git reset --hard` などの deny は優先する。毎回使う commit・push 系の許可はこの制限に含めない。
- project 固有の build・test runner、credential・環境変数を扱うコマンド、外向き通信（`curl`・`wget`・`rsync`）は足さず、適用先に判断を返す。

deny は綴りと token 境界を照合する。破壊的操作の防御には sandbox の OS 境界と hook 層を重ねる。`Bash(rm:*)` は先頭 token が `rm` なら当たる。`command rm` は wrapper が外れて当たるが、`/bin/rm` は通過する。`Bash(git push --force:*)` は `git push --force-with-lease` に当たらない。

## 環境依存チューニング

setup の提案には使わない。sandbox 導入後に症状が出てから該当するものだけを足す。macOS の印はその OS での実測。Bash が失敗したら [切り分け](troubleshooting.md) の順で調べる。

- **macOS の git remote 操作が `nc: authentication method negotiation failed` で失敗。** sandbox が注入する `nc` ProxyCommand と認証必須 SOCKS5 proxy の非互換が原因。session によっても変わる。`excludedCommands` に `git push:*`・`git fetch:*`・`git pull:*`・`git ls-remote:*` を足す。sandbox の外へ出すため「最小集合」の force push の deny 2 件と対にする。
- **`git merge` が `Operation not permitted` で失敗し、HEAD が動かず作業ツリーだけが変わる。** `hooks/`・`.claude/hooks`・`.claude/skills`・`.claude/agents` のどれかを repo 内に持つ場合に限る。`excludedCommands` に `git merge:*` を足す。組み込みの自己改変保護による拒否は設定で解除できない。`git pull`（fetch と merge）を既に除外している場合はその範囲に収まる。
- **gh が TLS 検証に失敗。** まず sandbox 内で `gh api user --silent` を実行し、終了コードと標準エラーを確かめる。`sandbox.enableWeakerNetworkIsolation: true` は隔離が弱まることと引き換えになる。
- **fetch・install が domain 拒否で失敗。** repo の実依存に合わせて `network.allowedDomains` を追加する。sandbox block の既定値には足さない。
- **macOS の unix socket の bind・connect が `Operation not permitted`（`EPERM`）で失敗。** socket を使うテストや常駐 daemon を持つ場合だけ、`network.allowUnixSockets` にディレクトリを並べる。配下だけが通る。`/tmp` は `/private/tmp` へ解決されるので後者だけでよい。他人の socket にも届くため、絞れるなら狭い場所を指定する。`filesystem.allowWrite` では `network-bind`・`network-outbound` を許可できない。`allowAllUnixSockets: true` は `/var/run/docker.sock` 経由で host を奪われうるため選ばない。
