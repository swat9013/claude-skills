#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の dashboard: 記録の置き場の全部の goal を 1 つの画面に組み立て、判断待ちへの答えを受ける。

`goal-dashboard.py <記録の置き場の root>`: 起こした機械の中 (127.0.0.1) の空いた port だけで待ち受け、起動ごとに
秘密の値 (token) を作って、画面の URL を 1 行 `dashboard: <URL>` で stdout へ出す。URL は token を含む。止めるまで動く。

- 画面は表示のたびに、記録 (goal-record.py を module として読む) と tracker から組み立てる。issue と、issue を閉じる CL の
  状態は記録に持たず、tracker から引く (gh と glab。CL は gh だけ。記録の tracker が other なら、引けないと表示する)
- 読めない記録 (版が違う・記録でない・文書の file の記録) は、読めないと表示する
- 記録に書くのは、人が画面で入力した判断待ちへの答えだけ (goal-record.py の dashboard の書き込み先)
- token を持たない要求・起こした機械の外からの接続・Host が起こした機械を指さない要求は、読みも書きも 403 で拒む。
  接続元と Host の検査は要求の body を読む前に、token の検査は body (上限 MAX_BODY) を読んだ後に行う。log の行からは token を消す

invariant:

1. 待ち受けるのは 127.0.0.1 だけで、loopback でない相手からの要求は拒む
2. token が一致しない要求は、表示も書き込みも拒む (別の page から書き込ませない)
3. Host header が 127.0.0.1 か localhost の待ち受けの port でない要求は拒む (DNS rebinding で token を読ませない)
4. 書き込み先の記録は、root の下で一覧に載る記録に限る
5. acknowledgement の無い答えを、受け取り済みと表示しない
6. issue と CL の状態は表示のたびに tracker から引き、引けなければ引けないと表示する
7. log に token を書かない
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import ipaddress
import json
import re
import secrets
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

HERE = Path(__file__).resolve().parent
ISSUE_FETCH = (HERE / "../../issue-tracker-operations/scripts/issue-fetch.py").resolve()
FETCH_TIMEOUT = 30
MAX_BODY = 64 * 1024
REQUEST_TIMEOUT = 10
TOKEN_IN_LOG_RE = re.compile(r"token=[^&\s\"]*")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


record = _load("goal_record", HERE / "goal-record.py")


def _run_json(argv: list[str]) -> object:
    """tracker の CLI を撃ち、JSON の出力を返す。撃てない・失敗した・JSON でないときは RuntimeError (message が理由)。"""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=FETCH_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"tracker から引けなかった: {e}") from e
    if r.returncode != 0:
        raise RuntimeError(f"tracker から引けなかった: {(r.stderr or r.stdout).strip()}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"tracker の応答を読めなかった: {e}") from e


def issue_states(tracker: str, refs: list[str]) -> dict[str, dict]:
    """issue と、issue を閉じる CL の今の状態を tracker から引く。tracker から状態を引くのはこの関数だけにする。

    返り値は参照 → `{"title", "state", "labels", "url", "closing_cls"}` か `{"error": <理由>}`。`closing_cls` は issue を
    閉じる CL ごとの `{"url", "state"}` か `{"url", "error"}` の列で、CL を引けない tracker では None。
    """
    if tracker not in ("gh", "glab"):
        return {ref: {"error": f"この tracker ({tracker}) からは dashboard で状態を引けない"} for ref in refs}
    fetch = _load("issue_fetch", ISSUE_FETCH)

    def cl(node: object) -> dict:
        url = node.get("url") if isinstance(node, dict) else None
        if not isinstance(url, str):
            return {"url": "", "error": f"tracker の応答を読めなかった: CL の参照に url が無い ({node!r})"}
        try:
            got = _run_json(["gh", "pr", "view", url, "--json", "state,isDraft"])
        except RuntimeError as e:
            return {"url": url, "error": str(e)}
        if not isinstance(got, dict):
            return {"url": url, "error": f"tracker の応答を読めなかった: {got!r}"}
        return {"url": url, "state": "draft" if got.get("isDraft") and got.get("state") == "OPEN" else got.get("state")}

    def one(ref: str) -> dict:
        repo, _, n = ref.rpartition("#")
        [cmd] = fetch.fetch_commands(tracker, repo, [int(n)], with_blocked_by=False)
        try:
            got = fetch.normalize(tracker, _run_json(shlex.split(cmd)))
            closing_cls = [cl(node) for node in got["closed_by"] or []] if tracker == "gh" else None
        except RuntimeError as e:
            return {"error": str(e)}
        except (KeyError, TypeError, AttributeError) as e:
            return {"error": f"tracker の応答を読めなかった: {e}"}
        return {**{k: got[k] for k in ("title", "state", "labels", "url")}, "closing_cls": closing_cls}

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(refs, pool.map(one, refs)))


