#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""再構成の計画を提示し、人の返信の出典と照らして GitHub・GitLab に反映する。

    apply-plan.py present PLAN [--previous OLD]
    apply-plan.py write PLAN --inbox-reply MESSAGE_ID
    apply-plan.py write PLAN --session SESSION_ID --ref REF

計画の形は references/apply-plan.md。承認の意味は呼び出し元が判断する。
exit 0 は提示文を保存して出力したか全件成功、1 は停止・失敗、2 は引数の誤り。

invariant:
1. その版の提示文を保存し、人が答えた問いに全文がなければ書き込まない。
2. 提示時と同じ計画だけを書く。返信で直した文面にも新しい提示と返信が要る。
3. 計画外の操作と ready-for-agent の付与を拒む。書き換え前にその label を外す。
4. 作成を先に済ませ、指定した箇所だけに番号を入れる。
5. コメントの後に閉じる。全メンバーを閉じてから手順を投稿する。
6. 閉じる CL が open なら書き換えない。
7. 更新直前に基準と比べ、旧本文を記録し、更新後も照合する。
8. 失敗した操作に依存する操作は実行せず、結果と残った文面を返す。
9. 再実行時は既に反映した分を重ねない。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).absolute().parent
QUERY = HERE / "../../transcript-query/scripts/transcript_query.py"
sys.path.insert(0, str(HERE / "../../worklist/scripts"))
sys.path.insert(0, str(HERE))
import inbox_messages  # noqa: E402

fetch = importlib.import_module("issue-fetch")
closers = importlib.import_module("open-cl")
normalized = importlib.import_module("body-compare").normalized
QUICK_ACTION = re.compile(r"(?m)^\s*/[a-zA-Z]\w*(?:\s|$)")
READY = "ready-for-agent"
HANDOFF = "深掘りのセッションへの手順 (issue の仕様ではない)"


class Stop(Exception):
    """書き込みの前提が成立しない。"""


def run(argv, payload=None):
    result = subprocess.run(argv, text=True, capture_output=True,
                            input=json.dumps(payload, ensure_ascii=False) if payload is not None else None)
    if result.returncode:
        if argv[0] == str(QUERY) and result.stdout:
            raise Stop(f"human-words の取得停止: {result.stdout.strip()} {result.stderr}")
        raise RuntimeError(f"{shlex.join(argv)} (exit {result.returncode}): {result.stderr}")
    return result.stdout


def shown_to_person(args):
    if args.inbox_reply:
        reply = inbox_messages.read_person_reply(args.inbox_reply)
        messages = inbox_messages.messages_answered_on_cards(reply) or inbox_messages.messages_answered_in_words(reply)
        require(messages and reply["body"].strip(), "Inbox の問いへの返信を確かめられない")
        return [inbox_messages.question_before_reply(reply, m["id"])["body"] for m in messages]

    result = json.loads(run([str(QUERY), "--source", "claude", "named", "human-words",
                             "--consumer", "issue-restructure", "--param", f"session_id={args.session}",
                             "--param", "shown=1"]))
    require("path" in result and "stopped" not in result, f"human-words の取得停止: {result}")
    rows = json.loads(Path(result["path"]).read_text(encoding="utf-8"))["rows"]
    matches = [r for r in rows if r["ref"] == args.ref]
    require(len(matches) == 1, "human-words の ref から発話を特定できない")
    row = matches[0]
    if row["kind"] not in ("prompt", "answer") or not row["text"].strip():
        raise Stop("人の発話を確かめられない。Inbox の返信は --inbox-reply で渡す")
    return [row["question"] if row["kind"] == "answer" else row["shown"]]


def ready_labels():
    root = run(["git", "rev-parse", "--show-toplevel"]).rstrip("\n")
    path = Path(root) / "docs/agents/triage-labels.md"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {READY}
    labels = {READY}
    for line in lines:
        if re.match(r"^\|\s*\x60?ready-for-agent\x60?\s*\|", line):
            labels.add(line.split("|")[2].strip().strip("\x60").casefold())
    return labels


