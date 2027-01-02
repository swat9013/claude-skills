#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py>=4,<5"]
# ///
"""ready-for-agent-review の手順 2 で規範を列挙し、検査者の読み取りを照合する。

    norm-coverage.py list --root <対象 repo の root> [<repo root 相対の path>...]
    norm-coverage.py prepare --required <issue 別の一覧の file>
    norm-coverage.py check --prepared <prepare の出力の file> [--reads <成果物の file> ...]

list は stdout に JSON `{"required": [{"path": <絶対 path (realpath)>, "why": <入った理由>}], "notes": [...]}` を出す。
一覧に入れるのは手順 2 のうち機械で決まるものだけ:

- 対象 repo の CLAUDE.md (あれば)
- plugin 同梱の本文の要素・原則の索引・原則 leaf 3 本 (この script の位置から解決する)
- list-matching-rules.py が返す rules (`paths` を持たない rules と、`paths` を読めず notes に挙がった rules を含む)
- list-harness-inventory.py が skill / claude-md / rules / agent と分けた path の component の reference。
  ディレクトリの path は配下の file を渡して分ける。hook は中身を読まないと決まらないので入れず notes に残す
- docs/agents/domain.md の「設計 doc の置き場」の表で、path が適用範囲に当たる行の索引の file。適用範囲の除外は、
  backtick の glob だけで書かれた節を機械で外し、そうでない除外の文は notes に残して当たる側に倒す。
  機械で決められない行 (適用範囲が空・索引が空か実在しない) は notes に残し、呼び出し元が読んで決める
- domain.md が backtick で案内する `…adr/` のディレクトリのうち、実在するものの下で、渡した path か変更対象の component の名前
  (skill のディレクトリ名・agent 定義の file 名 (拡張子を除く)) を本文に含み、status が Superseded / Deprecated でない ADR。
  名前は backtick で囲んだ形 (`name`・`<接頭辞>:name`・`/name`・`/<接頭辞>:name`) だけを数える (普通の語の一致は数えない)
  「- 決定の履歴: `<置き場>/adr/`」の箇条が root 相対で指す実在の置き場では ADR に代えて domain.md を入れ、照合に使う正本を手順で選ぶ。
  案内した置き場が入れ子なら、各 ADR に最も近い置き場の指定を使う

渡した path は、先頭の `./` と余分な `/` を除き、--root 配下の絶対 path は root 相対に直してから照合する。root の外の絶対 path は、
先頭の `/` を外した path が root の下に実在すればそれ (`/skills/foo/SKILL.md` は `skills/foo/SKILL.md`) として読む。実在しない root の外の path と、空・`/`・`.`
(root 全体になる path) は照合から外し、notes に出す。ディレクトリを辿るときは `.claude/worktrees` の下に入らない。

意味判断を要るもの (構成の正本・gate・path の抜き出し・主題語での ADR の grep) は入れない。呼び出し元の手順が読む。

prepare は `issues` (番号の列) と `required` を受け取る。各規範の `issues` は適用先で、省略は全件。
同じ実体の適用先を合わせ、各規範に今回だけ使う symlink の絶対 path `read_path` を付けて返す。

check --prepared は今回の `read_path` と reads の `rows` の `path` を逐語で照合する。
`uncovered` に未確認の規範を、`by_issue` に各 issue に適用される未確認の規範を返す。各規範は元の `path` と `why` を持つ。
--reads が無ければ確認済みは 0 件。複数の成功した照会結果は合わせて照合する。
準備できない規範には read_path の代わりに error を残し、適用先だけの未確認分に含める。

invariant:

1. check は、覆われない file が 1 つでもあれば exit 1、無ければ exit 0
2. 入力の形が違う (JSON でない・鍵が無い・file が読めない) か、下位の道具が失敗して、一覧・照合を決められないときは exit 2 で理由を stderr に出し、
   stdout には何も出さない
3. list は対象 repo に CLAUDE.md・rules・domain.md が無くても、plugin 同梱の file を返す
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

# 他の skill の file は、この file の dir からの相対 path 1 本で指す (skill の置き場の段数は配り方で変わり、この形の path だけがそれに合わせて書き換わる)
HERE = Path(__file__).resolve().parent
LIST_MATCHING_RULES = (HERE / "../../claude-config-reference/scripts/list-matching-rules.py").resolve()
LIST_HARNESS_INVENTORY = (HERE / "../../write-for-harness/scripts/list-harness-inventory.py").resolve()
COMPONENT_REFERENCES = (HERE / "../../write-for-harness/references/components").resolve()
LEAVES = (HERE / "../../principle-index/references/leaves").resolve()

PLUGIN_NORMS = [
    ((HERE / "../../issue-tracker-operations/references/body-elements.md").resolve(), "本文の要素 (軸 ①・② の判定基準)"),
    ((HERE / "../../principle-index/SKILL.md").resolve(), "原則の索引"),
    (LEAVES / "principle-ai-delegation-boundary.md", "軸 ③ の AFK 境界"),
    (LEAVES / "principle-norm-precedence.md", "軸 ③ の優先順位"),
    (LEAVES / "principle-design-conformance.md", "設計 doc に照らす検査と設計 doc の置き場の引き方"),
]
READ_COMPONENTS = {"skill", "claude-md", "rules", "agent"}
SKIPPED_DIRS = {".git", "__pycache__", "node_modules"}
OTHER_WORKTREES = Path(".claude") / "worktrees"
STATUS = re.compile(r"^\s*-?\s*Status:\s*(\S+)", re.IGNORECASE | re.MULTILINE)
RETIRED_STATUSES = ("superseded", "deprecated")
BACKTICK = re.compile(r"`([^`]+)`")
GLOB_LIST = re.compile(r"^\s*(?:`[^`]+`\s*[・、,]?\s*)+$")


class CoverageUndecidable(Exception):
    """入力の形の誤りか下位の道具の失敗で、一覧か照合を決められない。"""


def _load_glob_regex():
    spec = importlib.util.spec_from_file_location("list_matching_rules", LIST_MATCHING_RULES)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.glob_regex


glob_regex = _load_glob_regex()


def _real(path: Path) -> str:
    return str(path.resolve())


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run([str(script), *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise CoverageUndecidable(f"{script.name} が exit {proc.returncode} で終わった: {proc.stderr.strip()}")
    return proc


class Collector:
    def __init__(self) -> None:
        self.required: dict[str, str] = {}
        self.notes: list[str] = []

    def add(self, path: Path, why: str) -> None:
        self.required.setdefault(_real(path), why)

    def output(self) -> dict:
        return {"required": [{"path": path, "why": why} for path, why in self.required.items()], "notes": self.notes}


def _matching_rules(root: Path, paths: list[str], found: Collector) -> None:
    result = json.loads(_run(LIST_MATCHING_RULES, "--root", str(root), *paths).stdout)
    for rule in result["rules"]:
        found.add(root / rule, "`.claude/rules` の規則 (list-matching-rules.py が返したもの)")
    found.notes.extend(result.get("notes", []))


def _repo_relative(root: Path, raw: str) -> tuple[str | None, str]:
    """渡された path を root 相対にする。照合できないときは None と理由を返す。"""
    text = raw.strip()
    if not text:
        return None, "空"
    path = Path(os.path.normpath(text))
    if path.is_absolute():
        try:
            path = path.relative_to(root)
        except ValueError:
            try:
                path = path.resolve().relative_to(root)
            except ValueError:
                under_root = path.relative_to(path.anchor)
                if not under_root.parts or not (root / under_root).exists():
                    return None, "root の外"
                path = under_root
    if path == Path("."):
        return None, "root 全体で、変更対象を絞れない"
    if path.parts[0] == "..":
        return None, "root の外"
    return str(path), ""


def _repo_relative_paths(root: Path, paths: list[str], found: Collector) -> list[str]:
    placed: list[str] = []
    for raw in paths:
        path, reason = _repo_relative(root, raw)
        if path is None:
            found.notes.append(f"path `{raw}` ({reason}) は一覧の照合から外した: 変更対象の path を root 相対で渡し直す")
        else:
            placed.append(path)
    return placed


def _files_for_inventory(root: Path, paths: list[str]) -> list[str]:
    files: list[str] = []
    for path in paths:
        full = root / path
        if not full.is_dir():
            files.append(str(full))
            continue
        for dirpath, dirnames, filenames in os.walk(full):
            dirnames[:] = [name for name in dirnames
                           if name not in SKIPPED_DIRS and Path(dirpath, name) != root / OTHER_WORKTREES]
            files.extend(os.path.join(dirpath, name) for name in filenames)
    return files


def _component_references(root: Path, paths: list[str], found: Collector) -> None:
    files = _files_for_inventory(root, paths)
    if not files:
        return
    proc = _run(LIST_HARNESS_INVENTORY, *files)
    hooks: list[str] = []
    for line in proc.stdout.splitlines():
        path, _, component = line.rpartition(" - ")
        if component in READ_COMPONENTS:
            found.add(COMPONENT_REFERENCES / f"{component}.md", f"{component} の component の reference (変更対象に {component} がある)")
        elif component == "hook":
            hooks.append(os.path.relpath(path, root))
    if hooks:
        found.notes.append("hook の file は注入文を持つかを中身を読んで決める (持てば hook-inject の component の reference を読む): "
                           + "、".join(sorted(hooks)))


def _design_rows(domain_text: str) -> list[dict]:
    """設計 doc の置き場の表の行。適用範囲の cell は含める glob・外す glob・glob で書けない除外の文に分ける。"""
    section = re.search(r"^##\s*設計 doc の置き場\s*$(.*?)(?=^##\s|\Z)", domain_text, re.MULTILINE | re.DOTALL)
    if not section:
        return []
    rows = []
    for line in section.group(1).splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 3 or not BACKTICK.search(cells[0]):
            continue
        sentences = [part.strip() for part in cells[1].split("。") if part.strip()]
        include = BACKTICK.findall(sentences[0]) if sentences else []
        exclude: list[str] = []
        unwritable: list[str] = []
        for sentence in sentences[1:]:
            if "除く" not in sentence:
                continue
            clauses = sentence.split("と、")
            for clause in clauses:
                body = re.sub(r"は除く\s*$", "", clause)
                if GLOB_LIST.match(body):
                    exclude.extend(BACKTICK.findall(body))
                else:
                    unwritable.append(clause.strip())
        rows.append({"place": BACKTICK.search(cells[0]).group(1), "include": include, "exclude": exclude,
                     "unwritable": unwritable, "index": (BACKTICK.search(cells[2]) or [None, ""])[1]})
    return rows


def _design_docs(root: Path, paths: list[str], domain_text: str | None, found: Collector) -> None:
    if domain_text is None:
        return
    rows = _design_rows(domain_text)
    if not rows:
        found.notes.append("docs/agents/domain.md に「設計 doc の置き場」の表が無い: 設計 doc は一覧に入らない")
    candidates = [path + "/" if (root / path).is_dir() else path for path in paths]
    for row in rows:
        if not row["include"]:
            found.notes.append(f"{row['place']} は適用範囲が空: 設計 doc の中身から変更対象に当たるかを読んで決める")
            continue
        include = [glob_regex(glob) for glob in row["include"]]
        exclude = [glob_regex(glob) for glob in row["exclude"]]
        hits = [c for c in candidates if any(r.fullmatch(c) for r in include) and not any(r.fullmatch(c) for r in exclude)]
        if not hits:
            continue
        for sentence in row["unwritable"]:
            found.notes.append(f"{row['place']} の適用範囲の除外「{sentence}」は glob で書けないので外していない (当たる側に倒した): "
                               "除外に当たるかを読んで決める")
        index = root / row["place"] / row["index"] if row["index"] else None
        if index is None or not index.is_file():
            found.notes.append(f"{row['place']} に当たる path があるが、索引の file が空か実在しない: 置き場を読んで当たる設計 doc を決める")
            continue
        found.add(index, f"設計 doc の索引 ({row['place']}。適用範囲に当たる path がある)")


def _adr_dirs(root: Path, domain_text: str | None, found: Collector) -> dict[Path, bool]:
    """案内された置き場ごとに、決定の履歴と宣言されているかを返す。"""
    if domain_text is None:
        return {}
    lines = domain_text.split("\n")
    tokens = MarkdownIt().parse(domain_text)
    history = {
        match.group(1)
        for token in tokens
        if token.type == "list_item_open" and token.map
        if (match := re.fullmatch(r"- 決定の履歴: `([^`\s]+/adr/)`", lines[token.map[0]]))
    }
    names = (
        child.content for token in tokens for child in token.children or []
        if child.type == "code_inline" and child.content.endswith("adr/") and " " not in child.content
    )
    directories = {}
    for name in names:
        declared = name in history
        if declared and Path(name).is_absolute():
            continue
        path = root / name
        if not path.is_dir():
            continue
        directory = path.resolve()
        if not declared:
            directories.setdefault(directory, False)
        elif directory.is_relative_to(root):
            directories[directory] = True
    if any(directories.values()):
        found.add(root / "docs/agents/domain.md", "決定の履歴の宣言と現行の正本の案内")
    return directories


def _component_names(root: Path, paths: list[str]) -> list[str]:
    """変更対象の skill のディレクトリ名 (SKILL.md を持つ最も近い祖先の名前) と、agent 定義の file 名 (拡張子を除く)。"""
    names: dict[str, None] = {}
    for path in map(Path, paths):
        if path.name == "SKILL.md" and path.parent.name:
            names[path.parent.name] = None
        elif path.parent.name == "agents" and path.suffix == ".md":
            names[path.stem] = None
        else:
            skill_dir = next((parent for parent in [path, *path.parents]
                              if parent.name and (root / parent / "SKILL.md").is_file()), None)
            if skill_dir is not None:
                names[skill_dir.name] = None
    return list(names)


def _names_in(text: str, name: str) -> bool:
    """name を backtick で囲んだ形 (`name`・`<接頭辞>:name`・`/name`・`/<接頭辞>:name`) で本文に書いているか。"""
    return re.search(rf"`/?(?:[A-Za-z0-9_-]+:)?{re.escape(name)}`", text) is not None


def _adr_files(directory: Path, directories: dict[Path, bool]) -> list[Path]:
    """別に案内された置き場は、その置き場を起点に扱う。"""
    files = []
    for base, subdirs, names in os.walk(directory):
        subdirs[:] = [name for name in subdirs if Path(base, name) not in directories]
        files.extend(Path(base, name) for name in names if name.endswith(".md"))
    return sorted(files)


def _adrs(root: Path, paths: list[str], domain_text: str | None, found: Collector) -> None:
    names = _component_names(root, paths)
    directories = _adr_dirs(root, domain_text, found)
    for directory, is_history in directories.items():
        if is_history:
            continue
        for adr in _adr_files(directory, directories):
            text = adr.read_text(encoding="utf-8", errors="replace")
            status = STATUS.search(text)
            if status and status.group(1).lower().startswith(RETIRED_STATUSES):
                continue
            if any(path in text for path in paths):
                found.add(adr, "ADR (変更対象の path を本文に含み、status が有効)")
            elif named := next((name for name in names if _names_in(text, name)), None):
                found.add(adr, f"ADR (変更対象の component の名前 `{named}` を本文に含み、status が有効)")


def list_required(root: Path, paths: list[str]) -> dict:
    found = Collector()
    if (root / "CLAUDE.md").is_file():
        found.add(root / "CLAUDE.md", "対象 repo の CLAUDE.md")
    for path, why in PLUGIN_NORMS:
        found.add(path, f"plugin 同梱: {why}")
    paths = _repo_relative_paths(root, paths, found)
    _matching_rules(root, paths, found)
    _component_references(root, paths, found)
    domain = root / "docs" / "agents" / "domain.md"
    domain_text = domain.read_text(encoding="utf-8") if domain.is_file() else None
    _design_docs(root, paths, domain_text, found)
    _adrs(root, paths, domain_text, found)
    return found.output()


def _read_json(path: Path, what: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CoverageUndecidable(f"{what} ({path}) を JSON として読めない: {error}") from error
    if not isinstance(data, dict):
        raise CoverageUndecidable(f"{what} ({path}) の最上位が object でない")
    return data


def _entries(data: dict, key: str, what: str, with_why: bool) -> list[dict]:
    items = data.get(key)
    if not isinstance(items, list) or not all(isinstance(item, dict) and isinstance(item.get("path"), str) for item in items):
        raise CoverageUndecidable(f"{what} の {key} が path (文字列) を持つ object の list でない")
    if with_why and not all(isinstance(item.get("why", ""), str) for item in items):
        raise CoverageUndecidable(f"{what} の {key} の why が文字列でない")
    return items


def _issue_numbers(value: object) -> list[int]:
    if (not isinstance(value, list) or not value
            or any(type(number) is not int or number < 1 for number in value)
            or len(set(value)) != len(value)):
        raise CoverageUndecidable("issues は重複のない正の issue 番号の非空 list が必要")
    return value


def require_scope(issues: list[int], required: list[dict]) -> None:
    # 毎回読む規範があるので、適用先から落ちた issue を確認済みにはできない。
    missing = set(issues)
    for item in required:
        missing.difference_update(_issue_numbers(item.get("issues", issues)))
    if missing:
        raise CoverageUndecidable(f"規範の適用先に無い issue: {sorted(missing)}")


def prepare_reads(required_file: Path) -> dict:
    data = _read_json(required_file, "required")
    issues = _issue_numbers(data.get("issues"))
    required = _entries(data, "required", "required", True)
    require_scope(issues, required)
    norms: dict[str, dict] = {}
    prepared = []
    for item in required:
        if not Path(item["path"]).is_absolute():
            raise CoverageUndecidable("required の path は絶対 path が必要")
        scope = _issue_numbers(item.get("issues", issues))
        if set(scope) - set(issues):
            raise CoverageUndecidable("required に検査対象外の issue 番号がある")
        try:
            path = str(Path(item["path"]).resolve(strict=True))
        except (OSError, RuntimeError) as error:
            prepared.append({"path": item["path"], "why": item.get("why", ""), "issues": scope, "error": str(error)})
            continue
        norm = norms.setdefault(path, {"path": path, "why": [], "issues": set()})
        why = item.get("why", "")
        if why and why not in norm["why"]:
            norm["why"].append(why)
        norm["issues"].update(scope)

    directory = Path(tempfile.mkdtemp(prefix="norm-coverage-")).resolve()
    for index, norm in enumerate(norms.values(), start=1):
        read_path = directory / str(index) / Path(norm["path"]).name
        row = {"path": norm["path"], "why": " / ".join(norm["why"]), "issues": sorted(norm["issues"])}
        try:
            read_path.parent.mkdir()
            read_path.symlink_to(norm["path"])
            row["read_path"] = str(read_path)
        except OSError as error:
            row["error"] = str(error)
        prepared.append(row)
    return {"issues": issues, "required": prepared}


def check_coverage(required_file: Path, reads_files: list[Path]) -> dict:
    data = _read_json(required_file, "required")
    required = _entries(data, "required", "required", True)
    read = {row["path"] for reads_file in reads_files
            for row in _entries(_read_json(reads_file, "reads"), "rows", "reads", False)}
    by_issue: dict[int, list[dict]] = {issue: [] for issue in _issue_numbers(data.get("issues"))}
    require_scope(list(by_issue), required)
    uncovered = []
    for item in required:
        read_path = item.get("read_path")
        if not item.get("error") and (
                not isinstance(read_path, str) or not Path(read_path).is_absolute() or read_path == item["path"]):
            raise CoverageUndecidable("照合には prepare が作った読み取り path が必要")
        scope = _issue_numbers(item.get("issues"))
        if set(scope) - by_issue.keys():
            raise CoverageUndecidable("required に検査対象外の issue 番号がある")
        try:
            valid = (not item.get("error") and Path(read_path).is_symlink()
                     and str(Path(read_path).resolve(strict=True)) == item["path"])
        except (OSError, RuntimeError):
            valid = False
        if valid and read_path in read:
            continue
        missing = {"path": item["path"], "why": item.get("why", "")}
        if not valid:
            missing["error"] = item.get("error") or "今回の読み取り path から元の規範を確認できない"
        uncovered.append(missing)
        for issue in scope:
            by_issue[issue].append(missing)
    return {"uncovered": uncovered, "by_issue": by_issue}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--root", type=Path, required=True)
    listing.add_argument("paths", nargs="*")
    preparing = commands.add_parser("prepare")
    preparing.add_argument("--required", type=Path, required=True)
    checking = commands.add_parser("check")
    checking.add_argument("--prepared", type=Path, required=True)
    checking.add_argument("--reads", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            print(json.dumps(list_required(args.root.resolve(), args.paths), ensure_ascii=False, indent=2))
            return 0
        if args.command == "prepare":
            print(json.dumps(prepare_reads(args.required), ensure_ascii=False, indent=2))
            return 0
        result = check_coverage(args.prepared, args.reads)
    except (CoverageUndecidable, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["uncovered"] else 0


if __name__ == "__main__":
    sys.exit(main())
