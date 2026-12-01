#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""merge の前の確かめ (references/merge-check.md) の項目 1〜6 に当たるかを判定し、JSON で stdout へ出す。

入力は、手順が tracker の CLI の出力をそのまま保存した CL の file と、cwd の repo の git の履歴だけ。
tracker を読み書きせず、merge もしない。項目 3 の人の答えの出典を記録から引き直す確かめは、記録が入力に
無いので持たず、説明文に逐語で載るかの照合 (`listed_as_answered`) までを出す。

サブコマンド:

- `command --tracker gh|glab --number <N> --repo <CL の repo>`: check が読む CL の file を作る取得コマンドを 1 行で出す
- `check --cl <file> --remote <remote> [--recorded-head <SHA>] [--pending-output <file>]...`:
  CL の file (gh の `pr view --json` の形か glab の `mr view --comments --output json` の形) と、これから投稿する
  保存したレビュー出力 (投稿の順に渡す) を読み、項目ごとの結果を出す。`--recorded-head` を渡したときだけ項目 6 を判定する

CL の file の鍵 (gh / glab): draft は `isDraft` / `draft`、head は `headRefOid` / `sha`、target は
`baseRefName` / `target_branch`、コメントは `comments[]` / `Notes[]` (glab は `system` が false のものだけ) の
`body` と `createdAt` / `created_at`、説明文は `body` / `description`。

投稿の印は、本 skill の SKILL.md の「観点が走った巡の印」の段落とその前後の template から実行のたびに読む
(写しを持たない)。段落か template を読めなければ exit 2 で止まる。

語と項目の定義 (GitHub・GitLab のほかの tracker では、手順がこの定義を CL の状態と git の履歴に手で当てる):

- 巡: CL のコメント (投稿の古い順) と保存したレビュー出力 (渡した順) のうち、投稿の印を持つもの。
  最後の巡はその末尾。全差分の巡は、`reviewed:` の左側が `<remote>/<target>` に含まれる最も新しい巡。
  確かめる巡は全差分の巡から最後の巡まで (全差分の巡が無ければ全部の巡)
- CL 自身の commit: `<remote>/<target>` に含まれない commit。target を取り込む merge commit は、親が 2 つ以上で、
  どれかの親が `<remote>/<target>` に含まれる commit (conflict の解消の中身は読まない)
- 記録: 最後の巡の、行頭 (見出し・箇条・引用の印を除いて読む) が「レビュー後に修正 (未レビュー)」の行
  (文言の前後の強調の印 `*`・`_` を除いて、その文言だけか、その後に `:` か `：` が続く行。文言の途中の印は除かない) から後ろと、最後の巡より後のコメントのうち同じ行を持つもののその行から後ろ。記録に挙がった commit は、記録の中の
  SHA (7 文字以上の短縮形を含む) で指したものか、記録の 1 行と件名が、どちらも箇条の印・backtick・SHA を除いて一致する (行は件名に「 — 」で説明を続けてもよい) もので、
  除いた後の件名を持つ commit が範囲の中に 1 本だけで、その行が指す件名も 1 つだけのもの
- 項目 1: CL が draft
- 項目 2: 巡が無いか、最後の巡の `reviewed:` 行の 2 つの SHA が commit に解決しない
- 項目 3: 確かめる巡のどれかの `### Consider` 節 (次の `#` が 3 個以下の見出しまで。fence の中の行は見出しに数えず、fence は
  開いた記号と同じ記号で同じ長さ以上の行で閉じる。info string に backtick を含む backtick の行は fence を開かない) に
  「該当なし」以外の行がある。行ごとに、CL の説明文の `### 人が答えた件` 節のどれかの行 (箇条・番号の印を除く) が
  その行 (箇条の印を除く) と同じか、その行に空白で続けたものか (`listed_as_answered`) を添える
- 項目 4: 全差分の巡の右側から head までの CL 自身の commit のうち、確かめる巡の範囲にも入らず、target を取り込む
  merge commit でもないものが、記録に挙がっていないか、挙がっていても変更 file に拡張子 `.md` でないものを含むか、
  `.md` の frontmatter (先頭の `---` から次の `---` まで。実行時に読まれる設定。閉じが無ければ file 全体、symlink なら
  向き先、submodule なら指す commit。byte のまま比べる) を変える。
  全差分の巡が無ければ判定しない (null)
