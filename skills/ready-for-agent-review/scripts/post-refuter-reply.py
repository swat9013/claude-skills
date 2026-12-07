#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""refuter の返答を、transcript の観測 (named query `last-reply`) の成果物から logbook の行へ逐語で写し、行の番号を stdout へ出す。

    post-refuter-reply.py <logbook> --artifact <last-reply の成果物の file> --candidate <候補の id>

refuter は読み取り専用で logbook に書けないので、親が打ち直さずに済むよう、この script が返答の本文を行にする。
成果物の `reply` は、観測が成果物に写すほかの列と同じ伏せ方で、既知の秘密の形に当たる文字列 (形は last-reply の data contract) を `***` に伏せた本文で、
行の逐語はその伏せ字のうえでの逐語になる (伏せ字を戻さず、手を加えない)。
行は書き手 `refuter` から宛先 `reviewer` への `reply` で、header は `{"candidate": <候補の id>, "agent_id": <agent id>}`。
logbook は書き手 `reviewer` と `refuter` を持つ (呼び出し元が先に作る)。出力は `refuter:<番号>` の 1 行。

exit code: 0 = 写した / 1 = 成果物が 1 行の返答を持たないか、logbook に書けない (理由を stderr。行は書かない) / 2 = 引数の誤り。

invariant:

1. 行の本文は成果物の `rows[0].reply` と逐語で同じ (整形・切り詰めをしない)
2. 成果物の行が 1 つでない・`reply` が文字列でないときは、行を書かずに exit 1 (返答の代わりを作らない)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

WRITER = "refuter"
READER = "reviewer"


def _load_logbook():
    path = (Path(__file__).resolve().parent / "../../logbook/scripts/logbook.py").resolve()
    spec = importlib.util.spec_from_file_location("swat_logbook", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


logbook = _load_logbook()


class ArtifactError(Exception):
    pass


def read_reply(artifact: Path) -> tuple[str, str]:
    """(agent id, 返答の本文)。"""
    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArtifactError(f"成果物を読めない ({artifact}: {e})") from e
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ArtifactError(f"成果物の rows が 1 行でない ({artifact})")
    reply, agent_id = rows[0].get("reply"), rows[0].get("agent_id")
    if not isinstance(reply, str) or not isinstance(agent_id, str):
        raise ArtifactError(f"成果物の行の reply か agent_id が文字列でない ({artifact})")
    return agent_id, reply


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("logbook", type=Path)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--candidate", required=True)
    args = p.parse_args(argv)
    try:
        agent_id, reply = read_reply(args.artifact)
        conn = logbook.connect_standalone(args.logbook)
        try:
            n = logbook.post(conn, WRITER, READER, "reply", reply, {"candidate": args.candidate, "agent_id": agent_id})
        finally:
            conn.close()
    except (ArtifactError, logbook.LogbookError, sqlite3.Error) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{WRITER}:{n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