# 必須の鍵と、付けられる鍵。閉じる操作は理由の投稿を含む。
FIELDS = {
    "create": ("title body add", ""),
    "edit": ("number before body reason remove", "add title"),
    "label": ("number", "add remove"),
    "comment": ("number body", ""),
    "close": ("number body", "remove"),
    "handoff": ("number body", ""),
    "cl": ("number body", "close"),
    "child": ("number other", ""),
    "blocked_by": ("number other", ""),
}


def require(ok, message):
    if not ok:
        raise Stop(message)


def parts(value):
    return value if isinstance(value, list) else [value]


def check_plan(plan, ready):
    require(set(plan) == {"tracker", "repo", "cl_repo", "ops"} and plan["tracker"] in ("gh", "glab"),
            "計画の鍵か tracker が不正")
    for repo in (plan["repo"], plan["cl_repo"]):
        require(re.fullmatch(r"[\w-][\w.-]*(?:/[\w-][\w.-]*)+", repo), "置き場が不正")
        require(plan["tracker"] == "glab" or repo.count("/") == 1, "GitHub の置き場が不正")
    ops = plan["ops"]
    require(isinstance(ops, list) and ops, "操作が無い")
    for i, op in enumerate(ops, 1):
        require("id" in op and "kind" in op, f"操作 {i} に id か kind が無い")
    edits = {op["number"]: op["id"] for op in ops if op["kind"] == "edit" and type(op.get("number")) is int}
    # 作成・CL の差し戻し・通常の操作・深掘りの順。各組は計画順。
    ordered = sorted(ops, key=lambda op: {"create": 0, "cl": 1, "handoff": 3}.get(op["kind"], 2))
    prior, created, closed, targets = set(), set(), set(), {}
    for op in ordered:
        key, kind = op["id"], op["kind"]
        require(isinstance(key, str) and key and key not in prior and kind in FIELDS, "操作の id か kind が不正")
        required, optional = FIELDS[kind]
        keys = set(required.split()) | {"kind", "id"}
        require(keys <= op.keys() <= keys | set(optional.split()) | {"after"}, f"{key} の鍵が不正")
        require(kind not in ("child", "blocked_by") or plan["tracker"] == "gh", "GitLab の関連は本文に書く")
        require(type(op.get("close", False)) is bool, "CL の close は真偽値")
        require(isinstance(op.get("before", ""), str), "基準が文字列でない")
        additions = op.get("add", [])
        for labels in (additions, op.get("remove", [])):
            require(isinstance(labels, list) and all(isinstance(x, str) and x.strip() == x and x
                    and "," not in x and "\n" not in x for x in labels), "label が不正")
        require(not ready.intersection(x.casefold() for x in additions), "ready-for-agent は付けられない")
        require(kind != "create" or len(additions) == 1, "作成時の label は 1 つ")
        after = op.get("after", [])
        require(isinstance(after, list), "after は配列")
        deps = set(after)
        for field in ("body", "title", "reason"):
            if field not in op:
                continue
            for part in parts(op[field]):
                if isinstance(part, str):
                    continue
                require(isinstance(part, dict) and part.keys() == {"number"} and part["number"] in created,
                        "番号の差し替え先が不明")
                deps.add(part["number"])
            text = render(op[field], dict.fromkeys(created, "〈新規番号〉"))
            require(text.strip(), "空の文面")
            # 差し戻し先で示す repo#番号は、編集前の issue を指す。
            refs = text.replace(plan["repo"] + "#", "") if kind == "cl" else text
            for n in map(int, re.findall(r"#([0-9]+)", refs)):
                if n in edits and (kind not in ("create", "edit") or edits[n] in prior):
                    deps.add(edits[n])
            if field == "body" and kind == "edit":
                origin = [line for line in op["before"].splitlines() if line.startswith("発端:")]
                if origin:
                    lines = text.splitlines()
                    require([line for line in lines if line.startswith("発端:")] == origin == lines[-1:],
                            "元の発端: の行を末尾に 1 行残す")
            if field == "body" and text.lstrip().splitlines()[0].strip() == HANDOFF:
                require(kind == "handoff", "手順コメントには handoff を使う")
            if plan["tracker"] == "glab":
                require(not QUICK_ACTION.search(text), "GitLab の quick action は計画外")
        if plan["tracker"] == "glab" and kind == "edit":
            require(not QUICK_ACTION.search(op["before"]), "旧本文に GitLab の quick action")
        for field in ("number", "other"):
            if field not in op:
                continue
            n = op[field]
            if isinstance(n, str):
                require(n in created and kind != "cl", "作成前の番号")
                deps.add(n)
            else:
                require(type(n) is int and n > 0, "番号が不正")
        if kind == "create":
            created.add(key)
        else:
            target = (kind == "cl", op["number"])
            if target in targets:
                deps.add(targets[target])
            targets[target] = key
        if kind == "close":
            closed.add(key)
        if kind == "handoff":
            require(closed, "手順コメントの前に閉じるメンバーが無い")
            deps.update(closed)
        require(deps <= prior, f"{key} の依存先が未定")
        prior.add(key)
        yield op, deps