- 項目 5: 全差分の巡が無い。`reviewed:` の SHA が commit に解決しない巡は、どの項目の範囲にも数えず `unresolved_rounds` に出し、
  項目 5 に当たるときはその根拠にも足す
- 項目 6: 控えた head から今の head までの CL 自身の commit に、target を取り込む merge commit でないものがある。
  無ければ控えを今の head へ更新する

invariant (破ると exit 非 0 にするか、項目に当てる条件。項目の基準は上の定義が持つ):

1. 投稿の印を SKILL.md から読めなければ exit 2 (記憶の書式で判定しない)
2. CL の head か `<remote>/<target>` が cwd の repo で commit に解決しないか、記録に挙がった commit の親が commit object の
   parent の行と違えば (shallow clone の境界・info/grafts) exit 2 (fetch の漏れを当たらないと読まない。本物の root commit は親なしと読む)
3. 項目 5 は上の定義の「項目 5」で当てる
4. 項目 4 は上の定義の「項目 4」で当て、記録に挙がった commit も定義を満たさなければ当てる
5. 項目 4 と 6 は target を取り込む merge commit を数えない
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

SKILL_MD = Path(__file__).resolve().parent.parent / "SKILL.md"
MARKER_PARAGRAPH = "**観点が走った巡の印**"
RECORD_HEADING = "レビュー後に修正 (未レビュー)"
CONSIDER_TITLE = "Consider"
ANSWERED_TITLE = "人が答えた件"
DOCS_SUFFIX = ".md"
NONE_LINE = "該当なし"
SHA_TOKEN = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
BULLET = re.compile(r"^(?:[-*+]|\d+\.)\s+")
LEAD_MARKS = re.compile(r"^[\s#>*+-]*")
# 行頭の印を除いた後、前後の強調の印 (*・_) を許して見出しの文言だけか、その後に : か ： が続く行
RECORD_LINE = re.compile(r"[*_]*\s*" + re.escape(RECORD_HEADING) + r"\s*[*_]*\s*(?:[:：]|$)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(\S.*)$")


class Fatal(Exception):
    """判定を出せない入力。exit 2 で stderr に 1 行を出す。"""


# --- 投稿の印 -------------------------------------------------------------------


@dataclass(frozen=True)
class Marker:
    stage_prefix: str  # 例 "段階: "
    stages: tuple[str, ...]
    stage_sep: str  # 段階名の後に続く区切り
    stop_suffix: str  # 止まった巡の段階行の末尾
    reviewed_prefix: str
    reviewed_sep: str

    def is_round(self, text: str) -> bool:
        lines = text.splitlines()
        stage_ok = any(
            any(line.startswith(f"{self.stage_prefix}{s}{self.stage_sep}") for s in self.stages)
            and not line.rstrip().endswith(self.stop_suffix)
            for line in lines
        )
        return stage_ok and any(line.startswith(self.reviewed_prefix) for line in lines)

    def reviewed(self, text: str) -> tuple[str, str] | None:
        pat = re.compile(
            rf"^{re.escape(self.reviewed_prefix)}([0-9a-f]{{7,40}}){re.escape(self.reviewed_sep)}([0-9a-f]{{7,40}})\s*$",
            re.MULTILINE,
        )
        m = pat.search(text)
        return (m.group(1), m.group(2)) if m else None


def _code_blocks(text: str) -> list[tuple[int, list[str]]]:
    """(開始位置, 行) の list。"""
    blocks = []
    for m in re.finditer(r"^```[^\n]*\n(.*?)^```", text, re.MULTILINE | re.DOTALL):
        blocks.append((m.start(), m.group(1).splitlines()))
    return blocks


def _template_line(lines: list[str], key: str) -> tuple[str, list[str], str]:
    """key で始まる template の行を、接頭辞・最初の <...> の選択肢・その後の区切りに分ける。"""
    for line in lines:
        if line.startswith(key):
            m = re.match(r"^([^<]*)<([^>]*)>([^<]*)", line)
            if m:
                return m.group(1), [s.strip() for s in m.group(2).split("|")], m.group(3)
    raise Fatal(f"{SKILL_MD}: template に {key!r} で始まる行が無い")


