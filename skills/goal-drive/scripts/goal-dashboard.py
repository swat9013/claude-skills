#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""goal の dashboard: 記録の置き場の全部の goal を 1 つの画面に組み立て、判断待ちへの答えと、人に宛てた依頼への acknowledgement と応えと、人に宛てた知らせへの acknowledgement と、合意・受け入れ・差し戻しと、goal を進めるセッションへの direct message を受ける。

`goal-dashboard.py <記録の置き場の root> --session-pid <pid>`: 起こした機械の中 (127.0.0.1) の空いた port だけで待ち受け、起動ごとに
秘密の値 (token) を作って、画面の URL を 1 行 `dashboard: <URL>` で stdout へ出す。URL は token を含む。止めるか、`--session-pid` の
process (goal を進めるセッション) が無くなるまで動く。無くなったかは SESSION_POLL 秒ごとに確かめ、無くなったら待ち受けを閉じて exit 0 で終わる。

- 画面 (`/`) は 1 枚の HTML で、画面の中の script が記録 (`/state`) と選んだ goal の session (`/session`) を 5 秒ごとに、開いた goal の節の issue と CL の
  状態 (`/issues`) を 60 秒ごとに読み直し、入力の途中の答え・focus・折りたたみの開閉を書き換えずに表示へ反映する。
  対応待ちが増えたら、header の数と tab の title を変え、画面の右上に知らせを出し、tab が裏にあり人が許していれば browser の通知を出す
- 画面は、対応待ち (左、幅 40rem まで) と選んだ goal (右) の 2 つの領域。右は、進んでいる goal の tab の帯 (1 行で横にスクロールする) と、
  その右端の goal の一覧の menu (すべての goal・読めない記録) と、選んだ goal の節と session の欄を持つ。幅 1440px 以上で節と session を
  横に並べ、未満で session を上に積み、1180px 未満で右の領域を出さず session も読まない
- session の欄 (`/session`) は、記録にある goal を進めるセッションの id から、Claude Code の transcript (`<projects>/*/<id>.jsonl`。
  `<projects>` は `CLAUDE_CONFIG_DIR` か `~/.claude` の下の `projects`) を読み取り専用で読み、人の発話・goal を進める役が人に向けて書いた文・
  役が最後に呼んだ tool の名前と説明と時刻だけを返す。発話は直近の上限の件数までで、古い発話を切ったかも返す。読めなければ理由を返す。direct message とその返事は記録の行から読み、
  transcript が読めなくても返す
- 記録は goal-record.py を module として読む。issue と、issue を閉じる CL の状態は記録に持たず、tracker から引く
  (gh と glab。記録の tracker が other なら、引けないと返す)
- 読めない記録 (版が違う・logbook として読めない file) は、読めないと返す
- 対応待ち (答えの無い判断待ち・応える行の無い人に宛てた依頼・用の済んでいない人に宛てた知らせ・人の合意と受け入れと merge と対話の待ち) を 1 つの領域に、goal ごとの群に分けて出す。
  判断待ちと依頼と知らせの見出しには、問いの番号か行の id (goal を進めるセッションが人に言う名前) を出す。
  終わった goal (受け入れ済み・取り下げ) の対応待ちは、記録に行が残っていても出さず、数えない。
  合意・受け入れ・対話の待ちは記録から、merge の待ちは画面が引いた tracker の応答 (open で draft でない CL) から、表示のたびに
  組み立て、記録に書かない。合意と受け入れの待ちは、決める材料 (合意なら goal 契約の案のすべての欄と起票・登録予定、受け入れなら結果と受け入れ条件ごとの
  証拠) と操作を持つ card で出す
- 合意・受け入れ・差し戻しは、goal の状態を書かず、Command Message (goal-record.py の command) を goal を進めるセッションに宛てて書く。
  合意と受け入れは押した後に confirmation を 1 回挟み、差し戻しは入力した理由の文と一緒に 1 回で送る。送った言葉に acknowledgement が付くまで
  送ったことと届くのを待っていることを示して同じ待ちの操作を受けず、acknowledgement が付いたのに当てられなかった言葉は、当てられなかった
  ことを示して操作を戻す。取り下げと契約の案の直しの求めは受けない
- dashboard が書いた行のうち、goal を進めるセッションの acknowledgement が UNDELIVERED_AFTER 秒を超えて付かないものを、未達の待ちとして
  対応待ちに出す (記録には書かない)。goal を進めるセッションが取り消した問いと依頼は対応待ちに出さず、取り消した問いは、答えた判断待ちの
  列に理由と一緒に出す。入力の途中に対応待ちから外れて操作を受けなくなった card は、入力した文を read-only で残し、「閉じる」で消せる
- 人に宛てた依頼には、人が「確認した」を押したときに acknowledgement を書き、「済んだ」か入力した文で応える行を書く。応える行を
  書くときに acknowledgement が無ければ、一緒に書く。表示しただけでは書かない
- 対話用のセッションが書いた人に宛てた知らせには、人が「確認した」を押したときに acknowledgement だけを書き、応える行は書かない。
  知らせは、書いたセッションが受けた依頼に応える行が付いたら出さない
- 記録に書くのは、人が画面で送った判断待ちへの答えと、人が画面で操作した依頼への acknowledgement と応える行と、人が確かめた知らせへの acknowledgement と、Command Message と、
  人が session の欄で送った direct message (入力した文を逐語で。終わった goal には書かない) だけ (goal-record.py の dashboard の書き込み先)。「推奨で答える」と
  「全部を推奨で答える」は、記録にある推奨 (選択肢の label) をそのまま答えの行にする。「まとめて答える」は、入力した文をそのまま、送った時点で
  画面に出ていた答えの無い問いの番号を持つ一括の答えの行にし、答えの無い判断待ちを持つ goal ごとに 1 行書く
- 答えの無い問いは goal-record.py が組み立てる (問い 1 つへの人の答えも、選択肢を持つ答えの当てはめも無い問い)。答えの当てはめは
  人の答えと分けて「システムの読み」として出す
- 問いか人に宛てた依頼の今の行が、応える行の無い問い直しの行である間は、その card に thread (最初の行より後の、人の答えか応えの行と
  問い直しの行) を書かれた順に出し、問い直しの行の文に「返事」の文字を添える。thread は goal-record.py が記録の行から組み立てる。
  依頼の card の key は最初の依頼の行で、応えと acknowledgement は依頼の今の行に書く。書けた知らせに替えた card は、書いた後に
  問い直しの行が付くと、対応待ちに出し直す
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
9. acknowledgement の付いた行と、書かれてから UNDELIVERED_AFTER 秒以内の行を、未達の待ちとして返さない
10. transcript は読むだけで書かず、transcript から読んだものを記録に書かない
"""

from __future__ import annotations

import argparse
import importlib.util
import ipaddress
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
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
session_pid = _load("swat_session_pid", HERE / "session-pid.py")
# goal を進めるセッションの process が残っているかを確かめる間隔の秒
SESSION_POLL = 5.0
# 進んでいる goal の状態 (まだ遷移の先がある状態)。それ以外は終わった goal
ACTIVE_STATES = record.ACTIVE_STATES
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
    閉じる CL ごとの `{"url", "state"}` か `{"url", "error"}` の列。state は gh の綴り (`OPEN`・`draft`・`MERGED`・`CLOSED`) に揃える。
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

    def mr(node: object) -> dict:
        url = node.get("web_url") if isinstance(node, dict) else None
        if not isinstance(url, str):
            return {"url": "", "error": f"tracker の応答を読めなかった: MR に web_url が無い ({node!r})"}
        # locked は merge 中の一時的な状態なので opened と同じに読む
        opened = "draft" if node.get("draft") else "OPEN"
        raw_state = node.get("state")
        state = {"opened": opened, "locked": opened, "merged": "MERGED", "closed": "CLOSED"}.get(raw_state) if isinstance(raw_state, str) else None
        if state is None:
            return {"url": url, "error": f"tracker の応答を読めなかった: MR の state ({node.get('state')!r})"}
        return {"url": url, "state": state}

    def closing_mrs(issue: dict) -> list[dict]:
        # issue は引けているので、閉じる関連が引けなくても issue ごと error にせず、引けない CL として返す。
        # path は置き場の文字列から組まない (置き場が HOST/OWNER/REPO の形だと 404 になる)。issue の応答の
        # project_id・iid と、web_url の host から組む
        project, iid, web_url = issue.get("project_id"), issue.get("iid"), issue.get("web_url")
        host = urlsplit(web_url).hostname if isinstance(web_url, str) else None
        if not (isinstance(project, int) and isinstance(iid, int) and host):
            return [{"url": "", "error": f"tracker の応答を読めなかった: issue の project_id・iid・web_url の host が揃わない "
                                         f"({project!r}, {iid!r}, {web_url!r})"}]
        try:
            got = _run_json(["glab", "api", "--hostname", host, f"projects/{project}/issues/{iid}/closed_by?per_page=100"])
        except RuntimeError as e:
            return [{"url": "", "error": str(e)}]
        if not isinstance(got, list):
            return [{"url": "", "error": f"tracker の応答を読めなかった: {got!r}"}]
        return [mr(node) for node in got]

    def one(ref: str) -> dict:
        repo, _, n = ref.rpartition("#")
        [cmd] = fetch.fetch_commands(tracker, repo, [int(n)], with_blocked_by=False)
        try:
            raw = _run_json(shlex.split(cmd))
            got = fetch.normalize(tracker, raw)
            closing_cls = [cl(node) for node in got["closed_by"] or []] if tracker == "gh" else closing_mrs(raw)
        except RuntimeError as e:
            return {"error": str(e)}
        except (KeyError, TypeError, AttributeError) as e:
            return {"error": f"tracker の応答を読めなかった: {e}"}
        return {**{k: got[k] for k in ("title", "state", "labels", "url")}, "closing_cls": closing_cls}

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(refs, pool.map(one, refs)))


def load_goals(root: Path) -> tuple[list[dict], list[dict]]:
    """(読めた goal の要約の列, 読めない記録の列)。goal の要約は goal-record.py の summarize に `path` と `id` を足したもの。"""
    # CLI が無いか版が違えば、記録ごとの「読めない」に化けさせずに止める (RecordError)。dashboard は長く動くので、process ごとの
    # 1 回の確かめでなく、読み直しのたびに確かめる (起動後に CLI が消えたか替わったかを拾う)
    record.check_logbook()
    goals, unreadable = [], []
    for path in _record_paths(root).values():
        try:
            conn = record.connect(path)
        except (record.RecordError, OSError) as e:
            unreadable.append({"path": str(path), "unreadable": str(e)})
            continue
        try:
            goals.append({"path": str(path), "id": str(path.relative_to(root)), **record.summarize(conn)})
        except (record.RecordError, LookupError) as e:
            # 1 つの記録を組み立てられなくても、ほかの goal の読み直しを止めない
            unreadable.append({"path": str(path), "unreadable": f"goal の記録として組み立てられない ({path}: {e!r})"})
        finally:
            conn.close()
    return goals, unreadable


# dashboard が書いた行を、未達の待ちとして出すまでの秒 (goal を進めるセッションは、長い turn の途中では行を読まない)
UNDELIVERED_AFTER = 300


def _goal_view(g: dict) -> dict:
    """画面に出す object (goal・判断待ち・答え・受け入れ条件と証拠・不変条件と範囲外・issue の参照と足した理由・起きたこと) だけを残した goal の姿。

    対話用のセッションへの依頼と、そのセッションからの知らせは出さない。人に宛てた依頼と知らせ (requests) と、状態から組み立てた待ち (waits) は出す。"""
    return {
        "id": g["id"],
        "state": g["state"],
        "result": g["contract"]["result"] if g["contract"] else None,
        "invariants": g["contract"]["invariants"] if g["contract"] else [],
        "out_of_scope": g["contract"]["out_of_scope"] if g["contract"] else [],
        "issues": g["issues"],
        "issue_reasons": _issue_reasons(g),
        "questions": [
            {**{k: q.get(k) for k in ("qid", "at", "question", "options", "recommendation", "raised_by", "open", "item", "canceled")},
             "can_recommend": record.has_recommendation(q),
             "answers": [{k: a.get(k) for k in ("via", "at", "text", "acknowledged")} for a in q["answers"]],
             "set_aside": [{k: a.get(k) for k in ("via", "ref", "at", "text")} for a in q["set_aside"]],
             "bulk": [{k: b.get(k) for k in ("via", "ref", "at", "text")} for b in q["bulk"]],
             # 選択肢を持つ当てはめ (`on` を持つ) のうち、問い直しの行より前の行に応えたものは、問いへの答えに数えないので出さない
             "readings": [{k: r[k] for k in ("at", "option", "source", "reply", "kind")} for r in q["readings"]
                          if r.get("on", q["rows"][-1]) == q["rows"][-1]],
             "thread": q["thread"]}
            for q in g["questions"]
        ],
        "requests": [{k: r[k] for k in ("ref", "first", "kind", "from", "session", "issue", "at", "text", "acknowledged", "open",
                                        "replied", "thread")}
                     for r in g["human_requests"]],
        "waits": _waits(g),
        "decision": _decision(g),
        # 受け入れ条件ごとの今の判定と、今の判定を確かめていない遷移 (unchecked_since) は goal-record.py の組み立てをそのまま使う
        # (判定が無ければ None。画面は record.UNCHECKED の語を出す)。受け入れ待ちへの遷移を拒む判定と、規則を 2 か所に持たないため
        "conditions": [{"condition": c["condition"], "judgment": c["judgment"],
                        "evidence": [{k: e.get(k) for k in record.EVIDENCE_KEYS} for e in c["evidence"]],
                        "unchecked_since": c["unchecked_since"]}
                       for c in g["conditions"]],
        "events": [{"at": ev["at"], "text": ev["text"]} for ev in g["events"]],
    }


def _issue_reasons(g: dict) -> dict[str, str]:
    """合意の後に足した issue の参照 → 足した理由。

    変更の行を順に辿り、合意の後の add のうち、その時点で goal が引いていなかった ref への add だけを足したと数え、最後のそうした
    add の理由を持つ。合意の前から引いていて、remove されずにもう一度 add された issue は持たない。"""
    agreed = next((s["id"] for s in g["state_history"] if s.get("transition") == "合意"), None)
    if agreed is None:
        return {}
    held: set[str] = set()
    reasons: dict[str, str] = {}
    for c in g["issue_changes"]:
        key = record.issue_key(c["ref"])
        if c["op"] == "add":
            if c["id"] > agreed and key not in held:
                reasons[key] = c["reason"]
            held.add(key)
        else:
            held.discard(key)
            reasons.pop(key, None)
    return {ref: reasons[key] for ref in g["issues"] if (key := record.issue_key(ref)) in reasons}


def _waits(g: dict) -> list[dict]:
    """記録だけから分かる、人の対応を待つもの (合意・受け入れ・対話)。merge の待ちは画面が tracker の応答から組む。"""
    out = []
    if g["state"] == "合意前" and g["contract"]:
        out.append({"kind": "合意", "to": None})
    if g["state"] == "受け入れ待ち":
        out.append({"kind": "受け入れ", "to": None})
    out += [{"kind": "対話", "to": r.get("to")} for r in g["requests"] if not r["replied"]]
    # 未達: dashboard で送ったのに、goal を進めるセッションの acknowledgement が UNDELIVERED_AFTER 秒を超えて付かない行
    now = datetime.fromisoformat(record.now())
    out += [{"kind": "未達", "to": u["ref"], "what": u["what"], "at": u["at"]} for u in g["undelivered"]
            if (now - datetime.fromisoformat(u["at"])).total_seconds() > UNDELIVERED_AFTER]
    return out


def _decision(g: dict) -> dict | None:
    """合意と受け入れの待ちの card に出すもの: 待ちの種類・記録の版 (送るときに返す)・goal 契約の案 (合意のとき)・送った言葉。

    送った言葉は、今の状態になった後に画面に出した版で送った Command Message のうち最後のもの (前の待ちで送った言葉は出さない)。"""
    kind = record.DECISION_WAITS.get(g["state"])
    if kind is None or (kind == "合意" and not g["contract"]):
        return None
    since = g["state_history"][-1]["id"]
    sent = [c for c in g["commands"] if c["basis"] >= since]
    return {
        "kind": kind,
        "basis": g["basis"],
        "since": g["state_history"][-1].get("at"),
        "contract": {k: g["contract"][k] for k in record.CONTRACT_KEYS} if kind == "合意" else None,
        "issue_plan": g["contract"].get("issue_plan", []) if kind == "合意" else None,
        "command": {k: sent[-1][k] for k in ("command", "at", "acknowledged", "applied")} if sent else None,
    }


def snapshot(root: Path) -> dict:
    """記録だけから組む画面の中身 (tracker は引かない)。"""
    goals, unreadable = load_goals(root)
    return {
        "read_at": record.now(),
        "goals": [_goal_view(g) for g in goals],
        "unreadable": [_unreadable_view(root, u) for u in unreadable],
    }


def _unreadable_view(root: Path, u: dict) -> dict:
    """読めない記録の 1 行。path は goal の識別子と同じ、記録の置き場からの相対にし、理由の中の絶対 path も同じ形にそろえる。"""
    path = Path(u["path"])
    rel = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    return {"path": rel, "reason": u["unreadable"].replace(str(path), rel)}


def _record_paths(root: Path) -> dict[str, Path]:
    """置き場の一覧に載る記録の file (goal-record.py の list_records と同じ `*/*.db`) を、記録の置き場からの相対 path ごとに。

    読めるかは開くときに確かめる。開くたびに `logbook rows` を 1 回読むので、一覧を作るためには開かない (操作ごとの読みを記録 1 つにつき 1 回にする)。"""
    return {str(p.relative_to(root)): p for p in sorted(root.glob("*/*.db"))}


def _connect_listed(root: Path, goal: str) -> closing:
    """一覧に載る記録だけを開く (with で閉じる)。読めない記録は RecordError。"""
    paths = _record_paths(root)
    if goal not in paths:
        raise record.RecordError(f"goal の記録が一覧に無い: {goal}")
    return closing(record.connect(paths[goal]))


def goal_issues(root: Path, goal: str) -> dict:
    """一覧に載る goal 1 つが引く issue と CL の今の状態を、引いた時刻と一緒に返す。"""
    with _connect_listed(root, goal) as conn:
        g = record.summarize(conn)
    states = issue_states(g["tracker"], g["issues"])
    return {"fetched_at": record.now(), "issues": [{"ref": ref, **states[ref]} for ref in g["issues"]]}


def write_answer(root: Path, goal: str, qid: str, text: str) -> int:
    """人が画面で入力した答えを、一覧に載る記録に書き、書いた行の番号を返す。答えの付いた問いなら、2 つ目の答えの行になる。"""
    with _connect_listed(root, goal) as conn:
        return record.answer(conn, qid, text)


def write_recommendation(root: Path, goal: str, qid: str) -> int:
    """人が「推奨で答える」を押した問いに、記録にある推奨 (選択肢の label) を逐語で答えの行として書き、書いた行の番号を返す。"""
    with _connect_listed(root, goal) as conn:
        return record.answer_with_recommendation(conn, qid)


def write_request(root: Path, goal: str, ref: str, action: str, text: str) -> int | None:
    """人が画面で操作した、人に宛てた依頼か知らせへの acknowledgement (ack) か、依頼に応える行 (done は決まった文、reply は入力した文) を書く。
    応える行を書いたら、その行の番号を返す (ack は行を書かないので None)。"""
    if action not in ("ack", "done", "reply"):
        raise record.RecordError(f"人に宛てた依頼への操作として読めない: {action}")
    target = record.human_request_target(ref)
    with _connect_listed(root, goal) as conn:
        if action == "ack":
            record.human_ack(conn, target)
            return None
        return record.human_reply(conn, target, record.HUMAN_DONE if action == "done" else text)


def write_command(root: Path, goal: str, word: str, seen: str, text: str | None) -> int:
    """人が画面で送った合意・受け入れ・差し戻しを、画面に出した記録の版 (seen) と一緒に Command Message として書く。"""
    try:
        seen_basis = int(seen)
    except ValueError:
        raise record.RecordError("画面に出した記録の版が数でない") from None
    with _connect_listed(root, goal) as conn:
        return record.command(conn, word, seen_basis, text)


def write_bulk(root: Path, questions: dict[str, list[str]], text: str | None) -> dict:
    """BulkAnswerPanel の 1 回の操作を、goal ごとに書く。text が None なら「全部を推奨で答える」、文なら「まとめて答える」。

    questions は、人が押した時点で画面に出ていた答えの無い問いの番号を goal ごとに持つ。書けた問いの番号を `written` に、
    書けなかった goal の理由を `errors` に goal ごとに返す (ほかの goal の書き込みは止めない)。"""
    written: dict[str, list[str]] = {}
    errors: dict[str, str] = {}
    for goal, qids in questions.items():
        try:
            with _connect_listed(root, goal) as conn:
                if text is None:
                    written[goal] = record.answer_all_with_recommendation(conn, qids)
                else:
                    record.bulk_answer(conn, qids, text)
                    gone = record.canceled_questions(conn)
                    written[goal] = [q for q in qids if q not in gone]
        except record.RecordError as e:
            errors[goal] = str(e)
    return {"written": written, "errors": errors}


def _bulk_questions(raw: str | None) -> dict[str, list[str]]:
    """`questions` の欄 (goal → 問いの番号の列の JSON) を読む。形が違えば ValueError。"""
    value = json.loads(raw or "")
    if not isinstance(value, dict) or not value or not all(
            isinstance(g, str) and isinstance(qs, list) and qs and all(isinstance(q, str) for q in qs) for g, qs in value.items()):
        raise ValueError("questions は goal ごとの問いの番号の列を持つ object にする")
    return value


# Claude Code が session の transcript を置く場所 (`<projects>/<project の dir>/<session の id>.jsonl`)
PROJECTS = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def _transcript_at(entry: dict) -> str | None:
    """transcript の行の時刻を、記録の行と同じ形 (秒までの UTC) にする。読めなければ None。"""
    try:
        return datetime.fromisoformat(str(entry["timestamp"]).replace("Z", "+00:00")).astimezone(timezone.utc).isoformat(timespec="seconds")
    except (KeyError, ValueError):
        return None


# 人が打った slash command を Claude Code が包んだ形 (`<command-name>/x</command-name>` と `<command-args>y</command-args>`)。
# 文全体がこの包みのタグだけから成るときだけ包んだ形と読む (地の文にタグを含む人の言葉は、そのまま出す)
COMMAND_WRAPPER_RE = re.compile(r"\s*(?:<(command-message|command-name|command-args)>.*?</\1>\s*)+", re.S)
COMMAND_NAME_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# SessionPanel に返す発話の数の上限 (直近から)。transcript は session が続くほど伸びるので、全部は返さない
TRANSCRIPT_UTTERANCES = 200


def _human_text(text: str) -> str:
    """人の発話の文。slash command を包んだ形なら、人が打った `/x y` の形に戻す。"""
    name = COMMAND_NAME_RE.search(text)
    if not name or not COMMAND_WRAPPER_RE.fullmatch(text):
        return text
    args = COMMAND_ARGS_RE.search(text)
    return " ".join(p for p in (name.group(1).strip(), args.group(1).strip() if args else "") if p)


def _parse_line(entry: object) -> tuple[list[dict], dict | None] | None:
    """transcript の 1 行から、人に出す発話の列と、役が呼んだ tool (無ければ None) を読む。

    読まない行 (時刻の無い行・subagent の行・meta の行) と、欄が想定の形 (object) でない行は None。"""
    if not isinstance(entry, dict):
        return None
    at = _transcript_at(entry)
    # origin は人の行かを見分けるためだけに読む (役の行の origin は null のことがある)
    message, origin = entry.get("message"), entry.get("origin") or {}
    if at is None or entry.get("isSidechain") or entry.get("isMeta") or not isinstance(message, dict):
        return None
    if entry.get("type") == "user" and not isinstance(origin, dict):
        return None
    content = message.get("content")
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    utterances, activity = [], None
    if entry.get("type") == "user" and origin.get("kind") == "human":
        text = "\n".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
        if text.strip():
            utterances.append({"speaker": "human", "at": at, "text": _human_text(text)})
    elif entry.get("type") == "assistant":
        for b in blocks:
            if b.get("type") == "text" and str(b.get("text", "")).strip():
                utterances.append({"speaker": "agent", "at": at, "text": b["text"]})
            elif b.get("type") == "tool_use":
                tool_input = b.get("input", {})
                if not isinstance(tool_input, dict):
                    return None
                description = tool_input.get("description")
                activity = {"name": b.get("name"), "description": description if isinstance(description, str) else None, "at": at}
    return utterances, activity


class _Parsed:
    """1 つの transcript の file を解析し終えた所 (byte の位置) と、そこまでの結果。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.offset = 0
        self.utterances: deque[dict] = deque(maxlen=TRANSCRIPT_UTTERANCES)
        # 解析した発話の総数。utterances に残る数より多ければ、古い発話を切っている
        self.utterances_read = 0
        self.activity: dict | None = None