def load_goals(root: Path) -> tuple[list[dict], list[dict]]:
    """(読めた goal の要約の列, 読めない記録の列)。goal の要約は goal-record.py の summarize に `path` と `id` を足したもの。"""
    goals, unreadable = [], []
    for entry in record.list_records(root):
        path = Path(entry["path"])
        if "unreadable" in entry:
            unreadable.append(entry)
            continue
        try:
            conn = record.connect(path)
        except record.RecordError as e:
            unreadable.append({"path": str(path), "unreadable": str(e)})
            continue
        try:
            goals.append({"path": str(path), "id": str(path.relative_to(root)), **record.summarize(conn)})
        finally:
            conn.close()
    return goals, unreadable


def _e(value: object) -> str:
    return html.escape(str(value))


def _pre(text: str) -> str:
    return f"<pre>{_e(text)}</pre>"


def render(root: Path, token: str, message: str = "") -> str:
    goals, unreadable = load_goals(root)
    out = [
        "<!doctype html><html lang='ja'><head><meta charset='utf-8'><title>goal の dashboard</title>",
        "<style>body{font-family:sans-serif;max-width:60rem;margin:1rem auto;padding:0 1rem}"
        "section{border-top:1px solid #888;margin-top:1.5rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:.5rem}"
        "textarea{width:100%;min-height:5rem}.unread{color:#a40}.ack{color:#060}</style></head><body>",
        "<h1>goal の dashboard</h1>",
    ]
    if message:
        out.append(f"<p><strong>{_e(message)}</strong></p>")
    if not goals:
        out.append("<p>読める goal の記録が無い。</p>")
    for g in goals:
        out.append(f"<section><h2>{_e(g['id'])}: {_e(g['state'])}</h2>")
        if g["contract"]:
            out.append(f"<p>結果: {_e(g['contract']['result'])}</p>")
        open_qs = [q for q in g["questions"] if not q["answers"]]
        out.append(f"<h3>答えの無い判断待ち ({len(open_qs)})</h3>")
        for q in open_qs:
            out.append(
                f"<form method='post' action='/answer'><h4>{_e(q['qid'])} ({_e(q['raised_by'])})</h4>"
                f"{_pre(q['question'])}<p>選択肢:</p>{_pre(json.dumps(q['options'], ensure_ascii=False, indent=1))}"
                f"<p>推奨: {_e(q['recommendation'])}</p>"
                f"<input type='hidden' name='token' value='{_e(token)}'>"
                f"<input type='hidden' name='goal' value='{_e(g['id'])}'>"
                f"<input type='hidden' name='question' value='{_e(q['qid'])}'>"
                "<textarea name='text' required></textarea><button>答える</button></form>"
            )
        answered = [q for q in g["questions"] if q["answers"]]
        if answered:
            out.append("<h3>答えた判断待ち</h3><ul>")
            for q in answered:
                for a in q["answers"]:
                    mark = "<span class='ack'>受け取り済み</span>" if a["acknowledged"] else "<span class='unread'>未読</span>"
                    out.append(f"<li>{_e(q['qid'])}: {mark} ({_e(a['at'])})</li>")
            out.append("</ul>")
        out.append("<h3>goal が引く issue</h3><ul>")
        for ref, s in issue_states(g["tracker"], g["issues"]).items():
            if "error" in s:
                out.append(f"<li>{_e(ref)}: {_e(s['error'])}</li>")
            else:
                labels = ", ".join(s["labels"])
                if s["closing_cls"] is None:
                    cls = "CL: この tracker からは引けない"
                else:
                    cls = "CL: " + (", ".join(
                        f"<a href='{_e(c['url'])}'>{_e(c['url'].rsplit('/', 1)[-1])}</a> {_e(c.get('state') or c.get('error'))}"
                        for c in s["closing_cls"]) or "なし")
                out.append(
                    f"<li><a href='{_e(s['url'] or '')}'>{_e(ref)}</a> {_e(s['state'])} [{_e(labels)}] {_e(s['title'])}"
                    f" / {cls}</li>"
                )
        out.append("</ul><h3>起きたこと</h3><ul>")
        for ev in reversed(g["events"]):
            out.append(f"<li>{_e(ev['at'])}: {_e(ev['text'])}</li>")
        out.append("</ul></section>")
    if unreadable:
        out.append("<section><h2>読めない記録</h2><ul>")
        for u in unreadable:
            out.append(f"<li>{_e(u['path'])}: {_e(u['unreadable'])}</li>")
        out.append("</ul></section>")
    out.append("</body></html>")
    return "".join(out)


