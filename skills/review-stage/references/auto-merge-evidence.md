# auto-merge の証拠と運用の契約

対象 repo は、既定 branch の「auto-merge」の節から、検査・状態の読み直し・停止の書き込み・通知・merge に使う手順を引けるようにする。閾値、許容時間、通知先、証拠の取得方法と保存先は repo が決める。判定と操作には既定 branch の定義を使う。

## 検査し直すコマンドの出力

標準出力に UTF-8 の JSON object を 1 件出す。診断は標準エラーに出す。検査に通れば exit 0。失敗時も取得できた監視の記録を含める。値を確認できなければ null にする。証拠は CL に公開できる値だけにする。

| 鍵 | 値 |
|---|---|
| `head`, `base` | 検査した head と、定義を読んだ既定 branch の先頭の完全な SHA |
| `scope` | この証拠が覆う変更の全 path。`git diff -z --name-only --no-renames <base>...<head>` を NUL 区切りで読み、引用符で包まず repo root 相対の文字列の配列にする。改名の両側を含め、重複を除き Unicode 昇順にする |
| `expires_at` | 全条件の証拠が有効な期限のうち最も早い時刻。時刻はすべて Unix 秒の整数。期限に達したら無効 |
| `ordered` | 下の「停止と merge」の順序を保証する接続を使うなら true、接続が無ければ false |
| `stopped`, `generation` | 対象に停止中の範囲があれば true、無ければ false。後者の鍵は対象の停止履歴の版を示す空でない文字列。停止・解除のたびに新しい値にする |
| `latest_normal` | 直近に終わった監視の回が正常だったか。停止の書き込み先に依存しない記録から読む |
| `last_normal_at`, `max_age_seconds` | 最後に正常だった回の終了時刻と、そこから許す経過秒数の上限 (正の整数、上限を含む) |

次の鍵には、全変更について根拠がある条件だけ true を返す。満たさなければ false を返す。判定の根拠は merge 時点にさかのぼって引けるように残す。

| 鍵 | 確認する条件 |
|---|---|
| `policy_unchanged` | 保護 path の外も含め、許可の判定基準と実行方法が変わらない |
| `allowed` | 変更の内容から機能・運用の範囲と種類を判別でき、人の許可に収まる。path だけで許可しない |
| `low_impact`, `reversible`, `verified` | 順に、全変更の重要度が低い、全変更を元に戻せる、その変更に必要な検証がその head で通った。変更前後のテストを使うときは両版の合格が必要 |
| `health`, `audit`, `watchdog` | 下の監視の 1・2・3 がそれぞれ session 終了後も働く |
| `notification`, `investigation` | 停止と通知・再送が働き、通知を受けて調査と対応を始められる |
| `recovery`, `handoff`, `resume` | 順に、事前承認の範囲で復旧する、復旧失敗か回復未確認なら停止を保ち人へ引き継ぐ、全異常の復旧・回復を確認して人が承認した範囲だけ再開する |
| `abandoned` | 途中で止まった CL を監視が人へ返せる |

宣言の「変更前後のテスト」に当たる path が `scope` にあれば `test_versions` も要る。変更前の `before` と変更後の `after` に次の値を入れる。

- `sha` は順に `base` と `head`。両版とも実装は `head` を使う。
- `paths` は一致する path のうち、その版にある file の配列。`scope` と同じ順にする。
- `result` はその版でテストを実行して合格したときだけ `passed` とする。

規約の置き場を宣言した repo では、合格した最終規約判定のコメントの `id` と本文の UTF-8 バイト列の `sha256` を `final_norm` に入れる。依頼前の未編集の投稿で、投稿者に書き込み権限があるものを使う。実行先は判定の `final_norm` を検査した候補と結び、記録の `evidence` に残す。監視は merge 直前の既定 branch と merge した head、当時のコメントで項目 12 とこの記録を照合する。

「種類で分ける規範」の変更があれば、合格した分類コメントの `id` と本文の UTF-8 バイト列の `sha256` を `classification` に入れる。判定の `classification` を使い、記録の `evidence` にも残す。監視は merge 時点の宣言・差分・コメントで同じ分類を照合する。投稿者の権限と編集・削除はレビュー出力と同じ扱いにする。

## 記録と取り消し

それぞれ CL のコメント 1 件を使う。記録の 1 行目は `auto-merge の記録`。2 行目は JSON object で、`command` は置換前の宣言のコマンド、`exit` は終了コードの整数。`evidence` には上の 2 表の鍵と値すべてを入れる。対象の変更があれば `test_versions` も加える。検査した SHA は `evidence.head` に入る。判定側の `record` をそのまま投稿する。

