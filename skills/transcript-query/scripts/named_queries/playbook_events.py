"""GitHub の repo を指定し、親子の playbook と PR 作成の証拠だけを返す。本文は書き出さない。"""

import re
from collections import Counter
from pathlib import Path

from named_query import ALL_POPULATION, NamedQuery, QueryRun, Stopped
from named_queries._pr_create import create_commands, repl_creates

# 開始時の checkout と呼び出し元で標本を決める。後から worker の指示を引用した session は落とさない。
STARTS = r"""
SELECT session_id, cwd, git_branch, prompt_source, origin_kind,
       $worker_prompt <> '' AND regexp_matches(trim(array_to_string(text_blocks, ' ')), $worker_prompt) AS worker
FROM lake_port_message
WHERE transcript_kind = 'main' AND session_id <> '' AND ts_epoch < $until
QUALIFY row_number() OVER (PARTITION BY session_id ORDER BY ts_epoch, line_seq) = 1
"""

# 呼び出しと結果は別の問いで走査する。1 つの問いにすると、窓の外の呼び出しの結果まで本文を解釈して memory の
# 上限を超える。先に呼び出しを表に置き、その id を結果の側の絞り込みに渡す。
CALLS = r"""
CREATE TEMP TABLE playbook_call AS
SELECT * FROM (
    SELECT *, row_number() OVER (PARTITION BY path, tool_use_id ORDER BY line_seq, block_no) AS nth
    -- window は入力の行をすべて保持する。本文を含む列は、その前に小さい値へ落とす
    FROM (
        SELECT path, session_id, ts_epoch, line_seq, block_no, tool_use_id,
               tool = 'Skill' AND regexp_matches(unit_id, '^(swat-skills:)?playbook-[\w-]+$') AS invoked,
               CASE WHEN tool = 'Read' THEN regexp_extract(target_path, '(?:^|/)(playbook-[\w-]+)/SKILL\.md$', 1)
                    ELSE '' END AS name,
               regexp_matches(attribution_skill, '^(swat-skills:)?playbook-[\w-]+$') AS attributed,
               tool, is_inner,
               -- 作成かどうかは script が読む。ここは保持する量を絞るだけ
               CASE WHEN contains(raw_line, 'create') THEN
                   CASE tool WHEN 'Bash' THEN command WHEN 'REPL' THEN json_extract_string(tool_input, '$.code') END
               END AS given
        FROM lake_port_tool_call
        WHERE session_id IN (SELECT unnest($ids::VARCHAR[])) AND ts_epoch < $until
    )
)
WHERE invoked OR name <> '' OR attributed OR given IS NOT NULL
"""

# 呼び出しの行は別 file への追記で line_seq が動くので、照合の鍵は file・id・file 内の順番にする。
# `$wanted` の絞り込みは list_contains で書く。素の述語なので本文の解釈より下に降りる。`IN (SELECT ...)` は降りない。
# 証拠は 3 本の走査を 1 つの問いに載せず、順に表へ積む。同時に走ると memory が足し合わさって上限を超える。
REPLY_EVIDENCE = r"""
CREATE TEMP TABLE playbook_evidence AS
WITH replies AS (
    SELECT *, row_number() OVER (PARTITION BY path, tool_use_id ORDER BY line_seq, block_no) AS nth
    FROM (
        SELECT path, tool_use_id, ts_epoch, line_seq, block_no, outcome_base,
               regexp_extract_all(full_text, 'https://github\.com/([\w.-]+/[\w.-]+/pull/\d+)', 1) AS targets
        FROM lake_port_tool_result
        WHERE list_contains($wanted::VARCHAR[], tool_use_id)
    )
), completed AS (
    SELECT c.session_id, r.ts_epoch, r.line_seq, r.block_no, c.invoked, c.name, c.attributed, r.targets, c.tool,
           c.path, c.line_seq AS call_seq,
           CASE WHEN contains(c.given, 'create') AND contains(c.given, 'gh') THEN c.given END AS cmd
    FROM playbook_call c JOIN replies r USING (path, tool_use_id, nth)
    WHERE r.outcome_base = 'success' AND r.ts_epoch >= c.ts_epoch AND r.ts_epoch < $until
)
SELECT session_id, ts_epoch, line_seq, block_no, kind,
       CASE WHEN kind = 'read' THEN name ELSE '' END AS name, '' AS ref,
       CASE WHEN kind = 'created' THEN tool END AS tool,
       CASE WHEN kind = 'created' THEN cmd END AS cmd,
       CASE WHEN kind = 'created' THEN targets END AS targets,
       CASE WHEN kind = 'created' THEN path END AS path, call_seq
FROM completed, LATERAL (VALUES
    (CASE WHEN invoked THEN 'invoke' END),
    (CASE WHEN name <> '' THEN 'read' END),
    (CASE WHEN attributed THEN 'step' END),
    (CASE WHEN cmd IS NOT NULL THEN 'created' END)
) AS kinds(kind)
UNION ALL
-- REPL の中から呼んだ作成。結果の成否を問わず、呼んだ記録があれば REPL の呼び出しと対応する
SELECT session_id, ts_epoch, line_seq, block_no, 'inner', '', '', tool, given, NULL, path, line_seq
FROM playbook_call WHERE is_inner AND tool = 'Bash' AND contains(given, 'create') AND contains(given, 'gh')
"""

