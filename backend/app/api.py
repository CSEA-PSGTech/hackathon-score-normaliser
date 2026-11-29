"""JSON API (blueprint /api) — login, normalize, saved results, export, health."""
import re
import json
import math
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, send_file
from . import scoring, store
from .auth import verify_credentials, make_token, token_required
from .readers import read_upload, read_mongo, dedup
from .excel import build_xlsx, xlsx_name

api = Blueprint("api", __name__, url_prefix="/api")

DEFAULT_CRITERIA = [
    {"id": "innovation",   "name": "Innovation",                   "type": "adder", "weight": 1, "min_score": 0, "max_score": 20},
    {"id": "originality",  "name": "Originality",                  "type": "adder", "weight": 1, "min_score": 0, "max_score": 10},
    {"id": "technical",    "name": "Technical Implementation",     "type": "adder", "weight": 1, "min_score": 0, "max_score": 20},
    {"id": "demo",         "name": "Demo video",                   "type": "adder", "weight": 1, "min_score": 0, "max_score": 20},
    {"id": "relevance",    "name": "Problem Relevance and Impact", "type": "adder", "weight": 1, "min_score": 0, "max_score": 20,
     "aliases": ["Problem Revelance and Impact", "Relevance and Impact", "Impact and Relevance"]},
    {"id": "presentation", "name": "Presentation",                 "type": "adder", "weight": 1, "min_score": 0, "max_score": 10},
]


def _slug(name, used):
    cid = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_") or "c"
    base, n = cid, 2
    while cid in used:
        cid, n = f"{base}_{n}", n + 1
    used.add(cid)
    return cid


def _num(v, default):
    """Parse a finite float; fall back to default for empty/invalid/NaN/inf."""
    try:
        x = float(v)
        return x if math.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def _sanitize(obj):
    """Replace any non-finite float (NaN/inf) with 0.0 so the JSON is valid."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return 0.0
    return obj


def normalize_criteria(raw):
    """Accept the criteria array sent by the frontend; assign ids."""
    used, out = set(), []
    for c in raw or []:
        name = (c.get("name") or "").strip()
        if not name:
            continue
        t = c.get("type", "adder") or "adder"
        item = {"id": _slug(name, used), "name": name, "type": t,
                "weight": _num(c.get("weight"), 1.0),
                "min_score": _num(c.get("min_score"), 0.0),
                "max_score": _num(c.get("max_score"), 10.0)}
        if t == "multiplier":
            item["map_min"] = _num(c.get("map_min"), 0.0)
            item["map_max"] = _num(c.get("map_max"), 1.0)
        out.append(item)
    return out


@api.get("/healthz")
def healthz():
    mongo = "ok"
    try:
        store.ping()
    except Exception as e:
        mongo = f"error: {type(e).__name__}"
    return jsonify(status="ok", mongo=mongo), (200 if mongo == "ok" else 503)


@api.get("/defaults")
def defaults():
    """Default criteria to pre-fill the builder."""
    return jsonify(criteria=DEFAULT_CRITERIA)


@api.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    if verify_credentials((data.get("username") or "").strip(), data.get("password") or ""):
        return jsonify(token=make_token(data["username"].strip()), username=data["username"].strip())
    return jsonify(error="Invalid username or password."), 401


@api.post("/normalize")
@token_required
def normalize():
    try:
        criteria = normalize_criteria(json.loads(request.form.get("criteria") or "[]"))
        if not criteria:
            raise ValueError("Add at least one criterion.")
        method = request.form.get("method", "auto")
        agg = request.form.get("agg", "mean")
        topk = int(request.form.get("topk", 3) or 3)
        source = request.form.get("source", "upload")
        notes = []

        if source == "mongo":
            uri = (request.form.get("mongo_uri") or "").strip()
            dbname = (request.form.get("mongo_db") or "").strip()
            coll = (request.form.get("mongo_collection") or "").strip()
            if not (uri and dbname and coll):
                raise ValueError("Mongo URI, database and collection are all required.")
            rows = read_mongo(uri, dbname, coll, criteria, notes)
        else:
            files = request.files.getlist("sheets")
            if not files or all(not f.filename for f in files):
                raise ValueError("Upload at least one sheet.")
            rows = read_upload(files, criteria, notes)

        rows = dedup(rows, notes)
        result = scoring.run(rows, criteria, method=method, agg=agg, topk=topk)
        result = _sanitize(result)      # no NaN/inf -> always valid JSON
        result["meta"]["notes"] = notes
        event = (request.form.get("event") or "").strip() or "Untitled event"
        result["meta"]["event"] = event
        result["meta"]["saved_at"] = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")

        saved_id, save_error = None, None
        try:
            saved_id = store.save_run(event, result)
        except Exception as e:
            save_error = f"Results computed but not saved — MongoDB unreachable ({type(e).__name__})."
        return jsonify(result=result, saved_id=saved_id, save_error=save_error)
    except Exception as e:
        return jsonify(error=f"{type(e).__name__}: {e}"), 400


@api.get("/events")
@token_required
def events():
    try:
        runs = [{"id": r["id"], "event": r["event"], "created_at": r["created_at"],
                 "method": r.get("method"), "agg": r.get("agg"),
                 "judges": r.get("judges"), "teams": r.get("teams")} for r in store.list_runs()]
        return jsonify(runs=runs)
    except Exception as e:
        return jsonify(error=f"MongoDB unreachable ({type(e).__name__})."), 503


@api.get("/events/<run_id>")
@token_required
def event_view(run_id):
    result = store.get_run(run_id)
    if not result:
        return jsonify(error="Not found."), 404
    return jsonify(result=_sanitize(result), saved_id=run_id)


@api.get("/events/<run_id>/export")
@token_required
def event_export(run_id):
    result = store.get_run(run_id)
    if not result:
        return jsonify(error="Not found."), 404
    return send_file(build_xlsx(result), as_attachment=True, download_name=xlsx_name(result),
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@api.delete("/events/<run_id>")
@token_required
def event_delete(run_id):
    store.delete_run(run_id)
    return jsonify(ok=True)