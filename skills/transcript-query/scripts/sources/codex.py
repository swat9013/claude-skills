"""Codex の rollout (`$CODEX_HOME/sessions/`) の adapter。"""

from __future__ import annotations

import os
from pathlib import Path

from sources.base import TranscriptSource

SOURCE = TranscriptSource(
    name="codex",
    product="Codex",
    transcript_noun="rollout",
    default_lake=lambda: Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser() / "sessions",
    queries=frozenset({"human-words", "scan-prompts", "select-prompt-candidates"}),
)
