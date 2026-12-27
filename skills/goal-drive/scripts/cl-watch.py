#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""hc の子の terminal で、open の CL の状態を見張り、merged か closed になった CL があれば終わる。

goal を進めるセッションが hc の子の terminal (`hc run --bg`) で起こし、終わった知らせ (hc の exit の note) でセッションを起こす。見張りは状態を goal の
記録に書かず、何が変わったかの扱いは起きたセッションが tracker を引き直して決める。CL の状態の取得コマンドと取得結果の読み方は
同じディレクトリの cl-state.py (`command` と同じコマンド・`normalize` と同じ鍵) を module として読んで使う。

- `cl-watch.py --tracker <gh|glab> --repo <CL の repo> --session-pid <pid> <番号>...`: 60 秒待ってから
  CL を 1 本ずつ引くことを繰り返す。merged か closed の CL があれば `<番号> <merged|closed>` を 1 行ずつ出して exit 0 で終わる。
  どの CL も open の間と、引けなかった CL も続けて引けなかった回数が MAX_CONSECUTIVE_FAILURES に達していない間は、何も出さずに待つ。
  `--session-pid` は goal を進めるセッションの process の pid で、間隔ごとに確かめ、その process が無くなったら引かずに
  何も出さず exit 0 で終わる (理由を stderr)

exit code: 0 = merged か closed の CL があった (同じ引きで、続けて引けなかった回数が上限に達した CL があれば、その理由を stderr) か、
goal を進めるセッションの process が無くなった (CL の行を出さず、理由を stderr) /
1 = merged か closed の CL が無く、同じ CL を続けて上限の回数引けなかった (続けて引けなかった回数・引いたコマンド・理由を stderr) / 2 = 引数の誤り。

間隔は 60 秒。後片付けと同期は分単位の遅れを許せる。一時的な失敗で毎分人を呼ばず、別々の CL の失敗を足さないよう、
同じ CL で 5 回続いたら知らせる。取得は直列なので、応答が無ければ各回に CL ごとの取得時間も加わる。

invariant:

1. 最初の引きの前にも間隔だけ待つ (tracker を引けない状態が続くとき、起こし直すたびにすぐ終わって間隔より速く引かない)
2. 引けなかった CL を merged か closed と読まない。続けて引けなかった回数を CL ごとに数え、引けたら 0 に戻す。回数は見張りの
   process 1 つの中で数え、見張りを起こし直すと 0 から数え直す。上限に達した CL があれば、続けて引けなかった回数と最後の理由を
   stderr に出し、同じ引きで merged か closed の CL があればそれも出して exit 0、無ければ exit 1 で終わる
   (引けない状態が続くのを open のまま待ち続けて隠さない)。取得コマンドが FETCH_TIMEOUT のうちに戻らなければ、その CL は引けなかったものとする
3. 書くのは stdout と stderr だけで、ファイルにも goal の記録にも書かない
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cl_state = _load("swat_cl_state", HERE / "cl-state.py")
session_pid = _load("swat_session_pid", HERE / "session-pid.py")

# open の CL の状態を tracker から引く間隔 (秒)
INTERVAL = 60.0
# 取得コマンド 1 本を待つ上限の秒 (戻らない tracker で見張りが黙って止まらないため)
FETCH_TIMEOUT = 30.0
# 同じ CL を続けて引けなかったら終わる回数。上限に満たない失敗は伝えない (INTERVAL × 上限でおよそ 5 分)
MAX_CONSECUTIVE_FAILURES = 5


class FetchError(Exception):
    """CL の状態を引けなかった。message が引いたコマンドと理由。"""


def fetch(command: str) -> str:
    """取得コマンドを撃ち、CL の状態 (open / merged / closed) を返す。"""
    try:
        done = subprocess.run(shlex.split(command), capture_output=True, text=True, timeout=FETCH_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise FetchError(f"{command}: {FETCH_TIMEOUT:g} 秒のうちに戻らない") from None
    except OSError as e:
        raise FetchError(f"{command}: {e}") from e
    if done.returncode != 0:
        raise FetchError(f"{command}: exit {done.returncode}: {done.stderr.strip()}")
    try:
        data = json.loads(done.stdout)
    except json.JSONDecodeError as e:
        raise FetchError(f"{command}: JSON として読めない: {e}") from e
    if not isinstance(data, dict):
        raise FetchError(f"{command}: 最上位が object でない")
    try:
        return cl_state.normalize(data, Path(command))["state"]
    except cl_state.InputError as e:
        raise FetchError(str(e)) from e


def watch(tracker: str, repo: str, numbers: list[int], session: int) -> tuple[list[tuple[int, str]], list[str]] | None:
    """merged か closed の CL と、同じ引きで続けて引けなかった回数が上限に達した CL の理由を返す。どちらかが出た引きで返す。
    pid が session の process が無くなったら None を返す。"""
    numbers = list(dict.fromkeys(numbers))  # 同じ番号を重ねて渡されても、1 回の引きで 1 回だけ引き、1 回と数える
    commands = cl_state.commands(tracker, repo, numbers, False)
    failures = dict.fromkeys(numbers, 0)
    while True:
        time.sleep(INTERVAL)
        if not session_pid.alive(session):
            return None
        done, errors = [], []
        for n, c in zip(numbers, commands):
            try:
                state = fetch(c)
            except FetchError as e:
                failures[n] += 1
                if failures[n] >= MAX_CONSECUTIVE_FAILURES:
                    errors.append(f"続けて {failures[n]} 回: {e}")
                continue
            failures[n] = 0
            if state in ("merged", "closed"):
                done.append((n, state))
        if done or errors:
            return done, errors


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tracker", choices=["gh", "glab"], required=True)
    p.add_argument("--repo", required=True, help="CL の repo")
    p.add_argument("--session-pid", type=int, required=True, help="goal を進めるセッションの process の pid")
    p.add_argument("numbers", nargs="+", type=int, help="見張る open の CL の番号")
    a = p.parse_args(argv)
    found = watch(a.tracker, a.repo, a.numbers, a.session_pid)
    if found is None:
        session_pid.announce_gone(a.session_pid)
        return 0
    done, errors = found
    if errors:
        print(f"tracker を引けなかった: {' / '.join(errors)}", file=sys.stderr)
    for n, s in done:
        print(f"{n} {s}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
