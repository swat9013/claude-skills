"""設定側の分母 (permission entry / hook 設定) の列挙。

設定は観測窓を持たない「現在の状態」(declared state) なので、view に混ぜず実行のたびに読み直す
(設計規則 (9))。

汎用スキル制約により依存は Claude Code 標準ファイルのみ
(`<config dir>/settings.json` / `<repo>/.claude/settings(.local).json` /
install 済み plugin の `hooks/hooks.json`)。swat-skills 固有の hook 資産には触らない。

## invariant 一覧 (テストが項目ごとに拒否か値の検査を 1 本持つ):

1. sandbox の `excludedCommands` は `sandbox` と `permissions.sandbox` の両位置から読む
   (片方だけでは黙って 0 件になる)
2. worktree の project 層は main checkout の `settings.local.json` も分母に含める。main checkout の root は
   呼び出し側が `named_query.checkout_root` で引いて渡す (root の引き方を mart ごとに持たない)。git が root を
   答えられなければ呼び出し側は止めずに None を渡し、答えられなかった理由を meta に出す
"""

from __future__ import annotations

import dataclasses
import json
import re
import stat
from pathlib import Path

from named_queries._permissions_matcher import hook_command_key
from named_query import Stopped

# `Tool(pattern)` 形式を解体する。tool 名の位置に wildcard (`mcp__foo__*`) を許すのは
# 公式 doc の "Tool name wildcards" 節がその形を定めるため。**許さないと regex 自体が
# 外れ**、`tool = raw` の fallback 経由で同じ値に落ちる — 結果は同じでも「解釈できた」と
# 「解釈できずに素通しした」が同じ見た目になり、被覆判定 (`entry_tool_covers`) が
# 偶然に乗る。許す文字は `TOOL_NAME_WILDCARD_CHARS` と同じ集合。
PERMISSION_ENTRY_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_*?-]*)\s*(?:\((.*)\))?\s*$")

# 設定に書かれた文字列の保存上限 (mart は抜粋を出す。原型は settings.json が正本)。
SETTINGS_EXCERPT_LIMIT = 200

PERMISSION_CATEGORIES = ("allow", "deny", "ask")
SANDBOX_CATEGORY = "sandbox_excluded_commands"

# `WebFetch(domain:example.com)` の接頭辞。**pattern からは剥がして持つ** —
# 境界で生の設定文字列を照合用の値 (hostname pattern) へ変換し、matcher 側に
# 接頭辞の知識を持たせない。
DOMAIN_PREFIX = "domain:"


@dataclasses.dataclass(frozen=True)
class PermissionEntry:
    raw: str
    category: str
    source_path: str
    scope: str
    tool: str
    pattern: str
    confidence: str
    match_kind: str


def _clip(text: str, limit: int) -> str:
    """設定文字列の抜粋。adapter (transcript の形式層) には依存させない。"""
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit]


def parse_permission_entry(raw: str, category: str, source_path: str,
                           scope: str) -> PermissionEntry:
    """`Bash(git diff:*)` 等を分解し matcher の確度ラベルを付ける。

    match_kind: `exact_tool` (括弧なし) / `domain` (`domain:<host pattern>`) /
    `exact_command` / `prefix` (`xxx:*`) / `glob` (`*` や `?` を含む)。

    confidence が `approx` なのは wildcard を含む pattern — fnmatch も domain の
    wildcard 規則も Claude Code 本体の matcher と揺れうるため。**確度は数値の隣に
    置く**。

    **`domain:` は `:*` より先に見る**。後に回すと `WebFetch(domain:*)` が
    「`domain` で始まる command」の prefix entry として解釈され、URL とは永久に
    突合しない。ただし Bash の pattern は command 行そのものなので、
    `domain:` で始まっても command として読む — Bash 側で剥がすと `raw` と
    `pattern` の対応が崩れ、`(tool, pattern)` を鍵にする sandbox 対の突合が
    別 entry に当たる。
    """
    match = PERMISSION_ENTRY_RE.match(raw)
    tool = match.group(1) if match else raw.strip()
    pattern = match.group(2) if match else None
    if pattern is None:
        return PermissionEntry(raw=raw, category=category, source_path=source_path,
                               scope=scope, tool=tool, pattern="",
                               confidence="exact", match_kind="exact_tool")
    if tool != "Bash" and pattern.startswith(DOMAIN_PREFIX):
        pattern = pattern[len(DOMAIN_PREFIX):].strip()
        confidence = "approx" if "*" in pattern or "?" in pattern else "exact"
        return PermissionEntry(raw=raw, category=category, source_path=source_path,
                               scope=scope, tool=tool, pattern=pattern,
                               confidence=confidence, match_kind="domain")
    if pattern.endswith(":*"):
        match_kind, confidence = "prefix", "exact"
    elif "*" in pattern or "?" in pattern:
        match_kind, confidence = "glob", "approx"
    else:
        match_kind, confidence = "exact_command", "exact"
    return PermissionEntry(raw=raw, category=category, source_path=source_path,
                           scope=scope, tool=tool, pattern=pattern,
                           confidence=confidence, match_kind=match_kind)


