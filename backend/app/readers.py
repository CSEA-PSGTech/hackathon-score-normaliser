"""Input readers: map sheet/collection columns to criteria and build scoring rows."""
import io
import os
import re
import math
import difflib
import pandas as pd

JUDGE_ALIASES = ["judge", "judgeid", "judge_id", "judgename", "judge_name", "evaluator"]
TEAM_ID_ALIASES = ["team_id", "teamid", "team", "teamno", "team_no", "id"]
TEAM_NAME_ALIASES = ["team_name", "teamname", "name", "project", "project_name"]
FUZZY_THRESHOLD = 0.85


def _norm(s):
    return re.sub(r"\s+", "", str(s).strip().lower()).replace("-", "_")


def _clean_header(h):
    return re.sub(r"\(.*?\)", "", str(h))


def header_map(columns, criteria):
    """Map source columns -> canonical fields. Exact, then alias, then fuzzy (typo-tolerant)."""
    canon, taken = {}, set()
    entries = [(c, _norm(c), _norm(_clean_header(c))) for c in columns]

    def claim(col, target):
        canon[col] = target
        taken.add(col)

    def pick(names, target):
        for col, n, nc in entries:
            if col not in taken and (n in names or nc in names):
                claim(col, target)
                return

    pick(set(JUDGE_ALIASES), "judge")
    pick(set(TEAM_ID_ALIASES), "team_id")
    pick(set(TEAM_NAME_ALIASES), "team_name")

    for c in criteria:
        labels = [c["id"], c.get("name", c["id"]), *c.get("aliases", [])]
        names = {_norm(x) for x in labels} | {_norm(_clean_header(x)) for x in labels}
        matched = False
        for col, n, nc in entries:
            if col not in taken and (n in names or nc in names):
                claim(col, c["id"])
                matched = True
                break
        if matched:
            continue
        target = _norm(_clean_header(c.get("name", c["id"])))
        best, best_r = None, 0.0
        for col, n, nc in entries:
            if col in taken or not nc:
                continue
            r = difflib.SequenceMatcher(None, target, nc).ratio()
            if r > best_r:
                best, best_r = col, r
        if best is not None and best_r >= FUZZY_THRESHOLD:
            claim(best, c["id"])
    return canon


def records_to_rows(records, columns, criteria, judge_fallback, notes):
    hmap = header_map(columns, criteria)
    has_team = "team_id" in hmap.values()
    has_name = "team_name" in hmap.values()
    if not has_team and not has_name:
        raise ValueError(f"No team identifier found (looked for {TEAM_ID_ALIASES} or a team-name column). "
                         f"Available fields: {list(columns)}")
    if "judge" not in hmap.values() and judge_fallback:
        notes.append(f"no judge field -> using '{judge_fallback}'")
    missing = [c["id"] for c in criteria if c["id"] not in hmap.values()]
    if missing:
        notes.append(f"missing metric field(s) {missing} -> treated as 0")
    ignorable = {"total", "totalscore", "sum", "rank", "sno", "slno", "serialno"}
    ignored = [c for c in columns if c not in hmap and _norm(_clean_header(c)) not in ignorable]
    if ignored:
        notes.append(f"columns not used (not in criteria): {ignored}")

    rows = []
    for rec in records:
        o = {}
        for src, val in rec.items():
            if src in hmap:
                o[hmap[src]] = val
        o["judge"] = str(o.get("judge") or judge_fallback or "judge")
        tid = o.get("team_id")
        raw_id = tid if tid not in (None, "") else o.get("team_name")
        # drop blank / NaN rows (a NaN team name must not become a phantom "nan" team)
        if (raw_id is None or (isinstance(raw_id, float) and math.isnan(raw_id))
                or str(raw_id).strip().lower() in ("", "nan", "none")):
            continue
        o["team_id"] = re.sub(r"\s+", " ", str(raw_id).strip())
        o["team_name"] = re.sub(r"\s+", " ", str(o.get("team_name") or raw_id).strip())
        for c in criteria:
            try:
                val = float(o.get(c["id"]))
                # a cell like "NaN"/"inf"/"N/A"-> non-finite float; treat as 0
                o[c["id"]] = val if math.isfinite(val) else 0.0
            except (TypeError, ValueError):
                o[c["id"]] = 0.0
        rows.append(o)
    return rows


def dedup(rows, notes):
    seen = {}
    for o in rows:
        seen[(o["judge"], o["team_id"])] = o
    if len(seen) != len(rows):
        notes.append(f"de-duplicated {len(rows) - len(seen)} repeat (judge, team) row(s)")
    return list(seen.values())


def _extract_scoresheet(text):
    if "## Sheet name:" not in text:
        return text
    parts = re.split(r"##\s*Sheet name:\s*", text)
    first = None
    for p in parts[1:]:
        nl = p.find("\n")
        name, body = p[:nl].strip().lower(), p[nl + 1:]
        if "score" in name:
            return body
        first = first if first is not None else body
    return first if first is not None else text


def read_upload(files, criteria, notes):
    rows = []
    for f in files:
        if not f.filename:
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        data = f.read()
        if ext in ("xlsx", "xls"):
            xl = pd.ExcelFile(io.BytesIO(data))
            sheet = next((s for s in xl.sheet_names if "score" in s.lower()), xl.sheet_names[0])
            if len(xl.sheet_names) > 1:
                notes.append(f"{f.filename}: using sheet '{sheet}'")
            df = xl.parse(sheet)
        else:
            text = _extract_scoresheet(data.decode("utf-8", "replace"))
            df = pd.read_csv(io.StringIO(text), sep="\t" if ext == "tsv" else ",")
        df = df.where(pd.notnull(df), None)
        stem = re.sub(r"\.[^.]+$", "", os.path.basename(f.filename))
        file_notes = []
        rows += records_to_rows(df.to_dict("records"), list(df.columns), criteria, stem, file_notes)
        notes += [f"{f.filename}: {n}" for n in file_notes]
    return rows


def read_mongo(uri, dbname, coll, criteria, notes):
    """Read judge scores from a user-supplied Mongo collection (input source)."""
    from pymongo import MongoClient
    client = MongoClient(uri, serverSelectionTimeoutMS=6000)
    client.admin.command("ping")
    docs = list(client[dbname][coll].find({}, {"_id": 0}))
    if not docs:
        raise ValueError(f"Collection '{coll}' in db '{dbname}' returned no documents.")
    columns = sorted({k for d in docs for k in d.keys()})
    notes.append(f"read {len(docs)} documents from {dbname}.{coll}")
    return records_to_rows(docs, columns, criteria, None, notes)