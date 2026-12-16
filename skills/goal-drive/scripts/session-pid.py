"""goal を進めるセッションの process が残っているかを確かめる。待ち・dashboard・CL の見張りが module として読む。

3 つは hc の子の terminal で動き、その terminal の親は goal を進めるセッションの process ではなく、それを起こした shell の
terminal である。セッションが終わって shell が残ると、hc は子を止めない。そこで 3 つは起動の引数 `--session-pid` に
セッションの process の pid (Bash tool の `$PPID`) を受け、その process が無くなったら自分で終わる。
"""

from __future__ import annotations

import os
import sys


def alive(pid: int) -> bool:
    """pid の process が残っていれば true。signal を送る権限が無いだけの process (PermissionError) も残っているとする。"""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def announce_gone(pid: int) -> None:
    """pid の process が無いので終わる理由を stderr に出す。終わる 3 つが同じ文を出す。"""
    print(f"goal を進めるセッション (pid {pid}) が無いので終わる", file=sys.stderr, flush=True)
