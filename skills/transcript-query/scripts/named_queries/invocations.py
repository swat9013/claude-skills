"""skill / agent / MCP tool の invocation 実績の mart。

lake の呼出しと install 済みの分母を突き合わせ、提示の分母・token 経済・決定的ルールの候補までを 1 行に載せる。
bucket は確定しない — 出すのは候補と導出過程と未判定の条件までで、確定は呼び出し元が持つ。

invariant:
1. 数えるのは観測窓の中の record だけ (時刻の無い record は窓の中に数える)
2. subagent の transcript の呼出しは数えない (母集団は main)
3. 無関係な Read と、分母に無い組み込みの slash は skill の呼出しに数えない
4. `select:Bash` のような誤 invoke の prefix を plugin の分母に生やさない
5. 提示と呼出しは MCP server の表記が違っても join する
6. rule は候補までで bucket を確定しない
7. 編集だけの session も sessions に載せ、2 つの ts 欄は同じ表記で出す
8. 注入字数は find-invocations と同じ view で判定し、本文の入らない Read の経路は字数に数えない
9. body_changed_at を渡さなければ、返り値は注入字数と本文の変更の欄を持たない
"""

from __future__ import annotations

import collections
import dataclasses
import datetime as dt
import json
import re
from collections.abc import Callable, Collection
from pathlib import Path

from named_queries import _invocation_denominators as denominators
from named_query import REINVOCATION_NOTICE_READING, NamedQuery, QueryRun, SkillCall, Stopped, reinvocation_notice_unverified
from sources import claude

# 総 invocation がこれ未満なら、個別の 0 件を「使われていない」と読める母数が無い
SUFFICIENT_THRESHOLD = 30
EXCERPT_MAX_PER_UNIT = 3
EXCERPT_TEXT_LIMIT = 200

MCP_NAME_RE = re.compile(r"^mcp__(.+?)__(.+)$")
MCP_NAME_UNSAFE_RE = re.compile(r"[^A-Za-z0-9_-]")
SKILL_LOAD_CHANNELS = ("skill_tool", "command", "read")
# 本文の record が呼出しを指す経路。Read した SKILL.md は tool_result に入るので本文の record を持たない
SKILL_BODY_CHANNELS = ("skill_tool", "command")
CODE_EDIT_TOOLS = frozenset({"Edit", "MultiEdit", "Write", "NotebookEdit"})
PLAN_MODE_TOOLS = frozenset({"EnterPlanMode"})

# 分母の unit 型は units の unit 型と揃える。揃えないと分子と分母を join できない。
PRESENTED_UNIT_TYPE = {"skill_listing": "skill", "mcp_instructions_delta": "mcp_server",
                       "agent_listing_delta": "agent", "deferred_tools_delta": "deferred_tool"}
# plugin を名指しする提示は無いので、plugin の提示は配下の skill の提示から導く
PRESENTED_UNIT_TYPES = ("skill", "mcp_server", "agent", "deferred_tool", "plugin")
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")

IN_WINDOW = "(ts_epoch IS NULL OR ts_epoch BETWEEN $since AND $until)"
TOOL_USES = f"""
SELECT lake_project_dir(path) AS project_dir, path, line_seq, block_no, tool, body_key,
       unit_id, lake_bare_skill(unit_id) AS bare_unit_id, target_path, input_excerpt,
       outcome_base AS outcome, attribution_skill, session_id, ts, ts_epoch
FROM lake_tool_outcome
WHERE {IN_WINDOW} AND (tool IN ('Skill', 'Agent', 'Read') OR starts_with(tool, 'mcp__'))
"""
SLASHES = f"""
SELECT lake_project_dir(path) AS project_dir, path, line_seq, body_key, command_name,
       lake_bare_skill(command_name) AS bare_command, session_id, ts, ts_epoch
FROM lake_slash_invocation WHERE {IN_WINDOW}
"""
# 窓の前の呼出しは、窓の呼出しが 2 回目以降かを決めるためだけに引く (本文と通知は窓の呼出しの分だけを読む)
PRIOR_SKILL_TOOL_CALLS = """
SELECT path, unit_id, lake_bare_skill(unit_id) AS bare_unit_id FROM lake_tool_use
WHERE ts_epoch < $since AND tool = 'Skill' AND list_contains($paths, path)
"""
PRIOR_SLASH_CALLS = """
SELECT path, command_name, lake_bare_skill(command_name) AS bare_command FROM lake_slash_invocation WHERE ts_epoch < $since AND list_contains($paths, path)
"""
USER_TEXTS = f"SELECT path, line_seq, text_blocks FROM lake_user_prompt WHERE {IN_WINDOW} AND len(text_blocks) > 0"
TOOL_SESSIONS = f"""
SELECT tool, session_id, min(ts_epoch) AS first_ts_epoch
FROM lake_tool_use WHERE {IN_WINDOW} AND tool <> '' GROUP BY tool, session_id
"""
LISTING_SESSIONS = f"""
SELECT DISTINCT session_id FROM lake_attachment
WHERE {IN_WINDOW} AND attachment_type = 'skill_listing' AND session_id <> ''
"""
PRESENTED = f"""
SELECT attachment_type, unit_name, session_id, ts FROM lake_presented_name WHERE {IN_WINDOW} AND session_id <> ''
"""
USAGE = f"""
SELECT attribution_skill, {', '.join(USAGE_KEYS)} FROM lake_assistant_usage WHERE {IN_WINDOW}
"""