SLASH_EVIDENCE = r"""
INSERT INTO playbook_evidence
SELECT session_id, ts_epoch, line_seq, 0, 'invoke', '', '', NULL, NULL, NULL, NULL, NULL
FROM lake_slash_invocation WHERE regexp_matches(command_name, '^(swat-skills:)?playbook-[\w-]+$')
"""

SAID_EVIDENCE = r"""
INSERT INTO playbook_evidence
SELECT session_id, ts_epoch, line_seq, 0,
       CASE WHEN regexp_matches(body, '(?:^|[。\n])\s*(?:当てはまる\s*(?:playbook|skill)\s*が(?:無|な)かった(?:ので個別に進めます)?|playbook(?:-[\w-]+)?[ のはを:：*「」]*(?:不採用(?:とし(?:ます|ました)|です)?|採用しません|(?:が合わなかったので)?使いません|通しません|(?:(?:使わず|通さず)に?|(?:なし|無し)で)進め(?:ます|ました|た)))\s*(?:。|\n|$)', 'i')
            THEN 'declined'
            WHEN regexp_matches(body, 'playbook(?:-[\w-]+)?[ の:：*「」]*(?:step|手順)\s*\d+[ をが]*(?:完了(?:しました|した|です)?|実行しました|通しました|終えました)(?:[。 、]|$)', 'i')
            THEN 'reported_step' END, '', record_uuid, NULL, NULL, NULL, NULL, NULL
FROM (SELECT session_id, ts_epoch, line_seq, record_uuid, unnest(text_blocks) AS body
      FROM lake_agent_message WHERE session_id IN (SELECT unnest($ids::VARCHAR[])))
"""

EVENTS = r"""
SELECT session_id AS session, ts_epoch AS at_epoch, kind, name, ref, tool, cmd, targets, path, call_seq
FROM playbook_evidence WHERE kind IS NOT NULL AND session_id IN (SELECT unnest($ids::VARCHAR[]))
    AND ts_epoch >= $since AND ts_epoch < $until
ORDER BY ts_epoch, line_seq, block_no, kind = 'created'
"""


def creation_target(commands, targets, repo):
    """対象の作成なら created、別 repo なら除外、結果と対応づかない場合は保留。"""
    if len(commands) != 1 or commands[0] is None:
        return "unresolved"
    args = commands[0]
    destinations = []
    for i, arg in enumerate(args):
        if arg in ("-R", "--repo"):
            destinations.append(args[i + 1] if i + 1 < len(args) else "")
        elif arg.startswith(("--repo=", "-R=")):
            destinations.append(arg.split("=", 1)[1])
    # gh は作成の後の案内でも同じ URL を書くので、PR ごとに 1 つに寄せてから repo を見る。
    urls = [url.rsplit("/pull/", 1)[0] for url in {target.lower() for target in targets}]
    if destinations:
        dest = destinations[0].lower().removeprefix("github.com/")
        if len(destinations) != 1 or not re.fullmatch(r"[\w.-]+/[\w.-]+", dest):
            return "unresolved"
        urls = [target for target in urls if target == dest]
    if len(urls) != 1:
        return "unresolved"
    return "created" if urls[0] == repo else None


