#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""subagent の最後の返答を、transcript の観測 (named query `last-reply`) の成果物から file へ逐語で写す。

    copy-reply.py <last-reply の成果物の file> --out <写す先の file>

親が CL エージェントの最終報告を次の起動の入力へ渡すとき、本文を打ち直さずに済むよう、この script が返答の本文を file にする。
成果物の `reply` は、観測が既知の秘密の形に当たる文字列を `***` に伏せた本文で、写しはその伏せ字のうえでの逐語になる。
写す先の file が既にあれば上書きする (同じ成果物から写し直しても同じ中身になる)。出力は写した file の絶対 path の 1 行。

exit code: 0 = 写した / 1 = 成果物が 1 行の返答を持たないか、写す先に書けない (理由を stderr。file は書かない) / 2 = 引数の誤り。

invariant:

1. 写した file の中身は成果物の `rows[0].reply` と逐語で同じ (整形・切り詰めをしない)
2. 成果物の行が 1 つでない・`reply` が文字列でないときは、file を書かずに exit 1 (返答の代わりを作らない)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class ArtifactError(Exception):
    pass


def read_reply(artifact: Path) -> str:
    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArtifactError(f"成果物を読めない ({artifact}: {e})") from e
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ArtifactError(f"成果物の rows が 1 行でない ({artifact})")
    reply = rows[0].get("reply")
    if not isinstance(reply, str):
        raise ArtifactError(f"成果物の行の reply が文字列でない ({artifact})")
    return reply


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("artifact", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        reply = read_reply(args.artifact)
        args.out.write_text(reply, encoding="utf-8")
    except (ArtifactError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(args.out.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
