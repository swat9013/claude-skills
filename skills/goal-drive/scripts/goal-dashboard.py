#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の dashboard: 記録の置き場の全部の goal を 1 つの画面に組み立て、判断待ちへの答えを受ける。

`goal-dashboard.py <記録の置き場の root>`: 起こした機械の中 (127.0.0.1) の空いた port だけで待ち受け、起動ごとに
秘密の値 (token) を作って、画面の URL を 1 行 `dashboard: <URL>` で stdout へ出す。URL は token を含む。止めるまで動く。

- 画面 (`/`) は 1 枚の HTML で、画面の中の script が記録 (`/state`) を 5 秒ごとに、開いた goal の節の issue と CL の
  状態 (`/issues`) を 60 秒ごとに読み直し、入力の途中の答え・focus・折りたたみの開閉を書き換えずに表示へ反映する。
  答えの無い判断待ちが増えたら、header の数と tab の title を変え、tab が裏にあり人が許していれば browser の通知を出す
- 記録は goal-record.py を module として読む。issue と、issue を閉じる CL の状態は記録に持たず、tracker から引く
  (gh と glab。CL は gh だけ。記録の tracker が other なら、引けないと返す)
- 読めない記録 (版が違う・記録でない database file) は、読めないと返す
- 記録に書くのは、人が画面で送った判断待ちへの答えだけ (goal-record.py の dashboard の書き込み先)。「推奨で答える」は、
  記録にある推奨の文をそのまま答えの行にする
- token を持たない要求・起こした機械の外からの接続・Host が起こした機械を指さない要求は、読みも書きも 403 で拒む。
  接続元と Host の検査は要求の body を読む前に、token の検査は body (上限 MAX_BODY) を読んだ後に行う。log の行からは token を消す

invariant:

1. 待ち受けるのは 127.0.0.1 だけで、loopback でない相手からの要求は拒む
2. token が一致しない要求は、表示も読み出しも書き込みも拒む (別の page から書き込ませない)
3. Host header が 127.0.0.1 か localhost の待ち受けの port でない要求は拒む (DNS rebinding で token を読ませない)
4. 書き込み先と、issue の状態を引く記録は、root の下で一覧に載る記録に限る
5. acknowledgement の無い答えを、受け取り済みと返さない
6. issue と CL の状態は求められるたびに tracker から引き、引けなければ引けないと返す
7. log に token を書かない
8. 記録の読み直し (`/state`) は tracker を引かない (5 秒ごとの読み直しが tracker の回数の制限に当たらない)
"""

from __future__ import annotations

import argparse
import importlib.util
import ipaddress
import json
import re
import secrets
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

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
# 進んでいる goal の状態 (まだ遷移の先がある状態)。それ以外は終わった goal
ACTIVE_STATES = sorted({src for src, _ in record.TRANSITIONS}, key=record.STATES.index)
# goal の状態ごとの GoalStateBadge の面の色 (components.md「知らせと状態の component」の GoalStateBadge)
STATE_BADGES = {"合意前": "st-muted", "取り下げ": "st-muted", "進行中": "st-accent", "受け入れ待ち": "st-warning", "受け入れ済み": "st-success"}
assert set(STATE_BADGES) == set(record.STATES), "goal の状態の集合が変わったら、GoalStateBadge の色も決める"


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


def _goal_view(g: dict) -> dict:
    """画面に出す object (goal・判断待ち・答え・証拠・issue の参照・起きたこと) だけを残した goal の姿。依頼と知らせは出さない。"""
    return {
        "id": g["id"],
        "state": g["state"],
        "result": g["contract"]["result"] if g["contract"] else None,
        "issues": g["issues"],
        "questions": [
            {**{k: q.get(k) for k in ("qid", "at", "question", "options", "recommendation", "raised_by")},
             "can_recommend": record.has_recommendation(q),
             "answers": [{k: a[k] for k in ("via", "at", "text", "acknowledged")} for a in q["answers"]]}
            for q in g["questions"]
        ],
        "evidence": [{k: e.get(k) for k in record.EVIDENCE_KEYS} for e in g["evidence"]],
        "events": [{"at": ev["at"], "text": ev["text"]} for ev in g["events"]],
    }


def snapshot(root: Path) -> dict:
    """記録だけから組む画面の中身 (tracker は引かない)。"""
    goals, unreadable = load_goals(root)
    return {
        "read_at": record.now(),
        "goals": [_goal_view(g) for g in goals],
        "unreadable": [{"path": u["path"], "reason": u["unreadable"]} for u in unreadable],
    }


def _listed(root: Path) -> dict[str, Path]:
    return {str(Path(e["path"]).relative_to(root)): Path(e["path"]) for e in record.list_records(root)
            if "unreadable" not in e}


def _connect_listed(root: Path, goal: str) -> closing:
    """一覧に載る記録だけを開く (with で閉じる)。"""
    paths = _listed(root)
    if goal not in paths:
        raise record.RecordError(f"goal の記録が一覧に無い: {goal}")
    return closing(record.connect(paths[goal]))


def goal_issues(root: Path, goal: str) -> dict:
    """一覧に載る goal 1 つが引く issue と CL の今の状態を、引いた時刻と一緒に返す。"""
    with _connect_listed(root, goal) as conn:
        g = record.summarize(conn)
    states = issue_states(g["tracker"], g["issues"])
    return {"fetched_at": record.now(), "issues": [{"ref": ref, **states[ref]} for ref in g["issues"]]}


def write_answer(root: Path, goal: str, qid: str, text: str) -> None:
    """人が画面で入力した答えを、一覧に載る記録に書く。答えの付いた問いなら、2 つ目の答えの行になる。"""
    with _connect_listed(root, goal) as conn:
        record.answer(conn, qid, text)


def write_recommendation(root: Path, goal: str, qid: str) -> None:
    """人が「推奨で答える」を押した問いに、記録にある推奨の文を逐語で答えの行として書く。"""
    with _connect_listed(root, goal) as conn:
        record.answer_with_recommendation(conn, qid)


# 画面の色・文字・余白・角は docs の tokens に当たる値を CSS custom properties として持ち、外から読み込まない
STYLE = r"""
:root{--background:#FCFCFD;--foreground:#1C2024;--primary:#0D74CE;--primary-foreground:#FFFFFF;--muted:#F0F0F3;
--muted-foreground:#60646C;--accent:#E6F4FE;--accent-foreground:#113264;--success:#E6F6EB;--success-foreground:#193B2D;
--warning:#FFF7C2;--warning-foreground:#4F3422;--warning-border:#AB6400;--destructive:#FEEBEC;--destructive-foreground:#641723;
--destructive-border:#CE2C31;--border:#D9D9E0;--border-strong:#8B8D98;--ring:#0090FF;
--text-xl:1.728rem;--text-lg:1.44rem;--text-md:1.2rem;--text-base:1rem;--text-sm:0.833rem;--leading-normal:1.5;--leading-tight:1.1;
--space-0-5:0.25rem;--space-1:0.5rem;--space-2:1rem;--space-3:1.5rem;--space-4:2rem;--radius-sm:4px;--radius-md:6px}
*{box-sizing:border-box}
body{margin:0;background:var(--background);color:var(--foreground);font-family:system-ui,-apple-system,'Segoe UI',sans-serif;
font-size:var(--text-base);line-height:var(--leading-normal)}
h1,h2,h3,h4{line-height:var(--leading-tight);margin:0}
h1{font-size:var(--text-xl)}h2{font-size:var(--text-lg);margin-bottom:var(--space-2)}h3{font-size:var(--text-md)}
h4{font-size:var(--text-base);font-weight:bold;margin:var(--space-2) 0 var(--space-1)}
.wrap{max-width:60rem;margin:0 auto;padding:0 var(--space-2)}
header{position:sticky;top:0;z-index:1;background:var(--background);border-bottom:1px solid var(--border)}
header .wrap{display:flex;flex-wrap:wrap;align-items:center;gap:var(--space-1) var(--space-3);padding-top:var(--space-1);padding-bottom:var(--space-1)}
.hrow{display:flex;flex-wrap:wrap;align-items:center;gap:var(--space-1) var(--space-2)}
.conn{flex-basis:100%}
main section.region{margin:var(--space-4) 0}
.sub,.meta{color:var(--muted-foreground);font-size:var(--text-sm)}
.count{display:inline-block;padding:0 var(--space-1);border-radius:var(--radius-sm);font-size:var(--text-sm)}
.count.zero{color:var(--muted-foreground)}.count.some{background:var(--warning);color:var(--warning-foreground)}
.icon{width:1.25em;height:1.25em;flex:none;vertical-align:-0.25em}
button{font:inherit;display:inline-flex;align-items:center;gap:var(--space-0-5);border-radius:var(--radius-md);
padding:var(--space-0-5) var(--space-2);cursor:pointer;min-height:2.25rem}
button.primary{background:var(--primary);color:var(--primary-foreground);border:1px solid var(--primary)}
button.secondary{background:var(--background);color:var(--primary);border:1px solid var(--border-strong)}
button.primary:hover:not(:disabled){text-decoration:underline}button.secondary:hover:not(:disabled){background:var(--accent)}
button:active:not(:disabled){transform:translateY(1px)}
button:disabled{cursor:not-allowed;background:var(--muted);color:var(--muted-foreground);border-color:var(--border-strong)}button[aria-busy=true]{cursor:progress}
:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.alert{display:flex;gap:var(--space-1);align-items:flex-start;padding:var(--space-1) var(--space-2);border-radius:var(--radius-md);margin:var(--space-1) 0}
.alert.info{background:var(--accent);color:var(--accent-foreground)}
.alert.success{background:var(--success);color:var(--success-foreground)}
.alert.warning{background:var(--warning);color:var(--warning-foreground)}
.alert.error{background:var(--destructive);color:var(--destructive-foreground)}
.alert:empty{display:none}
.card{border:1px solid var(--border);border-radius:var(--radius-md);padding:var(--space-2);margin-bottom:var(--space-3)}
.card[data-state=new]{border-color:var(--warning-border)}
.card .newlabel{background:var(--warning);color:var(--warning-foreground);font-size:var(--text-sm);border-radius:var(--radius-sm);padding:0 var(--space-1);margin-left:var(--space-1);vertical-align:middle}
.pre{white-space:pre-wrap;overflow-wrap:anywhere}
label{display:block;font-weight:bold;margin-top:var(--space-2)}
textarea{width:100%;min-height:5rem;font:inherit;border:1px solid var(--border-strong);border-radius:var(--radius-md);padding:var(--space-1);background:var(--background);color:var(--foreground)}
textarea:hover:not(:disabled){border-color:var(--foreground)}
textarea[aria-invalid=true]{border-color:var(--destructive-border)}
textarea:disabled,textarea[readonly]{background:var(--muted)}
.fielderror{color:var(--destructive-border);font-size:var(--text-sm);margin:var(--space-0-5) 0 0}
.fielderror:empty{display:none}
.actions{display:flex;flex-wrap:wrap;gap:var(--space-1);margin-top:var(--space-1)}
.badge{display:inline-flex;align-items:center;gap:var(--space-0-5);border-radius:var(--radius-sm);padding:0 var(--space-1);font-size:var(--text-sm);font-weight:normal}
.st-muted{background:var(--muted);color:var(--foreground)}.st-accent{background:var(--accent);color:var(--accent-foreground)}
.st-warning{background:var(--warning);color:var(--warning-foreground)}.st-success{background:var(--success);color:var(--success-foreground)}
details.goal{border-top:1px solid var(--border);padding:var(--space-2) 0}
details.goal>summary{cursor:pointer;list-style-position:outside}
details.goal>summary h3{display:inline-flex;gap:var(--space-1);align-items:center;flex-wrap:wrap}
details.fold>summary{cursor:pointer}details.fold>summary h4{display:inline}
ul.plain{list-style:none;padding:0;margin:0}ul.plain>li{padding:var(--space-0-5) 0;border-bottom:1px solid var(--border)}
.overview a{display:block;color:var(--foreground);text-decoration:none;padding:var(--space-0-5) 0}
.overview .row{display:flex;flex-wrap:wrap;gap:var(--space-2);align-items:center}
.overview a:hover{text-decoration:underline}
a.ext{color:var(--primary)}a.ext:visited{color:var(--muted-foreground)}
.issue{display:flex;flex-wrap:wrap;gap:0 var(--space-2)}details.goal[hidden]{display:none}
.issuehead{display:flex;flex-wrap:wrap;gap:var(--space-1);align-items:center;margin-bottom:var(--space-1)}
@media (max-width:639.98px){
 header .wrap{flex-direction:column;align-items:flex-start}
 #pending{margin-left:calc(var(--space-1) - var(--space-2));margin-right:calc(var(--space-1) - var(--space-2))}
 .issue{display:grid;grid-template-columns:1fr}
}
"""

# Heroicons の 24px outline の path (MIT License, Copyright (c) Tailwind Labs, Inc.)。上流の同じ名前の icon と同じ形に保つ
ICONS = {
    "bell": ["M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0"],
    "arrow-path": ["M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99"],
    "check-circle": ["M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"],
    "envelope": ["M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75"],
    "exclamation-triangle": ["M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z"],
}

PAGE = r"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>goal の dashboard</title>
<style>__STYLE__</style></head><body>
<header><div class="wrap">
<div class="hrow"><h1>goal の dashboard</h1><span id="pending-count" class="count zero"></span></div>
<div class="hrow"><span id="read-at" class="sub"></span><span id="notify" class="hrow"></span></div>
<div id="conn" class="conn" aria-live="polite"></div>
</div></header>
<main class="wrap">
<section class="region" aria-labelledby="h-overview"><h2 id="h-overview">goal の概観</h2><p id="overview-empty" class="sub" hidden>読める goal の記録が無い。</p><ul id="overview" class="plain overview"></ul></section>
<section class="region" id="pending" aria-labelledby="h-pending"><h2 id="h-pending">答えの無い判断待ち</h2>
<div id="written" aria-live="polite"></div><p id="no-pending" class="sub" hidden>答えの無い判断待ちは無い。</p><div id="cards"></div></section>
<section class="region" aria-labelledby="h-active"><h2 id="h-active">進んでいる goal</h2><p id="active-empty" class="sub">進んでいる goal は無い。</p><div id="active"></div></section>
<section class="region" aria-labelledby="h-done"><h2 id="h-done">終わった goal</h2><p id="done-empty" class="sub">終わった goal は無い。</p><div id="done"></div></section>
<section class="region" id="unreadable-region" aria-labelledby="h-unreadable" hidden><h2 id="h-unreadable">読めない記録</h2><ul id="unreadable" class="plain"></ul></section>
</main>
<script>const TOKEN = __TOKEN__; const ICONS = __ICONS__; const ACTIVE_STATES = __ACTIVE_STATES__; const BADGE = __STATE_BADGES__;
__SCRIPT__</script></body></html>
"""

