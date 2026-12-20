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
    queries=frozenset({"human-words", "scan-prompts", "select-prompt-candidates", "session-reads"}),
    detects_runtime=lambda: bool(os.environ.get("CODEX_TOOL_CALL_ID", "").strip()),
    read_instruction=(
        "対象 file ごとに単独の cat で読み、絶対 path 全体を shell の単一引用符で囲む。"
        "例: cat '/absolute path/日本語.md'。exec の JavaScript tool では 1 file ずつ "
        """text(await tools.exec_command({"cmd":"cat '/absolute path/日本語.md'"})) を実行する。"""
        '出力が途中で切れたら、次の 2 行で同じ file を読み直す。\n'
        '// @exec: {"max_output_tokens": 30000}\n'
        """text(await tools.exec_command({"cmd":"cat '/absolute path/日本語.md'"}))"""
        "\n"
        "単一引用符や改行を含む path はこの形では扱えない。"
    ),
    help_text=(
        '既定の lake は $CODEX_HOME/sessions/ (既定 ~/.codex/sessions/) 以下の rollout-*.jsonl。\n'
        '使用例: --source codex named session-reads --param session_id=current --consumer declared-principles\n'
        'session-reads は名指しした main または子 1 件だけを読み、同じ記録内の成功結果と照合する。'
        'ID や読み取りを一意に照合できなければ停止する。\n'
        'human-words は main の発話だけを返す。入力の写しや既知の注入文を除くが、自動で送った依頼も入りうる。'
        '同じ発話の二重記録か決めきれないときは多く数える。\n'
        'ad-hoc に claude.sql の view は無い。子は独自の session id を持つ。入力 token はキャッシュ読取を含まず、'
        '出力 token は推論 token を含まない。キャッシュ作成の列は未対応で常に 0。'
    ),
    current_session_id=lambda: os.environ.get("CODEX_THREAD_ID"),
)