def render(value, numbers):
    return "".join(p if isinstance(p, str) else str(numbers[p["number"]]) for p in parts(value))


def resolve(op, numbers):
    result = op.copy()
    for field in ("number", "other"):
        if field in op:
            result[field] = numbers.get(op[field], op[field])
    for field in ("body", "title", "reason"):
        if field in op:
            try:
                result[field] = render(op[field], numbers)
            except KeyError:
                pass  # 作成に失敗した参照を含む文面は、計画のまま返す
    return result


def read_plan(path):
    raw = path.read_bytes()
    version = hashlib.sha256(raw).hexdigest()
    return json.loads(raw), version, path.with_name(f"{path.name}.{version}.json")


def present(plan, steps, old):
    prior = {op["id"]: op for op in old.get("ops", [])}
    changed, rest = set(), []
    # 取り消した操作への依存は新しい計画からは分からないので、残りも全文を示す。
    same = (all(plan[k] == old.get(k) for k in ("tracker", "repo", "cl_repo"))
            and prior.keys() <= {op["id"] for op, _ in steps})
    yield f'{plan["tracker"]}  issue {plan["repo"]}  CL {plan["cl_repo"]}'
    for op, deps in steps:
        key = op["id"]
        label = f'{op["kind"]} #{op.get("number", key)}'
        if prior.pop(key, None) == op and same and not changed & deps:
            rest.append(label)
            continue
        changed.add(key)
        yield f'\n{label} ({key})'
        for field, value in op.items():
            if field in ("title", "body", "reason"):
                value = render(value, {ref: f"〈{ref}〉" for ref in deps})
            if field not in ("kind", "id", "number"):
                yield f"{field}\n{value}"
    if rest:
        yield "\nあわせて実行する操作　" + "、".join(rest)
    if prior:
        numbers = {op["id"]: "〈新規番号〉" for op in old["ops"]}
        titles = {op["id"]: render(op["title"], numbers) for op in old["ops"] if op["kind"] == "create"}
        cancelled = []
        for op in prior.values():
            n = op.get("number", op["id"])
            cancelled.append(op["kind"] + (f" #{n}" if isinstance(n, int) else f" 「{titles[n]}」"))
        yield "取り消す操作　" + "、".join(cancelled)


def normalized_block(text):
    return "\n" + "\n".join(line.rstrip(" \t") for line in re.split(r"\r\n?|\n", text)) + "\n"