def read_marker(skill_md: Path) -> Marker:
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError as e:
        raise Fatal(f"{skill_md} を読めない: {e}") from e
    at = text.find(MARKER_PARAGRAPH)
    if at < 0:
        raise Fatal(f"{skill_md} に {MARKER_PARAGRAPH} の段落が無い")
    paragraph = text[at:].split("\n\n", 1)[0]
    codes = re.findall(r"`([^`]+)`", paragraph)
    keys = [c for c in codes if c.endswith(":")]
    stops = [c for c in codes if c.startswith("—")]
    if len(keys) < 2 or not stops:
        raise Fatal(f"{skill_md}: {MARKER_PARAGRAPH} の段落から段階の行・reviewed の行・停止の末尾を読めない")
    stage_key, reviewed_key, stop_suffix = keys[0], keys[1], stops[0]
    blocks = _code_blocks(text)
    after = [b for b in blocks if b[0] > at]
    if not after:
        raise Fatal(f"{skill_md}: {MARKER_PARAGRAPH} の後に template が無い")
    run = after[0][1]
    stage_prefix, stages, stage_sep = _template_line(run, stage_key)
    reviewed_prefix, _, reviewed_sep = _template_line(run, reviewed_key)
    reviewed_sep = reviewed_sep.strip() or reviewed_sep
    return Marker(stage_prefix, tuple(stages), stage_sep, stop_suffix, reviewed_prefix, reviewed_sep)


# --- CL の file -----------------------------------------------------------------


@dataclass
class Cl:
    draft: bool
    head: str
    target: str
    body: str
    comments: list[str]  # 投稿の古い順


def read_cl(path: str) -> Cl:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Fatal(f"CL の file {path} を JSON として読めない: {e}") from e
    if "headRefOid" in data:
        keys = ("isDraft", "headRefOid", "baseRefName", "body", "comments")
        missing = [k for k in keys if k not in data]
        if missing:
            raise Fatal(f"{path}: gh の形の鍵が無い: {', '.join(missing)} (command が出すコマンドで取り直す)")
        notes = sorted(data["comments"] or [], key=lambda c: c.get("createdAt") or "")
        return Cl(bool(data["isDraft"]), data["headRefOid"], data["baseRefName"], data["body"] or "",
                  [c.get("body") or "" for c in notes])
    if "sha" in data and "iid" in data:
        keys = ("draft", "sha", "target_branch", "description", "Notes")
        missing = [k for k in keys if k not in data]
        if missing:
            raise Fatal(f"{path}: glab の形の鍵が無い: {', '.join(missing)} (command が出すコマンドで取り直す)")
        notes = [n for n in (data["Notes"] or []) if not n.get("system")]
        notes.sort(key=lambda n: n.get("created_at") or "")
        return Cl(bool(data["draft"]), data["sha"], data["target_branch"], data["description"] or "",
                  [n.get("body") or "" for n in notes])
    raise Fatal(f"{path}: gh (headRefOid) の形でも glab (iid と sha) の形でもない")


# --- git ------------------------------------------------------------------------


