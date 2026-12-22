#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""retro の日次集計・承認済みの改善方針・採用した改善の記録と評価を、repo の git common dir の下に持つ。

store は `git rev-parse --git-common-dir` の下の swat-retro/ (worktree をまたいで 1 つ。commit されない)。
入るのは集計と、人が承認した方針と、採用した改善の観測条件・判定だけで、発話の原文・仮説・session id は書かない。
出力は JSON、失敗は stderr に理由を出して exit 1。

subcommand:
  record --date YYYY-MM-DD --input FILE [--none-observed]
                                          解釈の JSON を daily/<date>.json に書く (同じ日は上書き)。空の入力は --none-observed のときだけ受ける
  recurring                               今日を含む 30 日の窓で、独立した作業が 2 件以上の (key, kind)
  policy add --id --target 目的|価値観|根本課題 --direction --effect [--scope]
  policy revise --id --direction --effect --scope    範囲・方向・効果を見直した版で置き換える (見直した日 revised_on を持つ)
  policy retire --id                      取り下げる (取り下げた日 retired_on を持つ)。policy list は有効な方針だけ返す
                                          revise・retire は、その方針の採用の policy_change (人が方針判断に答えた記録) を解く
  adopt --id --policy --failure-key --opportunity-key [--judgment-axis]
                                          採用の日と、30 日の窓の現象別の集計結果 (baseline) を記録する
  adoptions list                          採用した改善の観測条件と判定。判断軸の採用は judgment_axis: true を返す
  evaluate                                採用した改善ごとの判定 (未判定 / 効いた / 再発) を求めて adoptions.json に保存する。
                                          判断軸は next_work_ids に再診断が未完了の作業をすべて返す
  diagnosed --id --work                   判断軸の作業 1 件の再診断を完了し、初回だけ再改善の回数に足す
  mark-policy-change --id                 再診断が原因を方針の側と判断した採用を記録する (next を出さず、weekly が方針判断として出す)
  weekly                                  今日を含む 7 日の集計と、今週に現れた現象の recurring と evaluate と方針判断

invariant:
1. record の入力は [{"key", "kind", "work", "session"}] で、kind は failure / success / opportunity。
   これ以外の key (原文の text 欄など) を持つ入力は、何も書かずに拒否する
2. 同じ作業 (work) の再試行は 1 件に束ね、daily には (key, kind) ごとの作業の集合だけを書く
3. record は --today より後の日付を拒否し、同じ日の file を上書きする (再実行で件数を増やさない)。
   空の入力で日を上書きしない (観測が劣化した日に 0 件で埋めない)
4. どの subcommand も、終わるときに --today を含む RETENTION_DAYS 日の窓の外の daily を消す。窓の定義 (_window_start) は recurring・weekly の基準と共有する
5. 書き込みは一時 file + os.replace で原子的に行い、store 単位の flock で subcommand 全体を排他する
6. adoptions.json は daily と違い消さない。採用の前後は作業 id ではなく、daily の記録が持つ観測した日で分ける:
   評価と recurring が数えるのは、日付が adopted_on より後の daily の記録だけ (採用当日の session が翌日に記録されても数えず、
   採用の前から続く作業でも採用後の日付の記録は数える)。作業 id を消さない記録に写さない。adopt は 30 日の窓の現象別の作業数 (baseline) を保存する
7. evaluate は、日付が adopted_on より後の記録で opportunity-key が出た作業ごとに、同じ作業に failure-key が出たかで判定する
   (機会が 0 なら 未判定、あって失敗が 0 なら 効いた、あれば 再発)。作業の集合と判定は adoptions.json に保存し、daily の消去で下げない
   判断軸の機会は、同じ作業に opportunity-key の success か failure-key の failure がある場合に累積する。両方あれば再発を優先する
   判断軸の累積には assessed_opportunity_work_ids を使う。旧版が機会だけで更新する opportunity_work_ids は判定に使わない。
   saw_opportunity は採用後に機会を観測したかを表す。未判定の機会の作業 ID は累積に残さない
