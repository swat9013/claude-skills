"""入力元の adapter が満たす port。

adapter は入力元ごとに、既定の lake・形式の照合の宣言 (`schemas/<名前>.json`)・
読む file の選び方と生の形式を port の view へ写す SQL (`sql/<名前>.sql`)・答えられる named query を持つ。script はこの型だけを読み、
入力元の名前で分岐しない。port の view の列は `sql/common.sql` の冒頭が持つ。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

SKILL_DIR = Path(__file__).resolve().parents[2]
SQL_DIR = SKILL_DIR / "sql"
SCHEMA_DIR = SKILL_DIR / "schemas"


def _no_session(_lake: Path, _session_id: str) -> str | None:
    return None


def _noop_prepare(_con: Any, _lake: Path) -> None:
    return None


@dataclass(frozen=True)
class TranscriptSource:
    """1 つの入力元の adapter。

    `resolve_session` は session id を名指しの transcript の path へ解決する。None を返すと、SQL が
    `named_session_id` から解決する。`variables` は adapter の SQL が読む変数。`prepare_connection` は
    SQL を読む前に接続へ補助の TEMP TABLE などを載せるフック。`queries` が None なら全 named query に答える。
    `detects_runtime` は実行環境の印を調べる。継承されうるセッション ID だけでは環境を識別しない。
    `current_session_id` は現在の識別子を返す関数。識別子を取る関数を持たない adapter には呼び出し元が ID を渡す。
    """

    name: str
    product: str
    transcript_noun: str
    default_lake: Callable[[], Path]
    resolve_session: Callable[[Path, str], str | None] = _no_session
    variables: Callable[[], dict[str, Any]] = dict
    prepare_connection: Callable[[Any, Path], None] = _noop_prepare
    queries: frozenset[str] | None = None
    current_session_id: Callable[[], str | None] | None = None

    detects_runtime: Callable[[], bool] = lambda: False
    read_instruction: str = "Read tool で 対象 file の絶対 path を開き、本文を読む。"
    help_text: str = ""
    # JSON を解釈する式は chunk ごとに thread の数だけ領域を持つ。
    threads: int = 4

    @property
    def sql(self) -> Path:
        return SQL_DIR / f"{self.name}.sql"

    def schema(self) -> dict[str, list[dict]]:
        return json.loads((SCHEMA_DIR / f"{self.name}.json").read_text(encoding="utf-8"))