RULE_UNIT_TABLE = "invocation_rule_unit"
BUCKET_CANDIDATES = {"skill": "delete-candidate-pending", "mcp_server": "disconnect-candidate-pending",
                     "plugin": "uninstall-candidate-pending"}
DENOMINATOR_KEYS = {"skill": "skills", "mcp_server": "mcp_servers", "plugin": "plugins"}


@dataclasses.dataclass(frozen=True)
class Invocation:
    unit_type: str  # skill / agent / mcp_tool
    unit_id: str
    session_id: str
    timestamp: str
    ts_epoch: float | None  # 順序の判定に使う。表示は timestamp
    project_dir: str
    user_prompt: str
    tool_input: str
    outcome: str
    attribution_skill: str | None
    channel: str = "skill_tool"  # skill の unit だけ意味を持つ
    path: str = dataclasses.field(kw_only=True)
    body_key: str = dataclasses.field(kw_only=True)  # 本文の record が親に持つ値。SKILL_BODY_CHANNELS の skill の呼出しだけが持つ
    bare_id: str = dataclasses.field(kw_only=True, default="")  # 接頭辞を外した名前。SKILL_BODY_CHANNELS の skill の呼出しだけが持つ


def _parse_mcp_name(name: str) -> tuple[str, str] | None:
    match = MCP_NAME_RE.match(name)
    return (match.group(1), match.group(2)) if match else None


def _normalize_mcp_server(name: str) -> str:
    """MCP server の表記の差を吸収した join の key。

    提示 (`claude.ai Slack`) と呼出し (`claude_ai_Slack`) で表記が違い、plugin 同梱の server も区切りが違う。
    tool の名前は英数字・`_`・`-` の外の文字をすべて `_` にし、`claude.ai ` で始まる server だけはさらに続く `_` を
    1 つに畳んで両端の `_` を落とすので、同じ写しを当てる。揃えないと毎日呼ばれている server が「提示されたが
    0 呼出」に見える。
    """
    normalized = MCP_NAME_UNSAFE_RE.sub("_", name)
    return re.sub(r"_+", "_", normalized).strip("_") if name.startswith("claude.ai ") else normalized


def _plugin_of_skill(skill_id: str, plugin_ids: Collection[str]) -> str | None:
    """skill id の namespace が登録済みの plugin なら、その名前。"""
    prefix, separator, _ = skill_id.partition(":")
    return prefix if separator and prefix in plugin_ids else None


def _bundled_tool_resolver(plugin_ids: Collection[str],
                           bundled: dict[str, set[str]]) -> Callable[[str], set[str]]:
    """MCP tool の名前 → それを同梱する plugin の名前の集合。

    tool の名前は `mcp__plugin_<plugin>_<server>__<tool>` で plugin と server の境が `_` なので、`foo` と
    `foo_bar` の両方に前方一致しうる。同梱の server の名前が tool の server に当たれば、その名前を同梱する plugin の全部
    (正規化で別の plugin の名前と重なれば複数) と、同梱の server の名前が分からない plugin のうち前方一致するものに数える。
    当たらなければ前方一致する plugin の全部に数える — 使われた plugin を 0 件に見せて uninstall の候補にしない。
    """
    owners: dict[str, set[str]] = collections.defaultdict(set)
    for plugin_id, servers in bundled.items():
        for server in servers:
            owners[_normalize_mcp_server(f"plugin:{plugin_id}:{server}")].add(plugin_id)

    def prefixed(tool_id: str, candidates: Collection[str]) -> set[str]:
        return {plugin_id for plugin_id in candidates
                if tool_id.startswith(f"mcp__plugin_{_normalize_mcp_server(plugin_id)}_")}

    def plugins_of(tool_id: str) -> set[str]:
        parsed = _parse_mcp_name(tool_id)
        if parsed and parsed[0] in owners:
            return owners[parsed[0]] | prefixed(tool_id, set(plugin_ids) - set(bundled))
        return prefixed(tool_id, plugin_ids)

    return plugins_of


def _earliest(*epochs: float | None) -> float | None:
    known = [epoch for epoch in epochs if epoch is not None]
    return min(known) if known else None


def _epoch_to_iso(epoch: float | None) -> str | None:
    if epoch is None:
        return None
    # 小数部の桁を揃える。省くと文字列の大小が時刻の前後と逆になる組が出る
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _skill_resolver(skills: list[dict]) -> tuple[set[str], Callable[[str], str | None]]:
    """分母の skill id と、Read した path → skill id の関数。

    symlink の配置は 2 つの表記で読まれるので両方を持つ。plugin の skill は、窓の中で更新された版や別の置き場の
    path でも読まれるので、plugin の名前を含む path の下の同じ相対 path を同じ skill と読む。
    """
    md_paths: dict[str, str] = {}
    plugin_tails: list[tuple[str, str, str]] = []
    for skill in skills:
        md_paths[skill["skill_md"]] = md_paths[str(Path(skill["skill_md"]).resolve())] = skill["id"]
        # manifest は install 先の外を指せるので、その skill は完全一致だけで読む
        if skill["plugin"] and Path(skill["skill_md"]).is_relative_to(skill["install_path"]):
            tail = "/" + str(Path(skill["skill_md"]).relative_to(skill["install_path"]))
            plugin_tails.append((tail, f"/{skill['plugin']}/", skill["id"]))

    def skill_of_read(path: str) -> str | None:
        if path in md_paths or not path.endswith("/SKILL.md"):
            return md_paths.get(path)
        return next((skill_id for tail, plugin_dir, skill_id in plugin_tails
                     if path.endswith(tail) and plugin_dir in path), None)

    return {skill["id"] for skill in skills}, skill_of_read