def _config_unreadable(path: Path) -> Stopped:
    return Stopped("config_unreadable", f"{path} を読めません。設定 file の path と権限を確かめてください")


def _is_settings_file(path: Path, *, user_config: bool) -> bool:
    if not user_config:
        return path.is_file()
    try:
        return stat.S_ISREG(path.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError as error:
        raise _config_unreadable(path) from error


def _load_json(path: Path, *, user_config: bool = False) -> tuple[dict | None, str | None]:
    """読めた JSON object と、読めなかったときの理由 (`unreadable` / `invalid_json` / `not_an_object`)。

    `{}` (空だが健全) と「読めなかった」を呼び分けるために None と理由を分ける —
    分母の観測 (`describe_settings_paths` と `describe_unreadable_declared_state`) が
    両者を別の reason に振る。
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, UnicodeDecodeError):
        return None, "unreadable"
    except OSError as error:
        if user_config:
            raise _config_unreadable(path) from error
        return None, "unreadable"
    except json.JSONDecodeError:
        return None, "invalid_json"
    return (data, None) if isinstance(data, dict) else (None, "not_an_object")


def _read_json(path: Path, *, user_config: bool = False) -> dict:
    return _load_json(path, user_config=user_config)[0] or {}


def _installed_plugins_path(config_dir: Path) -> Path:
    return config_dir / "plugins" / "installed_plugins.json"


def _sandbox_excluded_commands(data: dict) -> list[str]:
    """`sandbox.excludedCommands` を top-level と `permissions.sandbox` の両方から集める。

    片方しか読まないと excludedCommands が黙って 0 件になり、「allow entry と対に
    なる excludedCommands の連動削除確認」が無検出で素通りする (実測で 10 entry が
    0 件と報告された)。重複は初出順で除く。
    """
    permissions = data.get("permissions")
    containers = [data.get("sandbox"),
                  permissions.get("sandbox") if isinstance(permissions, dict) else None]
    seen: set[str] = set()
    out: list[str] = []
    for container in containers:
        if not isinstance(container, dict):
            continue
        for raw in (container.get("excludedCommands") or []):
            if isinstance(raw, str) and raw not in seen:
                seen.add(raw)
                out.append(raw)
    return out


def read_permission_entries(settings_path: Path, scope: str) -> list[PermissionEntry]:
    """settings.json から permission entry を列挙する。file が無ければ空 list。"""
    user_config = scope == "global"
    if not _is_settings_file(settings_path, user_config=user_config):
        return []
    data = _read_json(settings_path, user_config=user_config)
    entries: list[PermissionEntry] = []
    permissions = data.get("permissions")
    if isinstance(permissions, dict):
        for category in PERMISSION_CATEGORIES:
            for raw in (permissions.get(category) or []):
                if isinstance(raw, str):
                    entries.append(parse_permission_entry(
                        raw, category, str(settings_path), scope))
    for raw in _sandbox_excluded_commands(data):
        # excludedCommands は `Tool(...)` 形ではなく素の Bash command pattern
        # (`gh:*` / `git push:*`)。`Bash(<raw>)` として解釈しないと tool 名一致で
        # 弾かれ、常に match_count 0 になって zero-match view を汚す
        entry = parse_permission_entry(
            f"Bash({raw})", SANDBOX_CATEGORY, str(settings_path), scope)
        entries.append(dataclasses.replace(entry, raw=raw))
    return entries


def _settings_candidates(repo_root: Path, global_settings: Path, main_checkout: Path | None) -> list[dict]:
    """settings 層の候補表 (`sections` はその層を**分母として**読む section)。

    `is_layer: False` の行は分母に入れない。user scope の file 名は常に
    `settings.json` で、`.local.json` を作るのは project の local scope だけ
    (v2.1.234)。`<config dir>/settings.local.json` を置いても probe すらされない
    ため、足すと**効いていない entry が分母に混ざり**、promote 候補が黙って消える。
    列挙だけして読まない理由を残す。

    **例外**: cwd が config dir の親 (通常 `$HOME`) のとき、同 path は local scope
    の解決先そのものになり実際に効く。この場合は project 側の候補と path が一致し、
    先勝ちの重複除去で層として残る。

    global 層は section `project` でも**突合のためだけに**読むので、
    sections に project を含めず `_describe_candidate` が別 reason を付ける。
    """
    candidates = [
        {"path": repo_root / ".claude" / "settings.json",
         "scope": "project", "sections": ("project", "all"), "is_layer": True},
        {"path": repo_root / ".claude" / "settings.local.json",
         "scope": "project_local", "sections": ("project", "all"), "is_layer": True},
    ]
    if main_checkout is not None:
        # worktree セッションでは main checkout 側の settings.local.json も読まれる
        # (実測: probe されるのは main checkout の local だけで settings.json は読まれない)。
        # gitignore される file なので worktree には無く、main checkout 側にしか実体が無い
        candidates.append(
            {"path": main_checkout / ".claude" / "settings.local.json",
             "scope": "project_local_main_clone",
             "sections": ("project", "all"), "is_layer": True})
    candidates += [
        {"path": global_settings,
         "scope": "global", "sections": ("global", "all"), "is_layer": True},
        {"path": global_settings.parent / "settings.local.json",
         "scope": "global_local", "sections": (), "is_layer": False},
    ]
    # **同一 path は先勝ち**で畳む。cwd が config dir の親 (通常 `$HOME`) のとき
    # `<config dir>/settings.local.json` は local scope の解決先そのものになり、
    # 実際に効く — 層として先に並ぶ project 側が残り、`not_a_settings_layer` の
    # 行は消える。順序がこの正しさを担っているので入れ替えないこと。
    # 畳んだ候補の sections は残す側へ足す — `<config dir>/settings.json` は同じとき project と
    # global の両方の層で、落とすと global section が利用者の層を読まない
    kept: dict[str, dict] = {}
    for candidate in candidates:
        key = str(candidate["path"])
        if key in kept:
            first = kept[key]
            first["sections"] = (*first["sections"],
                                 *(s for s in candidate["sections"] if s not in first["sections"]))
            if candidate["scope"] == "global":
                # 利用者の settings.json は人が直す file なので、どの section で読んでも scope を global にする
                first["scope"] = "global"
        else:
            kept[key] = dict(candidate)
    return list(kept.values())


def enumerate_settings_sources(section: str, repo_root: Path,
                               global_settings: Path, main_checkout: Path | None) -> list[dict]:
    """section 別に読む settings.json の一覧。"""
    return [{"path": candidate["path"], "scope": candidate["scope"]}
            for candidate in _settings_candidates(repo_root, global_settings, main_checkout)
            if candidate["is_layer"] and section in candidate["sections"]]


def _resolved_path(path: Path) -> str:
    """symlink 解決後の表記 (解決できなければ解決前をそのまま返す)。"""
    try:
        return str(path.resolve())
    except OSError:
        return str(path)


def _describe_candidate(candidate: dict, section: str) -> dict:
    """候補 1 件を「読んだか / 読まなかったならなぜか」の行に落とす。"""
    path: Path = candidate["path"]
    user_config = candidate["scope"] == "global"
    exists = _is_settings_file(path, user_config=user_config)
    in_section = section in candidate["sections"]
    # global 層だけは section project でも突合用に読む
    read_for_cross_layer_match = candidate["scope"] == "global"
    if not candidate["is_layer"]:
        reason = "not_a_settings_layer"
    elif not (in_section or read_for_cross_layer_match):
        reason = "out_of_section"
    elif not exists:
        reason = "absent"
    elif _load_json(path, user_config=user_config)[1] is not None:
        reason = "unparsed"
    else:
        reason = "read" if in_section else "cross_layer_match"
    return {
        "path": str(path),
        "resolved_path": _resolved_path(path),
        "scope": candidate["scope"],
        "exists": exists,
        "read": reason in ("read", "cross_layer_match"),
        "reason": reason,
    }


def describe_settings_paths(section: str, repo_root: Path,
                            global_settings: Path, main_checkout: Path | None) -> list[dict]:
    """分母の観測可能性: 読んだ path と、存在するのに読まなかった path を列挙する。

    **読めた entry から逆算すると、読まなかった層は痕跡すら残らない**。
    reason は `read` (section の分母として読んだ) / `cross_layer_match` (global 突合
    のためだけに読んだ) / `absent` / `unparsed` (在るが JSON として読めない) /
    `out_of_section` / `not_a_settings_layer` に分ける。symlink は `path` (解決前) と
    `resolved_path` (解決後) の両方を出す。
    """
    return [_describe_candidate(candidate, section)
            for candidate in _settings_candidates(repo_root, global_settings, main_checkout)]


def collect_permission_entries(section: str, repo_root: Path,
                               global_settings: Path, main_checkout: Path | None) -> list[PermissionEntry]:
    entries: list[PermissionEntry] = []
    for source in enumerate_settings_sources(section, repo_root, global_settings, main_checkout):
        entries.extend(read_permission_entries(source["path"], source["scope"]))
    return entries


# --- hook 設定の分母 ---------------------------------------------------------
# transcript には fire した hook しか現れないので、observed だけでは「0 回」を
# 主張できない。分母は settings の `hooks` と plugin の `hooks.json` の
# 2 系統から列挙する。


def hook_name_for(event: str, matcher: str) -> str:
    """設定の (event, matcher) から観測側の hook の名前の表記を組む。

    matcher が空 / `*` の hook は観測側でも event 名だけで現れる (`Stop` 等)。
    """
    if not matcher or matcher == "*":
        return event
    return f"{event}:{matcher}"


def read_hook_entries(settings_path: Path, scope: str,
                      source_label: str) -> list[dict]:
    """settings / hooks.json の `hooks` から hook 設定を列挙する。

    1 単位は **(event, command) の組**で、同一 command に複数 matcher が紐づく場合は
    matchers に畳む — raw entry のままだと、同じ script を複数 matcher で登録した
    hook に同じ fire を重複計上してしまう。
    """
    data = _read_json(settings_path, user_config=scope == "global")
    grouped: dict[tuple[str, str], dict] = {}
    for event, matcher_groups in (data.get("hooks") or {}).items():
        if not isinstance(matcher_groups, list):
            continue
        for group in matcher_groups:
            if not isinstance(group, dict):
                continue
            matcher = str(group.get("matcher") or "")
            for hook in group.get("hooks") or []:
                if not isinstance(hook, dict):
                    continue
                command = str(hook.get("command") or "")
                if not command:
                    continue
                entry = grouped.setdefault((str(event), command), {
                    "hook_event": str(event),
                    "matchers": [],
                    "hook_names": [],
                    "command": _clip(command, SETTINGS_EXCERPT_LIMIT),
                    "command_key": hook_command_key(command),
                    "source_path": str(settings_path),
                    "source": source_label,
                    "scope": scope,
                })
                if matcher not in entry["matchers"]:
                    entry["matchers"].append(matcher)
                    entry["hook_names"].append(hook_name_for(str(event), matcher))
    return list(grouped.values())


def enumerate_hook_sources(repo_root: Path, global_settings: Path,
                           config_dir: Path) -> list[dict]:
    """hook 設定の source 一覧 (settings 3 種 + install 済み plugin の hooks.json)。

    plugin まで見るのは、統治対象の guard hook の実体が plugin 同梱だから。
    settings だけを分母にすると、統治対象の本体が丸ごと「未設定」に見える。
    """
    sources: list[dict] = [
        {"path": global_settings, "scope": "global", "source": "settings"},
        {"path": repo_root / ".claude" / "settings.json",
         "scope": "project", "source": "settings"},
        {"path": repo_root / ".claude" / "settings.local.json",
         "scope": "project-local", "source": "settings"},
    ]
    # skills ディレクトリプラグイン (symlink 配置) は installed_plugins.json に
    # 載らない。載らない側が本 repo の配布形なので、両方の install 形を列挙する
    installed = _installed_plugins_path(config_dir)
    installed_plugins = (_read_json(installed, user_config=True)
                         if _is_settings_file(installed, user_config=True) else {})
    skills_root = config_dir / "skills"
    if skills_root.is_dir():
        for entry in sorted(skills_root.iterdir()):
            sources.append({"path": entry / "hooks" / "hooks.json",
                            "scope": f"plugin:{entry.name}", "source": "plugin"})
    for plugin_key, entries in (installed_plugins.get("plugins") or {}).items():
        if not isinstance(entries, list) or not entries:
            continue
        first = entries[0] if isinstance(entries[0], dict) else {}
        install_path = first.get("installPath")
        if not install_path:
            continue
        sources.append({"path": Path(str(install_path)) / "hooks" / "hooks.json",
                        "scope": f"plugin:{str(plugin_key).split('@')[0]}",
                        "source": "plugin"})
    # 同一実体を 2 経路で拾うと (symlink 配置 + installed_plugins) 同じ hook が
    # 2 unit に割れ、unobserved_units が水増しされる。実 path で重複を落とす
    deduped: list[dict] = []
    seen: set[str] = set()
    for source in sources:
        if not _is_settings_file(source["path"], user_config=source["scope"] == "global"):
            continue
        try:
            key = str(source["path"].resolve())
        except OSError:
            key = str(source["path"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(source)
    return deduped


def describe_unreadable_declared_state(section: str, repo_root: Path, global_settings: Path,
                                      config_dir: Path, main_checkout: Path | None) -> list[dict]:
    """在るのに読めず、分母から外れた declared state の file と理由の一覧。

    `_read_json` は読めない file を空に落とすので、読む側の列挙をなぞって在る file を
    読み直し、落とした file をここで名指す — 名指さないと、その file の entry が
    分母から消えたことが返り値のどこにも残らない。対象は section の permission の層
    (global 層は突合のため常に読む)・hook の source・`installed_plugins.json`。
    """
    paths = [source["path"] for source in enumerate_settings_sources(section, repo_root, global_settings, main_checkout)]
    # global 層は section project でも突合のために読む
    paths += [global_settings, _installed_plugins_path(config_dir)]
    paths += [source["path"] for source in enumerate_hook_sources(repo_root, global_settings, config_dir)]
    rows: dict[str, dict] = {}
    for path in paths:
        user_config = path in (global_settings, _installed_plugins_path(config_dir))
        if _is_settings_file(path, user_config=user_config) and (reason := _load_json(path, user_config=user_config)[1]) is not None:
            rows[str(path)] = {"path": str(path), "reason": reason}
    return sorted(rows.values(), key=lambda row: row["path"])


def collect_hook_entries(repo_root: Path, global_settings: Path,
                         config_dir: Path) -> list[dict]:
    entries: list[dict] = []
    for source in enumerate_hook_sources(repo_root, global_settings, config_dir):
        entries.extend(read_hook_entries(
            source["path"], source["scope"], source["source"]))
    return entries