def _owner_repo(run: QueryRun, cwd: str) -> tuple[str | None, str | None]:
    # 集計前に消えた .claude/worktrees/<名前> は、作業ツリーを置いた checkout の origin で照合する。
    path = Path(cwd)
    if not path.exists() and "/.claude/worktrees/" in cwd:
        cwd = cwd.split("/.claude/worktrees/", 1)[0]
    resolved = run.resolve_repo(cwd)
    url = resolved["repo"] or ""
    match = re.search(r"(?:^|[@/])github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url, re.I)
    return (match[1].lower(), None) if match else (None, resolved["cause"] or "other_origin")


def _build(run: QueryRun) -> list[dict]:
    repo = run.params["repo"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or run.params["host"].lower() != "github.com":
        raise Stopped("bad_argument", "GitHub.com のみ対応。repo は所有者名/repo 名で指定してください")
    if run.degradation.get("unread_records"):
        run.meta["unread_kinds"] = run.select("SELECT * FROM lake_unread_kinds ORDER BY records DESC LIMIT 20")
    run.meta["oldest"] = run.select(
        "SELECT min(ts_epoch) AS oldest FROM lake_record WHERE transcript_kind = 'main'"
    )[0]["oldest"]
    ids = []
    unresolved = {}
    branch, path = run.params["worker_branch"], run.params["worker_path"]
    for row in run.select(STARTS):
        if (row["worker"] or (path and path in row["cwd"]) or (branch and row["git_branch"].startswith(branch))
                or {row["prompt_source"], row["origin_kind"]} & {"automation", "dispatcher", "scheduled"}):
            continue
        owner, cause = _owner_repo(run, row["cwd"]) if row["cwd"] else (None, "cwd_missing")
        if cause:
            unresolved[row["session_id"]] = cause
        elif owner == repo.lower():
            ids.append(row["session_id"])
    rows = []
    if ids or unresolved:
        run.select(CALLS, ids=ids + list(unresolved))
        wanted = run.select("SELECT DISTINCT tool_use_id FROM playbook_call WHERE tool_use_id <> ''")
        run.select(REPLY_EVIDENCE, wanted=[row["tool_use_id"] for row in wanted])
        run.select(SLASH_EVIDENCE)
        run.select(SAID_EVIDENCE, ids=ids + list(unresolved))
        rows = run.select(EVENTS, ids=ids + list(unresolved))
    run.meta["sessions_unresolved"] = dict(Counter(unresolved.values()))
    # transcript ごとの、REPL の中から作成を呼んだ最後の位置
    inner = {}
    for row in rows:
        if row["kind"] == "inner" and create_commands(row["cmd"]):
            inner[row["path"]] = max(row["call_seq"], inner.get(row["path"], 0))
    evidence = []
    for row in rows:
        tool, cmd, targets = row.pop("tool"), row.pop("cmd"), row.pop("targets")
        path, call_seq = row.pop("path"), row.pop("call_seq")
        if row["kind"] == "inner":
            continue
        cause = unresolved.get(row["session"])
        if row["kind"] == "created":
            if tool == "REPL":
                # REPL の記録からは作成にしない。中の呼び出しの記録が無いときだけ保留する
                if inner.get(path, 0) > call_seq or not repl_creates(cmd):
                    continue
                kind = "unresolved"
            else:
                commands = create_commands(cmd)
                if not commands:
                    continue
                kind = creation_target(commands, targets, repo.lower())
            if kind is None:
                continue
            if cause or kind == "unresolved":
                row.update(kind="unresolved", name=cause or "creation_target")
        elif cause:
            continue
        evidence.append(row)
    run.meta["unresolved_created"] = len({r["session"] for r in evidence if r["kind"] == "unresolved"})
    return evidence


QUERY = NamedQuery(
    build=_build, population=lambda _: ALL_POPULATION,
    params={"repo": None, "host": "github.com", "worker_prompt": "", "worker_branch": "", "worker_path": ""},
    contract={
        "params": {"repo": "所有者名/repo 名 (必須)", "host": "github.com のみ (既定)",
                   "worker_prompt": "先頭の発話に当てる RE2 正規表現", "worker_branch": "branch の接頭辞",
                   "worker_path": "cwd の部分文字列。worker_ の各条件は空なら使わず、一つでも一致すれば除く"},
        "columns": {
            "session": "親 session。子を含む。unresolved 以外は最初の main の cwd の origin が対象",
            "at_epoch": "証拠の時刻 (Unix 秒)。tool は成功結果が届いた時刻。同じ操作の step は created より先に返す",
            "kind": "invoke は Skill/スラッシュ、read は本文、step は帰属付き操作、reported_step は手順完了の明示、"
                    "declined は不採用の候補、created は対象 PR の作成成功、unresolved は作成元か宛先が未解決",
            "name": "read は playbook の名前、unresolved は理由。他は空",
            "ref": "reported_step と declined の元の発話の識別子。識別子が無ければ空",
        },
        "meta": {"oldest": "窓で絞る前の main の最古の Unix 秒。時刻なしは null",
                 "sessions_unresolved": "開始時の repo を識別できなかった理由別の親の件数",
                 "unresolved_created": "unresolved がある親の件数。未集計の初回作成への影響は行の時刻と session で判定する",
                 "unread_kinds": "未読時だけ、記録の種類と照合箇所別の上位 20 件"},
        "notes": ["開始を含み終了を含まない。無人起動の印がある親を除く。"
                  "absent_counted_paths は起動・Read・帰属・発話・作成と標本の選択を覆う。"
                  "reported_step と declined は推定。明示のない行動は不明のまま扱う。",
                  "非対話 (claude -p) で起動した session の subagent の結果は、成否の印も起動元の欄も無いと成否を決められず、"
                  "行に出ない。この欠けは absent_counted_paths に出ない。"],
    },
)