def _slash_skill_id(command: str, known_ids: set[str]) -> str | None:
    """namespace を持つ名前は plugin の skill と確定する。無い名前は分母にあるときだけで、組み込みの slash を落とす。"""
    return command if ":" in command or command in known_ids else None


def _user_excerpt(text_blocks: list[str]) -> str:
    """人が読める本文の抜粋。tag で始まる block (slash の展開を含む) は読まない。"""
    return " ".join(block for block in text_blocks if not block.startswith("<")).strip()[:EXCERPT_TEXT_LIMIT]


def _collect_invocations(run: QueryRun, known_ids: set[str],
                         skill_of_read: Callable[[str], str | None]) -> list[Invocation]:
    """3 つの系列を file の行の順に並べ、直前の user turn の抜粋を添えて呼出しの列にする。"""
    tool_uses = run.select(TOOL_USES)
    events = [(row["path"], row["line_seq"], 0, "user", row) for row in run.select(USER_TEXTS)]
    events += [(row["path"], row["line_seq"], 0, "slash", row) for row in run.select(SLASHES)]
    events += [(row["path"], row["line_seq"], row["block_no"], "tool_use", row) for row in tool_uses]
    events.sort(key=lambda event: event[:3])

    invocations: list[Invocation] = []
    last_prompt = ""
    current_file = None
    for path, _, _, kind, row in events:
        if path != current_file:
            current_file, last_prompt = path, ""
        if kind == "user":
            last_prompt = _user_excerpt(row["text_blocks"]) or last_prompt
        elif kind == "slash":
            skill_id = _slash_skill_id(row["command_name"], known_ids)
            if skill_id is not None:
                invocations.append(Invocation(
                    "skill", skill_id, row["session_id"], row["ts"], row["ts_epoch"], row["project_dir"],
                    f"/{row['command_name']}"[:EXCERPT_TEXT_LIMIT], "", "success", None, "command", path=path,
                    body_key=row["body_key"], bare_id=row["bare_command"]))
        else:
            unit = _tool_unit(row, skill_of_read)
            if unit is not None:
                body_key = row["body_key"] if unit[0] == "skill" and unit[2] in SKILL_BODY_CHANNELS else ""
                invocations.append(Invocation(
                    unit[0], unit[1], row["session_id"], row["ts"], row["ts_epoch"], row["project_dir"], last_prompt,
                    row["input_excerpt"], row["outcome"], row["attribution_skill"] or None, unit[2], path=path,
                    body_key=body_key, bare_id=row["bare_unit_id"] if body_key else ""))
    return invocations


def _tool_unit(row: dict, skill_of_read: Callable[[str], str | None]) -> tuple[str, str, str] | None:
    """tool_use を unit へ振り分ける。無関係な Read と識別の無い呼出しは None。"""
    tool = row["tool"]
    if tool == "Skill":
        unit = ("skill", row["unit_id"], "skill_tool")
    elif tool == "Agent":
        unit = ("agent", row["unit_id"], "skill_tool")
    elif tool == "Read":
        unit = ("skill", skill_of_read(row["target_path"]), "read")
    else:
        unit = ("mcp_tool", tool, "skill_tool")
    return unit if unit[1] else None


def _session_attributes(tool_sessions: list[dict]) -> dict[str, dict]:
    attributes: dict[str, dict] = collections.defaultdict(
        lambda: {"has_code_edit": False, "has_plan_mode": False, "first_code_edit_epoch": None})
    for row in tool_sessions:
        if row["tool"] in CODE_EDIT_TOOLS:
            session = attributes[row["session_id"]]
            session["has_code_edit"] = True
            session["first_code_edit_epoch"] = _earliest(session["first_code_edit_epoch"], row["first_ts_epoch"])
        if row["tool"] in PLAN_MODE_TOOLS:
            attributes[row["session_id"]]["has_plan_mode"] = True
    return attributes


def _sessions_section(invocations: list[Invocation], attributes: dict[str, dict]) -> list[dict]:
    """skill の呼出しを持つ session と、coverage の分母になる session (コード編集・plan mode) を載せる。

    編集して skill を呼ばなかった session は coverage の未遵守の側で、落とすと分母が分子に一致する。
    """
    loaded: dict[str, set[str]] = collections.defaultdict(set)
    first_invoke: dict[str, float | None] = {}
    for invocation in invocations:
        if invocation.unit_type == "skill":
            loaded[invocation.session_id].add(invocation.unit_id)
            first_invoke[invocation.session_id] = _earliest(first_invoke.get(invocation.session_id), invocation.ts_epoch)
    sessions = []
    for session_id in sorted(set(loaded) | set(attributes)):
        session = attributes.get(session_id, {})
        sessions.append({
            "session_id": session_id,
            "loaded_skills": sorted(loaded.get(session_id, ())),
            "has_code_edit": session.get("has_code_edit", False),
            "has_plan_mode": session.get("has_plan_mode", False),
            "first_code_edit_ts": _epoch_to_iso(session.get("first_code_edit_epoch")),
            "first_skill_invoke_ts": _epoch_to_iso(first_invoke.get(session_id)),
        })
    return sessions