class TranscriptReader:
    """goal を進める session の transcript を読み取り専用で読み、人に出すものだけを返す (system.md の (B326)〜(B328))。

    session ごとに解析し終えた byte の位置と結果を持ち、読み直しでは増えた行だけを解析する (transcript は数十 MB に伸びる)。"""

    def __init__(self, projects: Path) -> None:
        self.projects = projects
        self._parsed: dict[str, _Parsed] = {}
        self._lock = threading.Lock()

    def read(self, session: str | None) -> dict:
        """返すのは、人が session で言った言葉 (`origin` が人の発話の行)、goal を進める役が人に向けて書いた文 (subagent の行を除く
        assistant の text) の直近 TRANSCRIPT_UTTERANCES 件と、それより古い発話を切ったか (`older_omitted`)、
        役が最後に呼んだ tool の名前と説明 (`input.description`) と時刻だけ。
        書きかけの行 (改行で終わっていない行)・時刻の無い行・UTF-8 か JSON として読めない行は読まない。
        読めなければ `available` を偽にし、理由を `reason` に持つ。記録には何も書かない。"""
        if session is None:
            return {"available": False, "reason": "goal の記録に goal を進める session の id が無い (goal-drive が driver session-id を書く前)"}
        if not record.SESSION_ID_RE.fullmatch(session):
            return {"available": False, "reason": f"goal の記録の session の id として読めない: {session!r}"}
        found = sorted(self.projects.glob(f"*/{session}.jsonl"))
        if not found:
            return {"available": False, "reason": f"session {session} の transcript が見つからない ({self.projects} の下)"}
        with self._lock:
            parsed = self._parsed.get(session)
            try:
                if parsed is None or parsed.path != found[0] or found[0].stat().st_size < parsed.offset:
                    parsed = self._parsed[session] = _Parsed(found[0])
                with found[0].open("rb") as f:
                    f.seek(parsed.offset)
                    added = f.read()
            except OSError as e:
                return {"available": False, "reason": f"session {session} の transcript を読めない ({e})"}
            complete = added[:added.rfind(b"\n") + 1]
            parsed.offset += len(complete)
            for raw in complete.splitlines():
                try:
                    got = _parse_line(json.loads(raw.decode("utf-8")))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if got is not None:
                    parsed.utterances.extend(got[0])
                    parsed.utterances_read += len(got[0])
                    parsed.activity = got[1] or parsed.activity
            return {"available": True, "utterances": list(parsed.utterances),
                    "older_omitted": parsed.utterances_read > len(parsed.utterances), "activity": parsed.activity}


def goal_session(root: Path, goal: str, transcripts: TranscriptReader) -> dict:
    """一覧に載る goal 1 つの、goal を進める session の発話と今の活動 (transcript) と、direct message とその返事 (記録)。"""
    with _connect_listed(root, goal) as conn:
        session, dms = record.session_id(conn), record.direct_messages(conn)
    return {"session": transcripts.read(session), "direct_messages": dms}


def write_direct_message(root: Path, goal: str, text: str) -> int:
    """人が SessionPanel に入力した文を逐語で本文にした direct message を、一覧に載る記録に書き、書いた行の番号を返す。"""
    with _connect_listed(root, goal) as conn:
        return record.direct_message(conn, text)


# 画面の色・文字・余白・角は docs の tokens に当たる値を CSS custom properties として持ち、外から読み込まない
STYLE = r"""
:root{--background:#FCFCFD;--foreground:#1C2024;--primary:#0D74CE;--primary-foreground:#FFFFFF;--muted:#F0F0F3;
--muted-foreground:#60646C;--accent:#E6F4FE;--accent-foreground:#113264;--success:#E6F6EB;--success-foreground:#193B2D;
--warning:#FFF7C2;--warning-foreground:#4F3422;--warning-border:#AB6400;--destructive:#FEEBEC;--destructive-foreground:#641723;
--destructive-border:#CE2C31;--border:#D9D9E0;--border-strong:#8B8D98;--ring:#0090FF;
--text-xl:1.728rem;--text-lg:1.44rem;--text-md:1.2rem;--text-base:1rem;--text-sm:0.833rem;--leading-normal:1.5;--leading-tight:1.1;
--space-0-5:0.25rem;--space-1:0.5rem;--space-2:1rem;--space-3:1.5rem;--space-4:2rem;--radius-sm:4px;--radius-md:6px;
--shadow-raised:0 1px 2px rgba(28,32,36,0.08),0 4px 12px rgba(28,32,36,0.08)}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--background);color:var(--foreground);font-family:system-ui,-apple-system,'Segoe UI',sans-serif;
font-size:var(--text-base);line-height:var(--leading-normal)}
h1,h2,h3,h4{line-height:var(--leading-tight);margin:0}
h1{font-size:var(--text-xl)}h2{font-size:var(--text-lg);margin-bottom:var(--space-2)}h3{font-size:var(--text-md)}
h4{font-size:var(--text-base);font-weight:bold;margin:var(--space-2) 0 var(--space-1)}
.wrap{padding:0 var(--space-2)}
body{display:flex;flex-direction:column;height:100vh}
.panes{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,40rem) minmax(0,1fr)}
#detail{display:flex;flex-direction:column;min-height:0;min-width:0;border-left:1px solid var(--border);overflow-wrap:anywhere}
.tabbar{flex:none;display:flex;align-items:stretch;border-bottom:1px solid var(--border);background:var(--background)}
.tabs{flex:1;min-width:0;display:flex;flex-wrap:nowrap;overflow-x:auto;gap:var(--space-0-5);padding:var(--space-0-5) var(--space-1) 0}
.tabs button{flex:none;white-space:nowrap;background:none;border:0;border-bottom:2px solid transparent;border-radius:var(--radius-sm) var(--radius-sm) 0 0;color:var(--foreground)}
.tabs button:hover{background:var(--muted)}.tabs button[aria-selected=true]{font-weight:bold;border-bottom-color:var(--primary)}
.gmenu{flex:none;position:relative;padding:var(--space-0-5) var(--space-1);border-left:1px solid var(--border)}
.menuitems{position:absolute;right:var(--space-1);top:100%;z-index:3;min-width:18rem;list-style:none;margin:0;padding:var(--space-0-5);
background:var(--background);border:1px solid var(--border);border-radius:var(--radius-md);box-shadow:var(--shadow-raised)}
.menuitems button{width:100%;background:none;border:0;justify-content:flex-start;color:var(--foreground)}.menuitems button:hover{background:var(--muted)}
.views{flex:1;min-height:0}
.goalview{height:100%;display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) minmax(0,1fr);grid-template-areas:"session" "goal"}
.goalview>.goal{grid-area:goal;overflow:auto;min-height:0;padding:var(--space-2)}
.goalview>.session{grid-area:session;border-bottom:1px solid var(--border)}
.listview{height:100%;overflow:auto;padding:var(--space-2)}
.session{display:flex;flex-direction:column;min-height:0;padding:var(--space-2) var(--space-2) var(--space-1)}
.session>h3{margin-bottom:var(--space-1)}
.activity{flex:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.utterances{flex:1;min-height:0;overflow:auto;list-style:none;margin:0;padding:var(--space-1) 0;display:flex;flex-direction:column;gap:var(--space-1)}
.utt{max-width:85%;padding:var(--space-1) var(--space-2);border-radius:var(--radius-md)}
.utt.human{align-self:flex-end;background:var(--accent);color:var(--accent-foreground)}
.utt.agent{align-self:flex-start;border:1px solid var(--border)}
.sendbox{flex:none;border-top:1px solid var(--border);padding-top:var(--space-1)}.sendbox label{margin-top:0}.sendbox textarea{min-height:3rem}
#pending{position:relative;display:flex;flex-direction:column;min-height:0;min-width:0}
.phead{display:flex;flex-wrap:wrap;align-items:flex-start;gap:var(--space-1) var(--space-2);padding:var(--space-2) var(--space-2) 0}
.phead h2{margin:0}#bulk{flex:1;min-width:0}
.bulk{display:flex;flex-wrap:wrap;gap:var(--space-1) var(--space-2);align-items:center;justify-content:flex-end}
.bulk details[open]{flex-basis:100%;max-width:60rem}.bulk summary{cursor:pointer;color:var(--primary)}.bulkstatus{flex-basis:100%}
.queue{flex:1;min-height:0;overflow:auto;padding:var(--space-2)}.queue>*{max-width:60rem}
#toasts{position:fixed;right:var(--space-2);top:var(--space-2);width:22rem;max-width:calc(100% - var(--space-4));z-index:4}
#toasts .alert{align-items:center;justify-content:space-between;border:1px solid var(--warning-border)}#toasts button{flex:none;white-space:nowrap}
header{position:sticky;top:0;z-index:3;background:var(--background);border-bottom:1px solid var(--border);box-shadow:var(--shadow-raised)}
header .wrap{display:flex;flex-wrap:wrap;align-items:center;gap:var(--space-1) var(--space-3);padding-top:var(--space-1);padding-bottom:var(--space-1)}
.hrow{display:flex;flex-wrap:wrap;align-items:center;gap:var(--space-1) var(--space-2)}
.conn{flex-basis:100%}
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
.card{border:1px solid var(--border);border-radius:var(--radius-md);margin-bottom:var(--space-1)}
.cardhead{display:flex;align-items:center;gap:var(--space-1);padding:var(--space-1) var(--space-2);cursor:pointer}
.cardhead h4{font-size:var(--text-base);margin:0;flex:1;min-width:0;display:flex;align-items:center;gap:var(--space-1)}
.pgroup{margin-bottom:var(--space-3)}.ghead{font-size:var(--text-base);margin-bottom:var(--space-1);overflow-wrap:anywhere}
.ghead .meta{font-weight:normal}.ghead .meta:not(:first-child){margin-left:var(--space-1)}
.rowid{font-family:ui-monospace,monospace;font-size:var(--text-sm);background:var(--muted);padding:0 var(--space-0-5);border-radius:var(--radius-sm);margin-right:var(--space-1)}
.cardhead .meta{flex:none}.cardhead button:not(.toggle){flex:none}
button.toggle{background:none;border:0;padding:0;min-height:0;font-weight:bold;color:inherit;text-align:left;display:block;flex:1;min-width:0;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap;border-radius:var(--radius-sm)}
.card .faillabel{background:var(--destructive);color:var(--destructive-foreground)}.card .faillabel:empty{display:none}
.excerpt{font-weight:normal;margin-left:var(--space-1)}.card[data-open=true] .excerpt{display:none}
.cardbody{padding:0 var(--space-2) var(--space-2)}
.cardfoot{position:sticky;bottom:calc(-1 * var(--space-2));background:var(--background);border-top:1px solid var(--border);
padding:var(--space-1) var(--space-2) var(--space-2);border-radius:0 0 var(--radius-md) var(--radius-md)}
.cardfoot label{margin-top:0}.cardfoot textarea{min-height:3rem}
.recline{flex:1 1 8rem;min-width:0;align-self:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted-foreground);font-size:var(--text-sm)}
.card[data-open=true]{box-shadow:var(--shadow-raised)}
.card[data-state=new]{border-color:var(--warning-border)}
.written{margin-bottom:var(--space-1)}.written .alert{margin:0}
.card .newlabel{background:var(--warning);color:var(--warning-foreground);font-size:var(--text-sm);border-radius:var(--radius-sm);padding:0 var(--space-1);margin-left:var(--space-1);vertical-align:middle}
.pre{white-space:pre-wrap;overflow-wrap:anywhere}
.md{overflow-wrap:anywhere}.md>:first-child{margin-top:0}.md>:last-child{margin-bottom:0}
.md p,.md ul,.md ol,.md blockquote,.md pre,.md hr,.md .mdtable{margin:var(--space-1) 0}
.md ul,.md ol{padding-left:var(--space-3)}.md li>p{margin:0}
.md .mdh{font-weight:bold}
.md code{white-space:pre-wrap;font-family:ui-monospace,monospace;font-size:var(--text-sm);background:var(--muted);padding:0 var(--space-0-5);border-radius:var(--radius-sm)}
.md pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--muted);padding:var(--space-1);border-radius:var(--radius-sm)}
.md pre code{padding:0;background:none}
.md pre.diff span{display:block;min-height:1lh;border-left:2px solid transparent;padding-left:var(--space-1)}
.md pre.diff .del{color:var(--muted-foreground)}
.md pre.diff .add{font-weight:bold;border-left-color:var(--border)}
.md blockquote{border-left:2px solid var(--border);padding-left:var(--space-2);margin-left:0}
.md hr{border:0;border-top:1px solid var(--border)}
.md .mdtable{overflow-x:auto}.md table{border-collapse:collapse}
.md th,.md td{border:1px solid var(--border);padding:var(--space-0-5) var(--space-1);text-align:left;vertical-align:top}
.gwaits{margin-top:var(--space-1)}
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
.goal>h3{display:flex;gap:var(--space-1);align-items:center;flex-wrap:wrap}
details.fold>summary{cursor:pointer}details.fold>summary h4{display:inline}
.alert details.fold>summary{color:inherit}.alert ul.plain>li{border-bottom:0}
ul.plain{list-style:none;padding:0;margin:0}ul.plain>li{padding:var(--space-0-5) 0;border-bottom:1px solid var(--border)}
.overview a{display:block;color:var(--foreground);text-decoration:none;padding:var(--space-0-5) var(--space-1);border-radius:var(--radius-sm);border-left:3px solid transparent}
.overview a[aria-current=true]{background:var(--muted);border-left-color:var(--primary)}
.overview .row{display:flex;flex-wrap:wrap;gap:var(--space-0-5) var(--space-1);align-items:center}
.overview .otitle{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}
.overview a:hover{background:var(--muted)}
.goal{max-width:60rem}
a.ext{color:var(--primary)}a.ext:visited{color:var(--muted-foreground)}
.issue{display:flex;flex-wrap:wrap;gap:0 var(--space-2)}.issue .reason{flex-basis:100%}
.issuehead{display:flex;flex-wrap:wrap;gap:var(--space-1);align-items:center;margin-bottom:var(--space-1)}
@media (min-width:1180px){.panes[data-idle=true]{grid-template-columns:20rem minmax(0,1fr)}}
@media (min-width:1440px){.goalview{grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:minmax(0,1fr);grid-template-areas:"goal session"}
.goalview>.session{border-bottom:0;border-left:1px solid var(--border)}}
@media (max-width:1179.98px){.panes{grid-template-columns:minmax(0,1fr)}#detail{display:none}}
@media (max-width:639.98px){
 header .wrap{flex-direction:column;align-items:flex-start}
 body{display:block;height:auto}.panes{display:block}
 .queue{overflow:visible}.queue,.phead{padding-left:var(--space-1);padding-right:var(--space-1)}
 .cardfoot{bottom:0}
}
"""

