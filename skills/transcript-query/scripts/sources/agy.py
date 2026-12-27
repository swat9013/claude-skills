"""Antigravity の transcript (`$ANTIGRAVITY_APP_DATA_DIR`, 既定 `~/.gemini/antigravity-cli`) の adapter。"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

from sources.base import TranscriptSource


def _default_lake() -> Path:
    # lake の外を読まずに全文の記録と conversation_summaries.db の両方を読めるよう、アプリのデータの root を使う。
    return Path(os.environ.get("ANTIGRAVITY_APP_DATA_DIR") or Path.home() / ".gemini" / "antigravity-cli").expanduser()


def _detects_runtime() -> bool:
    return bool(os.environ.get("ANTIGRAVITY_SOURCE_METADATA", "").strip()) or os.environ.get("ANTIGRAVITY_AGENT") == "1"


def _first_workspace_cwd(workspace_uris: Any) -> str:
    if not isinstance(workspace_uris, str) or not workspace_uris.strip():
        return ""
    try:
        parsed = json.loads(workspace_uris)
    except ValueError:
        return ""
    if not isinstance(parsed, list) or not parsed or not isinstance(parsed[0], str):
        return ""
    first = parsed[0]
    if not first.startswith("file://"):
        return ""
    return unquote(urlparse(first).path)


def _read_session_metadata(lake: Path) -> list[tuple[str, str, bool]]:
    """lake 直下の conversation_summaries.db を読み取り専用で開き、cwd と subagent 判定を読む。

    DB が無い・symlink・lake の外を指す・壊れている・table が無い場合は空で返す。
    """
    db_path = lake / "conversation_summaries.db"
    try:
        if db_path.is_symlink() or not db_path.is_file():
            return []
        resolved = db_path.resolve()
        if not resolved.is_relative_to(lake.resolve()):
            return []
        uri = f"file:{quote(str(resolved))}?mode=ro&immutable=1"
        with contextlib.closing(sqlite3.connect(uri, uri=True)) as conn:
            cursor = conn.execute(
                "SELECT conversation_id, workspace_uris, parent_conversation_id, nesting_depth "
                "FROM conversation_summaries"
            )
            by_id: dict[str, tuple[str, bool]] = {}
            for conversation_id, workspace_uris, parent_id, nesting_depth in cursor.fetchall():
                if not isinstance(conversation_id, str) or not conversation_id:
                    continue
                cwd = _first_workspace_cwd(workspace_uris)
                is_agent = bool(isinstance(parent_id, str) and parent_id.strip()) or (
                    isinstance(nesting_depth, int) and nesting_depth > 0
                )
                prev = by_id.get(conversation_id)
                if prev is None:
                    by_id[conversation_id] = (cwd, is_agent)
                else:
                    by_id[conversation_id] = (prev[0] or cwd, prev[1] or is_agent)
            return [(cid, cwd, is_agent) for cid, (cwd, is_agent) in by_id.items()]
    except (OSError, sqlite3.Error):
        return []


def _prepare_connection(con: Any, lake: Path) -> None:
    rows = _read_session_metadata(lake)
    con.execute(
        "CREATE TEMP TABLE lake_agy_session_meta AS "
        "SELECT unnest(?::VARCHAR[]) AS session_id, unnest(?::VARCHAR[]) AS cwd, unnest(?::BOOLEAN[]) AS is_agent",
        [[r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]],
    )


SOURCE = TranscriptSource(
    name="agy",
    product="Antigravity",
    transcript_noun="transcript",
    default_lake=_default_lake,
    prepare_connection=_prepare_connection,
    queries=frozenset({"human-words", "scan-prompts", "select-prompt-candidates", "session-reads"}),
    detects_runtime=_detects_runtime,
    read_instruction=(
        "read_file tool で対象 file ごとに絶対 path を指定し、行範囲やバイト位置の指定を付けずに全文を読む。"
        "出力が途中で切り詰められた場合は未完了となる。"
    ),
    help_text=(
        "既定の lake は $ANTIGRAVITY_APP_DATA_DIR (既定 ~/.gemini/antigravity-cli) 以下の "
        "brain/<conversation-id>/.system_generated/logs/transcript_full.jsonl。\n"
        "使用例: --source agy named session-reads --param session_id=current --consumer declared-principles\n"
        "session-reads は名指しした main または子 1 件だけを読み、同じ記録内の成功結果と照合する。"
        "行範囲・バイト位置の指定や切り詰め出力、結果の対応付けが曖昧な呼び出しは成功に数えない。\n"
        "human-words は main の発話だけを返す。cwd と subagent 判定は lake 直下の conversation_summaries.db から"
        "任意で読み取り専用取得し、無い場合は空の cwd・main として扱う。\n"
        "ad-hoc に claude.sql の view は無い。入力 token はキャッシュ読取と別計上で、キャッシュ作成の列は未対応で常に 0。"
    ),
    current_session_id=lambda: os.environ.get("ANTIGRAVITY_CONVERSATION_ID"),
)