def write_answer(root: Path, goal: str, qid: str, text: str) -> None:
    """人が画面で入力した答えを、一覧に載る記録に書く。"""
    paths = {str(Path(e["path"]).relative_to(root)): Path(e["path"]) for e in record.list_records(root)
             if "unreadable" not in e}
    if goal not in paths:
        raise record.RecordError(f"goal の記録が一覧に無い: {goal}")
    conn = record.connect(paths[goal])
    try:
        record.answer(conn, qid, text)
    finally:
        conn.close()


def make_handler(root: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        timeout = REQUEST_TIMEOUT  # body を送らずに止まる接続で thread を抱え続けない

        def _from_this_machine(self) -> bool:
            if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                return False
            port = self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _allowed(self, given: str | None) -> bool:
            return given is not None and secrets.compare_digest(given, token)

        def _send(self, status: int, body: str, location: str | None = None) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            if location:
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            q = parse_qs(url.query)
            if url.path != "/" or not self._from_this_machine() or not self._allowed(q.get("token", [None])[0]):
                self._send(403, "forbidden")
                return
            self._send(200, render(root, token, q.get("message", [""])[0]))

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/answer" or not self._from_this_machine():
                self._send(403, "forbidden")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    raise ValueError(f"body の長さが範囲の外: {length}")
                form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            except (ValueError, UnicodeDecodeError):
                self._send(400, "bad request")
                return
            field = lambda k: form.get(k, [None])[0]  # noqa: E731
            if not self._allowed(field("token")):
                self._send(403, "forbidden")
                return
            try:
                write_answer(root, field("goal") or "", field("question") or "", field("text") or "")
                message = f"{field('question')} の答えを記録に書いた"
            except record.RecordError as e:
                message = f"書けなかった: {e}"
            self._send(303, "", "/?" + urlencode({"token": token, "message": message}))

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            # 既定の log 行は要求行をそのまま含み、URL の query の token が残る
            super().log_message("%s", TOKEN_IN_LOG_RE.sub("token=***", format % args))

    return Handler


def make_server(root: Path) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(root, token))
    return server, f"http://127.0.0.1:{server.server_address[1]}/?token={token}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path)
    a = p.parse_args(argv)
    if not a.root.is_dir():
        print(f"error: 記録の置き場が無い: {a.root}", file=sys.stderr)
        return 2
    server, url = make_server(a.root)
    print(f"dashboard: {url}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