def _sample_excerpts(invocations: list[Invocation]) -> list[dict]:
    """1 session 1 件を新しい順に。"""
    seen: set[str] = set()
    excerpts: list[dict] = []
    for invocation in sorted(invocations, key=lambda item: item.timestamp, reverse=True):
        if invocation.session_id in seen:
            continue
        seen.add(invocation.session_id)
        excerpts.append({"session_id": invocation.session_id, "timestamp": invocation.timestamp,
                         "project_dir": invocation.project_dir, "user_prompt": invocation.user_prompt,
                         "tool_input": invocation.tool_input, "outcome": invocation.outcome,
                         "attribution_skill": invocation.attribution_skill})
        if len(excerpts) >= EXCERPT_MAX_PER_UNIT:
            break
    return excerpts


def _ranked(entries: list[dict]) -> list[dict]:
    """count の降順に並べ、rank と percentile を足す。"""
    entries.sort(key=lambda entry: (-entry["count"], entry["id"]))
    for rank, entry in enumerate(entries, start=1):
        entry["rank"] = rank
        entry["percentile"] = sum(1 for other in entries if other["count"] < entry["count"]) / len(entries)
    return entries


def _aggregate_units(invocations: list[Invocation], plugin_ids: Collection[str]) -> dict[str, list[dict]]:
    grouped: dict[tuple[str, str], list[Invocation]] = collections.defaultdict(list)
    for invocation in invocations:
        grouped[(invocation.unit_type, invocation.unit_id)].append(invocation)
    total = len(invocations)

    def share(count: int) -> float:
        return count / total if total else 0.0

    units: dict[str, list[dict]] = {}
    for unit_type in ("skill", "agent", "mcp_tool"):
        entries = []
        for (kind, unit_id), members in grouped.items():
            if kind != unit_type:
                continue
            entry = {"id": unit_id, "count": len(members), "share": share(len(members)),
                     "outcomes": dict(collections.Counter(member.outcome for member in members)),
                     "excerpts": _sample_excerpts(members)}
            if unit_type == "skill":
                channels = collections.Counter(member.channel for member in members)
                entry["channels"] = {channel: channels[channel] for channel in SKILL_LOAD_CHANNELS}
            entries.append(entry)
        units[unit_type] = _ranked(entries)

    servers: dict[str, dict] = {}
    for tool in units["mcp_tool"]:
        parsed = _parse_mcp_name(tool["id"])
        if parsed:
            server = servers.setdefault(parsed[0], {"id": parsed[0], "count": 0, "tools": [],
                                                    "outcomes": collections.Counter()})
            server["count"] += tool["count"]
            server["tools"].append({"tool": parsed[1], "count": tool["count"]})
            server["outcomes"].update(tool["outcomes"])
    units["mcp_server"] = _ranked([
        {"id": server["id"], "count": server["count"], "share": share(server["count"]),
         "tools": sorted(server["tools"], key=lambda item: (-item["count"], item["tool"])),
         "outcomes": dict(server["outcomes"])}
        for server in servers.values()])

    plugins: dict[str, dict] = {}
    for skill in units["skill"]:
        plugin_id = _plugin_of_skill(skill["id"], plugin_ids)
        if plugin_id is not None:
            plugin = plugins.setdefault(plugin_id, {"id": plugin_id, "count": 0, "skill_ids": []})
            plugin["count"] += skill["count"]
            plugin["skill_ids"].append(skill["id"])
    units["plugin"] = _ranked([{"id": plugin["id"], "count": plugin["count"], "share": share(plugin["count"]),
                                "skill_ids": sorted(plugin["skill_ids"])} for plugin in plugins.values()])
    return units


def _body_changed_at(text: str) -> tuple[dict[str, float], dict[str, str]] | None:
    """`body_changed_at` (skill の id → 本文が変わった時刻の ISO 8601) を epoch と元の表記にする。渡されなければ None。"""
    if not text.strip():
        return None
    message = "body_changed_at は skill の id から時差つきの ISO 8601 の時刻への JSON object で渡してください"
    try:
        given = json.loads(text)
    except json.JSONDecodeError as error:
        raise Stopped("bad_argument", message) from error
    if not isinstance(given, dict) or not all(isinstance(value, str) for value in given.values()):
        raise Stopped("bad_argument", message)
    epochs = {}
    for skill_id, stamp in given.items():
        try:
            moment = dt.datetime.fromisoformat(stamp)
        except ValueError as error:
            raise Stopped("bad_argument", message) from error
        # 時差の無い時刻は実行する機械の時差で読まれ、呼出しとの前後が機械ごとに変わる
        if moment.tzinfo is None:
            raise Stopped("bad_argument", message)
        epochs[skill_id] = moment.timestamp()
    return epochs, given


def _skill_body_calls(invocations: list[Invocation]) -> list[Invocation]:
    """本文の record を持つ経路の skill の呼出し。SKILL.md への Read は本文の record を持たない。"""
    return [invocation for invocation in invocations
            if invocation.unit_type == "skill" and invocation.channel in SKILL_BODY_CHANNELS]


