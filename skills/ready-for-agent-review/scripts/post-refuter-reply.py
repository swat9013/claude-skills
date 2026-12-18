#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""refuter の返答を、transcript の観測 (named query `last-reply`) または redact-reply の成果物から logbook の行へ逐語で写し、行の番号を stdout へ出す。

    post-refuter-reply.py <logbook> --artifact <伏せ字処理済みの成果物> --candidate <候補の id> [--refuter-id <担当の識別子>]

refuter は読み取り専用で logbook に書けないので、親が打ち直さずに済むよう、この script が返答の本文を行にする。
成果物の `reply` は、観測が成果物に写すほかの列と同じ伏せ方で、既知の秘密の形に当たる文字列 (形は last-reply の data contract) を `***` に伏せた本文で、
行の逐語はその伏せ字のうえでの逐語になる (伏せ字を戻さず、手を加えない)。
行は書き手 `refuter` から宛先 `reviewer` への `reply` で、header は `{"candidate": <候補の id>, "agent_id": <agent id>}`。報告 file 由来なら agent_id の代わりに source と必須の refuter_id を載せる。
書き込みは host に入れた `logbook` の CLI (`logbook post`) で行う。
logbook は書き手 `reviewer` と `refuter` を持つ (呼び出し元が先に作る)。出力は `refuter:<番号>` の 1 行。

exit code: 0 = 写した / 1 = 成果物が 1 行の返答を持たないか、logbook に書けないか、`logbook` の CLI が無いか `logbook version` の
contract が 1 でない (理由を stderr。行は書かない) / 2 = 引数の誤り。

invariant:

1. 行の本文は成果物の `rows[0].reply` と逐語で同じ (整形・切り詰めをしない)
2. 成果物の行が 1 つでない・`reply` が文字列でないときは、行を書かずに exit 1 (返答の代わりを作らない)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

WRITER = "refuter"
READER = "reviewer"
CONTRACT = 1
INSTALL = "契約の版 1 の logbook の CLI が要る (https://github.com/swat9013/logbook の release のうち、logbook version の contract が 1 のものを入れる)"


class ArtifactError(Exception):
    pass


class LogbookError(Exception):
    pass


def require_logbook() -> None:
    """`logbook version` の contract が CONTRACT かを確かめる。CLI が無いか版が違えば、導入の案内で LogbookError。"""
    try:
        out = subprocess.run(["logbook", "version"], capture_output=True, text=True)
    except FileNotFoundError as e:
        raise LogbookError(INSTALL) from e
    try:
        contract = json.loads(out.stdout).get("contract") if out.returncode == 0 else None
    except (json.JSONDecodeError, AttributeError):
        contract = None
    if contract != CONTRACT:
        raise LogbookError(f"logbook の CLI の契約の版が {CONTRACT} でない (今の版: {contract})。{INSTALL}")


def post(db: Path, body: str, header: dict) -> str:
    """`logbook post` で返答の行を書き、行の番号を返す。"""
    require_logbook()
    with tempfile.TemporaryDirectory() as d:
        body_file, header_file = Path(d) / "body", Path(d) / "header.json"
        body_file.write_text(body, encoding="utf-8")
        header_file.write_text(json.dumps(header, ensure_ascii=False), encoding="utf-8")
        argv = ["logbook", "post", str(db), "--from", WRITER, "--to", READER, "--kind", "reply",
                "--file", str(body_file), "--header-file", str(header_file)]
        try:
            out = subprocess.run(argv, capture_output=True, text=True)
        except FileNotFoundError as e:
            raise LogbookError(INSTALL) from e
    if out.returncode != 0:
        reason = out.stderr.strip().splitlines()[-1] if out.stderr.strip() else f"exit {out.returncode}"
        raise LogbookError(f"logbook に書けない ({reason})")
    return json.loads(out.stdout)["ref"]


def read_reply(artifact: Path) -> tuple[dict[str, str], str]:
    """(出典, 返答の本文)。"""
    try:
        data = json.loads(artifact.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArtifactError(f"成果物を読めない ({artifact}: {e})") from e
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ArtifactError(f"成果物の rows が 1 行でない ({artifact})")
    reply, agent_id = rows[0].get("reply"), rows[0].get("agent_id")
    if agent_id is None and data.get("contract") == {"source": "report-file"}:
        if isinstance(reply, str) and reply.strip():
            return {"source": "report-file"}, reply
        raise ArtifactError("報告の本文がない")
    if not isinstance(reply, str) or not isinstance(agent_id, str):
        raise ArtifactError(f"成果物の行の reply か agent_id が文字列でない ({artifact})")
    return {"agent_id": agent_id}, reply


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("logbook", type=Path)
    p.add_argument("--artifact", type=Path, required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--refuter-id")
    args = p.parse_args(argv)
    try:
        source, reply = read_reply(args.artifact)
        if "agent_id" not in source:
            if not args.refuter_id or not args.refuter_id.strip():
                raise ArtifactError("報告 file には --refuter-id が要る")
            source["refuter_id"] = args.refuter_id
        elif args.refuter_id is not None:
            raise ArtifactError("agent id のある成果物には --refuter-id を付けない")
        ref = post(args.logbook, reply, {"candidate": args.candidate, **source})
    except (ArtifactError, LogbookError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(ref)
    return 0


if __name__ == "__main__":
    sys.exit(main())