# Heroicons の 24px outline の path (MIT License, Copyright (c) Tailwind Labs, Inc.)。上流の同じ名前の icon と同じ形に保つ
ICONS = {
    "bell": ["M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0"],
    "arrow-path": ["M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99"],
    "check-circle": ["M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"],
    "envelope": ["M21.75 6.75v10.5a2.25 2.25 0 0 1-2.25 2.25h-15a2.25 2.25 0 0 1-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0 0 19.5 4.5h-15a2.25 2.25 0 0 0-2.25 2.25m19.5 0v.243a2.25 2.25 0 0 1-1.07 1.916l-7.5 4.615a2.25 2.25 0 0 1-2.36 0L3.32 8.91a2.25 2.25 0 0 1-1.07-1.916V6.75"],
    "exclamation-triangle": ["M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z"],
    "cpu-chip": ["M8.25 3v1.5M4.5 8.25H3m18 0h-1.5M4.5 12H3m18 0h-1.5m-15 3.75H3m18 0h-1.5M8.25 19.5V21M12 3v1.5m0 15V21m3.75-18v1.5m0 15V21m-9-1.5h10.5a2.25 2.25 0 0 0 2.25-2.25V6.75a2.25 2.25 0 0 0-2.25-2.25H6.75A2.25 2.25 0 0 0 4.5 6.75v10.5a2.25 2.25 0 0 0 2.25 2.25Zm.75-12h9v9h-9v-9Z"],
    "chat-bubble-left": ["M2.25 12.76c0 1.6 1.123 2.994 2.707 3.227 1.087.16 2.185.283 3.293.369V21l4.076-4.076a1.526 1.526 0 0 1 1.037-.443 48.282 48.282 0 0 0 5.68-.494c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z"],
}