SCRIPT = r'''"use strict";
const RECORD_MS = 5000, TRACKER_MS = 60000, STATE_TIMEOUT_MS = 10000, ISSUES_TIMEOUT_MS = 120000;
const VIA = {dashboard: "dashboard", dialog: "対話用のセッション"};
const ui = {first: true, connected: true, lastOk: null, renderError: null, seen: new Set(), written: new Set(),
  placement: new Map(), cards: new Map(), sections: new Map(), domIds: new Map()};

function kids(list) { return [list].flat(Infinity).filter(function (k) { return k != null && k !== false; }); }
function h(tag, attrs) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids(Array.prototype.slice.call(arguments, 2))) e.append(k instanceof Node ? k : String(k));
  return e;
}
function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  const attrs = {fill: "none", viewBox: "0 0 24 24", "stroke-width": "1.5", stroke: "currentColor", "aria-hidden": "true", class: "icon"};
  for (const [k, v] of Object.entries(attrs)) s.setAttribute(k, v);
  for (const d of ICONS[name]) {
    const p = document.createElementNS(ns, "path");
    p.setAttribute("stroke-linecap", "round");
    p.setAttribute("stroke-linejoin", "round");
    p.setAttribute("d", d);
    s.append(p);
  }
  return s;
}
function key(goal, qid) { return goal + "\x00" + qid; }
function domId(goal) {
  if (!ui.domIds.has(goal)) ui.domIds.set(goal, "goal-" + ui.domIds.size);
  return ui.domIds.get(goal);
}
function byTime(at) { return function (a, b) { return at(a) < at(b) ? -1 : at(a) > at(b) ? 1 : 0; }; }
function focusedIn(el) { return document.activeElement !== document.body && el.contains(document.activeElement); }
// 中身が変わったときだけ、focus の無い container を描き直す (読み直しで focus と入力を書き換えない)。
// focus を持ちうる要素 (summary・a・button・textarea) は作った後に描き直さず、その中か隣の container だけを patch する
function patch(el, value, build) {
  const sig = JSON.stringify(value);
  if (el.dataset.sig === sig || focusedIn(el)) return;
  el.dataset.sig = sig;
  el.replaceChildren.apply(el, kids(build(value)));
}
// key ごとに子を持ち続け、中身は fill に任せる。消える子に focus があれば残す
function patchKeyed(el, entries, make, fill) {
  const have = new Map(Array.from(el.children).map(function (c) { return [c.dataset.key, c]; }));
  let prev = null;
  for (const [k, v] of entries) {
    let c = have.get(k);
    if (!c) {
      c = make(k);
      c.dataset.key = k;
      el.insertBefore(c, prev ? prev.nextSibling : el.firstChild);
    }
    have.delete(k);
    fill(c, v);
    prev = c;
  }
  for (const c of have.values()) if (!focusedIn(c)) c.remove();
}
function alertBox(kind, iconName, body) {
  return h("div", {class: "alert " + kind}, iconName ? icon(iconName) : null, h("div", {}, body));
}
function badge(state) { return h("span", {class: "badge " + (BADGE[state] || "st-muted")}, state); }
function safeUrl(u) { return typeof u === "string" && /^https?:\/\//.test(u) ? u : null; }
function extLink(url, label) {
  const u = safeUrl(url);
  return u ? h("a", {class: "ext", href: u, target: "_blank", rel: "noopener noreferrer"}, label) : label;
}

// fetch 自体の失敗 (接続が切れた) は TypeError のまま投げ、応答はあったが使えないときは refused を付けて投げる
// 応答の無いまま待ち続けると次の読み直しが予約されないので、待つ時間を切る (/issues は tracker の CLI を待つので長めに取る)
async function getJSON(path, params, timeoutMs) {
  const r = await fetch(path + "?" + new URLSearchParams(Object.assign({token: TOKEN}, params)),
    {cache: "no-store", signal: AbortSignal.timeout(timeoutMs)});
  if (!r.ok) {
    let reason = "dashboard が応答を返せなかった (status " + r.status + ")";
    if (r.status === 409) reason = (await r.json()).error;
    const e = new Error(reason);
    e.refused = true;
    throw e;
  }
  return r.json();
}

function paintStatus() {
  document.getElementById("read-at").textContent = "記録を最後に読んだ時刻: " + (ui.lastOk || "-");
  patch(document.getElementById("conn"), {ok: ui.connected, at: ui.lastOk, err: ui.renderError}, function (v) {
    return [v.ok ? null : alertBox("error", "exclamation-triangle",
      "dashboard に接続できない。答える操作と引き直しは、つながるまで受けない。最後に読めた時刻: " + (v.at || "まだ読めていない")),
    v.err ? alertBox("error", "exclamation-triangle", "記録を画面に組み立てられなかった: " + v.err) : null];
  });
}
function setConnected(ok, readAt) {
  if (ok) ui.lastOk = readAt;
  const changed = ui.connected !== ok;
  ui.connected = ok;
  paintStatus();
  if (changed) {
    for (const c of ui.cards.values()) updateCard(c);
    for (const s of ui.sections.values()) paintIssues(s);
  }
}

let seq = 0, applied = 0;
async function readRecord() {
  const mine = ++seq;
  let s;
  try {
    s = await getJSON("/state", {}, STATE_TIMEOUT_MS);
  } catch (e) {
    if (e.refused) console.error(e);
    if (mine >= applied) setConnected(false);
    return;
  }
  if (mine < applied) return;
  applied = mine;
  setConnected(true, s.read_at);
  // 組み立ての失敗は接続の失敗と分けて見せる (接続が切れたと読ませて操作を止めない)
  try {
    apply(s);
    ui.renderError = null;
  } catch (e) {
    console.error(e);
    ui.renderError = String((e && e.message) || e);
  }
  paintStatus();
}
async function loop() {
  // どこで例外が出ても次の読み直しを予約する (止まった画面が接続中と出し続けない)
  try {
    await readRecord();
    trackerTick();
  } catch (e) {
    console.error(e);
    ui.renderError = String((e && e.message) || e);
    paintStatus();
  } finally {
    setTimeout(loop, RECORD_MS);
  }
}

function apply(s) {
  const goals = new Map(s.goals.map(function (g) { return [g.id, g]; }));
  const open = [];
  for (const g of s.goals) for (const q of g.questions) if (q.answers.length === 0) open.push({goal: g.id, q: q});
  open.sort(byTime(function (o) { return o.q.at; }));
  const fresh = ui.first ? [] : open.filter(function (o) { return !ui.seen.has(key(o.goal, o.q.qid)); });
  for (const o of open) ui.seen.add(key(o.goal, o.q.qid));
  // 新しい問いの知らせは組み立てより先に出す (組み立てが失敗しても、新しい問いを知らせ損ねない)
  notify(fresh, open);
  ui.first = false;
  for (const g of s.goals) if (!ui.placement.has(g.id)) ui.placement.set(g.id, ACTIVE_STATES.includes(g.state) ? "active" : "done");
  const pc = document.getElementById("pending-count");
  pc.className = "count " + (open.length ? "some" : "zero");
  pc.textContent = "答えの無い判断待ち: " + open.length;
  document.title = (open.length ? "(" + open.length + ") " : "") + "goal の dashboard";
  renderCards(open, goals, new Set(fresh.map(function (o) { return key(o.goal, o.q.qid); })));
  renderOverview(s.goals, open);
  renderSections(s.goals);
  renderUnreadable(s.unreadable);
}

function notify(fresh, open) {
  if (!fresh.length || !document.hidden || !("Notification" in window) || Notification.permission !== "granted") return;
  for (const goal of new Set(fresh.map(function (o) { return o.goal; }))) {
    const n = open.filter(function (o) { return o.goal === goal; }).length;
    try {
      const note = new Notification(goal, {body: "答えの無い判断待ち: " + n, tag: goal});
      note.onclick = function () { window.focus(); note.close(); };
    } catch (e) {
      console.error(e);  // 通知を作れない browser でも、画面の中の表示は続ける
    }
  }
}
function renderNotify() {
  const box = document.getElementById("notify");
  const supported = "Notification" in window;
  const p = supported ? Notification.permission : "unsupported";
  if (p === "granted") return box.replaceChildren(h("span", {class: "meta"}, "通知: 許可済み"));
  const btn = h("button", {class: "secondary", type: "button", disabled: p !== "default"}, icon("bell"), "通知を許す");
  btn.addEventListener("click", async function () {
    btn.disabled = true;
    btn.setAttribute("aria-busy", "true");
    try { await Notification.requestPermission(); } finally { renderNotify(); }
  });
  const reason = {denied: "browser が通知を拒んでいる", unsupported: "この browser は通知に対応していない"}[p];
  box.replaceChildren.apply(box, kids([btn, reason ? h("span", {class: "meta"}, reason) : null]));
}

function optionList(options) {
  if (options == null || (Array.isArray(options) && !options.length)) return null;
  const list = Array.isArray(options) ? options : [options];
  return h("ol", {}, list.map(function (o) { return h("li", {class: "pre"}, typeof o === "string" ? o : JSON.stringify(o)); }));
}
function hasRecommendation(q) { return q.can_recommend === true; }  // 判定は server (goal-record.py) の 1 箇所にある
let cardSeq = 0;

function makeCard(goal, q, isNew) {
  const id = "answer-" + (cardSeq++);
  const ta = h("textarea", {id: id, "aria-describedby": id + "-error"});
  const c = {goal: goal, qid: q.qid, ta: ta, isNew: isNew, sending: null, failed: null, elsewhere: null, unreadable: false,
    status: h("div", {"aria-live": "polite"}),
    err: h("p", {class: "fielderror", id: id + "-error"}),
    newLabel: h("span", {class: "newlabel"}, "新しい"),
    answerBtn: h("button", {class: "primary", type: "button"}, "答える"),
    recBtn: hasRecommendation(q) ? h("button", {class: "secondary", type: "button"}, "推奨で答える") : null};
  c.el = h("article", {class: "card"},
    h("h3", {}, goal + " / " + q.qid, c.newLabel),
    h("p", {class: "meta"}, "問いを上げた作業: " + q.raised_by),
    h("div", {class: "pre"}, q.question),
    optionList(q.options),
    hasRecommendation(q) ? h("p", {}, h("strong", {}, "推奨: "), h("span", {class: "pre"}, q.recommendation)) : null,
    c.status,
    h("label", {for: id}, "答え"), ta, c.err,
    h("div", {class: "actions"}, c.answerBtn, c.recBtn));
  c.el.addEventListener("focusin", function () { if (c.isNew) { c.isNew = false; updateCard(c); } });
  ta.addEventListener("input", function () { updateCard(c); });
  c.answerBtn.addEventListener("click", function () { send(c, {text: ta.value}); });
  if (c.recBtn) c.recBtn.addEventListener("click", function () { send(c, {answer: "recommendation"}); });
  updateCard(c);
  return c;
}
function cardState(c) {
  if (c.sending) return "sending";
  if (c.elsewhere) return "answered-elsewhere";
  if (c.failed) return "write-failed";
  if (c.ta.value) return "editing";
  return c.isNew ? "new" : "default";
}
function updateCard(c) {
  c.el.dataset.state = cardState(c);
  c.newLabel.hidden = !c.isNew;
  const off = !ui.connected || c.sending !== null || c.unreadable;
  c.answerBtn.disabled = off || !c.ta.value.trim();
  c.answerBtn.textContent = c.sending === "text" ? "書いている…" : "答える";
  c.answerBtn.setAttribute("aria-busy", String(c.sending === "text"));
  if (c.recBtn) {
    c.recBtn.disabled = off;
    c.recBtn.textContent = c.sending === "recommendation" ? "書いている…" : "推奨で答える";
    c.recBtn.setAttribute("aria-busy", String(c.sending === "recommendation"));
  }
  c.ta.readOnly = c.sending !== null;
  c.ta.disabled = c.unreadable;
  c.ta.setAttribute("aria-invalid", String(c.failed !== null));
  c.err.textContent = c.failed ? "書けなかった: " + c.failed : "";
  patch(c.status, {e: c.elsewhere, f: c.failed}, function (v) {
    return [
      v.e ? alertBox("info", null, ["この問いには、別の経路で答えが付いた。入力した文は残してある。送ると、この問いの 2 つ目の答えになる。",
        v.e.map(function (a) { return h("div", {}, h("span", {class: "meta"}, (VIA[a.via] || a.via) + " (" + a.at + "): "), h("span", {class: "pre"}, a.text)); })]) : null,
      v.f ? alertBox("error", "exclamation-triangle", "答えを書けなかった: " + v.f) : null,
    ];
  });
}
async function send(c, params) {
  if (c.sending !== null || !ui.connected) return;
  c.sending = params.answer ? "recommendation" : "text";
  c.failed = null;
  updateCard(c);
  const k = key(c.goal, c.qid);
  try {
    const body = new URLSearchParams(Object.assign({token: TOKEN, goal: c.goal, question: c.qid}, params));
    const r = await fetch("/answer", {method: "POST", body: body});
    if (r.ok) {
      ui.written.add(k);
      ui.cards.delete(k);
      c.el.remove();
      showWritten(c.goal, c.qid);
      readRecord();
      return;
    }
    let reason = "dashboard が拒んだ (status " + r.status + ")";
    try { reason = (await r.json()).error || reason; } catch (_) { /* 本文が JSON でなければ status を出す */ }
    c.failed = reason;
  } catch (e) {
    c.failed = "dashboard に接続できない";
    setConnected(false);
  }
  c.sending = null;
  updateCard(c);
}
function showWritten(goal, qid) {
  const box = document.getElementById("written");
  box.replaceChildren(alertBox("success", "check-circle", goal + " の " + qid + " の答えを記録に書いた"));
  // 次に人が操作するまで出す。書けたのは fetch の後なので、送った操作の event は既に終わっている
  const stop = new AbortController();
  const clear = function () { box.replaceChildren(); stop.abort(); };
  for (const type of ["click", "keydown"]) document.addEventListener(type, clear, {capture: true, signal: stop.signal});
}
function renderCards(open, goals, freshKeys) {
  const box = document.getElementById("cards");
  const openKeys = new Set(open.map(function (o) { return key(o.goal, o.q.qid); }));
  for (const k of Array.from(ui.written)) if (!openKeys.has(k)) ui.written.delete(k);
  for (const [k, c] of Array.from(ui.cards)) {
    const g = goals.get(c.goal);
    if (openKeys.has(k)) {
      if (c.unreadable) { c.unreadable = false; updateCard(c); }
      continue;
    }
    if (c.sending !== null) continue;
    // 入力の無い問いに答えが付いたら消す (screens.md「自動の読み直し」(C10))。読めなくなった goal の card は、focus があれば残す
    if (!c.ta.value.trim() && (g || !focusedIn(c.el))) { c.el.remove(); ui.cards.delete(k); continue; }
    const q = g && g.questions.find(function (x) { return x.qid === c.qid; });
    c.unreadable = !g;
    if (q) c.elsewhere = q.answers.slice().sort(byTime(function (a) { return a.at; }));
    updateCard(c);
  }
  let prev = null;
  for (const o of open) {
    const k = key(o.goal, o.q.qid);
    if (ui.written.has(k)) continue;
    let c = ui.cards.get(k);
    if (!c) {
      c = makeCard(o.goal, o.q, freshKeys.has(k));
      ui.cards.set(k, c);
      box.insertBefore(c.el, prev ? prev.el.nextSibling : box.firstChild);
    }
    prev = c;
  }
  document.getElementById("no-pending").hidden = openKeys.size > 0;
}

function renderOverview(goals, open) {
  const counts = new Map();
  for (const o of open) counts.set(o.goal, (counts.get(o.goal) || 0) + 1);
  const rank = function (g) { return ui.placement.get(g.id) === "active" ? 0 : 1; };
  const rows = goals.slice().sort(function (a, b) { return rank(a) - rank(b); })
    .map(function (g) { return [g.id, {state: g.state, n: counts.get(g.id) || 0}]; });
  document.getElementById("overview-empty").hidden = rows.length > 0;
  patchKeyed(document.getElementById("overview"), rows, function (id) {
    const content = h("span", {class: "row"});
    const li = h("li", {}, h("a", {href: "#" + domId(id), onclick: function () { openSection(id); }}, content));
    li.rowPart = content;
    return li;
  }, function (li, v) {
    patch(li.rowPart, [li.dataset.key, v], function (x) {
      return [h("span", {}, x[0]), badge(x[1].state), h("span", {class: "count " + (x[1].n ? "some" : "zero")}, "答えの無い判断待ち: " + x[1].n)];
    });
  });
}
function openSection(id) {
  const s = ui.sections.get(id);
  if (s && !s.el.open) s.el.open = true;
}

function makeSection(g) {
  const done = ui.placement.get(g.id) === "done";
  const s = {id: g.id, done: done, refs: [], issueData: null, fetchedAt: null, fetching: false, fetchError: null, lastTry: 0,
    head: h("h3"), result: h("div"), evidence: h("div"),
    answeredHead: h("h4", {}, "答えた判断待ち"), answered: h("div"),
    eventsTitle: h("h4"), eventList: h("ul", {class: "plain"}),
    eventsEmpty: h("div", {}, h("h4", {}, "起きたこと"), h("p", {class: "sub"}, "まだ無い。")),
    issueTime: h("span", {class: "meta"}), issueAlerts: h("div", {"aria-live": "polite"}), issueList: h("ul", {class: "plain"}),
    issueEmpty: h("p", {class: "sub"}, "goal が引く issue は無い。"),
    refreshBtn: h("button", {class: "secondary", type: "button"})};
  s.refreshBtn.addEventListener("click", function () { fetchIssues(s); });
  s.events = h("details", {class: "fold"}, h("summary", {}, s.eventsTitle), s.eventList);
  s.events.open = done;
  s.el = h("details", {class: "goal", id: domId(g.id)}, h("summary", {}, s.head), s.result, s.evidence, s.answeredHead, s.answered,
    h("h4", {}, "goal が引く issue"), h("div", {class: "issuehead"}, s.issueTime, s.refreshBtn), s.issueAlerts, s.issueList, s.issueEmpty,
    s.events, s.eventsEmpty);
  s.el.open = !done;
  // 人が開いたら、前に引いた時刻によらず引く
  s.el.addEventListener("toggle", function () { if (s.el.open) fetchIssues(s); });
  paintIssues(s);
  return s;
}
function renderSections(goals) {
  const present = new Set(goals.map(function (g) { return g.id; }));
  // 読めなくなった goal の節は消さずに隠す (読めるようになったとき、開閉と最後に引いた状態を戻す)
  for (const s of ui.sections.values()) s.el.hidden = !present.has(s.id) && !focusedIn(s.el);
  for (const g of goals) {
    let s = ui.sections.get(g.id);
    if (!s) {
      s = makeSection(g);
      ui.sections.set(g.id, s);
      document.getElementById(ui.placement.get(g.id)).append(s.el);
    }
    fillSection(s, g);
  }
  for (const region of ["active", "done"]) {
    const shown = Array.from(document.getElementById(region).children).some(function (c) { return !c.hidden; });
    document.getElementById(region + "-empty").hidden = shown;
  }
}
function fillSection(s, g) {
  patch(s.head, [g.id, g.state], function (v) { return [v[0], badge(v[1])]; });
  patch(s.result, g.result, function (r) { return r == null ? null : [h("h4", {}, "結果"), h("p", {class: "pre"}, r)]; });
  patch(s.evidence, g.evidence, function (ev) {
    return [h("h4", {}, "証拠"), ev.length ? h("ul", {class: "plain"}, ev.map(function (e) {
      return h("li", {}, h("div", {class: "pre"}, e.condition),
        h("div", {class: "meta"}, "確かめた対象: " + e.target + " / 確かめた時刻: " + e.checked_at), h("div", {class: "pre"}, e.fact));
    })) : h("p", {class: "sub"}, "証拠はまだ無い。")];
  });
  const answered = g.questions.filter(function (q) { return q.answers.length; });
  s.answeredHead.hidden = !answered.length;
  patchKeyed(s.answered, answered.map(function (q) { return [q.qid, q]; }), function () {
    const d = h("details", {class: "fold"});
    d.markPart = h("span");
    d.bodyPart = h("div");
    d.append(h("summary", {}, d.markPart), d.bodyPart);
    d.open = s.done;
    return d;
  }, function (d, q) { fillAnswered(d, q); });
  s.eventsTitle.textContent = "起きたこと (" + g.events.length + ")";
  s.events.hidden = !g.events.length;
  s.eventsEmpty.hidden = g.events.length > 0;
  patch(s.eventList, g.events, function (evs) {
    return evs.slice().reverse().map(function (e) {
      return h("li", {}, h("span", {class: "meta"}, e.at + " "), h("span", {class: "pre"}, e.text));
    });
  });
  if (JSON.stringify(s.refs) !== JSON.stringify(g.issues)) { s.refs = g.issues; paintIssues(s); }
}
function fillAnswered(d, q) {
  const answers = q.answers.slice().sort(byTime(function (a) { return a.at; }));
  patch(d.markPart, [q.qid, answers], function (v) {
    const acked = v[1].every(function (a) { return a.acknowledged; });
    const mark = acked ? h("span", {class: "badge st-success"}, icon("check-circle"), "受け取り済み")
      : h("span", {class: "badge st-warning"}, icon("envelope"), "未読");
    return [h("strong", {}, v[0]), " ", mark, " ", h("span", {class: "meta"}, v[1][v[1].length - 1].at)];
  });
  patch(d.bodyPart, [q.question, answers], function (v) {
    return [h("div", {class: "pre"}, v[0]), h("ul", {class: "plain"}, v[1].map(function (a) {
      return h("li", {}, h("div", {class: "meta"}, a.at + " / " + (VIA[a.via] || a.via) + " / " + (a.acknowledged ? "受け取り済み" : "未読")),
        h("div", {class: "pre"}, a.text));
    }))];
  });
}

async function fetchIssues(s) {
  if (s.fetching || !ui.connected) return;
  s.fetching = true;
  s.lastTry = Date.now();
  paintIssues(s);
  try {
    const j = await getJSON("/issues", {goal: s.id}, ISSUES_TIMEOUT_MS);
    s.issueData = j.issues;
    s.fetchedAt = j.fetched_at;
    s.fetchError = null;
  } catch (e) {
    // 引き直しの失敗は、応答の有無によらず header に接続断を出し (screens.md「書き込みと接続」(C10))、
    // 引けなかったことと理由を IssueList にも残す (screens.md「自動の読み直し」(C12))
    console.error(e);
    s.fetchError = e.refused ? e.message : "dashboard に接続できなかった";
    setConnected(false);
  } finally {
    s.fetching = false;
    paintIssues(s);
  }
}
function trackerTick() {
  const now = Date.now();
  for (const s of ui.sections.values()) {
    if (s.el.open && !s.el.hidden && now - s.lastTry >= TRACKER_MS) fetchIssues(s);
  }
}
function fillIssueRow(li, i) {
  patch(li.refPart, [li.dataset.key, i && i.url], function (v) { return extLink(v[1], v[0]); });
  patch(li.statePart, i, function (x) {
    if (!x) return null;
    if (x.error) return "引けない: " + x.error;
    return [x.state, x.labels.length ? " [" + x.labels.join(", ") + "]" : ""];
  });
  patch(li.titlePart, i && i.title, function (t) { return t; });
  patch(li.clPart, i && !i.error ? i.closing_cls : undefined, function (cls) {
    if (cls === undefined) return null;
    if (cls === null) return "CL: この tracker からは引けない";
    if (!cls.length) return "CL: なし";
    return ["CL: ", cls.map(function (c, n) {
      return [n ? ", " : "", extLink(c.url, c.url ? c.url.split("/").pop() : "?"), " ", c.state || ("引けない: " + c.error)];
    })];
  });
}
function paintIssues(s) {
  s.issueTime.textContent = s.fetchedAt ? "tracker を引いた時刻: " + s.fetchedAt : "まだ tracker を引いていない";
  s.refreshBtn.replaceChildren(icon("arrow-path"), s.fetching ? "引き直している…" : "今すぐ引き直す");
  s.refreshBtn.disabled = s.fetching || !ui.connected;
  s.refreshBtn.setAttribute("aria-busy", String(s.fetching));
  const byRef = new Map((s.issueData || []).map(function (i) { return [i.ref, i]; }));
  const failed = (s.issueData || []).filter(function (i) { return i.error; }).length;
  patch(s.issueAlerts, [s.fetchError, failed], function (v) {
    const n = v[1];
    return [v[0] ? alertBox("warning", "exclamation-triangle", "issue の状態を引き直せなかった: " + v[0]) : null, n ? alertBox("warning", "exclamation-triangle", "tracker から引けない issue がある (" + n + " 件)") : null];
  });
  s.issueEmpty.hidden = s.refs.length > 0;
  patchKeyed(s.issueList, s.refs.map(function (ref) { return [ref, byRef.get(ref) || null]; }), function () {
    const li = h("li", {class: "issue"});
    li.refPart = h("span");
    li.statePart = h("span");
    li.titlePart = h("span");
    li.clPart = h("span");
    li.append(h("span", {class: "ihead"}, li.refPart, " ", li.statePart), li.titlePart, li.clPart);
    return li;
  }, fillIssueRow);
}

function renderUnreadable(list) {
  document.getElementById("unreadable-region").hidden = !list.length;
  patch(document.getElementById("unreadable"), list, function (l) {
    return l.map(function (u) { return h("li", {}, h("div", {}, u.path), h("div", {class: "meta pre"}, u.reason)); });
  });
}

renderNotify();
loop();
'''

