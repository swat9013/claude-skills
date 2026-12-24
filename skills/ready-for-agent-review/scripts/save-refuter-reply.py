#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""refuter の返答を、transcript の観測 (named query `last-reply`) または redact-reply の成果物から候補ごとの file へ逐語で写し、その path を stdout へ出す。

    save-refuter-reply.py <返答の dir> --artifact <伏せ字処理済みの成果物> --candidate <候補の id> [--refuter-id <担当の識別子>]

refuter は読み取り専用で file を書けないので、親が打ち直さずに済むよう、この script が返答を写す。
成果物の `reply` は、観測が成果物に写すほかの列と同じ伏せ方で、既知の秘密の形に当たる文字列 (形は last-reply の data contract) を `***` に伏せた本文で、
逐語はその伏せ字のうえでの逐語になる (伏せ字を戻さず、手を加えない)。
file は `<返答の dir>/<候補の id>.json` で、中身は `{"candidate": <候補の id>, "agent_id": <agent id>, "reply": <返答の本文>}`。
報告 file 由来なら agent_id の代わりに source と必須の refuter_id を載せる。
返答の dir は呼び出し元が先に作る。候補の id は英数字で始まり、英数字と `.` `_` `-` だけから成る (file の名前になるため)。

exit code: 0 = 写した / 1 = 成果物が 1 行の返答を持たないか、候補の id の形が違うか、返答の dir が無いか、
その候補の file が既にある (理由を stderr。file は書かない) / 2 = 引数の誤り。

invariant:

1. file の `reply` は成果物の `rows[0].reply` と逐語で同じ (整形・切り詰めをしない)
2. 成果物の行が 1 つでない・`reply` が文字列でないときは、file を書かずに exit 1 (返答の代わりを作らない)
3. 既にある file を上書きしない
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CANDIDATE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class ReplyError(Exception):
    pass


def save(replies_dir: Path, candidate: str, source: dict[str, str], reply: str) -> Path:
    """返答を候補の file に書き、その path を返す。"""
    if CANDIDATE_ID.fullmatch(candidate) is None:
        raise ReplyError(f"候補の id {candidate!r} が英数字と . _ - だけの名前でない")
    path = replies_dir / f"{candidate}.json"
    content = json.dumps({"candidate": candidate, **source, "reply": reply}, ensure_ascii=False, indent=2) + "\n"
    data = content.encode("utf-8")
    try:
        with path.open("xb") as f:
            f.write(data)
    except FileExistsError as e:
        raise ReplyError(f"候補 {candidate} の返答の file が既にある ({path})") from e
    except OSError as e:
        raise ReplyError(f"返答の file を書けない ({path}: {e})") from e
    return path


def read_reply(artifact: Path) -> tuple[dict[str, str], str]:
    """(出典, 返答の本文)。"""
    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ReplyError(f"成果物を読めない ({artifact}: {e})") from e
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ReplyError(f"成果物の rows が 1 行でない ({artifact})")
    reply, agent_id = rows[0].get("reply"), rows[0].get("agent_id")
    if agent_id is None and data.get("contract") == {"source": "report-file"}:
        if isinstance(reply, str) and reply.strip():
            return {"source": "report-file"}, reply
        raise ReplyError("報告の本文がない")
    if not isinstance(reply, str) or not isinstance(agent_id, str):
        raise ReplyError(f"成果物の行の reply か agent_id が文字列でない ({artifact})")
    return {"agent_id": agent_id}, reply


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("replies_dir", type=Path)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--refuter-id")
    args = p.parse_args(argv)
    try:
        source, reply = read_reply(args.artifact)
        if "agent_id" not in source:
            if not args.refuter_id or not args.refuter_id.strip():
                raise ReplyError("報告 file には --refuter-id が要る")
            source["refuter_id"] = args.refuter_id
        elif args.refuter_id is not None:
            raise ReplyError("agent id のある成果物には --refuter-id を付けない")
        path = save(args.replies_dir, args.candidate, source, reply)
    except ReplyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
