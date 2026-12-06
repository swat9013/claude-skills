#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal を進めるセッションの session の名前を決め、goal-drive の skill の hook がその名前を session に付ける。

- `set <goal の識別子> <session id>`: 名前 `goal-drive-<goal の識別子>` を決め、置き場に session ごとの file として書いて名前を出す。
  識別子をまるごと含めるのは、日付だけが違う 2 つの goal の名前を分けるため (識別子の形の正本は SKILL.md の「goal の記録」)。
  その session に既に名前を付けていれば、書かずにその旨を出す
- `hook`: UserPromptSubmit の hook として stdin の JSON を読み、その `session_id` に決めた名前があって、まだ付けていなければ、
  `hookSpecificOutput.sessionTitle` で名前を返し、付けたことを置き場に残す。それ以外は何も出さない

置き場は `~/.local/state/swat-skills/goal-session-names/`。決めた名前は `<session id>`、付けた名前は `<session id>.named` に置く。

invariant:

1. 1 つの session に名前を付けるのは 1 回だけ (付けた後に人が付け直した名前を上書きしない)
2. 名前を決めていない session では、hook は何も出さない
3. session id は英数字と `-` だけを受ける (置き場の外の path を作らない)
4. `set` は goal の識別子の形 (`<YYYY-MM-DD>-<ASCII の語>`) でない値から名前を作らない (どの goal かを示さない名前は 1 回きりで付け直せない)
5. hook は exit 2 で終わらない (exit 2 は人の入力を止める。名前を付けられなくても goal を止めない)。失敗は exit 1 と stderr で示す。
   script が動く前の失敗 (uv が interpreter を得られないなど。uv は exit 2 で終わる) は、SKILL.md の hook の command が exit 1 に替える

exit code: 0 = 成功 / 1 = 失敗 (理由を stderr) / 2 = 引数の誤り (`set` だけ)。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PREFIX = "goal-drive-"
SESSION_ID = re.compile(r"[A-Za-z0-9-]+")
GOAL_ID = re.compile(r"\d{4}-\d{2}-\d{2}-[A-Za-z0-9-]+")


def state_dir() -> Path:
    return Path.home() / ".local" / "state" / "swat-skills" / "goal-session-names"


def session_file(session_id: str) -> Path:
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError(f"session id に使えない字を含む: {session_id!r}")
    return state_dir() / session_id


def set_name(goal_id: str, session_id: str) -> str:
    if not GOAL_ID.fullmatch(goal_id):
        raise ValueError(f"goal の識別子の形 (<日付>-<ASCII の語>) でない: {goal_id!r}")
    pending = session_file(session_id)
    named = pending.with_name(pending.name + ".named")
    if named.exists():
        return f"この session には名前を付け済み: {named.read_text(encoding='utf-8')}"
    name = PREFIX + goal_id
    pending.parent.mkdir(parents=True, exist_ok=True)
    pending.write_text(name, encoding="utf-8")
    return name


def hook(payload: str) -> str | None:
    session_id = json.loads(payload)["session_id"]
    pending = session_file(session_id)
    named = pending.with_name(pending.name + ".named")
    if named.exists() or not pending.exists():
        return None
    name = pending.read_text(encoding="utf-8")
    pending.rename(named)
    return json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": name}}, ensure_ascii=False)


def main(argv: list[str]) -> int:
    if argv[:1] == ["hook"]:
        try:
            out = hook(sys.stdin.read())
        except Exception as e:  # noqa: BLE001 - hook は exit 2 にせず exit 1 で失敗を示す (invariant 4)
            print(f"goal-drive の session の名前を付けられない: {e}", file=sys.stderr)
            return 1
        if out is not None:
            print(out)
        return 0
    parser = argparse.ArgumentParser(description="goal を進めるセッションに付ける名前を決める")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set", help="名前を決めて置き場に書く")
    s.add_argument("goal_id", help="goal の識別子")
    s.add_argument("session_id", help="この session の id")
    args = parser.parse_args(argv)
    try:
        print(set_name(args.goal_id, args.session_id))
    except (ValueError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