8. next: 再改善 は、新しい再発 1 回につき 1 回だけ返す。返した時点の最新の再発の日付を next_issued_for に記録し、
   それより後の日付の再発が出たときだけ次を返す。判断軸では、diagnosed で作業ごとに再診断を完了するまで返す。
   方針の変更が要ると記録した採用と、取り下げた方針の採用には返さない。
   weekly の評価は日付による通知を進めず、判断軸の再診断も完了しない
9. 再発した採用は同じ id で採用し直せる (再改善)。採用の種類を引き継ぎ、adopted_on と評価の集計を新しくする。
   判断軸の再採用は、未完了の作業と再改善の回数を引き継ぎ、完了済みの作業をリセットする
10. policy revise・policy retire は、その方針に紐づく採用の policy_change を解く (人が方針判断に答えた記録)。
    weekly の policy_decisions は、有効な方針の採用で policy_change が立つものだけを出す
11. recurring は、採用済みの failure-key の現象から、日付が採用の日以前の記録を除いて数える。
    判断軸の opportunity-key の opportunity と、そのキーを判断軸に採用した日より後の success は recurring から除く
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

MIN_INDEPENDENT_WORKS = 2
RETENTION_DAYS = 30
WEEK_DAYS = 7
KINDS = ("failure", "success", "opportunity")
ENTRY_KEYS = {"key", "kind", "work", "session"}
TARGETS = ("目的", "価値観", "根本課題")
UNDECIDED, EFFECTIVE, RECURRED = "未判定", "効いた", "再発"
REIMPROVE = "再改善"

Works = dict[tuple[str, str], set[str]]
Observation = tuple[date, str, str, set[str]]  # (観測した日, key, kind, works)


class StoreError(Exception):
    pass


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise StoreError(f"日付は YYYY-MM-DD で渡す: {value}") from exc