```text
auto-merge の記録
{"command":"check --root <root> --head <head>","evidence":{"abandoned":true,"allowed":true,"audit":true,"base":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","expires_at":1100,"generation":"v1","handoff":true,"head":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","health":true,"investigation":true,"last_normal_at":900,"latest_normal":true,"low_impact":true,"max_age_seconds":100,"notification":true,"ordered":false,"policy_unchanged":true,"recovery":true,"resume":true,"reversible":true,"scope":["src/a","src/b"],"stopped":false,"verified":true,"watchdog":true},"exit":0}
```

取り消しの 1 行目は `auto-merge の取り消し`。2 行目は取り消す記録のコメント id だけを書く。読み直しと取り消しには同じ id を使う。GitHub は `gh pr view --json comments` の `comments[].id` (REST の `node_id`) を使う。GitLab は note の `id` を文字列にした値。数値の GitHub REST の `id` や URL では記録を特定できない。

```text
auto-merge の取り消し
IC_1
```

## 停止と merge

- 読み直しには、検査した head と base、今回投稿したコメントの id を渡す。JSON object に `record_id` (渡された id の文字列) と、表と同じ `head`・`base`・`scope` を入れる。`stopped`・`generation`・`latest_normal`・`last_normal_at`・`max_age_seconds` も同じ形式で含める。監視の記録はその時点で読み、停止を最後に読む。停止を読めなくても監視の結果を返す
- repo は未送信の知らせの保存先と再送手順を決める。停止の記録を書けないときも merge する側と監視がそこへ残せるようにする。監視は次の回で両方の未送信分を読み、再送する
- merge する側と監視の両方に、同じ停止の記録への書き込み権限を用意する。範囲・理由・成立時刻と解除の履歴を残す。並行・再試行を含め、停止を重ねても最初の成立時刻を保つ。監視が正常に戻っても停止を維持する
- 順序を保証する接続は、全実行で停止の成立と target の更新に順序を付ける。停止中は新規の要求を拒み、受理済みの要求による更新も止める。解除後は保留中の要求も含めて全条件を確認し直す
- この接続が無い場合に限り、repo は確認後に停止が成立した CL が merge されうることを受け入れられる。並列なら 2 本以上ありうる。受け入れると決めた場合だけ、宣言に `- **停止と merge の入れ違い**: 受け入れる` を 1 度書く

## 監視と復旧

監視は次の 3 種を検査する。

1. 既定 branch の健康の悪化を、repo の閾値と許容時間で検知する。サービスがあればエラー・性能・SLO を含める
2. merge された CL の「記録と取り消し」を merge 時点で照合する。その時点で取り消されていない記録を 1 件ずつ、当時の宣言、証拠と期限、停止の履歴、CL の事実に照らす。要素の欠けを含む逸脱を許容時間内に検知する。対応済みの CL と条件の組は除く
3. 直前に終わった回が正常でないか、前回の正常な回から許容時間を超えていたら異常とする。初回・記録の欠け・読み取り失敗も含める

異常ごとに影響範囲を停止し、異常と対象の変更を対応先に知らせる。停止を書けなくても知らせる。出せなかった知らせは次の回で出し直す。3 種すべての結果が出て、見つけた異常の停止と知らせがすべて済んだ回だけを正常とし、正常な回の記録を更新する。異常を見つけた回もこの条件で数える。直近の回の成否は停止の書き込み先とは独立に残す。

運用側は監視と merge する側のどちらからの知らせでも調査を始める。調査後、人が事前に承認した手順の範囲だけで復旧する。失敗したか指標の回復を確認できなければ、停止を続け、影響範囲・結果・残作業を人に引き継ぐ。停止理由にかかわらず、承認までに見つかった全逸脱を含む 3 種全部の復旧結果と指標の回復を確認する。人が再開を承認した範囲だけ停止を解除する。承認した逸脱は CL と満たさなかった条件の組で対応済みに残す。

宣言が `入れる` の間は、システムが出して ready にした、target が既定 branch の open な CL も監視する。最終規約判定の保留コメントがある場合は、draft に戻した後も対象に含める。`ready-for-human` の役の label が無く、最後の更新から repo の定めた時間を過ぎたら、未取り消しの記録をすべて取り消す。記録が無い場合も含め、理由を添えて [人へ返す](merge-check.md#人へ返す)。
