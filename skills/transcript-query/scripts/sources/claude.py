"""Claude Code の設定ディレクトリと transcript の adapter。"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from named_query import Stopped
from sources.base import TranscriptSource


def config_dir() -> Path:
    """呼び出し時の Claude Code の利用者設定の置き場。"""
    # --lake で指定した退避先の隣に記録時の設定があるとは限らないので、呼び出し時の設定を使う。
    configured = os.environ.get("CLAUDE_CONFIG_DIR")
    if configured:
        return Path(configured).absolute()
    return (Path.home() / ".claude").absolute()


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
    # 未読の判定で本文と別の欄を同時に解釈する。4 並列だと大きな行が続くときに 4 GB を超える。
    threads=2,
    product="Claude Code",
    transcript_noun="transcript",
    default_lake=lambda: config_dir() / "projects",
    resolve_session=_session_transcript,
    detects_runtime=lambda: os.environ.get("CLAUDECODE") == "1",
    help_text=(
        '既定の lake は $CLAUDE_CONFIG_DIR/projects/ (未設定・空なら ~/.claude/projects/)。'
        'session-reads は main とその subagent の Read を調べる。'
        'error と user-reject を除き、結果の record が無い Read は数える。'
    ),
    variables=lambda: {"record_structure": record_structure(SOURCE.schema()["record"])},
)