def _prior_skill_calls(run: QueryRun, calls: list[Invocation], known_ids: set[str]) -> list[SkillCall]:
    """窓の呼出しがある transcript の、窓の前の skill の呼出し。窓が前に開いていれば無い。"""
    paths = sorted({call.path for call in calls})
    if run.window.since is None or not paths:
        return []
    prior = [SkillCall(row["path"], row["unit_id"], row["bare_unit_id"], "", False)
             for row in run.select(PRIOR_SKILL_TOOL_CALLS, paths=paths)]
    for row in run.select(PRIOR_SLASH_CALLS, paths=paths):
        skill_id = _slash_skill_id(row["command_name"], known_ids)
        if skill_id is not None:
            prior.append(SkillCall(row["path"], skill_id, row["bare_command"], "", False))
    return prior


def _injection_rows(run: QueryRun, calls: list[Invocation]) -> list[dict]:
    """呼出しのある transcript の、呼出しごとの本文の字数と通知の数 (`lake_skill_injection_by_call` の行)。"""
    paths = sorted({call.path for call in calls})
    return run.select("SELECT * FROM lake_skill_injection_by_call($paths)", paths=paths) if paths else []


def _add_injected_chars(skills: list[dict], calls: list[Invocation], bodies: list[dict]) -> None:
    """skill の unit に、観測窓の呼出しで入った本文の注入字数の合計と、合計に入らなかった呼出しの数を足す。"""
    injected = {(row["path"], row["body_key"]): row["chars"] for row in bodies}
    chars: dict[str, list[int | None]] = collections.defaultdict(list)
    for call in calls:
        chars[call.unit_id].append(injected.get((call.path, call.body_key)) if call.body_key else None)
    for entry in skills:
        values = chars[entry["id"]]
        entry["injected_chars"] = sum(value for value in values if value is not None)
        entry["injected_chars_unmeasured"] = sum(1 for value in values if value is None)


def _body_changes(changed_at: dict[str, float], given: dict[str, str], invocations: list[Invocation]) -> list[dict]:
    """渡された skill ごとに、本文が変わった時刻より後の呼出数。窓の中に呼出しの無い skill も 0 で載せる。"""
    rows = []
    for skill_id, since in changed_at.items():
        # 時刻の無い呼出しは変更の前とも後とも決まらないので数えない
        count = sum(1 for invocation in invocations if invocation.unit_type == "skill" and invocation.unit_id == skill_id
                    and invocation.ts_epoch is not None and invocation.ts_epoch > since)
        rows.append({"id": skill_id, "changed_at": given[skill_id], "count_after_change": count})
    return sorted(rows, key=lambda row: (-row["count_after_change"], row["id"]))


def _complement_denominators(denoms: dict[str, list[dict]], units: dict[str, list[dict]]) -> None:
    """観測されたが分母に無い id を session-observed で補う。観測分の下限の保証で、install 済みの一覧ではない。"""
    known_skills = {skill["id"] for skill in denoms["skills"]}
    known_servers = {_normalize_mcp_server(server["id"]) for server in denoms["mcp_servers"]}
    for unit_id in sorted({unit["id"] for unit in units["skill"]} - known_skills):
        denoms["skills"].append({"id": unit_id, "source": "session-observed", "plugin": None, "install_path": None,
                                 "skill_md": None})
    for unit_id in sorted(unit["id"] for unit in units["mcp_server"]):
        if _normalize_mcp_server(unit_id) not in known_servers:
            denoms["mcp_servers"].append({"id": unit_id, "source": "session-observed", "scope": None})


def _presented_section(run: QueryRun, invocations: list[Invocation], tool_sessions: list[dict],
                       plugin_ids: Collection[str], plugins_of_tool: Callable[[str], set[str]]) -> dict:
    """session に実際に提示された分母 × 呼出しの有無。除去は追わない — 分母の定義が「一度でも提示された」だから。"""
    presented: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    stamps: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for row in run.select(PRESENTED):
        unit_type = PRESENTED_UNIT_TYPE[row["attachment_type"]]
        presented[(unit_type, row["unit_name"])].add(row["session_id"])
        stamps[(unit_type, row["unit_name"])].append(row["ts"])
        plugin_id = _plugin_of_skill(row["unit_name"], plugin_ids) if unit_type == "skill" else None
        if plugin_id is not None:
            presented[("plugin", plugin_id)].add(row["session_id"])
            stamps[("plugin", plugin_id)].append(row["ts"])

    invoked: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for invocation in invocations:
        invoked[(invocation.unit_type, invocation.unit_id)].add(invocation.session_id)
        if invocation.unit_type == "skill":
            plugin_id = _plugin_of_skill(invocation.unit_id, plugin_ids)
            if plugin_id:
                invoked[("plugin", plugin_id)].add(invocation.session_id)
        elif invocation.unit_type == "mcp_tool":
            parsed = _parse_mcp_name(invocation.unit_id)
            if parsed:
                invoked[("mcp_server", _normalize_mcp_server(parsed[0]))].add(invocation.session_id)
            # 同梱の MCP tool の呼出しも plugin が使われた証拠になる (uninstall は両方を巻き込む)
            for plugin_id in plugins_of_tool(invocation.unit_id):
                invoked[("plugin", plugin_id)].add(invocation.session_id)
    for row in tool_sessions:
        invoked[("deferred_tool", row["tool"])].add(row["session_id"])

    units: dict[str, list[dict]] = {unit_type: [] for unit_type in PRESENTED_UNIT_TYPES}
    for (unit_type, unit_id), sessions in presented.items():
        join_id = _normalize_mcp_server(unit_id) if unit_type == "mcp_server" else unit_id
        seen = [stamp for stamp in stamps[(unit_type, unit_id)] if stamp]
        units[unit_type].append({"id": unit_id, "sessions_presented": len(sessions),
                                 "sessions_invoked": len(invoked.get((unit_type, join_id), ())),
                                 "first_presented_at": min(seen, default=""),
                                 "last_presented_at": max(seen, default="")})
    for entries in units.values():
        entries.sort(key=lambda entry: (-entry["sessions_presented"], entry["id"]))
    return {"sessions_with_skill_listing": len(run.select(LISTING_SESSIONS)), "units": units}