def _store_dir(root: Path) -> Path:
    done = subprocess.run(
        ["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True
    )
    if done.returncode != 0:
        raise StoreError(f"git repo の中で実行する (git rev-parse が失敗): {done.stderr.strip()}")
    return (root / done.stdout.strip()).resolve() / "swat-retro"


@contextmanager
def _locked(store: Path) -> Iterator[None]:
    store.mkdir(parents=True, exist_ok=True)
    with (store / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _read(path: Path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else empty


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _validate_entries(raw) -> list[dict]:
    if not isinstance(raw, list):
        raise StoreError("入力は {key, kind, work, session} の配列にする")
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise StoreError(f"入力 {i} 件目がオブジェクトでない")
        extra = sorted(set(entry) - ENTRY_KEYS)
        if extra:
            raise StoreError(f"入力 {i} 件目に受け付けない欄がある (原文や仮説は store に書かない): {', '.join(extra)}")
        missing = sorted(ENTRY_KEYS - set(entry))
        if missing:
            raise StoreError(f"入力 {i} 件目に欄が足りない: {', '.join(missing)}")
        if entry["kind"] not in KINDS:
            raise StoreError(f"入力 {i} 件目の kind が不正: {entry['kind']} ({' / '.join(KINDS)})")
        if not all(isinstance(entry[k], str) and entry[k] for k in ENTRY_KEYS):
            raise StoreError(f"入力 {i} 件目の欄は空でない文字列にする")
    return raw


def _window_start(until: date, days: int) -> date:
    """until を含めて days 日の窓の初日。recurring・weekly の基準値と、daily の消去が共有する。"""
    return until - timedelta(days=days - 1)


def _observations(store: Path, since: date, until: date) -> list[Observation]:
    """since 以上 until 以下の daily の記録を、観測した日つきで読む。"""
    found: list[Observation] = []
    for path in sorted((store / "daily").glob("*.json")):
        day = date.fromisoformat(path.stem)
        if since <= day <= until:
            for entry in _read(path, {"entries": []})["entries"]:
                found.append((day, entry["key"], entry["kind"], set(entry["works"])))
    return found


def _bundled(observations: list[Observation]) -> Works:
    """記録を (key, kind) ごとの作業の集合に束ねる。"""
    works: Works = {}
    for _, key, kind, ws in observations:
        works.setdefault((key, kind), set()).update(ws)
    return works


def _window(store: Path, today: date) -> list[Observation]:
    return _observations(store, _window_start(today, RETENTION_DAYS), today)


def _prune(store: Path, today: date) -> None:
    cutoff = _window_start(today, RETENTION_DAYS)
    expired = [
        path for path in (store / "daily").glob("*.json")
        if date.fromisoformat(path.stem) < cutoff
    ]
    if expired:
        # 旧版で記録した機会も、日次を消す前に採用に引き継ぐ。
        _remember_expiring_opportunities(store, today)
        for path in expired:
            path.unlink()


def _counts(works: Works) -> list[dict]:
    return [{"key": k, "kind": kind, "works": len(ws)} for (k, kind), ws in sorted(works.items())]


def _adoptions(store: Path) -> list[dict]:
    return _read(store / "adoptions.json", {"adoptions": []})["adoptions"]


def _recurring_observations(adoptions: list[dict], observations: list[Observation]) -> list[Observation]:
    """深掘りの対象になる観測を選ぶ。"""
    adopted_on: dict[str, str] = {}
    axis_since: dict[str, str] = {}
    for adoption in adoptions:
        key = adoption["failure_key"]
        adopted_on[key] = max(adopted_on.get(key, ""), adoption["adopted_on"])
        if adoption.get("judgment_axis"):
            key = adoption["opportunity_key"]
            since = adoption.get("axis_key_since", adoption["adopted_on"])
            axis_since[key] = min(axis_since.get(key, since), since)
    return [
        (day, key, kind, works)
        for day, key, kind, works in observations
        if not (key in axis_since and kind == "opportunity")
        and not (kind == "success" and key in axis_since and day.isoformat() > axis_since[key])
        and not (kind == "failure" and day.isoformat() <= adopted_on.get(key, ""))
    ]


def _recurring(works: Works) -> list[dict]:
    return [c for c in _counts(works) if c["works"] >= MIN_INDEPENDENT_WORKS]


def cmd_record(store: Path, args: argparse.Namespace) -> dict:
    day = _parse_date(args.date)
    if day > args.today:
        raise StoreError(f"--date {args.date} が今日 ({args.today.isoformat()}) より後")
    entries = _validate_entries(json.loads(Path(args.input).read_text(encoding="utf-8")))
    if args.none_observed and entries:
        raise StoreError("--none-observed は入力が空のときだけ使う")
    if not entries and not args.none_observed:
        raise StoreError("入力が空: 観測が劣化していないと確かめた上で 0 件にするなら --none-observed を付ける")
    grouped: dict[tuple[str, str], set[str]] = {}
    for e in entries:
        grouped.setdefault((e["key"], e["kind"]), set()).add(e["work"])
    recorded = [{"key": k, "kind": kind, "works": sorted(ws)} for (k, kind), ws in sorted(grouped.items())]
    _write(store / "daily" / f"{day.isoformat()}.json", {"date": day.isoformat(), "entries": recorded})
    _remember_opportunities(store, [(day, key, kind, works) for (key, kind), works in grouped.items()])
    return {
        "date": day.isoformat(),
        "recorded": [{"key": e["key"], "kind": e["kind"], "works": len(e["works"])} for e in recorded],
    }


def cmd_recurring(store: Path, args: argparse.Namespace) -> dict:
    observations = _recurring_observations(_adoptions(store), _window(store, args.today))
    return {"recurring": _recurring(_bundled(observations))}


def _remember_opportunities(store: Path, observations: list[Observation]) -> None:
    """日次の保存期限とは別に、採用後に機会があったことを記録する。"""
    latest_by_key: dict[str, str] = {}
    for day, key, kind, _ in observations:
        if kind == "opportunity":
            latest_by_key[key] = max(latest_by_key.get(key, ""), day.isoformat())
    if not latest_by_key:
        return
    adoptions = _adoptions(store)
    newly_observed = [
        a for a in adoptions
        if not a.get("saw_opportunity")
        and latest_by_key.get(a["opportunity_key"], "") > a["adopted_on"]
    ]
    for adoption in newly_observed:
        adoption["saw_opportunity"] = True
    if newly_observed:
        _write(store / "adoptions.json", {"adoptions": adoptions})


def _remember_expiring_opportunities(store: Path, today: date) -> None:
    cutoff = _window_start(today, RETENTION_DAYS)
    _remember_opportunities(store, _observations(store, date.min, cutoff - timedelta(days=1)))


def _policy_by_id(policies: list[dict], policy_id: str) -> dict:
    found = next((p for p in policies if p["id"] == policy_id and "retired_on" not in p), None)
    if found is None:
        raise StoreError(f"有効な方針 {policy_id} が無い")
    return found


def cmd_policy(store: Path, args: argparse.Namespace) -> dict:
    path = store / "policies.json"
    policies = _read(path, {"policies": []})["policies"]
    today = args.today.isoformat()
    if args.action == "list":
        return {"policies": [p for p in policies if "retired_on" not in p]}
    if args.action == "add":
        if any(p["id"] == args.id for p in policies):
            raise StoreError(f"方針 {args.id} は既にある")
        policy = {
            "id": args.id, "target": args.target, "direction": args.direction,
            "effect": args.effect, "scope": args.scope, "approved_on": today,
        }
        _write(path, {"policies": [*policies, policy]})
        return {"policy": policy}
    policy = _policy_by_id(policies, args.id)
    if args.action == "revise":
        policy.update(direction=args.direction, effect=args.effect, scope=args.scope, revised_on=today)
    else:
        policy["retired_on"] = today
    _write(path, {"policies": policies})
    _clear_policy_change(store, args.id)
    return {"policy": policy}


def _clear_policy_change(store: Path, policy_id: str) -> None:
    """人が方針判断に答えた (見直した・取り下げた) ので、その方針の採用の policy_change を解く。"""
    adoptions = _adoptions(store)
    answered = [a for a in adoptions if a["policy"] == policy_id and a["policy_change"]]
    for adoption in answered:
        adoption["policy_change"] = False
    if answered:
        _write(store / "adoptions.json", {"adoptions": adoptions})


def _refreshed(adoption: dict, observations: list[Observation]) -> dict:
    """採用日の翌日以降の記録で評価し、判定できた機会を保存済みの集合に足す。"""
    after = [o for o in observations if o[0].isoformat() > adoption["adopted_on"]]
    opportunity_key = adoption["opportunity_key"]
    works_by_kind = _bundled(after)
    judgment_axis = adoption.get("judgment_axis")
    saved_key = "assessed_opportunity_work_ids" if judgment_axis else "opportunity_work_ids"
    saved_opportunities = set(adoption.get(saved_key, []))
    opportunities = saved_opportunities | works_by_kind.get((opportunity_key, "opportunity"), set())
    recurred = set(adoption["recurred_work_ids"])
    saw_opportunity = bool(
        adoption.get("saw_opportunity") or opportunities or recurred or adoption["opportunity_work_ids"]
    )
    last_recurred_on = adoption["last_recurred_on"]
    first_failure_by_work: dict[str, str] = {}
    for day, key, kind, works in after:
        hit = works & opportunities
        if (key, kind) == (adoption["failure_key"], "failure") and hit:
            recurred |= hit
            last_recurred_on = max(last_recurred_on or "", day.isoformat())
            for work in hit:
                first_failure_by_work.setdefault(work, day.isoformat())
    if judgment_axis:
        supported = works_by_kind.get((opportunity_key, "success"), set())
        opportunities = saved_opportunities | (opportunities & supported) | recurred
        adoption = {**adoption, **_axis_diagnosis_state(adoption, first_failure_by_work), "opportunity_work_ids": []}
    if recurred:
        verdict = RECURRED
    elif opportunities:
        verdict = EFFECTIVE
    else:
        verdict = UNDECIDED
    return {
        **adoption,
        saved_key: sorted(opportunities),
        "recurred_work_ids": sorted(recurred),
        "last_recurred_on": last_recurred_on,
        "verdict": verdict,
        "opportunity_works": len(opportunities),
        "saw_opportunity": saw_opportunity,
        "failure_works": len(recurred),
    }


def _active_policy_ids(store: Path) -> set[str]:
    return {p["id"] for p in _read(store / "policies.json", {"policies": []})["policies"] if "retired_on" not in p}


def _axis_diagnosis_state(adoption: dict, first_failure_by_work: dict[str, str]) -> dict:
    """日付で通知する旧版が通知した再発を引き継ぐ。"""
    diagnosed = set(adoption.get("diagnosed_work_ids", []))
    count = adoption["reimprovements"]
    issued_for = adoption["next_issued_for"]
    if issued_for and issued_for != adoption.get("next_synced_for"):
        # 観測が消えていても、最新の再発が発行日以前なら全件が通知の範囲に入る。
        # 週次で発行後の再発が加わった場合は、日付を特定できない作業も再診断に残す。
        inherited = {
            work for work in adoption["recurred_work_ids"]
            if first_failure_by_work.get(work, adoption["last_recurred_on"]) <= issued_for
        }
        if inherited - diagnosed:
            count += 1  # 旧版は日付につき再改善を 1 件返す。
        diagnosed.update(inherited)
    return {
        "diagnosed_work_ids": sorted(diagnosed),
        "reimprovements": count,
        "next_synced_for": issued_for,
    }


def _pending_diagnoses(adoption: dict) -> set[str]:
    recurred = set(adoption["recurred_work_ids"]) | set(adoption.get("pending_diagnosis_work_ids", []))
    return recurred - set(adoption["diagnosed_work_ids"])


def _evaluation(adoption: dict) -> dict:
    return {
        "id": adoption["id"],
        "policy": adoption["policy"],
        "verdict": adoption["verdict"],
        "failure_works": adoption["failure_works"],
        "opportunity_works": adoption["opportunity_works"],
        "saw_opportunity": adoption["saw_opportunity"],
        "reimprovements": adoption["reimprovements"],
        "policy_change": adoption["policy_change"],
        "next": None,
    }


def cmd_adopt(store: Path, args: argparse.Namespace) -> dict:
    policies = _read(store / "policies.json", {"policies": []})["policies"]
    _policy_by_id(policies, args.policy)
    path = store / "adoptions.json"
    adoptions = _adoptions(store)
    window = _window(store, args.today)
    works = _bundled(window)
    previous = next((a for a in adoptions if a["id"] == args.id), None)
    adoption = {
        "id": args.id,
        "policy": args.policy,
        "failure_key": args.failure_key,
        "opportunity_key": args.opportunity_key,
        "adopted_on": args.today.isoformat(),
        "baseline": {
            "failure_works": len(works.get((args.failure_key, "failure"), set())),
            "opportunity_works": len(works.get((args.opportunity_key, "opportunity"), set())),
        },
        "opportunity_work_ids": [],
        "recurred_work_ids": [],
        "last_recurred_on": None,
        "next_issued_for": None,
        "verdict": UNDECIDED,
        "opportunity_works": 0,
        "saw_opportunity": False,
        "failure_works": 0,
        "reimprovements": 0,
        "policy_change": False,
    }
    is_axis = previous.get("judgment_axis") if previous is not None else args.judgment_axis
    if is_axis:
        adoption["judgment_axis"] = True
        adoption["assessed_opportunity_work_ids"] = []
    if previous is None:
        adoptions.append(adoption)
    else:
        current = _refreshed(previous, window)
        if current["verdict"] != RECURRED:
            raise StoreError(f"採用 {args.id} の判定は {current['verdict']}。採用し直せるのは再発したものだけ")
        adoption["reimprovements"] = current["reimprovements"]
        if is_axis:
            adoption["pending_diagnosis_work_ids"] = sorted(_pending_diagnoses(current))
            if current["opportunity_key"] == args.opportunity_key:
                adoption["axis_key_since"] = current.get("axis_key_since", current["adopted_on"])
        else:
            adoption["reimprovements"] += 1
        adoptions[adoptions.index(previous)] = adoption
    _write(path, {"adoptions": adoptions})
    return {"adoption": adoption}


def cmd_adoptions(store: Path, args: argparse.Namespace) -> dict:
    keys = ("id", "policy", "failure_key", "opportunity_key", "verdict", "adopted_on")
    listed = []
    for adoption in _adoptions(store):
        item = {key: adoption[key] for key in keys}
        if adoption.get("judgment_axis"):
            item["judgment_axis"] = True
        listed.append(item)
    return {"adoptions": listed}


def _evaluate(store: Path, args: argparse.Namespace, issue_next: bool) -> dict:
    _remember_expiring_opportunities(store, args.today)
    window = _window(store, args.today)
    active = _active_policy_ids(store)
    adoptions = [_refreshed(a, window) for a in _adoptions(store)]
    evaluations = []
    for adoption in adoptions:
        evaluation = _evaluation(adoption)
        if not adoption["policy_change"] and adoption["policy"] in active:
            if adoption.get("judgment_axis"):
                pending = _pending_diagnoses(adoption)
                if pending:
                    evaluation.update(next=REIMPROVE, next_work_ids=sorted(pending))
            elif adoption["verdict"] == RECURRED and (
                adoption["next_issued_for"] is None or adoption["last_recurred_on"] > adoption["next_issued_for"]
            ):
                evaluation["next"] = REIMPROVE
                if issue_next:
                    adoption["next_issued_for"] = adoption["last_recurred_on"]
        evaluations.append(evaluation)
    if adoptions:
        _write(store / "adoptions.json", {"adoptions": adoptions})
    return {"today": args.today.isoformat(), "evaluations": evaluations}


def cmd_evaluate(store: Path, args: argparse.Namespace) -> dict:
    return _evaluate(store, args, issue_next=True)


def cmd_diagnosed(store: Path, args: argparse.Namespace) -> dict:
    adoptions = _adoptions(store)
    target = next((a for a in adoptions if a["id"] == args.id and a.get("judgment_axis")), None)
    if target is None:
        raise StoreError(f"判断軸の採用 {args.id} が無い")
    updated = _refreshed(target, _window(store, args.today))
    diagnosed = set(updated["diagnosed_work_ids"])
    if args.work not in diagnosed:
        if args.work not in _pending_diagnoses(updated):
            raise StoreError(f"採用 {args.id} に作業 {args.work} の再発が無い")
        diagnosed.add(args.work)
        updated["diagnosed_work_ids"] = sorted(diagnosed)
        updated["pending_diagnosis_work_ids"] = sorted(set(updated.get("pending_diagnosis_work_ids", [])) - diagnosed)
        updated["reimprovements"] += 1
        # 旧版の日付は、現在の採用の再発がすべて済んだところまで進める。
        if set(updated["recurred_work_ids"]) <= diagnosed and updated["last_recurred_on"]:
            updated["next_issued_for"] = updated["next_synced_for"] = updated["last_recurred_on"]
        adoptions[adoptions.index(target)] = updated
        _write(store / "adoptions.json", {"adoptions": adoptions})
    return {"id": args.id, "work": args.work, "reimprovements": updated["reimprovements"]}


def cmd_mark_policy_change(store: Path, args: argparse.Namespace) -> dict:
    adoptions = _adoptions(store)
    target = next((a for a in adoptions if a["id"] == args.id), None)
    if target is None:
        raise StoreError(f"採用 {args.id} が無い")
    target["policy_change"] = True
    _write(store / "adoptions.json", {"adoptions": adoptions})
    return {"id": args.id, "policy_change": True}


def cmd_weekly(store: Path, args: argparse.Namespace) -> dict:
    since = _window_start(args.today, WEEK_DAYS)
    week = _observations(store, since, args.today)
    adoptions = _adoptions(store)
    week_phenomena = _bundled(_recurring_observations(adoptions, week))
    evaluations = _evaluate(store, args, issue_next=False)["evaluations"]
    active = _active_policy_ids(store)
    return {
        "since": since.isoformat(),
        "until": args.today.isoformat(),
        "counts": _counts(_bundled(week)),
        # 今週に現れた現象の反復は 30 日の窓で判定する (初回が先週以前でも週次から消さない)
        "recurring": _recurring(
            {
                k: ws
                for k, ws in _bundled(_recurring_observations(adoptions, _window(store, args.today))).items()
                if k in week_phenomena
            }
        ),
        "evaluations": evaluations,
        "policy_decisions": [
            {"id": e["id"], "policy": e["policy"], "verdict": e["verdict"]}
            for e in evaluations
            if e["policy_change"] and e["policy"] in active
        ],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="git repo の中の dir (既定: cwd)")
    p.add_argument("--today", default=date.today().isoformat(), help="今日の日付 (既定: 実行日)")
    sub = p.add_subparsers(dest="command", required=True)

    record = sub.add_parser("record")
    record.add_argument("--date", required=True)
    record.add_argument("--input", required=True)
    record.add_argument("--none-observed", action="store_true")
    record.set_defaults(run=cmd_record)

    sub.add_parser("recurring").set_defaults(run=cmd_recurring)

    policy = sub.add_parser("policy")
    policy_sub = policy.add_subparsers(dest="action", required=True)
    add = policy_sub.add_parser("add")
    add.add_argument("--id", required=True)
    add.add_argument("--target", required=True, choices=TARGETS)
    add.add_argument("--direction", required=True)
    add.add_argument("--effect", required=True)
    add.add_argument("--scope", default="")
    revise = policy_sub.add_parser("revise")
    revise.add_argument("--id", required=True)
    revise.add_argument("--direction", required=True)
    revise.add_argument("--effect", required=True)
    revise.add_argument("--scope", required=True)
    policy_sub.add_parser("retire").add_argument("--id", required=True)
    policy_sub.add_parser("list")
    policy.set_defaults(run=cmd_policy)

    adopt = sub.add_parser("adopt")
    adopt.add_argument("--id", required=True)
    adopt.add_argument("--policy", required=True)
    adopt.add_argument("--failure-key", required=True)
    adopt.add_argument("--opportunity-key", required=True)
    adopt.add_argument("--judgment-axis", action="store_true")
    adopt.set_defaults(run=cmd_adopt)

    adoptions = sub.add_parser("adoptions")
    adoptions.add_subparsers(dest="action", required=True).add_parser("list")
    adoptions.set_defaults(run=cmd_adoptions)

    sub.add_parser("evaluate").set_defaults(run=cmd_evaluate)

    diagnosed = sub.add_parser("diagnosed")
    diagnosed.add_argument("--id", required=True)
    diagnosed.add_argument("--work", required=True)
    diagnosed.set_defaults(run=cmd_diagnosed)

    mark = sub.add_parser("mark-policy-change")
    mark.add_argument("--id", required=True)
    mark.set_defaults(run=cmd_mark_policy_change)

    sub.add_parser("weekly").set_defaults(run=cmd_weekly)

    args = p.parse_args(argv)
    try:
        args.today = _parse_date(args.today)
    except StoreError as exc:
        p.error(str(exc))
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        store = _store_dir(args.root)
        with _locked(store):
            result = args.run(store, args)
            _prune(store, args.today)
    except (StoreError, OSError, json.JSONDecodeError) as exc:
        print(f"retro-store: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