def page(token: str) -> str:
    """画面の HTML。中身は画面の中の script が /state と /issues から組む。"""
    return (PAGE.replace("__STYLE__", STYLE)
            .replace("__TOKEN__", json.dumps(token))
            .replace("__ICONS__", json.dumps(ICONS))
            .replace("__ACTIVE_STATES__", json.dumps(ACTIVE_STATES, ensure_ascii=False))
            .replace("__STATE_BADGES__", json.dumps(STATE_BADGES, ensure_ascii=False))
            .replace("__SCRIPT__", SCRIPT))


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

        def _send(self, status: int, body: str, content_type: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, status: int, value: object) -> None:
            self._send(status, json.dumps(value, ensure_ascii=False), "application/json; charset=utf-8")

        def _forbidden(self) -> None:
            self._send(403, "forbidden", "text/plain; charset=utf-8")

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            q = parse_qs(url.query)
            if not self._from_this_machine() or not self._allowed(q.get("token", [None])[0]):
                self._forbidden()
                return
            if url.path == "/":
                self._send(200, page(token), "text/html; charset=utf-8")
            elif url.path == "/state":
                self._send_json(200, snapshot(root))
            elif url.path == "/issues":
                try:
                    self._send_json(200, goal_issues(root, q.get("goal", [""])[0]))
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
            else:
                self._forbidden()

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/answer" or not self._from_this_machine():
                self._forbidden()
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    raise ValueError(f"body の長さが範囲の外: {length}")
                form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            except (ValueError, UnicodeDecodeError):
                self._send(400, "bad request", "text/plain; charset=utf-8")
                return
            field = lambda k: form.get(k, [None])[0]  # noqa: E731
            if not self._allowed(field("token")):
                self._forbidden()
                return
            goal, qid = field("goal") or "", field("question") or ""
            try:
                if field("answer") == "recommendation":
                    write_recommendation(root, goal, qid)
                else:
                    write_answer(root, goal, qid, field("text") or "")
            except record.RecordError as e:
                self._send_json(409, {"error": str(e)})
                return
            self._send_json(200, {"goal": goal, "question": qid})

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