PAGE = r"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>goal の dashboard</title>
<style>__STYLE__</style></head><body>
<header><div class="wrap">
<div class="hrow"><h1>goal の dashboard</h1><span id="pending-count" class="count zero"></span></div>
<div class="hrow"><span id="read-at" class="sub"></span><span id="notify" class="hrow"></span></div>
<div id="conn" class="conn" aria-live="polite"></div>
</div></header>
<div class="panes">
<main id="pending" aria-labelledby="h-pending"><div class="phead"><h2 id="h-pending">対応待ち</h2><div id="bulk"></div></div>
<div class="queue"><p id="loading" class="sub">記録を読んでいる…</p><p id="no-pending" class="sub" hidden>対応待ちは無い。</p><div id="groups"></div></div>
</main>
<section id="detail" aria-label="選んだ goal">
<div class="tabbar"><div id="goal-tabs" class="tabs" role="tablist" aria-label="進んでいる goal"></div>
<div class="gmenu"><button id="menu-btn" class="secondary" type="button" aria-haspopup="true" aria-expanded="false">goal の一覧</button>
<ul id="menu-items" class="menuitems" hidden><li><button type="button" data-list="all" id="menu-all"></button></li>
<li id="menu-unreadable-item"><button type="button" data-list="unreadable" id="menu-unreadable"></button></li></ul></div></div>
<div id="views" class="views"></div>
<div id="list-all" class="listview" hidden><h2>すべての goal</h2><p id="overview-empty" class="sub" hidden>読める goal の記録が無い。</p>
<ul id="overview" class="plain overview"></ul><h3 id="h-done" hidden></h3><ul id="overview-done" class="plain overview"></ul></div>
<div id="list-unreadable" class="listview" hidden><h2 id="h-unreadable"></h2>
<p class="sub">読めない記録は、goal の tab とすべての goal の一覧と対応待ちに数えない。</p><ul id="unreadable" class="plain"></ul></div>
</section>
</div>
<div id="toasts" aria-live="polite"></div>
<script>const TOKEN = __TOKEN__; const ICONS = __ICONS__; const ACTIVE_STATES = __ACTIVE_STATES__; const BADGE = __STATE_BADGES__; const UNCHECKED = __UNCHECKED__;
__SCRIPT__</script></body></html>
"""

# 画面の script のうち DOM と通信に触れない計算 (画面の状態は引数で受ける)。ACTIVE_STATES は PAGE の前置きが定める。
# テスト (tests/test_goal_dashboard.py) が node で直接呼ぶ
LOGIC = r'''"use strict";
function key(goal, qid) { return goal + "\x00" + qid; }
function byTime(at) { return function (a, b) { return at(a) < at(b) ? -1 : at(a) > at(b) ? 1 : 0; }; }
function waitKey(goal, w) { return key(goal, "W:" + w.kind + ":" + (w.to || "")); }

// merge を待つ待ちを、節が最後に引いた tracker の応答から、進んでいる goal の分だけ組み立てる。呼ぶたびに節の状態
// (seeded・mergeKeys) を進めるので、1 回の読み直しにつき 1 回だけ呼ぶ。
// held は、今回引けなかった issue に付いていて、前の回まで出ていた待ちの key (消えて見えるだけなので忘れない。screens.md「通知」(C11))
function advanceMergeWaits(sections, goals) {
  const waits = [], held = [];
  const whole = function (i) { return !i.error && (i.closing_cls || []).every(function (c) { return !c.error; }); };
  for (const sec of sections) {
    const g = goals.get(sec.id);
    if (!g || !ACTIVE_STATES.includes(g.state) || !sec.issueData) { sec.mergeKeys = new Map(); continue; }
    // 答えの無い件の問いがある CL は、人の merge を待つ待ちに出さない (件の問いが人の判断を待つ)
    const asked = new Set(g.questions.filter(function (q) { return q.open && q.item; }).map(function (q) { return q.item.cl; }));
    // 1 つの CL が goal の issue を 2 件以上閉じても、待ちは CL 1 つにつき 1 つ
    const byUrl = new Map();
    for (const i of sec.issueData) for (const c of i.closing_cls || []) {
      if (c.state !== "OPEN") continue;
      // 画面を開いた時点からある issue の待ちは、その issue と CL を引き切れた応答が届くまで、開く前からあったものとして
      // 知らせない (screens.md「通知」(C7))。CL を閉じる issue のどれかがこれに当たらなければ、知らせる
      const seed = sec.atOpenRefs.has(i.ref) && !sec.seeded.has(i.ref);
      const e = byUrl.get(c.url);
      if (e) { e.seed = e.seed && seed; e.refs.push(i.ref); }
      else byUrl.set(c.url, {seed: seed, refs: [i.ref]});
    }
    const broken = new Set(sec.issueData.filter(function (i) { return !whole(i); }).map(function (i) { return i.ref; }));
    const keys = new Map();
    for (const [url, e] of byUrl) {
      if (asked.has(url)) continue;
      const w = {kind: "merge", to: url, at: sec.fetchedAt};
      keys.set(waitKey(sec.id, w), e.refs);
      waits.push({goal: sec.id, w: w, seed: e.seed});
    }
    for (const [k, refs] of sec.mergeKeys) {
      if (!keys.has(k) && refs.some(function (r) { return broken.has(r); })) { held.push(k); keys.set(k, refs); }
    }
    for (const i of sec.issueData) if (!broken.has(i.ref)) sec.seeded.add(i.ref);
    sec.mergeKeys = keys;
  }
  return {waits: waits, held: held};
}

// 記録の文を markdown として読み、描く前の木にする (components.md「記録の文の描き方」)。DOM に触れないので、描くのは画面の
// script の md()。HTML の tag は解釈せずに文字のまま残し、link にするのは http と https の URL だけにする。
// MD_MAX を超える文と、MD_DEPTH を超える入れ子は解釈しない (外から写した長い文で、描画の時間と stack を食わない)
const MD_MAX = 20000, MD_DEPTH = 8;
function safeUrl(u) { return typeof u === "string" && /^https?:\/\//.test(u) ? u : null; }
const MD_FENCE = /^ {0,3}(\x60{3,}|~{3,})\s*([^\x60\s]*)/;
const MD_HEAD = /^ {0,3}(#{1,6})(?:[ \t]+(.*))?$/;
const MD_HR = /^ {0,3}([-*_])(\s*\1){2,}\s*$/;
const MD_QUOTE = /^ {0,3}>\s?/;
const MD_ITEM = /^( *)([-*+]|\d{1,9}[.)])\s+(.*)$/;
const MD_TABLE_SEP = /^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?$/;
const MD_CODE_INDENT = /^ {4}/;
// fence の開始の行か。backtick の fence は、info の後ろに backtick を持たない (持てば行頭の inline code)
function mdFence(line) {
  const m = MD_FENCE.exec(line);
  return m && !(m[1][0] === "\x60" && line.slice(m.index + m[0].length).includes("\x60")) ? m : null;
}
function mdTableAt(lines, i) {
  return lines[i].includes("|") && i + 1 < lines.length && lines[i + 1].includes("|") && lines[i + 1].includes("-") && MD_TABLE_SEP.test(lines[i + 1].trim());
}
// 段落を割って新しい block を始める行か。番号の箇条は 1 から始まるときだけ割る (「2026. 12. 2」のような文を箇条にしない)
function mdInterrupts(lines, i) {
  const l = lines[i];
  if (mdFence(l) || MD_HEAD.test(l) || MD_HR.test(l) || MD_QUOTE.test(l) || mdTableAt(lines, i)) return true;
  const m = MD_ITEM.exec(l);
  return !!m && m[1].length < 4 && (!/\d/.test(m[2]) || parseInt(m[2], 10) === 1);
}
// 表の行を cell に分ける。\| は cell を分けず | として残す (GFM)
function mdCells(line) {
  const s = line.trim().replace(/^\|/, "").replace(/(^|[^\\])\|$/, "$1");
  const cells = [];
  let cur = "";
  for (let k = 0; k < s.length; k++) {
    if (s[k] === "\\" && s[k + 1] === "|") { cur += "|"; k++; continue; }
    if (s[k] === "|") { cells.push(cur); cur = ""; continue; }
    cur += s[k];
  }
  cells.push(cur);
  return cells.map(function (c) { return mdInline(c.trim()); });
}
// 見出しの文から、末尾の閉じの # の並びを外す (前が空白のときだけ。正規表現で後戻りさせない)
function mdHeadText(s) {
  let t = s.trimEnd(), k = t.length;
  while (k > 0 && t[k - 1] === "#") k--;
  if (k < t.length && (k === 0 || t[k - 1] === " " || t[k - 1] === "\t")) t = t.slice(0, k).trimEnd();
  return t;
}
function mdBlocks(text, depth) {
  depth = depth || 0;
  const src = String(text == null ? "" : text).replace(/\r\n?/g, "\n");
  // 長すぎる文と深すぎる入れ子は解釈せず、素の文字の block 1 つにする (components.md「記録の文の描き方」(C8)・(C9))
  if (depth > MD_DEPTH || (src.length > MD_MAX && Array.from(src).length > MD_MAX)) return [{t: "plain", text: src}];
  const lines = src.split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    let m;
    if (!line.trim()) { i++; continue; }
    if ((m = mdFence(line))) {
      const close = new RegExp("^ {0,3}" + (m[1][0] === "~" ? "~" : "\x60") + "{" + m[1].length + ",}\\s*$");
      const body = [];
      for (i++; i < lines.length && !close.test(lines[i]); i++) body.push(lines[i]);
      i++;
      // info が diff の fence は行ごとに前 (-)・後 (+)・そのほかへ分ける。前後の意味はここで決め、見た目は mdNodes が決める (components.md「記録の文の描き方」(C10))
      if (m[2] === "diff") out.push({t: "diff", lines: body.map(function (l) { return {kind: l[0] === "-" ? "del" : l[0] === "+" ? "add" : "ctx", text: l}; })});
      else out.push({t: "code", lang: m[2], text: body.join("\n")});
      continue;
    }
    if (MD_CODE_INDENT.test(line)) {
      // 字下げの code block: 4 字以上の字下げの行と、その間の空行
      const body = [];
      while (i < lines.length && (MD_CODE_INDENT.test(lines[i]) || !lines[i].trim())) { body.push(lines[i].slice(4)); i++; }
      while (body.length && !body[body.length - 1].trim()) body.pop();
      out.push({t: "code", lang: "", text: body.join("\n")});
      continue;
    }
    if ((m = MD_HEAD.exec(line))) { out.push({t: "h", level: m[1].length, inl: mdInline(mdHeadText(m[2] || ""))}); i++; continue; }
    if (MD_HR.test(line)) { out.push({t: "hr"}); i++; continue; }
    if (MD_QUOTE.test(line)) {
      const body = [];
      for (; i < lines.length && MD_QUOTE.test(lines[i]); i++) body.push(lines[i].replace(MD_QUOTE, ""));
      out.push({t: "quote", blocks: mdBlocks(body.join("\n"), depth + 1)});
      continue;
    }
    if ((m = MD_ITEM.exec(line))) {
      const indent = m[1].length, ordered = /\d/.test(m[2]);
      const list = {t: ordered ? "ol" : "ul", start: ordered ? parseInt(m[2], 10) : 1, items: []};
      let cur = null;
      while (i < lines.length) {
        const l = lines[i];
        const im = MD_ITEM.exec(l);
        if (im && im[1].length === indent && /\d/.test(im[2]) === ordered) {
          cur = {lines: [im[3]], pad: indent + im[2].length + 1};
          list.items.push(cur);
          i++;
          continue;
        }
        if (!l.trim()) {
          // 空行の後も、字下げした行か同じ種類の項目が続けば、同じ list に入れる
          let j = i + 1;
          while (j < lines.length && !lines[j].trim()) j++;
          const next = j < lines.length ? lines[j] : null;
          const nm = next === null ? null : MD_ITEM.exec(next);
          if (next !== null && (next.search(/\S/) > indent || (nm && nm[1].length === indent && /\d/.test(nm[2]) === ordered))) {
            for (; i < j; i++) cur.lines.push("");
            continue;
          }
          break;
        }
        const lead = l.search(/\S/);
        if (lead > indent) { cur.lines.push(l.slice(Math.min(lead, cur.pad))); i++; continue; }
        // 字下げの無い行は、空行を挟まず別の block を始めない間だけ、前の項目の続きとして読む
        if (cur.lines[cur.lines.length - 1] !== "" && !mdInterrupts(lines, i)) { cur.lines.push(l.trim()); i++; continue; }
        break;
      }
      list.items = list.items.map(function (it) { return mdBlocks(it.lines.join("\n"), depth + 1); });
      out.push(list);
      continue;
    }
    if (mdTableAt(lines, i)) {
      const table = {t: "table", head: mdCells(line), rows: []};
      for (i += 2; i < lines.length && lines[i].trim() && lines[i].includes("|"); i++) table.rows.push(mdCells(lines[i]));
      out.push(table);
      continue;
    }
    const para = [line];
    for (i++; i < lines.length && lines[i].trim() && !mdInterrupts(lines, i); i++) para.push(lines[i]);
    // 段落の中の改行は改行のまま出す (記録の文は、改行で行を分けて書かれる)
    const inl = [];
    para.forEach(function (p, n) { if (n) inl.push({t: "br"}); inl.push.apply(inl, mdInline(p.trim())); });
    out.push({t: "p", inl: inl});
  }
  return out;
}
// 行の中の記法。backslash escape と code span (同じ数の backtick で閉じる) を先に決めて印に替え、残りに強調と
// link を当ててから、印を戻す。code の中の文字は記法として読まず、code をまたぐ強調と link はそのまま組み立てる。
// 印には、入力に無い私用領域の文字の組を使う (入力の文字を印と取り違えない)
const MD_PUNCT = /[!-\/:-@\[-\x60{-~]/;
function mdMarks(s) {
  let c = 0xE000;
  while (s.includes(String.fromCodePoint(c)) || s.includes(String.fromCodePoint(c + 1))) c += 2;
  const open = String.fromCodePoint(c), close = String.fromCodePoint(c + 1);
  return {open: open, close: close, re: new RegExp(open + "(\\d+)" + close)};
}
function mdInline(s) {
  const mk = mdMarks(s), marks = [];
  let masked = "", i = 0;
  const put = function (x) { masked += mk.open + marks.length + mk.close; marks.push(x); };
  while (i < s.length) {
    const ch = s[i];
    if (ch === "\\" && i + 1 < s.length && MD_PUNCT.test(s[i + 1])) { put({t: "text", v: s[i + 1]}); i += 2; continue; }
    if (ch === "\x60") {
      let n = 1;
      while (s[i + n] === "\x60") n++;
      let j = i + n, close = -1;
      while (j < s.length) {
        if (s[j] !== "\x60") { j++; continue; }
        let k = 1;
        while (s[j + k] === "\x60") k++;
        if (k === n) { close = j; break; }
        j += k;
      }
      if (close < 0) { masked += s.slice(i, i + n); i += n; continue; }
      let v = s.slice(i + n, close);
      if (v.length > 2 && v[0] === " " && v[v.length - 1] === " " && v.trim()) v = v.slice(1, -1);
      put({t: "code", v: v});
      i = close + n;
      continue;
    }
    masked += ch;
    i++;
  }
  return mdUnmask(mdSpans(masked, false), marks, mk.re);
}
function mdUnmask(list, marks, re) {
  const out = [];
  for (const x of list) {
    if (x.c) { out.push(Object.assign({}, x, {c: mdUnmask(x.c, marks, re)})); continue; }
    if (x.t !== "text") { out.push(x); continue; }
    let v = x.v, m;
    while ((m = re.exec(v))) {
      if (m.index) out.push({t: "text", v: v.slice(0, m.index)});
      out.push(marks[Number(m[1])]);
      v = v.slice(m.index + m[0].length);
    }
    if (v) out.push({t: "text", v: v});
  }
  // 隣り合う文字の節は 1 つにまとめる
  return out.reduce(function (acc, x) {
    const last = acc[acc.length - 1];
    if (x.t === "text" && last && last.t === "text") acc[acc.length - 1] = {t: "text", v: last.v + x.v};
    else acc.push(x);
    return acc;
  }, []);
}
// URL の文字は ASCII に限る (日本語の文が続いても、URL がそこで終わる)。印は ASCII の外なので URL に入らない
const MD_URL_CHAR = "(?:(?![<>()\\[\\]])[\\x21-\\x7e]|\\((?:(?![<>()\\[\\]])[\\x21-\\x7e])*\\))";
const MD_HREF_CHAR = "(?:(?![()])[\\x21-\\x7e]|\\((?:(?![()])[\\x21-\\x7e])*\\))";
const MD_SPAN = new RegExp(
  "(?<![\\w*])\\*\\*(?![\\s*])(.+?)(?<![\\s*])\\*\\*(?![\\w*])" +
  "|\\[([^\\]\\n]{1,300})\\]\\((" + MD_HREF_CHAR + "{1,2000})\\)" +
  "|(https?:\\/\\/" + MD_URL_CHAR + "*(?:(?![<>()\\[\\].,;:!?])[\\x21-\\x7e]|\\((?:(?![<>()\\[\\]])[\\x21-\\x7e])*\\)))" +
  "|(?<![\\w*])\\*([^*\\s](?:[^*]*[^*\\s])?)\\*(?![\\w*])");
// inLabel: link の文の中では、URL を link にしない (link の中に link を作らない)
function mdSpans(s, inLabel) {
  const out = [];
  let rest = s;
  while (rest) {
    const m = MD_SPAN.exec(rest);
    if (!m) { out.push({t: "text", v: rest}); break; }
    if (m.index) out.push({t: "text", v: rest.slice(0, m.index)});
    if (m[1] !== undefined) out.push({t: "strong", c: mdSpans(m[1], inLabel)});
    else if (m[2] !== undefined) out.push(!inLabel && safeUrl(m[3]) ? {t: "link", href: m[3], c: mdSpans(m[2], true)} : {t: "text", v: m[0]});
    else if (m[4] !== undefined) out.push(inLabel ? {t: "text", v: m[4]} : {t: "link", href: m[4], c: [{t: "text", v: m[4]}]});
    else out.push({t: "em", c: mdSpans(m[5], inLabel)});
    rest = rest.slice(m.index + m[0].length);
  }
  return out;
}

// 答えの文を人の言葉として素の文字で出すか。システムの読みと、推奨の文そのものの答え (推奨で答えた行) は agent が
// 書いた文なので markdown として描く (components.md「記録の文の描き方」(C7))
function isHumanWords(a, recommendation) { return a.via !== "reading" && !a.reply && a.text !== recommendation; }

// 人への依頼の card の key は、最初の依頼の行で決める (問い直しの行で今の行が替わっても、同じ依頼の card のままにする)
function reqKey(goal, first) { return key(goal, "R:" + first); }

// 判断待ちと人への依頼を、積まれた時刻と書かれた時刻の古い順に 1 列に並べる (screens.md「領域」(C3))。CL の件から積んだ
// 問い (item を持つ問い) は、同じ CL の問いのうち最も古い問いの位置に、件の番号の順に続けて並べる — 人が同じ CL の件を続けて読める
function cardQueue(open, reqs) {
  const items = open.map(function (o) { return {k: key(o.goal, o.q.qid), at: o.q.at, o: o}; })
    .concat(reqs.map(function (x) { return {k: reqKey(x.goal, x.r.first), at: x.r.at, x: x}; }))
    .sort(byTime(function (i) { return i.at; }));
  const clOf = function (i) { return i.o && i.o.q.item ? i.o.q.item.cl : null; };
  const byCl = new Map();
  for (const i of items) if (clOf(i)) byCl.set(clOf(i), (byCl.get(clOf(i)) || []).concat([i]));
  const out = [];
  for (const i of items) {
    const group = byCl.get(clOf(i));
    if (!clOf(i)) out.push(i);
    else if (group) {
      out.push.apply(out, group.sort(function (a, b) { return a.o.q.item.number - b.o.q.item.number; }));
      byCl.delete(clOf(i));
    }
  }
  return out;
}

// CL の件から積んだ問いの見出しに出す、CL の差分へ移る link の文。CL の参照は tracker の書き方 (GitHub の #n・
// GitLab の !n) にし、どちらの URL の形でもなければ URL そのもの
function itemLabel(item) {
  const m = /^https?:\/\/[^\/?#]+\/[^?#]*?\/(pull|merge_requests)\/([0-9]+)\/?(?:[?#].*)?$/.exec(item.cl);
  return (m ? (m[1] === "pull" ? "#" : "!") + m[2] : item.cl) + " の件 " + item.number;
}

// 対応待ちの全体 (判断待ち・人への依頼・状態から組み立てた待ち) を goal と key で数え、新しく知らせる待ち (fresh) と、
// 次の回へ持ち越す知った待ちの key (seen) を決める。prev は前の回までの {first, seen}、merge は advanceMergeWaits の結果。
// 終わった goal (受け入れ済み・取り下げ) は対応待ちを持たないので、待ちの種類を問わず入口で外す (system.md (B261))
function tally(goals, merge, prev) {
  const active = goals.filter(function (g) { return ACTIVE_STATES.includes(g.state); });
  const open = [];
  for (const g of active) for (const q of g.questions) if (q.open) open.push({goal: g.id, q: q});
  open.sort(byTime(function (o) { return o.q.at; }));
  const reqs = [];
  for (const g of active) for (const r of g.requests) if (r.open) reqs.push({goal: g.id, r: r});
  // 状態から組み立てた待ち: 合意・受け入れ・対話は記録から、merge は節が最後に引いた tracker の応答から
  const waits = [];
  for (const g of active) for (const w of g.waits) waits.push({goal: g.id, w: w});
  for (const x of merge.waits) waits.push(x);
  const pending = open.map(function (o) { return {goal: o.goal, k: key(o.goal, o.q.qid)}; })
    .concat(reqs.map(function (x) { return {goal: x.goal, k: reqKey(x.goal, x.r.first)}; }))
    .concat(waits.map(function (x) { return {goal: x.goal, k: waitKey(x.goal, x.w), seed: x.seed}; }));
  const counts = new Map();
  for (const p of pending) counts.set(p.goal, (counts.get(p.goal) || 0) + 1);
  const fresh = prev.first ? [] : pending.filter(function (p) { return !prev.seen.has(p.k) && !p.seed; });
  // 消えた対応待ちは忘れる (同じ待ちがもう一度現れたら、新しい対応待ちとして知らせる)。tracker を引けなかった回に
  // 消えて見えるだけの merge の待ち (merge.held) は忘れない
  const seen = new Set(merge.held.concat(pending.map(function (p) { return p.k; })));
  return {open: open, reqs: reqs, waits: waits, pending: pending, counts: counts, fresh: fresh, seen: seen};
}

// 一括の答えの card の状態: 一括の答えから決まらなかった当てはめ (理由を持たない) のうち最後のものの後に dashboard で送り直して
// いなければ bulk-unresolved (元の経路を問わない)、dashboard で送った一括の答えがあれば bulk-sent。載せる文は、unresolved なら
// 当てはめの元の行、bulk-sent なら送った行
function bulkState(q) {
  const byAt = byTime(function (x) { return x.at; });
  const sent = q.bulk.filter(function (b) { return b.via === "dashboard"; }).sort(byAt).pop() || null;
  const unresolved = q.readings.filter(function (r) { return r.option === null && r.kind === "bulk"; }).sort(byAt).pop() || null;
  if (unresolved && !(sent && sent.at > unresolved.at)) {
    const src = q.bulk.find(function (b) { return b.ref === unresolved.source; });
    return src ? {sent: src, unresolved: true} : null;
  }
  return sent ? {sent: sent, unresolved: false} : null;
}
// thread の最後が応える行の無い問い直しの行 (返事) か。今の行に応える行が無いこと (open) は呼ぶ側が確かめる
function endsWithReply(thread) { return thread.length > 0 && thread[thread.length - 1].kind === "reply"; }
// replied の QuestionCard に載せる thread: 答えの無い問いで、今の行が問い直しの行である間の、問いの行より後の行の列
// (人の答えと返事を書かれた順に)。返事より後に dashboard で送った一括の答えの行があれば、一括の答えの状態に進むので null
// (bulkState と同じく dashboard の一括の答えだけを見る。components.md (C38)・(C41)・(C42))
function questionThread(q) {
  if (!q.open || !endsWithReply(q.thread)) return null;
  const reply = q.thread[q.thread.length - 1];
  if (q.bulk.some(function (b) { return b.via === "dashboard" && b.at > reply.at; })) return null;
  return q.thread;
}
// replied の RequestCard に載せる thread: 依頼の今の行が、応える行の無い問い直しの行である間だけ (components.md (C54)・(C55))
function requestThread(r) { return r.open && r.replied ? r.thread : null; }
// 読み直した依頼 r から決まる RequestCard の中身: 今の行 ref (見出しの行の id と、応えと acknowledgement を書く先。components.md (C1))・
// acknowledgement・thread。今の行が問い直しの行に替わったら、acknowledgement も新しい今の行で読み直す
function requestCardFacts(c, r) {
  return {ref: r.ref, acked: (c.ref === r.ref && c.acked) || r.acknowledged, thread: requestThread(r)};
}
// 問いに付いた答え: 問い 1 つへの人の答えと、選択肢を持つ答えの当てはめと、問い直しの行
// (当てはめはシステムの読み。問い直しの行は返事の文を text に持つ)。時刻 (1 秒の精度) が同じなら問い直しの行を先に置く —
// q.answers は問いの今の行 (最後の問い直しの行) に応えた答えなので、どの問い直しの行よりも後に書かれている
function answersOf(q) {
  const at = byTime(function (a) { return a.at; });
  return q.answers.concat(q.readings.filter(function (r) { return r.option !== null || r.kind === "reply"; }).map(function (r) {
    return r.option !== null ? {via: "reading", at: r.at, text: r.option, source: r.source}
      : {via: "driver", at: r.at, text: r.reply, source: r.source, reply: true};
  })).sort(function (a, b) { return at(a, b) || Number(Boolean(b.reply)) - Number(Boolean(a.reply)); });
}
// 書けた知らせに替えた card を出し直すか: 書けた答えか応えの行 (参照 writtenRef) より後に、問い直しの行 (返事) が書かれたときだけ。
// thread は questionThread か requestThread の値 (null でなければ最後が問い直しの行) で、書かれた順に並ぶので、行の参照の位置で比べる
// (時刻は 1 秒の精度で、同じ秒に書いた行の前後を分けられない)。書く前に取得した /state の応答にある古い返事では出し直さない
// (同じ行に 2 回応えさせない)
function reshowsWritten(thread, writtenRef) {
  if (!thread || writtenRef === null) return false;
  const i = thread.findIndex(function (t) { return t.ref === writtenRef; });
  return i >= 0 && i < thread.length - 1;
}
// 記録から決まる QuestionCard の中身: 一括の答えの状態と、replied に載せる thread
function cardFacts(q) { return {bulk: bulkState(q), thread: questionThread(q)}; }
function cardState(c) {
  if (c.sending) return "sending";
  if (c.unreadable) return "inactive";
  if (c.elsewhere) return "answered-elsewhere";
  if (c.failed) return "write-failed";
  if (c.thread) return "replied";
  if (c.bulk && c.bulk.unresolved) return "bulk-unresolved";
  if (c.bulk) return "bulk-sent";
  if (c.ta.value) return "editing";
  return c.isNew ? "new" : "default";
}
// RequestCard の state (components.md「対応待ちの component」(C4)・(C54))。c.thread は requestThread の値
function requestCardState(c) {
  if (c.sending) return "sending";
  if (c.failed) return "write-failed";
  if (c.unreadable) return "answered-elsewhere";
  if (c.thread) return "replied";
  if (c.ta.value) return "editing";
  return c.isNew ? "new" : c.acked ? "acknowledged" : "default";
}

// 節のうち、merge の待ちを組み立てる状態の初期値。atOpen は画面を開いた時点の goal ごとの issue の参照
function sectionState(id, atOpen) {
  return {id: id, atOpenRefs: new Set(atOpen.get(id) || []), seeded: new Set(), mergeKeys: new Map(), issueData: null, fetchedAt: null};
}

// 畳んだ対応待ちの行に出す、文の先頭の 1 行 (components.md「対応待ちの component」(C38))
function firstLine(text) {
  if (typeof text !== "string") return "";
  return text.split("\n").map(function (l) { return l.trim(); }).find(function (l) { return l; }) || "";
}
// 行の中の markdown の木から、記号を除いた文字だけを取る (link は label の文字)
function mdText(list) {
  return list.map(function (x) { return x.t === "br" ? " " : x.c ? mdText(x.c) : x.v; }).join("");
}
// goal の題: goal 契約の結果の先頭の 1 行を markdown として読んだ文字。結果が無ければ空 (概観の行と、対応待ちの群の見出しが使う)
function goalTitle(result) { return mdText(mdInline(firstLine(result))); }
// 対応待ちの群を並べる順 (screens.md「領域」(C22)): /state の goal の並び (order) にある群を先に、その並びに無い群
// (読めなくなった goal の、入力の残る card を持つ群) を後に置く。keys は今ある群の goal の識別子
function groupOrder(order, keys) {
  const have = new Set(keys), listed = new Set(order);
  return order.filter(function (id) { return have.has(id); }).concat(keys.filter(function (id) { return !listed.has(id); }));
}
// goal の概観の行を、進んでいる goal と終わった goal の群に分けて組む (screens.md「領域」(C8)・(C9))。
// 行の題は goal 契約の結果の先頭の 1 行を markdown として読んだ文字で、結果が無ければ識別子 (components.md「goal の進み具合の component」(C25))
function overviewRows(goals, placement, counts) {
  const rows = {active: [], done: []};
  for (const g of goals) {
    rows[placement.get(g.id) === "active" ? "active" : "done"].push([g.id, {title: goalTitle(g.result) || g.id, state: g.state, n: counts.get(g.id) || 0}]);
  }
  return rows;
}
// 画面を開いた時点で GoalMenu から出しておく一覧: 進んでいる goal が無ければすべての goal の一覧、あれば出さない (screens.md「情報の構造」(C19)・(C20))
function listAtOpen(rows) { return rows.active.length ? null : "all"; }
// 引けなかった issue と CL の、参照と理由の列 (components.md「goal の進み具合の component」(C28))。issue が引けなければ CL は引いていないので、
// CL の理由は issue が引けたときだけ並べる。URL の無い CL は issue の参照で指す
function issueFailures(issueData) {
  return (issueData || []).flatMap(function (i) {
    if (i.error) return [[i.ref, i.error]];
    return (i.closing_cls || []).filter(function (c) { return c.error; }).map(function (c) { return [c.url || i.ref, c.error]; });
  });
}
// 開いていた card (list の i 番目) が書けた知らせに替わったときに、次に開く card: 後ろにある応えられる card のうち最も近いもの、
// 無ければ列の先頭に最も近いもの (screens.md「書き込みと接続」(C54)・(C55))。応えられる card が無ければ null
function nextAfter(list, i, answerable) { return list.slice(i + 1).find(answerable) || list.slice(0, i).find(answerable) || null; }
// SessionPanel の発話の列 (components.md「session の component」(C3)・(C15)・(C17)・(C19)): transcript の発話と、direct message と
// その返事の行を、時刻の古い順に 1 列に並べる。読めない transcript からは何も足さず、direct message とその返事は出し続ける
// (screens.md「自動の読み直し」(C65))。state は UtteranceItem の state (transcript の発話は null)
function sessionItems(session, dms) {
  const items = (session && session.available ? session.utterances : []).map(function (u) {
    return {speaker: u.speaker, via: "session", state: null, at: u.at, text: u.text};
  });
  for (const d of dms || []) {
    items.push({speaker: "human", via: "dashboard", state: d.acknowledged ? "human-acknowledged" : "human-unread", at: d.at, text: d.text});
    if (d.reply) items.push({speaker: "agent", via: "dashboard", state: "agent-reply", at: d.reply.at, text: d.reply.text});
  }
  return items.sort(byTime(function (i) { return i.at; }));
}

// 記録を 1 回読み直した分の対応待ちを組み立て、画面の状態 (screen の atOpen・seen・first と、sections の節の状態) を
// 次の回へ進める。goals は /state の goals。呼び出し側の通知と描画より先に状態を進めるので、同じ回に 2 回呼ばない
function readRound(screen, goals) {
  // 画面を開いた時点からある goal と issue は、最初に読めた記録で決める (描画の成否で変えない)
  if (!screen.atOpen) screen.atOpen = new Map(goals.map(function (g) { return [g.id, g.issues]; }));
  const byId = new Map(goals.map(function (g) { return [g.id, g]; }));
  const t = tally(goals, advanceMergeWaits(screen.sections.values(), byId), screen);
  screen.seen = t.seen;
  screen.first = false;
  t.goals = byId;
  return t;
}
'''

SCRIPT = r'''const RECORD_MS = 5000, TRACKER_MS = 60000, STATE_TIMEOUT_MS = 10000, ISSUES_TIMEOUT_MS = 120000;
const ISSUE_FETCHES = 2, TOAST_MS = 6000;
const VIA = {dashboard: "dashboard", dialog: "対話用のセッション", session: "goal を進めるセッション", reading: "システムの読み", driver: "goal を進めるセッション"};
const ui = {first: true, connected: true, lastOk: null, renderError: null, seen: new Set(), written: new Map(), open: [],
  placement: new Map(), goals: new Map(), atOpen: null, groups: new Map(), cards: new Map(), rcards: new Map(), dcards: new Map(), sections: new Map(), domIds: new Map(), selected: null, list: null, openCard: null, autoOpen: true};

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
function domId(goal) {
  if (!ui.domIds.has(goal)) ui.domIds.set(goal, "goal-" + ui.domIds.size);
  return ui.domIds.get(goal);
}
function focusedIn(el) { return document.activeElement !== document.body && el.contains(document.activeElement); }
// 中身が変わったときだけ、focus の無い container を描き直す (読み直しで focus と入力を書き換えない)。
// focus を持ちうる要素 (summary・a・button・textarea) は作った後に描き直さず、その中か隣の container だけを patch する
// 描いている中身が value のものになっていれば true を返す
function patch(el, value, build) {
  const sig = JSON.stringify(value);
  if (el.dataset.sig === sig) return true;
  if (focusedIn(el)) return false;
  el.dataset.sig = sig;
  el.replaceChildren.apply(el, kids(build(value)));
  return true;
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
function extLink(url, label) {
  const u = safeUrl(url);
  return u ? h("a", {class: "ext", href: u, target: "_blank", rel: "noopener noreferrer"}, label) : label;
}

// 記録の文を markdown として描く。木は mdBlocks が作り、ここでは文字を text node で入れる (HTML として解釈しない)
function mdInlineNodes(list) {
  return list.map(function (x) {
    if (x.t === "text") return x.v;
    if (x.t === "br") return h("br");
    if (x.t === "code") return h("code", {}, x.v);
    if (x.t === "strong") return h("strong", {}, mdInlineNodes(x.c));
    if (x.t === "em") return h("em", {}, mdInlineNodes(x.c));
    return extLink(x.href, mdInlineNodes(x.c));
  });
}
function mdNodes(blocks) {
  return blocks.map(function (b) {
    if (b.t === "plain") return plain(b.text);
    if (b.t === "p") return h("p", {}, mdInlineNodes(b.inl));
    // markdown の見出しは画面の見出しの階層に入れない (components.md「記録の文の描き方」(C6))
    if (b.t === "h") return h("p", {class: "mdh"}, mdInlineNodes(b.inl));
    if (b.t === "code") return h("pre", {}, h("code", {}, b.text));
    if (b.t === "diff") return h("pre", {class: "diff"}, h("code", {}, b.lines.map(function (l) { return h("span", {class: l.kind}, l.text); })));
    if (b.t === "hr") return h("hr");
    if (b.t === "quote") return h("blockquote", {}, mdNodes(b.blocks));
    if (b.t === "table") {
      return h("div", {class: "mdtable"}, h("table", {},
        h("thead", {}, h("tr", {}, b.head.map(function (c) { return h("th", {}, mdInlineNodes(c)); }))),
        h("tbody", {}, b.rows.map(function (r) { return h("tr", {}, r.map(function (c) { return h("td", {}, mdInlineNodes(c)); })); }))));
    }
    return h(b.t, {start: b.t === "ol" && b.start !== 1 ? String(b.start) : null},
      b.items.map(function (it) { return h("li", {}, mdNodes(it)); }));
  });
}
function md(text) { return h("div", {class: "md"}, mdNodes(mdBlocks(text))); }
// 人の言葉 (答え・一括の答え) は記法として読まず、改行と空白を保った素の文字で出す (components.md「記録の文の描き方」(C7))
function plain(text) { return h("div", {class: "pre"}, text); }
// 問いに付いた答えの文: システムの読み (選択肢の文) は記録の文として、人の答えは人の言葉として出す
function answerText(a, recommendation) { return isHumanWords(a, recommendation) ? plain(a.text) : md(a.text); }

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
    for (const c of ui.rcards.values()) updateRequestCard(c);
    for (const c of ui.dcards.values()) updateDecisionCard(c);
    for (const s of ui.sections.values()) { paintIssues(s); paintSessionInput(s); }
    updateBulk();
  }
}

// goal を選ぶ: 選んだ goal の節だけを出す (screens.md「領域」(C5))。pull は選んだ goal の issue の引き方で、人が選んだら
// fetchIssues (前に引いた時刻によらずすぐ引く)、画面が選んだら fetchIssuesAuto (自動の引き直しとして数える) を渡す
function selectGoal(id, pull) {
  if (ui.selected === id) return;
  ui.selected = id;
  paintSelection();
  const s = ui.sections.get(id);
  if (s) s.session.toEnd = true;  // goal を選んだ時点で、発話の列の末尾を出す (components.md「session の component」(C4))
  if (s && detailShown()) { pull(s); readSession(); }
}
// goal の tab か、すべての goal の一覧の行を押した: 一覧を閉じて、その goal の節と SessionPanel を出す (screens.md「領域」(C42))
function showGoal(id) {
  const closing = ui.list !== null;
  ui.list = null;
  paintSelection();
  if (ui.selected !== id) { selectGoal(id, fetchIssues); return; }
  // 一覧から、選んであった goal に戻った: 一覧を出している間は session を読まなかったので、ここで読み直して末尾を出す (同 (C4))
  const s = ui.sections.get(id);
  if (closing && s) { s.session.toEnd = true; readSession(); }
}
// 選んだ goal の領域が出ているか (幅 1180px 未満では出さない。screens.md「領域」(C16))。出ていない間は、選んだ goal のためには引かない
function detailShown() { return getComputedStyle(document.getElementById("detail")).display !== "none"; }
function overviewItems() { return [...document.getElementById("overview").children, ...document.getElementById("overview-done").children]; }
function paintSelection() {
  for (const s of ui.sections.values()) s.view.hidden = ui.list !== null || s.id !== ui.selected || (s.gone && !focusedIn(s.view));
  for (const li of overviewItems()) li.linkPart.setAttribute("aria-current", String(li.dataset.key === ui.selected));
  for (const b of document.getElementById("goal-tabs").children) b.setAttribute("aria-selected", String(ui.list === null && b.dataset.key === ui.selected));
  document.getElementById("list-all").hidden = ui.list !== "all";
  document.getElementById("list-unreadable").hidden = ui.list !== "unreadable";
}
// 対応待ちの領域の、goal ごとの群 (screens.md「領域」(C22)〜(C25))。群は、その goal の対応待ちを初めて置くときに作る
let groupSeq = 0;
function groupHasItems(g) { return Boolean(g.cards.childElementCount || g.decisions.childElementCount || g.waits.childElementCount); }
function pendingGroup(goal) {
  let g = ui.groups.get(goal);
  if (!g) {
    const hid = "pgroup-" + (groupSeq++);
    g = {head: h("h3", {class: "ghead", id: hid}), cards: h("div", {class: "gcards"}), decisions: h("div", {class: "gdecisions"}), waits: h("ul", {class: "plain gwaits"})};
    g.el = h("section", {class: "pgroup", hidden: true, "aria-labelledby": hid}, g.head, g.cards, g.decisions, g.waits);
    ui.groups.set(goal, g);
  }
  return g;
}
// 出すもの (card・書けた知らせ・WaitingItem) が無い群は出さない (同 (C25))
function paintGroups() {
  for (const g of ui.groups.values()) g.el.hidden = !groupHasItems(g);
}
// 群を goal の概観の並び (order は /state の goal の識別子の順) に置き、見出しを goal 契約の結果の先頭の 1 行と識別子にする。
// 置いた群は動かさない (読み直しで、focus のある card を DOM から外さない)。出すものが無くなった群は捨てる (次に要るときに作り直す)
function placeGroups(order, goals) {
  const box = document.getElementById("groups");
  for (const [id, g] of Array.from(ui.groups)) if (!groupHasItems(g)) { g.el.remove(); ui.groups.delete(id); }
  let prev = null;
  for (const id of groupOrder(order, Array.from(ui.groups.keys()))) {
    const g = ui.groups.get(id);
    if (!g.el.parentNode) box.insertBefore(g.el, prev ? prev.nextSibling : box.firstChild);
    prev = g.el;
    const goal = goals.get(id);
    patch(g.head, [id, goal ? goalTitle(goal.result) : ""], function (v) {
      return [v[1], h("span", {class: "meta"}, v[0])];
    });
  }
  paintGroups();
}
// 見出しに出す、問いの番号か行の id (goal を進める役が人に言う名前と同じ文字)
function rowId(id) { return h("span", {class: "rowid"}, id); }
// 対応待ちの card の見出しの行。行を押すたびに開閉を切り替える (components.md「対応待ちの component」(C38)・(C39))
function cardHead(c, title, extra, excerpt, at, quick) {
  c.excerpt = h("span", {class: "excerpt"}, firstLine(excerpt));
  c.failLabel = h("span", {class: "newlabel faillabel", role: "status"});
  c.toggle = h("button", {class: "toggle", type: "button", "aria-expanded": "false"}, title, c.excerpt);
  c.quick = quick;
  const head = h("div", {class: "cardhead"}, h("h4", {}, c.toggle, extra, c.failLabel), at ? h("span", {class: "meta"}, at) : null, quick);
  head.addEventListener("click", function (e) {
    const b = e.target.closest("a, button");
    if (b && b !== c.toggle) return;
    setOpen(ui.openCard === c ? null : c, fetchIssues);
  });
  return head;
}
// 開く card は同時に 1 つ (screens.md「情報の構造」(C16))。開いた card の goal を選ぶ (同 (C14))
function setOpen(c, pull) {
  const prev = ui.openCard;
  ui.openCard = c;
  if (prev && prev !== c) prev.update();
  // 開いた card の goal を選ぶ。GoalMenu の一覧は閉じない (一覧を閉じるのは goal の tab か一覧の行を押したときだけ。screens.md「領域」(C42))
  if (c) { c.update(); paintSelection(); selectGoal(c.goal, pull); }
}
function paintOpen(c) {
  const open = ui.openCard === c;
  c.el.dataset.open = String(open);
  c.toggle.setAttribute("aria-expanded", String(open));
  c.bodyEl.hidden = !open;
  c.footEl.hidden = !open;
  // 畳んだ行の操作で書けなかったことは、行に出す (理由は開くと読める)
  c.failLabel.textContent = open || !c.failed ? "" : "書けなかった";
  return open;
}
function openables() {
  return Array.from(document.querySelectorAll("#groups .gcards > article, #groups .gdecisions > article")).map(function (el) { return el.card; });
}
function drop(c) {
  if (ui.openCard === c) ui.openCard = null;
  c.el.remove();
  paintGroups();
}
// 人が応えられる card か (screens.md「情報の構造」(C18)): 操作を受けない card・送っている間の card・別の経路で答えが付いた card・
// 送った言葉が届くのを待つ card・確かめた人への知らせを除く
function answerable(c) {
  return c.sending === null && !c.unreadable && !c.elsewhere && !(c.command && !c.command.acknowledged) && !(c.spent && c.spent());
}
// 書けた card を書けた知らせに替える。開いていた card が替わったら、次の card を開く (screens.md「書き込みと接続」(C54)・(C55))。
// pairs は [card, 知らせの文] の列 (一括の答えは、全部を替えてから次の card を 1 回だけ選ぶ)
function retire(pairs, hadFocus) {
  const list = openables(), i = list.indexOf(ui.openCard), gone = new Set(pairs.map(function (p) { return p[0]; }));
  for (const [c, text] of pairs) replaceWithNote(c.el, text, hadFocus);
  if (i < 0 || !gone.has(list[i])) return;
  setOpen(nextAfter(list, i, function (c) { return !gone.has(c) && answerable(c); }), fetchIssuesAuto);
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
    readSession();
  } catch (e) {
    console.error(e);
    ui.renderError = String((e && e.message) || e);
    paintStatus();
  } finally {
    // 最初の読み出しが、成否によらず終わった (screens.md「領域」(C20))。失敗は header の知らせが示す
    document.getElementById("loading").hidden = true;
    setTimeout(loop, RECORD_MS);
  }
}

function apply(s) {
  const t = readRound(ui, s.goals);
  const goals = t.goals;
  const open = t.open, reqs = t.reqs, waits = t.waits, pending = t.pending, counts = t.counts, fresh = t.fresh;
  // 新しい対応待ちの知らせは組み立てより先に出す (組み立てが失敗しても、知らせ損ねない)
  notify(fresh, counts);
  toast(fresh, counts);
  for (const g of s.goals) if (!ui.placement.has(g.id)) ui.placement.set(g.id, ACTIVE_STATES.includes(g.state) ? "active" : "done");
  ui.goals = goals;
  const pc = document.getElementById("pending-count");
  pc.className = "count " + (pending.length ? "some" : "zero");
  pc.textContent = "対応待ち: " + pending.length;
  document.title = (pending.length ? "(" + pending.length + ") " : "") + "goal の dashboard";
  document.getElementById("no-pending").hidden = pending.length > 0;
  ui.open = open;
  const freshKeys = new Set(fresh.map(function (p) { return p.k; }));
  renderCards(open, reqs, goals, freshKeys);
  renderDecisions(s.goals, freshKeys);
  renderWaits(waits);
  placeGroups(s.goals.map(function (g) { return g.id; }), goals);
  updateBulk();
  renderOverview(s.goals, counts);
  renderTabs(s.goals, counts);
  renderSections(s.goals);
  renderUnreadable(s.unreadable);
  // 対応待ちの領域に出すものが無い間は、その領域を狭め、選んだ goal の領域を広げる (screens.md「領域」(C21))
  document.querySelector(".panes").dataset.idle = String(!document.querySelector("#groups > section:not([hidden])"));
  // 画面を開いた時点で、列の先頭の card を開く (screens.md「情報の構造」(C17))
  if (ui.autoOpen) {
    ui.autoOpen = false;
    // 進んでいる goal が無ければ、すべての goal の一覧を出す (同 (C20))
    ui.list = listAtOpen(overviewRows(s.goals, ui.placement, counts));
    paintSelection();
    const first = openables().find(answerable);
    if (first) setOpen(first, fetchIssuesAuto);
  }
  // 選んだ goal が無いか読めなくなったら、概観の先頭の goal を選ぶ (同 (C15))
  if (!goals.has(ui.selected)) {
    const top = overviewItems()[0];
    selectGoal(top ? top.dataset.key : null, fetchIssuesAuto);
  }
}

// tab が前にある間の、新しい対応待ちの知らせ (screens.md「通知」(C12)〜(C15))
function toast(fresh, counts) {
  if (!fresh.length || document.hidden) return;
  const box = document.getElementById("toasts");
  for (const goal of new Set(fresh.map(function (p) { return p.goal; }))) {
    const close = h("button", {class: "secondary", type: "button"}, "閉じる");
    const t = alertBox("warning", null, "新しい対応待ち: " + goal + " (対応待ち: " + (counts.get(goal) || 0) + ")");
    t.append(close);
    close.addEventListener("click", function () { t.remove(); });
    box.append(t);
    setTimeout(function () { t.remove(); }, TOAST_MS);
  }
}

function notify(fresh, counts) {
  if (!fresh.length || !document.hidden || !("Notification" in window) || Notification.permission !== "granted") return;
  for (const goal of new Set(fresh.map(function (p) { return p.goal; }))) {
    const n = counts.get(goal) || 0;
    try {
      const note = new Notification(goal, {body: "対応待ち: " + n, tag: goal});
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
  if (!Array.isArray(options) || !options.length) return null;
  return h("ol", {}, options.map(function (o) { return h("li", {}, optionBody(o)); }));
}
// 選択肢は {label, description}
function optionBody(o) { return [h("strong", {}, o.label), md(String(o.description || ""))]; }
function hasRecommendation(q) { return q.can_recommend === true; }  // 判定は server (goal-record.py) の 1 箇所にある
let cardSeq = 0;

function makeCard(goal, q, isNew) {
  const id = "answer-" + (cardSeq++);
  const ta = h("textarea", {id: id, "aria-describedby": id + "-error"});
  const c = {goal: goal, qid: q.qid, rec: q.recommendation, ta: ta, isNew: isNew, sending: null, failed: null, elsewhere: null, thread: null, unreadable: false,
    status: h("div", {"aria-live": "polite"}),
    err: h("p", {class: "fielderror", id: id + "-error"}),
    newLabel: h("span", {class: "newlabel"}, "新しい"),
    answerBtn: h("button", {class: "primary", type: "button"}, "答える"),
    closeBtn: h("button", {class: "secondary", type: "button"}, "閉じる"),
    recBtn: hasRecommendation(q) ? h("button", {class: "secondary", type: "button"}, "推奨で答える") : null};
  c.update = function () { updateCard(c); };
  const quick = hasRecommendation(q) ? h("button", {class: "secondary", type: "button"}) : null;
  const head = cardHead(c, rowId(q.qid), [q.item ? extLink(q.item.cl, itemLabel(q.item)) : null, c.newLabel], q.question, q.at, quick);
  c.bodyEl = h("div", {class: "cardbody"},
    h("p", {class: "meta"}, "問いを上げた作業: " + q.raised_by),
    md(q.question),
    optionList(q.options),
    hasRecommendation(q) ? h("div", {}, h("strong", {}, "推奨:"), md(q.recommendation)) : null,
    c.status);
  c.footEl = h("div", {class: "cardfoot"}, h("label", {for: id}, "答え"), ta, c.err,
    h("div", {class: "actions"}, c.answerBtn, c.recBtn, c.closeBtn,
      hasRecommendation(q) ? h("span", {class: "recline"}, "推奨: " + firstLine(q.recommendation)) : null));
  c.el = h("article", {class: "card"}, head, c.bodyEl, c.footEl);
  c.el.card = c;
  if (quick) quick.addEventListener("click", function () { send(c, {answer: "recommendation"}); });
  c.el.addEventListener("focusin", function () { if (c.isNew) { c.isNew = false; updateCard(c); } });
  ta.addEventListener("input", function () { updateCard(c); });
  c.answerBtn.addEventListener("click", function () { send(c, {text: ta.value}); });
  // 操作を受けない card の出口 (screens.md「書き込みと接続」(C57)・(C58))。記録には書かない
  c.closeBtn.addEventListener("click", function () { ui.cards.delete(key(c.goal, c.qid)); drop(c); });
  if (c.recBtn) c.recBtn.addEventListener("click", function () { send(c, {answer: "recommendation"}); });
  updateCard(c);
  return c;
}
function updateCard(c) {
  c.el.dataset.state = cardState(c);
  c.newLabel.hidden = !c.isNew;
  const off = !ui.connected || c.sending !== null || c.unreadable;
  const open = paintOpen(c);
  if (c.quick) {
    c.quick.hidden = open;
    // 入力した文がある間は受けない (推奨の文で答えると、入力した文が答えにならずに消える)
    c.quick.disabled = off || c.ta.value.trim() !== "";
    c.quick.textContent = c.sending === "recommendation" ? "書いている…" : "推奨で答える";
  }
  c.answerBtn.disabled = off || !c.ta.value.trim();
  c.answerBtn.textContent = c.sending === "text" ? "書いている…" : "答える";
  c.answerBtn.setAttribute("aria-busy", String(c.sending === "text"));
  if (c.recBtn) {
    c.recBtn.disabled = off;
    c.recBtn.textContent = c.sending === "recommendation" ? "書いている…" : "推奨で答える";
    c.recBtn.setAttribute("aria-busy", String(c.sending === "recommendation"));
  }
  // 操作を受けない card は、入力した文を写せるよう read-only で残す (disabled の入力欄は文を選べないことがある)
  c.ta.readOnly = c.sending !== null || c.unreadable;
  c.closeBtn.hidden = !c.unreadable;
  c.ta.setAttribute("aria-invalid", String(c.failed !== null));
  c.err.textContent = c.failed ? "書けなかった: " + c.failed : "";
  patch(c.status, {e: c.elsewhere, f: c.failed, b: c.elsewhere ? null : c.bulk, t: c.elsewhere ? null : c.thread, x: c.unreadable}, function (v) {
    return [
      v.x ? alertBox("info", null, "この問いは対応待ちから外れた (取り消された・goal が終わった・記録が読めない)。入力した文は残してある。写したら「閉じる」で消せる。") : null,
      v.t ? threadList(v.t) : null,
      v.e ? alertBox("info", null, ["この問いには、別の経路で答えが付いた。入力した文は残してある。送ると、この問いの 2 つ目の答えになる。",
        v.e.map(function (a) { return h("div", {}, h("div", {class: "meta"}, (VIA[a.via] || a.via) + " (" + a.at + "):"), answerText(a, c.rec)); })]) : null,
      v.b ? alertBox(v.b.unresolved ? "warning" : "info", null, [v.b.unresolved ? h("div", {}, h("strong", {}, "一括の答えからは決まらなかった")) : null,
        h("div", {}, h("div", {class: "meta"}, "この問いを含む一括の答え (" + (VIA[v.b.sent.via] || v.b.sent.via) + " " + v.b.sent.at + "):"),
          plain(v.b.sent.text))]) : null,
      v.f ? alertBox("error", "exclamation-triangle", "答えを書けなかった: " + v.f) : null,
    ];
  });
}
async function send(c, params) {
  if (c.sending !== null || !ui.connected) return;
  const hadFocus = focusedIn(c.el);
  c.sending = params.answer ? "recommendation" : "text";
  c.failed = null;
  updateCard(c);
  const k = key(c.goal, c.qid);
  try {
    const body = new URLSearchParams(Object.assign({token: TOKEN, goal: c.goal, question: c.qid}, params));
    const r = await fetch("/answer", {method: "POST", body: body});
    if (r.ok) {
      let ref = null;
      try { ref = (await r.json()).ref || null; } catch (_) { /* 書いた行が読めなければ、返事で出し直さない */ }
      ui.written.set(k, ref);
      replaceWithWritten(c, hadFocus);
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
// 書けた card を、同じ場所で 1 行の書けた知らせに替える。知らせは画面を開いている間残す (screens.md「書き込みと接続」(C2)・(C26)・(C33))
function writtenPair(c) {
  ui.cards.delete(key(c.goal, c.qid));
  return [c, c.goal + " の " + c.qid + " の答えを記録に書いた"];
}
function replaceWithWritten(c, hadFocus) { retire([writtenPair(c)], hadFocus); }
function replaceWithNote(el, text, hadFocus) {
  const note = h("div", {class: "written", role: "status", tabindex: "-1"});
  el.replaceWith(note);
  // live region を置いてから中身を入れる (中身ごと差し込んだ live region は読み上げられないことがある)
  setTimeout(function () { note.append(alertBox("success", "check-circle", text)); });
  if (hadFocus && (document.activeElement === document.body || document.activeElement === null)) note.focus();
}

// RequestCard: 人に宛てた依頼か知らせを読み、acknowledgement と (依頼なら) 応えを送る。知らせは応えの入力と済んだ・応えるを持たない
function makeRequestCard(goal, r, isNew) {
  const id = "reply-" + (cardSeq++);
  const ta = h("textarea", {id: id, "aria-describedby": id + "-error"});
  // ref は依頼の今の行 (応えと acknowledgement を書く先。読み直しで問い直しの行に替わる)、first は card の key にする最初の依頼の行
  const c = {goal: goal, ref: r.ref, first: r.first, thread: requestThread(r), ta: ta, isNew: isNew, acked: r.acknowledged, sending: null, failed: null, unreadable: false,
    idEl: rowId(r.ref),
    status: h("div", {"aria-live": "polite"}),
    err: h("p", {class: "fielderror", id: id + "-error"}),
    newLabel: h("span", {class: "newlabel"}, "新しい"),
    ackLabel: h("span", {class: "badge st-success"}, icon("check-circle"), "確認済み"),
    doneBtn: h("button", {class: "primary", type: "button"}),
    replyBtn: h("button", {class: "secondary", type: "button"}),
    closeBtn: h("button", {class: "secondary", type: "button"}, "閉じる"),
    ackBtn: h("button", {class: "secondary", type: "button"})};
  // 依頼だけが持つ要素 (応えの入力と、済んだ・応える)。知らせは持たない
  // quick は、畳んだ行に出す操作 (components.md「対応待ちの component」(C41))。開いた card の同じ操作を押す
  const own = r.kind === "notice" ? {head: "人への知らせ / ", field: [], actions: [], quick: c.ackBtn}
    : {head: "人への依頼 / ", field: [h("label", {for: id}, "応え"), ta], actions: [c.doneBtn, c.replyBtn], quick: c.doneBtn};
  const from = r.from === "dialog" ? "対話用のセッション" + (r.session ? " " + r.session : "") : "goal を進めるセッション";
  c.quickOf = own.quick;
  c.isNotice = r.kind === "notice";
  c.spent = function () { return own.quick === c.ackBtn && c.acked; };  // 確かめた知らせには、残る操作が無い
  c.update = function () { updateRequestCard(c); };
  const quick = h("button", {class: "secondary", type: "button"});
  const head = cardHead(c, [c.idEl, own.head + from], [c.newLabel, c.ackLabel], r.text, r.at, quick);
  c.threadEl = h("div");
  c.bodyEl = h("div", {class: "cardbody"}, r.issue ? h("p", {class: "meta"}, "issue: " + r.issue) : null, md(r.text), c.threadEl, c.status);
  c.footEl = h("div", {class: "cardfoot"}, own.field, c.err, h("div", {class: "actions"}, own.actions, c.ackBtn, c.closeBtn));
  c.el = h("article", {class: "card"}, head, c.bodyEl, c.footEl);
  c.el.card = c;
  quick.addEventListener("click", function () { c.quickOf.click(); });
  c.el.addEventListener("focusin", function () { if (c.isNew) { c.isNew = false; updateRequestCard(c); } });
  ta.addEventListener("input", function () { updateRequestCard(c); });
  c.doneBtn.addEventListener("click", function () { sendRequest(c, "done"); });
  c.replyBtn.addEventListener("click", function () { sendRequest(c, "reply"); });
  c.ackBtn.addEventListener("click", function () { sendRequest(c, "ack"); });
  c.closeBtn.addEventListener("click", function () { ui.rcards.delete(reqKey(c.goal, c.first)); drop(c); });
  updateRequestCard(c);
  return c;
}
function updateRequestCard(c) {
  c.el.dataset.state = requestCardState(c);
  c.idEl.textContent = c.ref;  // 見出しの行の id は依頼の今の行 (読み直しで問い直しの行に替わる。components.md (C1))
  c.newLabel.hidden = !c.isNew;
  c.ackLabel.hidden = !c.acked;
  const off = !ui.connected || c.sending !== null || c.unreadable;
  const label = function (btn, action, text) {
    btn.textContent = c.sending === action ? "書いている…" : text;
    btn.setAttribute("aria-busy", String(c.sending === action));
  };
  label(c.doneBtn, "done", "済んだ");
  label(c.replyBtn, "reply", "応える");
  label(c.ackBtn, "ack", "確認した");
  // 入力した文がある間は「済んだ」を受けない (文が応えにならずに消える)
  c.doneBtn.disabled = off || c.ta.value.trim() !== "";
  c.replyBtn.disabled = off || !c.ta.value.trim();
  c.ackBtn.disabled = off;
  c.ackBtn.hidden = c.acked;
  const open = paintOpen(c);
  c.quick.textContent = c.quickOf.textContent;
  c.quick.hidden = open || c.quickOf.hidden;
  c.quick.disabled = c.quickOf.disabled;
  c.quick.setAttribute("aria-busy", c.quickOf.getAttribute("aria-busy"));
  c.ta.readOnly = c.sending !== null || c.unreadable;
  c.closeBtn.hidden = !c.unreadable;
  c.ta.setAttribute("aria-invalid", String(c.failed !== null));
  c.err.textContent = c.failed ? "書けなかった: " + c.failed : "";
  // replied の間だけ、行の文と AnswerInput の間に thread を出す (components.md「対応待ちの component」(C55)〜(C57))
  patch(c.threadEl, c.unreadable ? null : c.thread, function (t) { return t ? threadList(t) : null; });
  patch(c.status, {f: c.failed, x: c.unreadable}, function (v) {
    return [v.x ? alertBox("info", null, "この依頼は対応待ちから外れた (別の経路で応えが付いた・取り消された・goal が終わった)。入力した文は残してある。写したら「閉じる」で消せる。") : null,
      v.f ? alertBox("error", "exclamation-triangle", "依頼への行を書けなかった: " + v.f) : null];
  });
}
async function sendRequest(c, action) {
  if (c.sending !== null || !ui.connected) return;
  const hadFocus = focusedIn(c.el);
  c.sending = action;
  c.failed = null;
  updateRequestCard(c);
  const k = reqKey(c.goal, c.first);
  try {
    const params = {token: TOKEN, goal: c.goal, request: c.ref, action: action};
    if (action === "reply") params.text = c.ta.value;
    const r = await fetch("/request", {method: "POST", body: new URLSearchParams(params)});
    if (r.ok) {
      if (action === "ack") {
        c.acked = true;
      } else {
        let ref = null;
        try { ref = (await r.json()).ref || null; } catch (_) { /* 書いた行が読めなければ、返事で出し直さない */ }
        ui.written.set(k, ref);
        ui.rcards.delete(k);
        retire([[c, c.goal + " の人への依頼に応えた"]], hadFocus);
      }
      c.sending = null;
      if (action === "ack") updateRequestCard(c);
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
  updateRequestCard(c);
}
const WAIT_TEXT = {
  "merge": "人の merge を待っている CL がある",
  "対話": "対話用のセッションが、人との対話を待っている",
  "未達": "dashboard で送った言葉に、goal を進めるセッションの acknowledgement がまだ無い (届いていないか、扱いの途中)。続くならセッションを確かめる",
};
// WaitingItem: 状態から組み立てた待ちのうち merge と対話。行き先を読むだけで、答える操作を持たない
// (合意と受け入れの待ちは DecisionCard で出す。components.md「対応待ちの component」(C10)・(C36))
function renderWaits(waits) {
  const by = new Map();
  for (const x of waits) {
    if (DECISION[x.w.kind]) continue;
    pendingGroup(x.goal);
    by.set(x.goal, (by.get(x.goal) || []).concat([x]));
  }
  for (const [goal, g] of ui.groups) patch(g.waits, by.get(goal) || [], function (list) {
    return list.map(function (x) {
      const to = x.w.kind === "merge" ? [" ", extLink(x.w.to, x.w.to ? x.w.to.split("/").pop() : "?"), " (tracker を引いた時刻: " + x.w.at + ")"]
        : x.w.kind === "未達" ? " (" + x.w.what + " / 書いた時刻: " + x.w.at + ")"
        : x.w.to ? " (" + x.w.to + ")" : null;
      return h("li", {}, h("span", {class: "badge st-warning"}, x.w.kind), " ", x.w.kind === "未達" ? rowId(x.w.to) : null, WAIT_TEXT[x.w.kind] || x.w.kind, to);
    });
  });
}
// DecisionCard: 合意と受け入れの待ち。決める材料を読み、合意する・受け入れる (confirmation を 1 回挟む)・差し戻す (理由の文と一緒に 1 回で) を
// Command Message として送る。goal の状態は書かない (状態を進めるのは goal を進めるセッション)
const DECISION = {
  "合意": {head: "合意待ち", act: "合意する", confirm: "確定すると、goal 契約が固定され、どの欄も書き換えられなくなる。",
    result: function (g, d) { return d.contract.result; }},
  "受け入れ": {head: "受け入れ待ち", act: "受け入れる", confirm: "確定すると、goal が終わる (受け入れ済みからは戻せない)。",
    result: function (g) { return g.result; }},
};
const CONTRACT_FIELDS = [["result", "結果と理由"], ["acceptance", "受け入れ条件"], ["invariants", "不変条件"], ["out_of_scope", "範囲外"]];
function contractField(v) {
  if (typeof v === "string") return md(v);
  if (Array.isArray(v)) {
    return v.length ? h("ul", {}, v.map(function (x) { return h("li", {}, typeof x === "string" ? md(x) : JSON.stringify(x)); }))
      : h("p", {class: "sub"}, "無い。");
  }
  return h("div", {class: "pre"}, JSON.stringify(v));
}
// EvidenceList: 受け入れ条件 1 つを 1 行にし、条件の文と今の判定 (証拠が無ければ UNCHECKED) を出し、今の判定を goal が最後に
// 進行中へ入った遷移の後に確かめていなければ、その遷移も添える。その条件の証拠は、行の下の折りたたみに確かめた時刻の新しい順で出す
// (components.md「goal の進み具合の component」(C33)〜(C35)・(C38)・(C39)・(C56))。
// 折りたたみの既定の開閉は呼び出し側が決める (GoalSection は閉じる・受け入れの DecisionCard は開く。(C40)・(C41))
function makeConditionRow(open) {
  const li = h("li");
  li.headPart = h("div");
  li.countPart = h("span");
  li.evidencePart = h("div");
  li.fold = h("details", {class: "fold", open: open}, h("summary", {}, li.countPart), li.evidencePart);
  li.append(li.headPart, li.fold);
  return li;
}
function fillConditionRow(li, c) {
  patch(li.headPart, [c.condition, c.judgment, c.unchecked_since], function (v) {
    // 条件の文は記録の値で型を検査されないので、文字列でなければ contractField と同じく JSON の文字で出す (画面を止めない)
    return [typeof v[0] === "string" ? md(v[0]) : JSON.stringify(v[0]), h("div", {class: "meta"}, "今の判定: " + (v[1] || UNCHECKED) + (v[2] ? " (" + v[2] + "の後に確かめていない)" : ""))];
  });
  li.fold.hidden = !c.evidence.length;
  li.countPart.textContent = "証拠 (" + c.evidence.length + ")";
  patch(li.evidencePart, c.evidence, function (ev) {
    return h("ul", {class: "plain"}, ev.map(function (e) {
      return h("li", {}, h("div", {class: "meta"}, "確かめた対象: " + e.target + " / 確かめた時刻: " + e.checked_at + " / 判定: " + e.judgment), md(e.fact));
    }));
  });
}
const NO_CONDITIONS = "受け入れ条件は無い。";
function evidenceList(conditions, open) {
  if (!conditions.length) return h("p", {class: "sub"}, NO_CONDITIONS);
  return h("ul", {class: "plain"}, conditions.map(function (c) { const li = makeConditionRow(open); fillConditionRow(li, c); return li; }));
}
function decisionBody(g, d) {
  if (d.kind === "合意") {
    const fields = CONTRACT_FIELDS.map(function (f) { return [h("h4", {}, f[1]), contractField(d.contract[f[0]])]; });
    const operations = {add: "追加", remove: "除外", outside: "契約外で追跡"};
    const plan = d.issue_plan.map(function (item) {
      return h("li", {}, operations[item.op] + " · " + (item.ref || "起票予定"), md(item.reason));
    });
    return [fields, h("h4", {}, "起票・登録予定"), plan.length ? h("ul", {}, plan) : h("p", {class: "sub"}, "無い。")];
  }
  return [h("h4", {}, "結果"), g.result == null ? h("p", {class: "sub"}, "無い。") : md(g.result), h("h4", {}, "受け入れ条件"), evidenceList(g.conditions, true)];
}
function makeDecisionCard(g, d, isNew) {
  const goal = g.id;
  const id = "decision-" + (cardSeq++);
  const spec = DECISION[d.kind];
  const c = {goal: goal, kind: d.kind, basis: null, isNew: isNew, confirming: false, sending: null, failed: null, failedWord: null, command: d.command,
    body: h("div"), status: h("div", {"aria-live": "polite"}),
    newLabel: h("span", {class: "newlabel"}, "新しい"),
    actBtn: h("button", {class: "secondary", type: "button"}, spec.act),
    okBtn: h("button", {class: "primary", type: "button"}), cancelBtn: h("button", {class: "secondary", type: "button"}, "やめる"),
    ta: null, backBtn: null, err: null};
  c.actRow = h("div", {class: "actions"}, c.actBtn);
  c.confirmBox = h("div", {}, h("p", {}, spec.confirm), h("div", {class: "actions"}, c.okBtn, c.cancelBtn));
  let back = null;
  if (d.kind === "受け入れ") {
    c.ta = h("textarea", {id: id, "aria-describedby": id + "-error"});
    c.err = h("p", {class: "fielderror", id: id + "-error"});
    c.backBtn = h("button", {class: "secondary", type: "button"});
    back = [h("label", {for: id}, "差し戻しの理由"), c.ta, c.err, h("div", {class: "actions"}, c.backBtn)];
    c.ta.addEventListener("input", function () { updateDecisionCard(c); });
    c.backBtn.addEventListener("click", function () { sendCommand(c, "差し戻し"); });
  }
  c.update = function () { updateDecisionCard(c); };
  const head = cardHead(c, spec.head, c.newLabel, spec.result(g, d), d.since, null);
  c.bodyEl = h("div", {class: "cardbody"}, c.body, c.status);
  c.footEl = h("div", {class: "cardfoot"}, c.actRow, c.confirmBox, back);
  c.el = h("article", {class: "card"}, head, c.bodyEl, c.footEl);
  c.el.card = c;
  c.el.addEventListener("focusin", function () { if (c.isNew) { c.isNew = false; updateDecisionCard(c); } });
  c.actBtn.addEventListener("click", function () { c.confirming = true; updateDecisionCard(c); c.okBtn.focus(); });
  c.cancelBtn.addEventListener("click", function () { c.confirming = false; updateDecisionCard(c); c.actBtn.focus(); });
  c.okBtn.addEventListener("click", function () { sendCommand(c, c.kind); });
  return c;
}
function decisionState(c) {
  if (c.sending) return "sending";
  if (c.command && !c.command.acknowledged) return "sent";
  if (c.failed) return "write-failed";
  if (c.confirming) return "confirming";
  if (c.ta && c.ta.value) return "editing";
  if (c.command && !c.command.applied) return "not-applied";
  return c.isNew ? "new" : "default";
}
function updateDecisionCard(c) {
  c.el.dataset.state = decisionState(c);
  paintOpen(c);
  c.newLabel.hidden = !c.isNew;
  const waiting = !!(c.command && !c.command.acknowledged);
  const notApplied = !!(c.command && c.command.acknowledged && !c.command.applied);
  // 差し戻しを書けなかった理由は入力欄の下に、合意と受け入れを書けなかった理由は StatusAlert に、1 か所だけ出す
  const backFailed = c.failed !== null && c.failedWord === "差し戻し";
  const off = !ui.connected || c.sending !== null || waiting;
  c.actRow.hidden = c.confirming;
  c.confirmBox.hidden = !c.confirming;
  c.actBtn.disabled = off || Boolean(c.lingering);
  c.okBtn.disabled = off;
  c.okBtn.textContent = c.sending === c.kind ? "書いている…" : "確定する";
  c.okBtn.setAttribute("aria-busy", String(c.sending === c.kind));
  c.cancelBtn.disabled = c.sending !== null;
  if (c.ta) {
    c.backBtn.disabled = off || !c.ta.value.trim();
    c.backBtn.textContent = c.sending === "差し戻し" ? "書いている…" : "差し戻す";
    c.backBtn.setAttribute("aria-busy", String(c.sending === "差し戻し"));
    c.ta.readOnly = c.sending !== null;
    c.ta.setAttribute("aria-invalid", String(backFailed));
    c.err.textContent = backFailed ? "送れなかった: " + c.failed : "";
  }
  patch(c.status, {w: waiting, n: notApplied && !c.failed, f: backFailed ? null : c.failed}, function (v) {
    return [
      v.w ? alertBox("info", null, "送った。goal を進めるセッションに届くのを待っている。") : null,
      v.n ? alertBox("warning", "exclamation-triangle", "送った言葉は当てられなかった (送った後に goal の状態・契約の案・証拠のどれかが書き換わった。理由は起きたことにある)。読み直して、もう一度送れる。") : null,
      v.f ? alertBox("error", "exclamation-triangle", "送れなかった: " + v.f) : null,
    ];
  });
}
// 読み直しで書き換えない途中の card か (confirmation の途中・送っている間・入力した文がある間。入力した文を消さないのは screens.md「自動の読み直し」(K3))
function midDecision(c) { return c.confirming || c.sending !== null || !!(c.ta && c.ta.value.trim()); }
// 決める材料を描き直す。途中の card は描き直さない。送る版は、描いている材料の版にする
// (focus があって描き直さなかった回は、前の版のまま残し、書き換わった後の版で送らない)
function fillDecisionBody(c, g, d) {
  if (c.basis !== null && midDecision(c)) return;
  if (patch(c.body, [d.kind, d.contract, d.issue_plan, g.result, g.conditions], function () { return decisionBody(g, d); })) c.basis = d.basis;
}
function renderDecisions(goals, freshKeys) {
  const want = new Map();
  for (const g of goals) if (g.decision) want.set(waitKey(g.id, {kind: g.decision.kind}), g);
  // 待ちが無くなった card (状態が変わった・goal が読めなくなった) は消す (README の D5)。入力した文か focus があるか、
  // confirmation の途中の card は読み直しで書き換えずに残す (入力した文を消さないのは screens.md「自動の読み直し」(K3))。送れば、送れなかった理由を updateDecisionCard が card に出す
  for (const [k, c] of Array.from(ui.dcards)) {
    if (want.has(k)) continue;
    if (midDecision(c) || focusedIn(c.el)) {
      // 残した card の送った言葉は、待ちと一緒に済んでいる。材料と版は描いたままにする (送れば、書く時点の照らしで理由が出る)
      c.command = null;
      c.lingering = true;  // 待ちが無いので、新しい confirmation は始めさせない
      updateDecisionCard(c);
      continue;
    }
    drop(c);
    ui.dcards.delete(k);
  }
  for (const [k, g] of want) {
    let c = ui.dcards.get(k);
    if (!c) {
      c = makeDecisionCard(g, g.decision, freshKeys.has(k));
      ui.dcards.set(k, c);
      pendingGroup(g.id).decisions.append(c.el);
    }
    c.command = g.decision.command;
    c.lingering = false;
    fillDecisionBody(c, g, g.decision);
    updateDecisionCard(c);
  }
}
async function sendCommand(c, word) {
  if (c.sending !== null || !ui.connected) return;
  c.sending = word;
  c.failed = null;
  c.failedWord = word;
  updateDecisionCard(c);
  try {
    const params = {token: TOKEN, goal: c.goal, command: word, basis: String(c.basis)};
    if (word === "差し戻し") params.text = c.ta.value;
    const r = await fetch("/command", {method: "POST", body: new URLSearchParams(params)});
    if (r.ok) {
      c.command = {command: word, acknowledged: false, applied: false};
      if (word === "差し戻し") c.ta.value = "";  // 送った理由は記録にある。残すのは書けなかったときだけ
    } else {
      let reason = "dashboard が拒んだ (status " + r.status + ")";
      try { reason = (await r.json()).error || reason; } catch (_) { /* 本文が JSON でなければ status を出す */ }
      c.failed = reason;
    }
  } catch (e) {
    c.failed = "dashboard に接続できない";
    setConnected(false);
  }
  c.sending = null;
  c.confirming = false;
  updateDecisionCard(c);
  readRecord();
}

function renderCards(open, reqs, goals, freshKeys) {
  const openKeys = new Map(open.map(function (o) { return [key(o.goal, o.q.qid), o.q]; }));
  const reqKeys = new Map(reqs.map(function (x) { return [reqKey(x.goal, x.r.first), x.r]; }));
  // 答えた問いと応えた依頼が、書いた後に問い直しの行 (返事) を受けたら、card を出し直す ([cards/request] の「対応待ちに戻る」)
  for (const [k, ref] of Array.from(ui.written)) {
    if ((!openKeys.has(k) && !reqKeys.has(k)) || (openKeys.has(k) && reshowsWritten(questionThread(openKeys.get(k)), ref))
        || (reqKeys.has(k) && reshowsWritten(requestThread(reqKeys.get(k)), ref))) ui.written.delete(k);
  }
  for (const [k, c] of Array.from(ui.rcards)) {
    if (reqKeys.has(k)) {
      c.unreadable = false;
      Object.assign(c, requestCardFacts(c, reqKeys.get(k)));
      updateRequestCard(c);
      continue;
    }
    if (c.sending !== null) continue;
    // 対応待ちから外れた行 (応えが付いた・用が済んだ・goal が読めなくなった)。入力か focus があれば、操作を受けない
    // answered-elsewhere の card として残す (components.md (C19))
    // 知らせは入力を持たないので、focus があっても消す
    if (!c.ta.value.trim() && (c.isNotice || !focusedIn(c.el))) { drop(c); ui.rcards.delete(k); continue; }
    c.unreadable = true;
    updateRequestCard(c);
  }
  for (const [k, c] of Array.from(ui.cards)) {
    const g = goals.get(c.goal);
    if (openKeys.has(k)) {
      c.unreadable = false;
      c.elsewhere = null;
      Object.assign(c, cardFacts(openKeys.get(k)));
      updateCard(c);
      continue;
    }
    if (c.sending !== null) continue;
    // 入力の無い問いは、答えが付いても、答えの付かないまま外れても消す。focus がある間は残す
    // (screens.md「自動の読み直し」(C10)・(C29)・(C60))
    if (!c.ta.value.trim() && !focusedIn(c.el)) { drop(c); ui.cards.delete(k); continue; }
    const q = g && g.questions.find(function (x) { return x.qid === c.qid; });
    // 答えの付かないまま外れた問い (goal が終わったなど) は、別の経路の答えとせず操作を受けない card にする
    const answers = q ? answersOf(q) : [];
    // 取り消した問いは、後から答えが付いても操作を受けないままにする (送っても記録が拒む)
    const canceled = Boolean(q && q.canceled);
    c.unreadable = !g || (Boolean(q) && (!answers.length || canceled));
    if (answers.length && !canceled) c.elsewhere = answers;
    else if (q) c.elsewhere = null;
    updateCard(c);
  }
  const prev = new Map();  // goal ごとの、直前に置いた card
  for (const it of cardQueue(open, reqs)) {
    if (ui.written.has(it.k)) continue;
    let c = it.o ? ui.cards.get(it.k) : ui.rcards.get(it.k);
    if (!c) {
      if (it.o) {
        c = makeCard(it.o.goal, it.o.q, freshKeys.has(it.k));
        Object.assign(c, cardFacts(it.o.q));
        updateCard(c);
        ui.cards.set(it.k, c);
      } else {
        c = makeRequestCard(it.x.goal, it.x.r, freshKeys.has(it.k));
        ui.rcards.set(it.k, c);
      }
      const box = pendingGroup(c.goal).cards, p = prev.get(c.goal);
      box.insertBefore(c.el, p ? p.el.nextSibling : box.firstChild);
    }
    prev.set(c.goal, c);
  }
}

// BulkAnswerPanel: 答えの無い判断待ちの全体へ 1 回で答える
const bulkPanel = {sending: null, failed: null, done: null,
  ta: h("textarea", {id: "bulk-answer", "aria-describedby": "bulk-answer-error"}),
  count: h("p", {class: "meta"}), status: h("div", {"aria-live": "polite"}),
  err: h("p", {class: "fielderror", id: "bulk-answer-error"}),
  sendBtn: h("button", {class: "secondary", type: "button"}), recBtn: h("button", {class: "secondary", type: "button"})};
// 画面を開いた時点では畳み、「全部を推奨で答える」と開閉の操作だけを見せる (components.md「判断待ちの component」(C22)・(C45)〜(C47))
bulkPanel.el = h("div", {class: "bulk"}, bulkPanel.recBtn,
  h("details", {class: "fold"}, h("summary", {}, "全体への答えを書く"), bulkPanel.count,
    h("label", {for: "bulk-answer"}, "全体への答え"), bulkPanel.ta, bulkPanel.err, h("div", {class: "actions"}, bulkPanel.sendBtn)),
  h("div", {class: "bulkstatus"}, bulkPanel.status));
bulkPanel.ta.addEventListener("input", function () { updateBulk(); });
bulkPanel.sendBtn.addEventListener("click", function () { sendBulk("text"); });
bulkPanel.recBtn.addEventListener("click", function () { sendBulk("recommendation"); });
// 画面に出ている答えの無い問い (人が読んだ問いにだけ一括で答える)
function shownOpen() { return ui.open.filter(function (o) { return ui.cards.has(key(o.goal, o.q.qid)); }); }
function updateBulk() {
  const p = bulkPanel, shown = shownOpen();
  const rec = shown.filter(function (o) { return hasRecommendation(o.q); });
  p.el.hidden = !ui.open.length;
  if (p.el.hidden) p.done = null;  // BulkAnswerPanel を出さない間は、書けた知らせも出さない (components.md (C5))
  p.count.textContent = "答えの無い判断待ち: " + shown.length + " 件 / そのうち推奨のある問い: " + rec.length + " 件";
  const off = !ui.connected || p.sending !== null;
  p.sendBtn.disabled = off || !p.ta.value.trim() || !shown.length;
  p.sendBtn.textContent = p.sending === "text" ? "書いている…" : "まとめて答える";
  p.sendBtn.setAttribute("aria-busy", String(p.sending === "text"));
  p.recBtn.disabled = off || !rec.length;
  p.recBtn.textContent = p.sending === "recommendation" ? "書いている…" : "全部を推奨で答える";
  p.recBtn.setAttribute("aria-busy", String(p.sending === "recommendation"));
  p.ta.readOnly = p.sending !== null;
  p.ta.setAttribute("aria-invalid", String(p.failed !== null));
  p.err.textContent = p.failed ? "書けなかった: " + p.failed : "";
  patch(p.status, {d: p.done, f: p.failed}, function (v) {
    return [v.d ? alertBox("success", "check-circle", v.d) : null,
      v.f ? alertBox("error", "exclamation-triangle", "書けなかった: " + v.f) : null];
  });
}
// BulkAnswerPanel の操作ごとの振る舞い: 向ける問い・送る欄・書けた問いの card を書けた知らせに替えるか・知らせの文・入力欄を消すか
const BULK_MODES = {
  text: {targets: function () { return shownOpen(); }, fields: function (p) { return {text: p.ta.value}; },
    answersQuestions: false, done: "一括の答えの行を書いた: ", clearsInput: true},
  recommendation: {targets: function () { return shownOpen().filter(function (o) { return hasRecommendation(o.q); }); },
    fields: function () { return {answer: "recommendation"}; }, answersQuestions: true, done: "推奨の文で答えの行を書いた: ", clearsInput: false},
};
async function sendBulk(mode) {
  const p = bulkPanel, m = BULK_MODES[mode];
  if (p.sending !== null || !ui.connected) return;
  const questions = {};
  for (const o of m.targets()) (questions[o.goal] = questions[o.goal] || []).push(o.q.qid);
  const params = Object.assign({token: TOKEN, questions: JSON.stringify(questions)}, m.fields(p));
  p.sending = mode;
  p.failed = null;
  updateBulk();
  try {
    const r = await fetch("/bulk", {method: "POST", body: new URLSearchParams(params)});
    let j = null;
    try { j = await r.json(); } catch (_) { /* 本文が JSON でなければ status を出す */ }
    const written = [], pairs = [];
    for (const [goal, qids] of Object.entries((j && j.written) || {})) {
      for (const qid of qids) {
        written.push(goal + " の " + qid);
        if (!m.answersQuestions) continue;
        const k = key(goal, qid), c = ui.cards.get(k);
        ui.written.set(k, null);
        if (c) pairs.push(writtenPair(c));
      }
    }
    retire(pairs, false);
    // 書けた知らせは、次に行を書けるまで残す (書けなかった送信では前の知らせを消さない)
    if (written.length) p.done = m.done + written.join("、");
    if (r.ok) {
      if (m.clearsInput) p.ta.value = "";
    } else {
      p.failed = j && j.errors ? Object.entries(j.errors).map(function (e) { return e[0] + ": " + e[1]; }).join(" / ")
        : "dashboard が拒んだ (status " + r.status + ")";
    }
  } catch (e) {
    p.failed = "dashboard に接続できない";
    setConnected(false);
  }
  p.sending = null;
  updateBulk();
  readRecord();
}

function renderOverview(goals, counts) {
  const rows = overviewRows(goals, ui.placement, counts);
  document.getElementById("overview-empty").hidden = goals.length > 0;
  // すべての goal の一覧は、進んでいる goal の後に終わった goal を並べる (screens.md「領域」(C9))。GoalMenu の項目に終わった goal の数を出す
  const done = document.getElementById("h-done");
  done.hidden = !rows.done.length;
  done.textContent = "終わった goal (" + rows.done.length + ")";
  document.getElementById("menu-all").textContent = "すべての goal (終わった goal: " + rows.done.length + ")";
  for (const [el, list] of [["overview", rows.active], ["overview-done", rows.done]]) {
    patchKeyed(document.getElementById(el), list, function (id) {
      const title = h("span", {class: "otitle"}), content = h("span", {class: "row"});
      const a = h("a", {href: "#" + domId(id), onclick: function (e) { e.preventDefault(); showGoal(id); }}, title, content);
      const li = h("li", {}, a);
      li.titlePart = title;
      li.rowPart = content;
      li.linkPart = a;
      return li;
    }, function (li, v) {
      li.titlePart.textContent = v.title;
      patch(li.rowPart, [li.dataset.key, v], function (x) {
        return [badge(x[1].state), x[1].n ? h("span", {class: "count some"}, "対応待ち: " + x[1].n) : null,
          x[1].title === x[0] ? null : h("span", {class: "meta"}, x[0])];
      });
    });
  }
}

function makeSection(g) {
  const s = Object.assign(sectionState(g.id, ui.atOpen), {gone: false, refs: [], issueReasons: {}, fetching: false, fetchError: null, lastTry: 0,
    head: h("h3"), result: h("div"), conditionList: h("ul", {class: "plain"}), conditionEmpty: h("p", {class: "sub"}, NO_CONDITIONS),
    scopeBody: h("div"),
    answeredHead: h("h4", {}, "答えた判断待ち"), answered: h("div"),
    eventsTitle: h("h4"), eventList: h("ul", {class: "plain"}),
    eventsEmpty: h("div", {}, h("h4", {}, "起きたこと"), h("p", {class: "sub"}, "まだ無い。")),
    issueTime: h("span", {class: "meta"}), issueAlerts: h("div", {"aria-live": "polite"}), issueList: h("ul", {class: "plain"}),
    issueEmpty: h("p", {class: "sub"}, "goal が引く issue は無い。"),
    refreshBtn: h("button", {class: "secondary", type: "button"})});
  s.refreshBtn.addEventListener("click", function () { fetchIssues(s); });
  s.events = h("details", {class: "fold"}, h("summary", {}, s.eventsTitle), s.eventList);
  // 不変条件と範囲外は 1 つの折りたたみに入れる。details は 1 度だけ作り、読み直しでは中身だけを描き直す (開閉を保つ。components.md (C37))
  s.scope = h("details", {class: "fold"}, h("summary", {}, h("h4", {}, "不変条件と範囲外")), s.scopeBody);
  // 並びは 見出し・結果・受け入れ条件・不変条件と範囲外・goal が引く issue・答えた判断待ち・起きたこと (components.md (C2))
  s.el = h("section", {class: "goal", id: domId(g.id)}, s.head, s.result,
    h("h4", {}, "受け入れ条件"), s.conditionList, s.conditionEmpty, s.scope,
    h("h4", {}, "goal が引く issue"), h("div", {class: "issuehead"}, s.issueTime, s.refreshBtn), s.issueAlerts, s.issueList, s.issueEmpty,
    s.answeredHead, s.answered, s.events, s.eventsEmpty);
  s.session = makeSessionPanel(s);
  // 選んだ goal の節と SessionPanel (幅 1440px 以上で横に、未満で SessionPanel を上に積む。screens.md「領域」(C27)〜(C29))
  s.view = h("div", {class: "goalview", hidden: true}, s.el, s.session.el);
  paintIssues(s);
  return s;
}
function renderSections(goals) {
  const present = new Set(goals.map(function (g) { return g.id; }));
  // 読めなくなった goal の節は消さずに隠す (読めるようになったとき、開閉と最後に引いた状態を戻す)
  for (const s of ui.sections.values()) s.gone = !present.has(s.id);
  for (const g of goals) {
    let s = ui.sections.get(g.id);
    if (!s) {
      s = makeSection(g);
      ui.sections.set(g.id, s);
      document.getElementById("views").append(s.view);
    }
    fillSection(s, g);
    paintSession(s);
  }
  paintSelection();
}
function fillSection(s, g) {
  patch(s.head, [g.id, g.state], function (v) { return [v[0], badge(v[1])]; });
  patch(s.result, g.result, function (r) { return r == null ? null : [h("h4", {}, "結果"), md(r)]; });
  s.conditionEmpty.hidden = g.conditions.length > 0;
  patchKeyed(s.conditionList, g.conditions.map(function (c, n) { return [n + ":" + c.condition, c]; }), function () { return makeConditionRow(false); }, fillConditionRow);
  patch(s.scopeBody, [g.invariants, g.out_of_scope], function (v) {
    return [h("h4", {}, "不変条件"), contractField(v[0]), h("h4", {}, "範囲外"), contractField(v[1])];
  });
  const answered = g.questions.filter(function (q) { return !q.open; });
  s.answeredHead.hidden = !answered.length;
  patchKeyed(s.answered, answered.map(function (q) { return [q.qid, q]; }), function () {
    const d = h("details", {class: "fold"});
    d.markPart = h("span");
    d.bodyPart = h("div");
    d.append(h("summary", {}, d.markPart), d.bodyPart);
    return d;
  }, function (d, q) { fillAnswered(d, q); });
  s.eventsTitle.textContent = "起きたこと (" + g.events.length + ")";
  s.events.hidden = !g.events.length;
  s.eventsEmpty.hidden = g.events.length > 0;
  patch(s.eventList, g.events, function (evs) {
    return evs.slice().reverse().map(function (e) {
      return h("li", {}, h("div", {class: "meta"}, e.at), md(e.text));
    });
  });
  if (JSON.stringify([s.refs, s.issueReasons]) !== JSON.stringify([g.issues, g.issue_reasons])) {
    s.refs = g.issues;
    s.issueReasons = g.issue_reasons;
    paintIssues(s);
  }
}
// 人の答えが答えの当てはめに勝つ (人の答えがあれば、その受け取りで見出しを決める)。運んだ答えの受け取りを先に見せる
function answeredMark(q) {
  const carried = q.answers.filter(function (a) { return a.via !== "session"; });
  if (q.canceled) return h("span", {class: "badge st-muted"}, "取り消し");
  if (carried.some(function (a) { return !a.acknowledged; })) return h("span", {class: "badge st-warning"}, icon("envelope"), "未読");
  if (carried.length) return h("span", {class: "badge st-success"}, icon("check-circle"), "受け取り済み");
  if (q.answers.length) return h("span", {class: "badge st-success"}, icon("chat-bubble-left"), "セッションで受けた");
  return systemReading();
}
function systemReading() { return h("span", {class: "badge st-accent"}, icon("cpu-chip"), "システムの読み"); }
// 問い直しの行 (人の文への返事) の印 (components.md「判断待ちの component」(C39)・(C53)、「対応待ちの component」(C57))
function replyMark() { return h("span", {class: "badge st-accent"}, "返事"); }
// thread (問いか依頼の、最初の行より後の行) を書かれた順に出す。返事は「返事」の印を添えて記録の文として、人の文は素の文字で描く
function threadList(thread) {
  return h("ul", {class: "plain"}, thread.map(function (t) {
    const reply = t.kind === "reply";
    return h("li", {}, h("div", {class: "meta"}, reply ? [replyMark(), " "] : null, t.at + " / " + (VIA[t.from] || t.from)),
      reply ? md(t.text) : plain(t.text));
  }));
}
function answerLine(a, q) {
  if (a.reply) {
    const sent = q.set_aside.find(function (s) { return s.ref === a.source; });
    return h("li", {}, h("div", {class: "meta"}, replyMark(), " " + a.at + " / " + VIA.driver), md(a.text),
      sent ? [h("div", {class: "meta"}, "決まらなかった答え (" + (VIA[sent.via] || sent.via) + " " + sent.at + "):"), plain(sent.text)] : null);
  }
  if (a.via === "reading") {
    const src = q.bulk.find(function (b) { return b.ref === a.source; });
    return h("li", {}, h("div", {class: "meta"}, a.at + " / システムの読み"), md(a.text),
      src ? [h("div", {class: "meta"}, "元の一括の答え (" + (VIA[src.via] || src.via) + " " + src.at + "):"), plain(src.text)] : null);
  }
  const mark = a.via === "session" ? "セッションで受けた" : a.acknowledged ? "受け取り済み" : "未読";
  return h("li", {}, h("div", {class: "meta"}, a.at + " / " + (VIA[a.via] || a.via) + " / " + mark), answerText(a, q.recommendation));
}
function fillAnswered(d, q) {
  const answers = answersOf(q);
  patch(d.markPart, [q.qid, q.answers, q.readings, q.canceled], function (v) {
    return [h("strong", {}, v[0]), " ", answeredMark(q), " ", h("span", {class: "meta"}, q.canceled ? q.canceled.at : answers[answers.length - 1].at)];
  });
  patch(d.bodyPart, [q.question, answers, q.bulk, q.set_aside, q.canceled], function (v) {
    return [md(v[0]),
      q.canceled ? h("div", {}, h("div", {class: "meta"}, q.canceled.at + " / goal を進めるセッション / 取り消した理由"), md(q.canceled.reason)) : null,
      h("ul", {class: "plain"}, v[1].map(function (a) { return answerLine(a, q); }))];
  });
}

// 自動の引き直しの数を絞り、browser が同じ相手へ同時に張れる接続を、答えの書き込みと記録の読み直しに残す。
// 人が押すか開いた引き直しは、すぐに引くので数えない (screens.md「自動の読み直し」(C21))
const trackerSlots = {free: ISSUE_FETCHES, waiters: [],
  acquire: function () {
    if (this.free > 0) { this.free--; return Promise.resolve(); }
    const waiters = this.waiters;
    return new Promise(function (resolve) { waiters.push(resolve); });
  },
  release: function () {
    const next = this.waiters.shift();
    if (next) next(); else this.free++;
  }};
// 人の操作による引き直し: 空きを待たずにすぐ引く
function fetchIssues(s) {
  if (s.fetching || !ui.connected) return;
  pullIssues(s);
}
// 人の操作なしの引き直し: 空きを待つ。待つ間は fetching にしないので、人が押した引き直しは待たずに走る
async function fetchIssuesAuto(s) {
  if (s.fetching || s.queued || !ui.connected) return;
  s.queued = true;
  s.lastTry = Date.now();
  await trackerSlots.acquire();
  s.queued = false;
  try {
    if (!s.fetching && ui.connected) await pullIssues(s);
  } finally {
    trackerSlots.release();
  }
}
async function pullIssues(s) {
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
    // 進んでいる goal は、選んでいなくても引く (merge を待つ待ちを落とさない。screens.md「自動の読み直し」(C22))
    const g = ui.goals.get(s.id);
    if (((s.id === ui.selected && detailShown()) || (g && ACTIVE_STATES.includes(g.state))) && !s.gone && now - s.lastTry >= TRACKER_MS) fetchIssuesAuto(s);
  }
}
function fillIssueRow(li, i, reason) {
  patch(li.refPart, [li.dataset.key, i && i.url], function (v) { return extLink(v[1], v[0]); });
  patch(li.statePart, i, function (x) {
    if (!x) return null;
    if (x.error) return "引けない";
    return [x.state, x.labels.length ? " [" + x.labels.join(", ") + "]" : ""];
  });
  patch(li.titlePart, i && i.title, function (t) { return t; });
  // 合意の後に足した issue だけ、行の下に足した理由を出す (components.md (C36))
  patch(li.reasonPart, reason || null, function (r) { return r && [h("span", {class: "meta"}, "足した理由:"), md(r)]; });
  li.reasonPart.hidden = !reason;
  patch(li.clPart, i && !i.error ? i.closing_cls : undefined, function (cls) {
    if (cls === undefined) return null;
    if (!cls.length) return "CL: なし";
    return ["CL: ", cls.map(function (c, n) {
      return [n ? ", " : "", extLink(c.url, c.url ? c.url.split("/").pop() : "?"), " ", c.state || "引けない"];
    })];
  });
}
function paintIssues(s) {
  s.issueTime.textContent = s.fetchedAt ? "tracker を引いた時刻: " + s.fetchedAt : "まだ tracker を引いていない";
  s.refreshBtn.replaceChildren(icon("arrow-path"), s.fetching ? "引き直している…" : "今すぐ引き直す");
  s.refreshBtn.disabled = s.fetching || !ui.connected;
  s.refreshBtn.setAttribute("aria-busy", String(s.fetching));
  const byRef = new Map((s.issueData || []).map(function (i) { return [i.ref, i]; }));
  // 引けない理由は行に書かず、知らせの折りたたみに並べる (components.md「知らせと状態の component」(C6))
  const failed = (s.issueData || []).filter(function (i) { return i.error; }).length;
  const reasons = issueFailures(s.issueData);
  patch(s.issueAlerts, [s.fetchError, failed, reasons], function (v) {
    return [v[0] ? alertBox("warning", "exclamation-triangle", "issue の状態を引き直せなかった: " + v[0]) : null,
      v[2].length ? alertBox("warning", "exclamation-triangle", [
        v[1] ? "tracker から引けない issue がある (" + v[1] + " 件)。" : "tracker から引けない CL がある。", "続くときは、tracker の認証と network の設定を確かめる。",
        h("details", {class: "fold"}, h("summary", {}, "引けない理由"),
          h("ul", {class: "plain"}, v[2].map(function (r) { return h("li", {class: "pre"}, r[0] + ": " + r[1]); })))]) : null];
  });
  s.issueEmpty.hidden = s.refs.length > 0;
  patchKeyed(s.issueList, s.refs.map(function (ref) { return [ref, byRef.get(ref) || null]; }), function () {
    const li = h("li", {class: "issue"});
    li.refPart = h("span");
    li.statePart = h("span");
    li.titlePart = h("span");
    li.clPart = h("span");
    li.reasonPart = h("div", {class: "reason"});
    li.append(h("span", {class: "ihead"}, li.refPart, " ", li.statePart), li.titlePart, li.clPart, li.reasonPart);
    return li;
  }, function (li, i) { fillIssueRow(li, i, s.issueReasons[li.dataset.key]); });
}

// GoalTabs: 進んでいる goal (画面を開いた時点の群) の tab を 1 行に並べる (components.md「goal の進み具合の component」(C42)〜(C47))
function renderTabs(goals, counts) {
  const active = goals.filter(function (g) { return ui.placement.get(g.id) === "active"; });
  patchKeyed(document.getElementById("goal-tabs"), active.map(function (g) { return [g.id, [g.id, g.state, counts.get(g.id) || 0]]; }), function (id) {
    const b = h("button", {type: "button", role: "tab", onclick: function () { showGoal(id); }});
    b.label = h("span", {class: "hrow"});
    b.append(b.label);
    return b;
  }, function (b, v) {
    patch(b.label, v, function (x) { return [badge(x[1]), x[0], x[2] ? h("span", {class: "count some"}, "対応待ち: " + x[2]) : null]; });
  });
  paintSelection();
}
// GoalMenu: button を押すたびに項目の列を開閉し、項目を選ぶか外を押すと閉じる (同 (C48)〜(C53))
function setMenu(open) {
  document.getElementById("menu-items").hidden = !open;
  document.getElementById("menu-btn").setAttribute("aria-expanded", String(open));
}
document.getElementById("menu-btn").addEventListener("click", function () { setMenu(document.getElementById("menu-items").hidden); });
document.addEventListener("click", function (e) { if (!e.target.closest(".gmenu")) setMenu(false); });
for (const b of document.querySelectorAll("#menu-items button")) {
  b.addEventListener("click", function () { ui.list = b.dataset.list; setMenu(false); paintSelection(); });
}

// SessionPanel: 選んだ goal の session の ActivityLine・発話の列・言葉の入力 (components.md「session の component」)
function makeSessionPanel(s) {
  const p = {data: null, error: null, seq: 0, sending: false, failed: null, toEnd: true,
    activity: h("div", {class: "activity meta"}), alert: h("div", {"aria-live": "polite"}),
    empty: h("p", {class: "sub", hidden: true}, "発話はまだ無い。"),
    list: h("ol", {class: "utterances", "aria-label": "発話の列"}),
    ta: h("textarea", {id: "say-" + domId(s.id)}), err: h("p", {class: "fielderror", role: "alert"}),
    btn: h("button", {class: "primary", type: "button"}, "送る")};
  p.foot = h("div", {class: "sendbox"}, h("label", {for: p.ta.id}, "goal を進める役へ言う"), p.ta, p.err, h("div", {class: "actions"}, p.btn));
  p.el = h("section", {class: "session", "aria-label": "goal を進める session"}, h("h3", {}, "goal を進める session"),
    p.activity, p.alert, p.empty, p.list, p.foot);
  p.ta.addEventListener("input", function () { p.failed = null; paintSessionInput(s); });
  p.btn.addEventListener("click", function () { sendDirectMessage(s); });
  return p;
}
const UTTERANCE_MARK = {"human-unread": ["st-warning", "未読"], "human-acknowledged": ["st-success", "受け取り済み"], "agent-reply": ["st-accent", "返事"]};
function utteranceItem(i) {
  const mark = UTTERANCE_MARK[i.state];
  const who = i.speaker === "human" ? "人 / " + (i.via === "dashboard" ? "dashboard" : "session") : "goal を進める役";
  return h("li", {class: "utt " + i.speaker},
    h("div", {class: "meta"}, mark ? [h("span", {class: "badge " + mark[0]}, mark[1]), " "] : null, who + " / " + i.at),
    i.speaker === "human" ? plain(i.text) : md(i.text));
}
function paintSession(s) {
  const p = s.session, d = p.data, g = ui.goals.get(s.id);
  const act = d && d.session.available ? d.session.activity : null;
  p.activity.hidden = !act;
  p.activity.textContent = act ? "今の活動: " + act.name + (act.description ? " — " + act.description : "") + " (" + act.at + ")" : "";
  patch(p.alert, [d && !d.session.available ? d.session.reason : null, p.error], function (v) {
    return [v[0] ? alertBox("warning", "exclamation-triangle", "session の発話を読めない: " + v[0]) : null,
      v[1] ? alertBox("error", "exclamation-triangle", "session を読み直せなかった: " + v[1]) : null];
  });
  const items = d ? sessionItems(d.session, d.direct_messages) : [];
  p.empty.hidden = !d || !d.session.available || items.length > 0;
  // 人が列の末尾を見ている間に足された発話は出す (同 (C5))。上へ戻して読んでいる間は、読み直しで動かさない
  const atEnd = p.list.scrollHeight - p.list.scrollTop - p.list.clientHeight < 8;
  // transcript の古い発話を切ったときは、列の先頭でそう示す
  const omitted = Boolean(d && d.session.available && d.session.older_omitted);
  patch(p.list, {items: items, omitted: omitted}, function (v) {
    return [v.omitted ? h("li", {class: "sub"}, "これより古い session の発話は出していない。") : null, v.items.map(utteranceItem)];
  });
  if (p.toEnd || atEnd) {
    p.list.scrollTop = p.list.scrollHeight;
    if (d && !s.view.hidden) p.toEnd = false;
  }
  // 終わった goal では言葉の入力を出さない (screens.md「領域」(C30))
  p.foot.hidden = g ? !ACTIVE_STATES.includes(g.state) : false;
  paintSessionInput(s);
}
function paintSessionInput(s) {
  const p = s.session;
  // 空の間・送っている間・接続が切れている間は送らない (components.md (C43)、screens.md「書き込みと接続」(C63)・(C64))
  p.btn.disabled = !p.ta.value.trim() || p.sending || !ui.connected;
  p.btn.setAttribute("aria-busy", String(p.sending));
  p.btn.textContent = p.sending ? "送っている…" : "送る";
  p.ta.readOnly = p.sending;
  p.ta.setAttribute("aria-invalid", String(Boolean(p.failed)));
  p.err.textContent = p.failed || "";
}
// 選んだ goal の session を読み直す。選んだ goal の領域を出さない幅と、GoalMenu の一覧を出している間は読まない (screens.md「自動の読み直し」(C61)・(C62))
async function readSession() {
  const s = ui.sections.get(ui.selected);
  if (!s || s.gone || ui.list !== null || !detailShown()) return;
  const p = s.session, mine = ++p.seq;
  try {
    const d = await getJSON("/session", {goal: s.id}, STATE_TIMEOUT_MS);
    if (mine !== p.seq) return;
    p.data = d;
    p.error = null;
  } catch (e) {
    if (mine !== p.seq) return;
    console.error(e);
    p.error = e.refused ? e.message : "dashboard に接続できなかった";
  }
  paintSession(s);
}
// 「送る」: 入力した文を逐語で本文にした direct message を、confirmation を挟まず 1 回で書く (screens.md「書き込みと接続」(C60)〜(C65))
async function sendDirectMessage(s) {
  const p = s.session, text = p.ta.value;
  if (p.sending || !ui.connected || !text.trim()) return;
  p.sending = true;
  p.failed = null;
  paintSessionInput(s);
  try {
    const r = await fetch("/direct-message", {method: "POST", body: new URLSearchParams({token: TOKEN, goal: s.id, text: text})});
    if (r.ok) {
      p.ta.value = "";
      p.toEnd = true;
    } else {
      let reason = "dashboard が拒んだ (status " + r.status + ")";
      try { reason = (await r.json()).error || reason; } catch (_) { /* 本文が JSON でなければ status を出す */ }
      p.failed = reason;
    }
  } catch (e) {
    p.failed = "dashboard に接続できない";
    setConnected(false);
  }
  p.sending = false;
  paintSessionInput(s);
  readSession();
}

function renderUnreadable(list) {
  document.getElementById("h-unreadable").textContent = "読めない記録 (" + list.length + ")";
  // 読めない記録が無ければ、GoalMenu に項目を出さない (screens.md「領域」(C7))
  document.getElementById("menu-unreadable-item").hidden = !list.length;
  document.getElementById("menu-unreadable").textContent = "読めない記録 (" + list.length + ")";
  patch(document.getElementById("unreadable"), list, function (l) {
    // 理由が path を含むときは、path を重ねて出さない (components.md「goal の進み具合の component」(C29))
    return l.map(function (u) { return h("li", {}, u.reason.includes(u.path) ? null : h("div", {}, u.path), h("div", {class: "meta pre"}, u.reason)); });
  });
}

renderNotify();
document.getElementById("bulk").append(bulkPanel.el);
updateBulk();
loop();
'''

def page(token: str) -> str:
    """画面の HTML。中身は画面の中の script が /state と /issues から組む。"""
    return (PAGE.replace("__STYLE__", STYLE)
            .replace("__TOKEN__", json.dumps(token))
            .replace("__ICONS__", json.dumps(ICONS))
            .replace("__ACTIVE_STATES__", json.dumps(ACTIVE_STATES, ensure_ascii=False))
            .replace("__STATE_BADGES__", json.dumps(STATE_BADGES, ensure_ascii=False))
            .replace("__UNCHECKED__", json.dumps(record.UNCHECKED, ensure_ascii=False))
            .replace("__SCRIPT__", LOGIC + SCRIPT))


def make_handler(root: Path, token: str, transcripts: TranscriptReader):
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
                try:
                    self._send_json(200, snapshot(root))
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
            elif url.path == "/issues":
                try:
                    self._send_json(200, goal_issues(root, q.get("goal", [""])[0]))
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
            elif url.path == "/session":
                try:
                    self._send_json(200, goal_session(root, q.get("goal", [""])[0], transcripts))
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
            else:
                self._forbidden()

        def do_POST(self) -> None:
            path = urlsplit(self.path).path
            if path not in ("/answer", "/bulk", "/request", "/command", "/direct-message") or not self._from_this_machine():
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
            if path == "/bulk":
                try:
                    questions = _bulk_questions(field("questions"))
                except ValueError:
                    self._send(400, "bad request", "text/plain; charset=utf-8")
                    return
                text = None if field("answer") == "recommendation" else field("text") or ""
                result = write_bulk(root, questions, text)
                self._send_json(409 if result["errors"] else 200, result)
                return
            if path == "/command":
                try:
                    write_command(root, field("goal") or "", field("command") or "", field("basis") or "", field("text"))
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
                    return
                self._send_json(200, {"goal": field("goal"), "command": field("command")})
                return
            if path == "/direct-message":
                try:
                    rid = write_direct_message(root, field("goal") or "", field("text") or "")
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
                    return
                self._send_json(200, {"goal": field("goal"), "ref": f"dashboard:{rid}"})
                return
            if path == "/request":
                try:
                    rid = write_request(root, field("goal") or "", field("request") or "", field("action") or "", field("text") or "")
                except record.RecordError as e:
                    self._send_json(409, {"error": str(e)})
                    return
                # ref は書いた応える行の参照。画面は、この行より後に書かれた問い直しの行でだけ card を出し直す
                self._send_json(200, {"goal": field("goal"), "request": field("request"), "ref": f"dashboard:{rid}" if rid is not None else None})
                return
            goal, qid = field("goal") or "", field("question") or ""
            try:
                if field("answer") == "recommendation":
                    rid = write_recommendation(root, goal, qid)
                else:
                    rid = write_answer(root, goal, qid, field("text") or "")
            except record.RecordError as e:
                self._send_json(409, {"error": str(e)})
                return
            self._send_json(200, {"goal": goal, "question": qid, "ref": f"dashboard:{rid}"})

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            # 既定の log 行は要求行をそのまま含み、URL の query の token が残る
            super().log_message("%s", TOKEN_IN_LOG_RE.sub("token=***", format % args))

    return Handler


def make_server(root: Path, projects: Path = PROJECTS) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(root, token, TranscriptReader(projects)))
    return server, f"http://127.0.0.1:{server.server_address[1]}/?token={token}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path)
    p.add_argument("--session-pid", type=int, required=True, help="goal を進めるセッションの process の pid")
    a = p.parse_args(argv)
    if not a.root.is_dir():
        print(f"error: 記録の置き場が無い: {a.root}", file=sys.stderr)
        return 2
    server, url = make_server(a.root)
    print(f"dashboard: {url}", flush=True)
    stop = threading.Event()

    def close_when_session_is_gone() -> None:
        while session_pid.alive(a.session_pid):
            if stop.wait(SESSION_POLL):
                return
        session_pid.announce_gone(a.session_pid)
        server.shutdown()

    threading.Thread(target=close_when_session_is_gone, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
