"""MongoDB results store — one document per normalization run, keyed by event."""
from datetime import datetime, timezone
from pymongo import MongoClient, DESCENDING
from bson import ObjectId
from bson.errors import InvalidId

_coll = None


def init_store(uri, dbname, collname):
    """Create the client (lazy connection; errors surface on first real op)."""
    global _coll
    client = MongoClient(uri, serverSelectionTimeoutMS=4000)
    _coll = client[dbname][collname]
    return _coll


def ping():
    """Raise if MongoDB is unreachable (used by the readiness probe)."""
    _coll.database.client.admin.command("ping")


def save_run(event, result):
    m = result["meta"]
    doc = {
        "event": event,
        "created_at": m["saved_at"],
        "created_dt": datetime.now(timezone.utc),
        "method": m["method"], "agg": m["agg"],
        "judges": m["judges"], "teams": m["teams"],
        "payload": result,
    }
    return str(_coll.insert_one(doc).inserted_id)


def list_runs():
    runs = []
    for d in _coll.find({}, {"payload": 0}).sort("created_dt", DESCENDING):
        d["id"] = str(d.pop("_id"))
        runs.append(d)
    return runs


def get_run(run_id):
    try:
        doc = _coll.find_one({"_id": ObjectId(run_id)})
    except (InvalidId, TypeError):
        return None
    return doc["payload"] if doc else None


def delete_run(run_id):
    try:
        _coll.delete_one({"_id": ObjectId(run_id)})
    except (InvalidId, TypeError):
        pass