def _env() -> dict[str, str]:
    """git を replace ref を効かせずに起動する env (差し替えた object の中身で判定しない)。"""
    return {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    # UTF-8 でない byte (別の符号化の文書・path) で traceback に落ちないよう、置き換えて読む
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", env=_env())


def _git_out(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=True,
                          env=_env()).stdout.strip()


def _commit(ref: str) -> str | None:
    proc = _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return proc.stdout.strip() if proc.returncode == 0 else None


def _is_ancestor(a: str, b: str) -> bool:
    """exit 1 だけを偽と読む。それ以外の非 0 は git 自体の失敗で、当たる・当たらないに読まない。"""
    proc = _git("merge-base", "--is-ancestor", a, b)
    if proc.returncode not in (0, 1):
        raise subprocess.CalledProcessError(proc.returncode, proc.args, proc.stdout, proc.stderr)
    return proc.returncode == 0


def _rev_list(*args: str) -> list[str]:
    out = _git_out("rev-list", "--reverse", *args)
    return out.splitlines() if out else []


def _subject(sha: str) -> str:
    return _git_out("log", "-1", "--format=%s", sha)


def _files(sha: str, parent: str | None) -> list[str]:
    """NUL 区切りの byte で読む (非 ASCII の path を引用符で包む core.quotePath を避ける)。

    os.fsdecode で戻せる str にする (UTF-8 でない path も ls-tree へ同じ byte で渡る)。parent が None (root commit) なら
    --root で読む。
    """
    revs = [parent, sha] if parent else ["--root", sha]
    out = subprocess.run(["git", "diff-tree", "-z", "--no-commit-id", "--name-only", "-r", *revs],
                         capture_output=True, check=True, env=_env()).stdout
    return sorted({os.fsdecode(p) for p in out.split(b"\0") if p})


def _parents(sha: str) -> list[str]:
    return _git_out("rev-list", "--parents", "-n", "1", sha).split()[1:]


def _first_parent(sha: str) -> str | None:
    """sha の第 1 親。root commit なら None。

    git が引く親が commit object の parent の行と違う (shallow clone の境界か info/grafts が親を隠すか差し替える) なら
    Fatal (fetch の漏れや差し替えた親を、本物の親と読まない)。replace ref は _env で効かせない。
    """
    parents = _parents(sha)
    header = _git_out("cat-file", "commit", sha).split("\n\n", 1)[0]
    written = [line.split()[1] for line in header.splitlines() if line.startswith("parent ")]
    if parents != written:
        raise Fatal(f"{sha} の親が commit object の parent の行と違う (shallow clone の境界か info/grafts。"
                    "shallow なら git fetch --unshallow で取り直し、そうでなければ info/grafts を確かめる)")
    return parents[0] if parents else None


def _shown(path: str) -> str:
    """出力に載せる path。UTF-8 でない byte は置き換える。"""
    return os.fsencode(path).decode("utf-8", "replace")


def _frontmatter(rev: str | None, path: str) -> bytes | None:
    """rev の path の frontmatter (先頭の `---` から次の `---` まで) の byte 列。

    None を返すのは、rev が無い (root commit の親) か、path に file が無いか directory か、frontmatter が無いとき。
    byte のまま返す (改行コード・BOM・末尾の空白の変更も比べる)。
    閉じの `---` が無ければ file 全体を返す (どこを変えても frontmatter の変更に数える)。
    symlink は向き先を、submodule (gitlink) は指す commit を返す (張り替えを変更に数える)。
    git 自体の失敗 (blob を取り寄せられない等) は CalledProcessError。
    """
    if rev is None:
        return None
    # path は repo root 相対で、文字どおりに読む (`:` で始まる名前を pathspec の magic に読ませない)。無ければ空
    entry = _git_out("--literal-pathspecs", "ls-tree", "--full-tree", rev, "--", path)
    if not entry:
        return None
    mode, kind, obj = entry.split("\t", 1)[0].split(" ")
    if kind == "tree":  # file でなく directory
        return None
    if mode == "160000":
        return b"gitlink: " + obj.encode()
    data = subprocess.run(["git", "cat-file", "blob", obj], capture_output=True, check=True, env=_env()).stdout
    if mode == "120000":
        return b"symlink: " + data
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    lines = data[len(bom):].splitlines(keepends=True)
    if not lines or lines[0].strip() != b"---":
        return None
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == b"---"), None)
    return data if end is None else bom + b"".join(lines[: end + 1])


def _is_target_merge(sha: str, target: str) -> bool:
    parents = _parents(sha)
    return len(parents) >= 2 and any(_is_ancestor(p, target) for p in parents)


def _commit_ref(sha: str) -> dict:
    return {"sha": sha, "subject": _subject(sha)}


# --- 判定 -----------------------------------------------------------------------


@dataclass
class Round:
    source: str
    text: str
    reviewed: tuple[str, str] | None = None  # 解決した full SHA
    unresolved: str | None = None  # reviewed: 行はあるが commit に解決しない SHA


@dataclass
class Result:
    items: list[dict] = field(default_factory=list)

    def add(self, number: int, hit: bool | None, evidence: list, **extra) -> None:
        self.items.append({"number": number, "hit": hit, "evidence": evidence, **extra})


def _headings(text: str) -> list[tuple[int, int, str]]:
    """(行番号, 段, 見出しの文) の list。fence の中の行は見出しに数えない。"""
    found, fence = [], None  # 開いている fence の記号の並び (```` や ~~~~ を含む)
    for i, line in enumerate(text.splitlines()):
        f = FENCE.match(line)
        if f:
            mark = f.group(1)
            if fence is None:
                if mark[0] == "`" and "`" in f.group(2):
                    continue  # info string に backtick を含む行は fence を開かない (CommonMark)
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) and not f.group(2).strip():
                fence = None
            continue
        m = HEADING.match(line)
        if m and fence is None:
            found.append((i, len(m.group(1)), m.group(2).strip()))
    return found