class Tracker:
    def __init__(self, plan, ready, directory):
        self.gh = plan["tracker"] == "gh"
        self.repo, self.cl = plan["repo"], plan["cl_repo"]
        self.ready = ready
        self.directory = directory
        self.issues = None

    def api(self, repo, path, method="GET", payload=None, *, pages=False):
        if self.gh:
            args = ["gh", "api", f"repos/{repo}/{path}"]
            if pages:
                args += ["--paginate", "--slurp"]
        else:
            args = ["glab", "api", f"projects/{quote(repo, safe='')}/{path}"]
            if pages:
                args += ["--paginate"]
        if payload is not None:
            args += ["--method", method, "--input", "-"]
        raw = run(args, payload).strip()
        if pages and not self.gh:
            # glab はページごとの配列を区切りなしで続けて出す。
            decoder, data, offset = json.JSONDecoder(), [], 0
            while True:
                page, offset = decoder.raw_decode(raw, offset)
                require(isinstance(page, list), "一覧を取得できない")
                data.extend(page)
                while offset < len(raw) and raw[offset].isspace():
                    offset += 1
                if offset == len(raw):
                    return data
        data = json.loads(raw)
        if pages:
            require(isinstance(data, list) and all(isinstance(page, list) for page in data), "一覧を取得できない")
            data = [item for page in data for item in page]
        require(isinstance(data, list if pages else dict), "API の応答が不正")
        return data

    def issue(self, number, *, notes=False):
        command, = fetch.fetch_commands("gh" if self.gh else "glab", self.repo, [number], False)
        path = self.directory / "issue.json"
        raw = run(shlex.split(command))
        if notes and not self.gh:
            # glab issue view の Notes は先頭の page だけ。
            raw = json.dumps({**json.loads(raw), "Notes": self.api(self.repo, f"issues/{number}/notes", pages=True)})
        path.write_text(raw, encoding="utf-8")
        data = fetch.read_result(path, number)
        require(data["kind"] == "issue" and data["state"], "issue の種類か状態が不明")
        return data

    def check_cls(self, number):
        if self.gh:
            issue = self.directory / "issue.json"
            views = []
            for url in closers.closing_refs(issue, number):
                view = self.directory / f"pr-{len(views)}.json"
                raw = run(["gh", "pr", "view", url, "--json", "url,state"])
                require(json.loads(raw)["state"] in ("OPEN", "CLOSED", "MERGED"), "PR の状態が不明")
                view.write_text(raw, encoding="utf-8")
                views.append(view)
            found = closers.open_closers(issue, number, views)
            listing = self.directory / "open.json"
            listing.write_text(run(["gh", "pr", "list", "-R", self.cl, "--state", "open",
                                    "--limit", "1000", "--json", "number,body"]), encoding="utf-8")
            found += closers.body_matches(listing, number, self.repo, self.cl, 1000)
        else:
            related = self.api(self.repo, f"issues/{number}/closed_by", pages=True)
            found = [mr["iid"] for mr in related if mr["state"] not in ("merged", "closed")]
            refs = [re.escape(self.repo) + "#", r"https?://[^/\s]+/" + re.escape(self.repo) + r"/(?:-/)?issues/"]
            if self.repo == self.cl:
                refs.append("#")
            keyword = r"(?<!\w)(?:clos(?:e[sd]?|ing)|fix(?:e[sd]|ing)?|resolv(?:e[sd]?|ing)|implement(?:s|ed|ing)?)(?::\s*|\s+)"
            pattern = re.compile(keyword + "(?:" + "|".join(refs) + ")" + str(number) + r"(?!\d)", re.I)
            found += [mr["iid"] for mr in self.api(self.cl, "merge_requests?state=opened", pages=True)
                      if pattern.search(mr["description"] or "")]
        require(not found, f"閉じる open CL: {found}")

    def update(self, path, **payload):
        self.api(self.repo, path, "PATCH" if self.gh else "PUT", payload)

    def labels(self, number, current, op):
        add = [x for x in op.get("add", []) if x not in current]
        remove = [x for x in op.get("remove", []) if x in current]
        if not add and not remove:
            return
        if self.gh:
            args = ["gh", "issue", "edit", str(number), "-R", self.repo]
            if add:
                args += ["--add-label", ",".join(add)]
            if remove:
                args += ["--remove-label", ",".join(remove)]
            run(args)
        else:
            self.update(f"issues/{number}", add_labels=",".join(add), remove_labels=",".join(remove))

    def comment(self, repo, path, body, comments):
        if any(normalized(c["body"]) == normalized(body) for c in comments):
            return
        suffix = "comments" if self.gh else "notes"
        self.api(repo, f"{path}/{suffix}", "POST", {"body": body})

    def create(self, op):
        title, body = op["title"], op["body"]
        key = "body" if self.gh else "description"
        if self.issues is None:
            query = "issues?state=all" if self.gh else "issues?scope=all&state=all"
            self.issues = self.api(self.repo, query, pages=True)
        matches = [i for i in self.issues if "pull_request" not in i and i["title"] == title]
        if matches:
            require(len(matches) == 1 and normalized(matches[0][key] or "") == normalized(body)
                    and matches[0]["state"] in ("open", "opened"), "作成済みか確かめられない")
            issue = matches[0]
        else:
            labels = op["add"] if self.gh else ",".join(op["add"])
            issue = self.api(self.repo, "issues", "POST", {"title": title, key: body, "labels": labels})
            self.issues.append({"title": title, key: body, "state": "open", **issue})
        number = issue["number" if self.gh else "iid"]
        require(type(number) is int and number > 0, "作成した番号が不明")
        return number

    def edit(self, op, current):
        number, path = op["number"], f"issues/{op['number']}"
        before, body = op["before"], op["body"]
        record = (f"{fetch.OLD_BODY_RECORD_HEADING}\n\n{op['reason']}\n\n"
                  f"<details><summary>旧本文</summary>\n\n{before}\n\n</details>")

        def matches(issue):
            return normalized(issue["body"]) == normalized(body) and issue["title"] == op.get("title", issue["title"])

        if not matches(current):
            self.check_cls(number)
            require(all(x in op["remove"] for x in current["labels"] if x.casefold() in self.ready),
                    "計画に ready-for-agent の解除が無い")
            self.labels(number, current["labels"], op)
            current = self.issue(number, notes=True)
            require(not self.ready.intersection(x.casefold() for x in current["labels"]),
                    "ready-for-agent が残っている")
            require(normalized(current["body"]) == normalized(before), "書き換え直前の競合")
            payload = {"body" if self.gh else "description": body}
            if "title" in op:
                payload["title"] = op["title"]
            self.update(path, **payload)
        try:
            self.comment(self.repo, path, record, current["old_body_records"])
        finally:
            require(matches(self.issue(number)), "書き換え後の競合")

    def change_cl(self, op):
        number = op["number"]
        path = f"pulls/{number}" if self.gh else f"merge_requests/{number}"
        cl = self.api(self.cl, path)
        require(cl["state"] in ("open", "opened", "closed", "merged"), "CL の状態が不明")
        if op.get("close"):
            require(not (cl["state"] == "merged" or cl.get("merged") or cl.get("merged_at")), "CL は merge 済み")
        thread = f"issues/{number}" if self.gh else path
        comments = self.api(self.cl, thread + ("/comments" if self.gh else "/notes"), pages=True)
        self.comment(self.cl, thread, op["body"], comments)
        if op.get("close") and cl["state"] in ("open", "opened"):
            if self.gh:
                self.api(self.cl, path, "PATCH", {"state": "closed"})
            else:
                self.api(self.cl, path, "PUT", {"state_event": "close"})

    def apply(self, op):
        kind = op["kind"]
        if kind == "create":
            return self.create(op)
        if kind == "cl":
            return self.change_cl(op)
        n = op["number"]
        path = f"issues/{n}"
        issue = self.issue(n, notes=kind in ("edit", "comment", "close", "handoff"))
        if kind == "edit":
            self.edit(op, issue)
        elif kind == "label":
            self.labels(n, issue["labels"], op)
        elif kind in ("child", "blocked_by"):
            link, field = ("sub_issues", "sub_issue_id") if kind == "child" else ("dependencies/blocked_by", "issue_id")
            other = self.api(self.repo, f"issues/{op['other']}")
            if not any(i["id"] == other["id"] for i in self.api(self.repo, f"{path}/{link}", pages=True)):
                self.api(self.repo, f"{path}/{link}", "POST", {field: other["id"]})
        else:
            if kind == "handoff":
                for comment in issue["comments"]:
                    if comment["body"].strip().split("\n")[0] == HANDOFF:
                        require(normalized(comment["body"]) == normalized(op["body"]), "異なる手順コメントがある")
                        return
            self.comment(self.repo, path, op["body"], issue["comments"])
            if kind == "close":
                if issue["state"] != "closed":
                    self.update(path, **({"state": "closed"} if self.gh else {"state_event": "close"}))
                current = self.issue(n)
                require(current["state"] == "closed", f"#{n} が閉じていない")
                self.labels(n, current["labels"], op)