def _usage_section(run: QueryRun) -> dict:
    totals = dict.fromkeys(USAGE_KEYS, 0)
    by_skill: dict[str, dict] = {}
    turns = attributed = 0
    for row in run.select(USAGE):
        turns += 1
        for key in USAGE_KEYS:
            totals[key] += row[key]
        skill = row["attribution_skill"]
        if skill:
            attributed += 1
            bucket = by_skill.setdefault(skill, {"id": skill, "assistant_turns": 0, **dict.fromkeys(USAGE_KEYS, 0)})
            bucket["assistant_turns"] += 1
            for key in USAGE_KEYS:
                bucket[key] += row[key]
    return {"totals": dict(sorted(totals.items())) if turns else {}, "assistant_turns": turns,
            "attributed_turns": attributed,
            "by_skill": sorted(by_skill.values(), key=lambda entry: (-entry["output_tokens"], entry["id"]))}


def _rule_units(denoms: dict[str, list[dict]], units: dict[str, list[dict]], presented: dict, sufficient: bool,
                total: int, plugins_of_tool: Callable[[str], set[str]]) -> list[dict]:
    """決定的ルールの入力の表。母集団は分母で、invocation の無い unit も載る。"""
    def key_of(kind: str, unit_id: str) -> str:
        return _normalize_mcp_server(unit_id) if kind == "mcp_server" else unit_id

    plugin_ids = frozenset(plugin["id"] for plugin in denoms["plugins"])

    def sibling_invocations(plugin_id: str) -> int:
        return (sum(unit["count"] for unit in units["skill"] if _plugin_of_skill(unit["id"], plugin_ids) == plugin_id)
                + sum(unit["count"] for unit in units["mcp_tool"] if plugin_id in plugins_of_tool(unit["id"])))

    rows = []
    for kind, denominator_key in DENOMINATOR_KEYS.items():
        counts = {key_of(kind, unit["id"]): unit["count"] for unit in units[kind]}
        sessions = {key_of(kind, unit["id"]): unit["sessions_presented"] for unit in presented["units"][kind]}
        for entry in denoms[denominator_key]:
            lookup = key_of(kind, entry["id"])
            rows.append({"unit": entry["id"], "unit_kind": kind, "count": counts.get(lookup, 0),
                         "denominator_source": entry["source"], "total_invocations": total,
                         "sessions_presented": sessions.get(lookup, 0), "sufficient": sufficient,
                         "sibling_invocations": sibling_invocations(entry["id"]) if kind == "plugin" else 0})
    return rows


def _rule_candidates(run: QueryRun, rule_units: list[dict]) -> list[dict]:
    """決定的ルールの view に unit の表を渡す。判定の述語は view だけが持つ (設計規則 (5))。"""
    run.con.execute(
        f"""CREATE TEMP TABLE {RULE_UNIT_TABLE} AS
        SELECT unnest(?::VARCHAR[]) AS unit, unnest(?::VARCHAR[]) AS unit_kind, unnest(?::BIGINT[]) AS "count",
               unnest(?::VARCHAR[]) AS denominator_source, unnest(?::BIGINT[]) AS total_invocations,
               unnest(?::BIGINT[]) AS sessions_presented, unnest(?::BOOLEAN[]) AS sufficient,
               unnest(?::BIGINT[]) AS sibling_invocations""",
        [[row[column] for row in rule_units]
         for column in ("unit", "unit_kind", "count", "denominator_source", "total_invocations", "sessions_presented",
                        "sufficient", "sibling_invocations")])
    order = {(row["unit_kind"], row["unit"]): position for position, row in enumerate(rule_units)}
    candidates = []
    for verdict in run.select(f"SELECT * FROM lake_rule_invocations('{RULE_UNIT_TABLE}')"):
        rule_id = (verdict["rule_fired"] or [miss["rule_id"] for miss in verdict["near_misses"]])[0]
        candidates.append({
            **verdict,
            "rule_inputs": json.loads(verdict["rule_inputs"]),
            "near_misses": [{**miss, "inputs": json.loads(miss["inputs"])} for miss in verdict["near_misses"]],
            "unit_kind": rule_id.removeprefix("unused_"),
        })
    candidates.sort(key=lambda candidate: order[(candidate["unit_kind"], candidate["unit"])])
    return candidates


