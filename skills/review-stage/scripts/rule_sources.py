"""原則の観点と最終規約判定に共通の宣言の読み方。"""
import re


NORM_MARK = "最終規約判定"


def norm_note(body):
    return body.partition("\n")[0].strip() == NORM_MARK


def section(text):
    match = re.search(r"^##[ \t]+規約の置き場[ \t]*(?:\n|\Z)(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    return match[1] if match else None


def _table_rows(section: str) -> list[list[str]]:
    rows = [line for line in section.splitlines() if line.lstrip().startswith("|")]
    # 両端の `|` は 1 本ずつだけ外す: `||` の空欄を列の欠けにしない
    cells = [[c.strip().strip("`") for c in row.strip().removeprefix("|").removesuffix("|").split("|")] for row in rows]
    return [row for row in cells if not all(set(c) <= set("-: ") for c in row) or not any(row)]


def declared(text, changed, matcher):
    """節なしは None、読めない宣言は理由のある空の一覧。"""
    body = section(text)
    if body is None:
        return None, []
    rows = _table_rows(body)
    if not rows or rows[0][:2] != ["file", "当たる path"]:
        return [], ["宣言を読めず: 表に file / 当たる path の列が無い"]
    if "`paths` と同じ照合" not in body:
        return [], ["宣言を読めず: 照合規則の文が無いか、既定の文 (`paths` と同じ照合) と違う"]
    if any(len(row) < 2 or not row[0] for row in rows[1:]):
        return [], ["宣言を読めず: 表に列の足りない行がある"]
    declared, notes = [], []
    for file, globs in (row[:2] for row in rows[1:]):
        # `{a,b}` の中のカンマでは切らない
        if changed is not None:
            patterns = [matcher.glob_regex(g) for g in matcher.split_globs(globs)]
            if patterns and not any(p.fullmatch(path) for p in patterns for path in changed):
                continue
        declared.append(file)
    return declared, notes