def _section_lines(text: str, title: str) -> list[tuple[str | None, str]]:
    """`### <title>` 節の行を (囲む ## 見出し, 行) で返す。節は次の `#` が 3 個以下の見出しで閉じる (`####` 以下の小見出しの下の行も節に数え、当たる側に倒す)。"""
    lines = text.splitlines()
    heads = _headings(text)
    found = []
    for k, (i, level, name) in enumerate(heads):
        if level != 3 or name != title:
            continue
        parent = next((n for j, lv, n in reversed(heads[:k]) if lv <= 2), None)
        end = next((j for j, lv, _ in heads[k + 1:] if lv <= 3), len(lines))
        found += [(parent, line) for line in lines[i + 1:end]]
    return found


def _consider_lines(text: str, answered: list[str]) -> list[dict]:
    found = []
    for section, line in _section_lines(text, CONSIDER_TITLE):
        body = line.strip()
        item = BULLET.sub("", body)
        if body and item != NONE_LINE:
            found.append({"section": section, "line": body,
                          "listed_as_answered": any(a == item or a.startswith(item + " ") for a in answered)})
    return found


def _record_lines(text: str) -> list[str] | None:
    """行頭が記録の見出しの行から後ろの行。無ければ None。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if RECORD_LINE.match(LEAD_MARKS.sub("", line).rstrip()):
            return lines[i:]
    return None


def _record(rounds: list[Round], texts: list[tuple[str, str]]) -> list[str]:
    """最後の巡に書き足した記録と、その後に足したコメントの記録。"""
    last = rounds[-1]
    out = _record_lines(last.text) or []
    seen = False
    for source, text in texts:
        if source == last.source:
            seen = True
            continue
        if seen:
            out += _record_lines(text) or []
    return out


def _normalize(line: str) -> str:
    """箇条・番号の印、backtick、SHA を除く。記録の行と件名の両方に当てて比べる。"""
    body = SHA_TOKEN.sub("", BULLET.sub("", line.strip())).replace("`", "")
    return " ".join(body.split()).strip(" :—-")


def _named_in_record(shas: list[str], record: list[str]) -> set[str]:
    tokens = {t for line in record for t in SHA_TOKEN.findall(line)}
    named = {s for s in shas if any(s.startswith(t) for t in tokens)}
    by_key: dict[str, list[str]] = {}
    for s in shas:
        key = _normalize(_subject(s))
        if key:
            by_key.setdefault(key, []).append(s)
    for line in {_normalize(line) for line in record}:
        hit = [owners for key, owners in by_key.items() if line == key or line.startswith(key + " —")]
        # 件名が範囲の中で 1 本に決まり、行が指す件名も 1 つに決まるときだけ挙がったとする
        if len(hit) == 1 and len(hit[0]) == 1:
            named.add(hit[0][0])
    return named


def check(cl: Cl, remote: str, recorded_head: str | None, pending: list[str], marker: Marker) -> dict:
    target = f"{remote}/{cl.target}"
    if _commit(target) is None:
        raise Fatal(f"{target} が commit に解決しない (remote を fetch したか確かめる)")
    head = _commit(cl.head)
    if head is None:
        raise Fatal(f"CL の head {cl.head} が cwd の repo に無い (remote を fetch したか確かめる)")

    texts = [(f"comment {i + 1}", body) for i, body in enumerate(cl.comments)]
    for path in pending:
        try:
            texts.append((f"pending {path}", Path(path).read_text(encoding="utf-8")))
        except OSError as e:
            raise Fatal(f"保存したレビュー出力 {path} を読めない: {e}") from e
    rounds = [Round(src, text) for src, text in texts if marker.is_round(text)]
    for r in rounds:
        pair = marker.reviewed(r.text)
        if pair:
            left, right = _commit(pair[0]), _commit(pair[1])
            if left and right:
                r.reviewed = (left, right)
            else:
                r.unresolved = "..".join(pair)
    unresolved = [f"{r.source} の reviewed: {r.unresolved} が commit に解決しない" for r in rounds if r.unresolved]

    res = Result()
    res.add(1, cl.draft, ["draft"] if cl.draft else [])

    if not rounds:
        res.add(2, True, ["投稿の印を持つ巡が無い"])
    elif rounds[-1].reviewed is None:
        res.add(2, True, [f"最後の巡 ({rounds[-1].source}) の reviewed: 行から 2 つの commit を読めない"])
    else:
        res.add(2, False, [])

    full = None
    for i in range(len(rounds) - 1, -1, -1):
        if rounds[i].reviewed and _is_ancestor(rounds[i].reviewed[0], target):
            full = i
            break
    checked = list(range(full, len(rounds))) if full is not None else list(range(len(rounds)))

    answered = [BULLET.sub("", line.strip()) for _, line in _section_lines(cl.body, ANSWERED_TITLE)]
    considers = [
        {"round": rounds[i].source, **c} for i in checked for c in _consider_lines(rounds[i].text, answered)
    ]
    res.add(3, bool(considers), considers)

    if full is None:
        res.add(4, None, ["全差分の巡が無いので判定しない (項目 5 に当たる)"])
        reason = "投稿の印を持つ巡が無い" if not rounds else f"reviewed: の左側が {target} に含まれる巡が無い"
        res.add(5, True, [reason, *unresolved])
    else:
        reviewed_shas: set[str] = set()
        for i in checked:
            if rounds[i].reviewed:
                left, right = rounds[i].reviewed
                reviewed_shas.update(_rev_list(f"{left}..{right}"))
        outside = [
            s for s in _rev_list(f"{rounds[full].reviewed[1]}..{head}", f"^{target}")
            if s not in reviewed_shas and not _is_target_merge(s, target)
        ]
        named = _named_in_record(outside, _record(rounds, texts))
        hits = []
        for s in outside:
            if s not in named:
                hits.append({**_commit_ref(s), "reason": "記録に挙がっていない"})
                continue
            parent = _first_parent(s)  # 変更 file より先に引く (shallow の境界を tree 全体の変更と読まない)
            files = _files(s, parent)
            not_docs = [f for f in files if not f.endswith(DOCS_SUFFIX)]
            if not_docs:
                hits.append({**_commit_ref(s), "reason": "記録に挙がったが拡張子 .md でない file を変える",
                             "files": [_shown(f) for f in not_docs]})
                continue
            front = [f for f in files if _frontmatter(parent, f) != _frontmatter(s, f)]
            if front:
                hits.append({**_commit_ref(s), "reason": "記録に挙がったが .md の frontmatter を変える",
                             "files": [_shown(f) for f in front]})
        res.add(4, bool(hits), hits)
        res.add(5, False, [])

    out = {
        "head": head,
        "target": target,
        "rounds": [{"source": r.source, "reviewed": "..".join(r.reviewed) if r.reviewed else None} for r in rounds],
        "unresolved_rounds": unresolved,
        "full_round": rounds[full].source if full is not None else None,
        "checked_rounds": [rounds[i].source for i in checked],
    }

    if recorded_head is not None:
        recorded = _commit(recorded_head)
        if recorded is None:
            raise Fatal(f"控えた head {recorded_head} が cwd の repo に無い")
        grown = _rev_list(f"{recorded}..{head}", f"^{target}")
        own = [s for s in grown if not _is_target_merge(s, target)]
        res.add(6, bool(own), [_commit_ref(s) for s in own], recorded_head=recorded if own else head)

    out["items"] = res.items
    return out


# --- CLI ------------------------------------------------------------------------


def fetch_command(tracker: str, number: str, repo: str) -> str:
    if tracker == "gh":
        return f"gh pr view {number} -R {repo} --json isDraft,headRefOid,baseRefName,body,comments"
    return f"glab mr view {number} -R {repo} --comments --output json"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # 呼び出し元は stderr の 1 行目を読むので、usage は出さず原因だけを出す
        print(message, file=sys.stderr)
        sys.exit(2)


def main(argv: list[str]) -> int:
    ap = _Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("command")
    c.add_argument("--tracker", required=True, choices=("gh", "glab"))
    c.add_argument("--number", required=True)
    c.add_argument("--repo", required=True)
    k = sub.add_parser("check")
    k.add_argument("--cl", required=True, help="取得コマンドの出力をそのまま保存した file")
    k.add_argument("--remote", required=True)
    k.add_argument("--recorded-head", help="控えた head の SHA。渡したときだけ項目 6 を判定する")
    k.add_argument("--pending-output", action="append", default=[], help="これから投稿する保存したレビュー出力 (投稿の順)")
    args = ap.parse_args(argv)
    if args.cmd == "command":
        print(fetch_command(args.tracker, args.number, args.repo))
        return 0
    try:
        result = check(read_cl(args.cl), args.remote, args.recorded_head, args.pending_output, read_marker(SKILL_MD))
    except Fatal as e:
        print(str(e), file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        reason = err.strip().splitlines()
        print(f"{' '.join(_shown(os.fsdecode(a)) for a in e.cmd)} が失敗 (exit {e.returncode}): {reason[0] if reason else '出力なし'}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