def _build(run: QueryRun) -> list[dict]:
    changed_at = _body_changed_at(run.params["body_changed_at"])
    repo_root = Path(run.params["repo_root"]).expanduser().absolute()
    config_dir = claude.config_dir()
    plugins = denominators.enumerate_installed_plugins(config_dir)
    skills = denominators.enumerate_skills(config_dir, repo_root)
    # manifest が読めない plugin は Claude Code が読み込まないので分母から外し、path は meta に出す
    loaded = [plugin_id for plugin_id, install_path in plugins.items()
              if not (install_path and denominators.manifest_unreadable(Path(install_path)))]
    plugin_ids = frozenset(loaded)
    denoms = {
        "skills": skills,
        "mcp_servers": denominators.enumerate_mcp_servers(Path.home() / ".claude.json", repo_root, plugin_ids),
        "plugins": [{"id": plugin_id, "source": "config", "install_path": plugins[plugin_id]} for plugin_id in loaded],
    }
    plugins_of_tool = _bundled_tool_resolver(plugin_ids, denominators.enumerate_bundled_servers(plugins))

    known_ids, skill_of_read = _skill_resolver(skills)
    invocations = _collect_invocations(run, known_ids, skill_of_read)
    tool_sessions = run.select(TOOL_SESSIONS)
    total = len(invocations)
    units = _aggregate_units(invocations, plugin_ids)
    _complement_denominators(denoms, units)
    presented = _presented_section(run, invocations, tool_sessions, plugin_ids, plugins_of_tool)
    usage = _usage_section(run)
    sufficient = total >= SUFFICIENT_THRESHOLD
    rule_candidates = _rule_candidates(run, _rule_units(denoms, units, presented, sufficient, total, plugins_of_tool))
    body, body_meta = {}, {}
    if changed_at is not None:
        # 本文の record は最後に引く。先に引くと、後の問いが memory の上限を超える (実測)
        calls = _skill_body_calls(invocations)
        prior = _prior_skill_calls(run, calls, known_ids)
        bodies = _injection_rows(run, calls)
        _add_injected_chars(units["skill"], calls, bodies)
        body_meta = {"reinvocation_notice_unverified": reinvocation_notice_unverified(
            [*prior, *(SkillCall(call.path, call.unit_id, call.bare_id, call.body_key, True) for call in calls)], bodies)}
        body = {"body_changes": _body_changes(*changed_at, invocations)}
    return [{
        "meta": {
            "window_start": _epoch_to_iso(run.window.since),
            "window_end": _epoch_to_iso(run.window.until),
            "total_invocations": total,
            "distinct_sessions": len({invocation.session_id for invocation in invocations}),
            "distinct_projects": len({invocation.project_dir for invocation in invocations}),
            "config_dir": str(config_dir),
            "repo_root": str(repo_root),
            "unreadable_components": denominators.unreadable_components(plugins, repo_root),
            **body_meta,
        },
        "distribution": {"total": total, "threshold": SUFFICIENT_THRESHOLD, "sufficient_for_relative_judgment": sufficient},
        "denominators": denoms,
        "units": units,
        "sessions": _sessions_section(invocations, _session_attributes(tool_sessions)),
        "presented": presented,
        "usage": usage,
        "rule_candidates": rule_candidates,
        **body,
    }]


_CONDITIONS = [
    {"name": "relative_judgment_available", "report_near_miss": True,
     "predicate": "総 invocation 数が sufficient_threshold 以上 (個別 0 件を「使われていない」と読める母数がある)"},
    {"name": "zero_invocation", "report_near_miss": False, "predicate": "観測窓内の count が 0"},
    {"name": "presented_at_least_once", "report_near_miss": True,
     "predicate": "その session に実際に提示されていた (sessions_presented >= 1)。"
                  "提示されていない unit の 0 件は環境差 (plugin 無効化等) であって不使用ではない"},
    {"name": "denominator_source_config", "report_near_miss": True,
     "predicate": "分母 source が config (session-observed の補完でなく、ローカルの設定から確実に列挙されたもの)"},
]
_NO_SIBLING_USAGE = {"name": "no_sibling_usage", "report_near_miss": True,
                     "predicate": "配下 skill と同梱 MCP tool の invocation がいずれも 0 件 "
                                  "(1 つでも使われていれば uninstall は依存を巻き込む)"}
_OPEN_PREDICATES = [
    {"name": "rename_or_removal_in_window",
     "predicate": "観測窓が unit の rename / 削除日をまたいでいないか (またいでいれば旧名の 0 件は正常で、参照元の修正も要らない)"},
    {"name": "denominator_completeness", "predicate": "ローカルの設定に出ない提供元 (claude.ai connectors 等) を分母へ補完したか"},
]
_REMOVABLE_INDEPENDENTLY = {"name": "removable_independently",
                            "predicate": "その unit を単体で外せるか (第三者 plugin 同梱の skill は plugin の操作でしか"
                                         "触れず、削除が他の unit を巻き込む)"}


def _rule_catalog() -> list[dict]:
    return [{
        "rule_id": f"unused_{kind}", "unit_kind": kind, "scope": f"denominators に列挙された {kind} 全件",
        "bucket_candidate": candidate,
        "conditions": _CONDITIONS + ([_NO_SIBLING_USAGE] if kind == "plugin" else []),
        "open_predicates": _OPEN_PREDICATES + ([] if kind == "plugin" else [_REMOVABLE_INDEPENDENTLY]),
        "thresholds": {"sufficient_threshold": SUFFICIENT_THRESHOLD},
    } for kind, candidate in BUCKET_CANDIDATES.items()]