ERRORS = (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError, fetch.Refetch,
          closers.Refetch, inbox_messages.InboxError)


def execute(tracker, steps, progress):
    done = json.loads(progress.read_bytes()) if progress.exists() else {}
    require(isinstance(done, dict), "保存した結果が不正")
    numbers, failed, report = {}, set(), []
    for raw, deps in steps:
        key = raw["id"]
        op = resolve(raw, numbers)
        row = {"operation": op}
        report.append(row)
        if deps & failed:
            row.update(status="未実行", reason=f"依存先: {sorted(deps & failed)}")
        else:
            try:
                if key not in done:
                    done[key] = tracker.apply(op)
                    pending = progress.with_suffix(".tmp")
                    pending.write_text(json.dumps(done), encoding="utf-8")
                    pending.replace(progress)
                if op["kind"] == "create":
                    require(type(done[key]) is int and done[key] > 0, "保存した番号が不正")
                    numbers[key] = row["number"] = done[key]
                row.update(status="成功")
                continue
            except (Stop, closers.Refetch) as exc:
                row.update(status="停止", reason=str(exc))
            except ERRORS as exc:
                row.update(status="失敗", reason=str(exc))
        failed.add(key)
    print(json.dumps(report, ensure_ascii=False))
    return int(bool(failed))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("present")
    show.add_argument("plan", type=Path)
    show.add_argument("--previous", type=Path)
    write = sub.add_parser("write")
    write.add_argument("plan", type=Path)
    source = write.add_mutually_exclusive_group(required=True)
    source.add_argument("--inbox-reply")
    source.add_argument("--session")
    write.add_argument("--ref")
    args = parser.parse_args(argv)
    if args.command == "write" and bool(args.session) != bool(args.ref):
        parser.error("--session と --ref は一緒に渡す")
    plan = {}
    try:
        plan, version, progress = read_plan(args.plan)
        ready = ready_labels()
        steps = list(check_plan(plan, ready))
        saved = progress.with_suffix(".txt")
        replaced = progress.with_suffix(".replaced")
        mark = f"apply-plan 版={version}"
        if args.command == "present":
            old = {}
            if args.previous:
                old, _, before = read_plan(args.previous)
                require(before.with_suffix(".txt").is_file(), "前の版の提示文がない。--previous なしで全文を示す")
                require(not before.exists(), "反映を始めた版。成功済みの操作を外し、作成した番号を整数で書いて全文を示す")
            body = "\n".join(present(plan, steps, old))
            quoted = "\n".join("│ " + line for line in re.split(r"\r\n?|\n", body))
            output = f"```text\n{quoted}\n```\n{mark}\n"
            if args.previous:
                before.with_suffix(".replaced").touch()
            saved.write_text(output, encoding="utf-8")
            replaced.unlink(missing_ok=True)
            print(output, end="")
            return 0
        require(saved.is_file(), "この版の提示文がない")
        require(not replaced.exists(), "直した版に置き換えた計画")
        output = saved.read_text(encoding="utf-8")
        require(output.startswith("```text\n│ ") and output.endswith(f"\n```\n{mark}\n"), "この版の提示文が不正")
        block = normalized_block(output.removesuffix("\n"))
        require(any(block in normalized_block(q) for q in shown_to_person(args)), "提示した版の全文が問いにない")
        with tempfile.TemporaryDirectory() as folder:
            return execute(Tracker(plan, ready, Path(folder)), steps, progress)
    except (Stop, *ERRORS) as exc:
        print(f"停止: {exc}", file=sys.stderr)
        if args.command == "write" and isinstance(plan, dict) and isinstance(plan.get("ops"), list):
            print(json.dumps([{"status": "未実行", "operation": op} for op in plan["ops"]], ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
