"""Claude Code の transcript (`~/.claude/projects/`) の adapter。"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from named_query import Stopped
from sources.base import TranscriptSource


def record_structure(entries: list[dict]) -> str:
    """json_transform に渡す列の宣言。入れ子を持つ top の key は JSON のまま受ける。"""
    structure: dict[str, str] = {}
    for entry in entries:
        top, _, rest = entry["path"].partition(".")
        declared = entry["type"]
        structure[top] = "JSON" if rest else (declared[0] if isinstance(declared, list) else declared)
    return json.dumps(structure)


def _session_transcript(lake: Path, session_id: str) -> str:
    """session id に当たる main の transcript の path。当たる file が 1 つに決まらなければ、どれの session か決めずに止まる。"""
    if not re.fullmatch(r"[A-Za-z0-9-]+", session_id):
        raise Stopped("bad_argument", "session id は英数字と - だけで渡してください")
    found = sorted(lake.glob(f"*/{session_id}.jsonl"))
    if len(found) != 1:
        raise Stopped("bad_argument", f"session id に当たる main の transcript が lake に {len(found)} 個あり、1 つに決まりません。"
                      "渡した session id を確かめてください")
    return str(found[0])


SOURCE = TranscriptSource(
    name="claude",
    product="Claude Code",
    transcript_noun="transcript",
    default_lake=lambda: Path.home() / ".claude" / "projects",
    resolve_session=_session_transcript,
    detects_runtime=lambda: os.environ.get("CLAUDECODE") == "1",
    help_text=(
        '既定の lake は ~/.claude/projects/。session-reads は main とその subagent の Read を調べる。'
        'error と user-reject を除き、結果の record が無い Read は数える。'
    ),
    variables=lambda: {"record_structure": record_structure(SOURCE.schema()["record"])},
)