CONTRACT = {
    "schema_version": 2,
    "rules": _rule_catalog(),
    "notes": [
        "rows は 1 行で、mart の節 (meta / distribution / denominators / units / sessions / presented / usage / "
        "rule_candidates) を列に持つ。",
        "skill unit の count は 3 channel (Skill の tool_use / slash command / SKILL.md への Read) の合算で、"
        "内訳は units.skill[].channels に出る。plugin の skill の Read は、plugin の名前を含む path の下の同じ相対 path "
        "(更新前の版・開発中の checkout) も数える。"
        "session の再開で別の file へ写った呼出しは file ごとに数える。",
        "body_changed_at (skill の id → 本文が変わった時刻) を渡したときだけ、units.skill[] に injected_chars と "
        "injected_chars_unmeasured が付き、行に body_changes の列が足される。渡さなければ返り値はこれらを持たない。",
        "units.skill[].injected_chars は観測窓の呼出しで入った skill 本文の注入字数の合計で、読み方は find-invocations の "
        "injected_chars と同じ (呼び直しの通知は数えず、後から Read した file は含まない)。数えるのは Skill の tool_use と "
        "slash command の呼出しだけで、SKILL.md への Read は本文の record を持たないので数えない。"
        "injected_chars_unmeasured は、本文の record が無いか字数を解釈できず合計に入らなかった呼出しの数で、0 でなければ "
        "injected_chars はその分を欠いた下限。",
        "meta.reinvocation_notice_unverified は body_changed_at を渡したときだけ付く。" + REINVOCATION_NOTICE_READING + "。",
        "body_changes は body_changed_at に渡した skill ごとに 1 行で、渡した時刻 (changed_at。渡した表記のまま) より後の"
        "呼出しの数 (count_after_change。3 channel の合算) を持ち、count_after_change の降順に並ぶ。窓の中に呼出しの無い "
        "skill も 0 で載る。時刻の無い呼出しは数えない。id は units の id と完全一致で照らすので、id の形が違えば 0 になる。",
        "meta.unreadable_components は在るのに読めない plugin の manifest と .mcp.json の path で、Claude Code もその component を"
        "読み込まない。manifest が読めない plugin は plugin・skill・同梱の server のどれも分母に無い。.mcp.json だけが読めない plugin は"
        "skill と plugin の行が分母に残り、その .mcp.json の server は分母にも同梱の server の一覧にも無い。repo の .mcp.json が読めない"
        "ときは project の server が分母に無い。どの場合も、その component の unit が分母に無いことを「install されていない」と読まない。",
        "分母に無い id は source: session-observed で補完されるが、これは観測分の下限の保証であって install 済みの一覧"
        "ではない (claude.ai connectors 等はローカルの設定に出ない)。",
        "presented.units の sessions_presented > 0 かつ sessions_invoked == 0 が「載っているのに使われていない」の証拠。"
        "sessions_presented == 0 は「そもそも提示されていない」で、不使用の証拠にはならない。母集団は main なので、"
        "subagent の中でだけ使われる unit も 0 件に見える。",
        "usage は 1 つの応答を 1 回だけ数える。usage.by_skill は skill に帰属した turn だけの合計 (下限) で、"
        "帰属の付かない turn は totals にだけ入る。「この skill が消費させた総量」とは読まない。",
        "sufficient_for_relative_judgment が false なら相対判定は成立しない — 観測不足であって不使用の証拠ではない。",
        "返り値の absent_counted_paths が覆うのは、rule が読む skill・MCP server・plugin の count と sessions_presented の"
        "数え方。agent の count (meta.total_invocations のうち agent の分)・usage・injected_chars・agent と deferred tool の"
        "提示の数え方は覆わない。",
        "sessions の母集団は「skill invocation を持つ session ∪ コード編集を持つ session ∪ plan mode の session」。"
        "skill を 1 つも呼ばなかった session も載るので、has_code_edit / has_plan_mode を coverage の分母に取れる "
        "(loaded_skills が空の行が未遵守の側)。どれも無い session は載らない。",
        "first_code_edit_ts / first_skill_invoke_ts は順序の判定用の 2 欄で、UTC ISO-8601 に正規化済み (そのまま大小"
        "比較してよい)。first_skill_invoke_ts が first_code_edit_ts より前 = 「編集に着手する前に skill を呼んだ」。",
        "first_skill_invoke_ts は session 内の最初の skill invoke であって特定の skill のものではない。loaded_skills が "
        "2 件以上ある session では、対象の skill 自身が編集より前だったかは本 mart からは確定しない。",
        "coverage の分母は sessions の行を数える。meta.distinct_sessions は invocation 由来のままで sessions より小さく、"
        "そこから取ると未遵守の session が消える。",
        "sessions の ts 欄は正規化済みで、units[].excerpts[].timestamp (生の時刻の転記) とは表記が違う。2 系統を混ぜて"
        "大小比較しない。",
        "時刻の付かない record (欠損・解釈不能) は初回時刻の算出から外れる。該当分しか無ければ ts 欄は null で、最古にも"
        "最新にも倒していない — null を「編集前」とも「編集後」とも読まない。",
    ],
}

QUERY = NamedQuery(contract=CONTRACT, params={"repo_root": ".", "body_changed_at": ""}, build=_build)
