# 後から届く報告の待ち方

subagent などを起動する前と、4 分を超えうるコマンド (検査・テスト・CI の完了待ち) を走らせる前と、`exec` を使うなら最初の完了待ちの前に本書を読み、起動したら結果が届くまで待つ。起動より先に読むのは、`REPL` も `exec` も使えないと subagent の起動の引数が変わるため。何も届いていない確認も、1 回ごとに会話全体を読み直すので、空の確認を重ねずに、使える tool に当たる下の節の形で待つ。

以下の節の「報告」には、background に回したコマンドの完了の通知も含む。

途中経過だけの報告は届いたことに数えず、本文が後から届くかを完了通知で見分ける。

- 相手が自分の background の処理を待っている (`waiting on its own background work`) と告げれば、本文は後から届くので待ち続ける
- 相手が終わった (`finished`) か失敗したと告げて本文が無ければ、相手は報告を返さずに止まったものとして、待たせた手順の扱いに進む

## subagent として動くとき

- 待つために turn を終えない — 途中経過が最終報告として起動元へ渡る
- 1 回の待ち (tool の呼び出しと、その中の sleep や polling の loop) は 240 秒以内に戻す — subagent の prompt cache は 5 分で切れる
- 4 分を超えうるコマンドは、前景で最後まで待たない。`REPL` の呼び出しが終了を待たずに戻る (`Poll` を使える) なら、下の `Poll` の手順で待つ。終了まで戻らないなら `$` に `.timeout(240000)` を付ける。戻り値に `running` があるときだけ `taskId` と `outputPath` を控えて完了の通知を待つ (拒否されたか終わっていれば通知は来ない)。`exec` で走らせるときは、下の「`exec` と `wait` を使うとき」の形で待つ
- hook か repo の規範がコマンドの timeout を決めていれば、その値を付ける
- background に回せない環境と、待ちを区切れないコマンド (決まった timeout が 240000 を超え、呼び出しが終了まで戻らないものなど) は、240 秒の例外として終了まで待つ

## `Poll` を使えるとき

`Poll` は 1 つの応答で 1 本だけ呼ぶ — 並べて呼ぶと、先に呼んだ分が空で返る。subagent は 1 を飛ばして 2 から始める — `Poll` だけの呼び出しは、戻るまでの長さを決められない。

1. `Poll` で待つ。空 (`(no pending events)`) で即座に返ったら、呼び直さずに 2 へ進む
2. `REPL` で `await sleep(<ミリ秒>)` を 1 本走らせ、その後の `Poll` で待つ。ミリ秒と `REPL` の tool 引数 `timeout` は次の値にする。main の会話は 590000 と 600000、subagent は 240000 と 300000 (`timeout` を渡さないと 30 秒で切れる)。報告が届くと、sleep の途中でも `Poll` が戻る
3. 待つ報告が残っている間に `Poll` が戻ったら、sleep が走っていれば sleep を足さずに `Poll` だけを呼び直し、終わっていれば 2 に戻る
4. 待ちを終えるときは、報告がそろっていなくても、`running()` のうち自分が起こした sleep だけを `abort()` で止める

## `Poll` を使えず、`REPL` を使えるとき

報告は、待ちの呼び出しが戻った後に届く。`REPL` で `await sleep(240000)` を 1 本、tool 引数に `timeout: 300000` を渡して走らせ、待つ報告が届くまで繰り返す。

## `exec` と `wait` を使うとき

下の `240000` は、そのままの値で渡す。短くすると、空で返る回が増える。

- コマンドは、`exec` の script 1 本の中で、終了か期限まで待つ。`write_stdin` は前の呼び出しより後の出力だけを返すので、返るたびに `text` に出す

  ```js
  // @exec: {"yield_time_ms": 240000}
  const deadline = Date.now() + 3600000; // 手順が別の期限を持てば置き換える
  let r = await tools.exec_command({cmd: "<コマンド>", yield_time_ms: 30000});
  text(r.output);
  while (r.session_id !== undefined && Date.now() < deadline) {
    const ms = Math.max(5000, Math.min(240000, deadline - Date.now()));
    r = await tools.write_stdin({session_id: r.session_id, chars: "", yield_time_ms: ms});
    text(r.output);
  }
  text(r.session_id === undefined ? r.exit_code : "session_id: " + r.session_id);
  ```

- `exec` が `Script running with cell ID` で返ったら、`wait` に `yield_time_ms: 240000` を渡して待つ
- 起こした agent の報告は、`wait_agent` に `timeout_ms: 240000` を渡して待つ

## `REPL` も `exec` も使えないとき

コマンドは前景で走らせて終了まで待つ。この節の待ち方には、subagent の 240 秒の上限を当てない。

Agent tool に `run_in_background: false` を渡して起動し、tool の戻りか、戻りが案内する別の message で報告を受ける。戻りが途中経過だけなら、相手が残した background の処理は止められていて本文は後から届かないので、冒頭の、報告を返さずに止まった相手に当たる。Bash の長い `sleep` は host が拒否するので使わない。

## 待つ時間の上限

上限を当てるのは、`exec` と `wait` で待つときと、待たせた手順が当てると書いたとき。ほかの待ちには本節を当てない。

- 期限は起動する時に決める。起動から 60 分後とし、待たせた手順が別の期限を持つか、期限を持たずに待つ相手 (人の答え、CL を受け持つ担当など) を定めていれば、それに従う
- 1 回の待ちは、上の節の長さと、期限までの残りの短いほうにする
- 期限が来たら待ちの呼び出しをやめ、相手の処理は止めない。相手の終了とは扱わず、結果は未確定として、識別子 (`session_id`・cell ID・agent id)・途中の出力・再開の条件 (何を確かめれば終わったと分かるか) を返す。手順に扱いが無ければ、人に (subagent なら最終報告で起動元に) 返す
- 相手の終了を確かめるまで、同じ処理の起動し直し・同じ作業ツリーへの書き込み・CL の ready 化をしない
- 終了まで戻らない呼び出し (前景の起動、待ちを区切れないコマンド) は期限で切れない。上限を当てる待ちで使うときは、呼び出しと同じメッセージに「上限を守れない」と書く
