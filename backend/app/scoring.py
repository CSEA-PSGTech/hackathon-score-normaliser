"""
scoring.py — generalized hackathon score normalization (pure Python).

Operates on a list of score rows (dicts), each = one judge scoring one team:
    {"judge": "...", "team_id": "...", "team_name": "...", <criterion_id>: number, ...}

Math (verified identical to scorenorm's normalize_scores for method="zscore"):
    adder part  A = Σ weight_c * s_c
    mult  part  M = Π clip(map_min + (s-min)/(max-min)*(map_max-map_min))
    raw        = A * M
    zscore     per judge z=(raw-mean)/std ; score = clip((z+3)/6*100,0,100)   [round 2]
    percentile per judge within-batch percentile * 100
    linkage    fit raw ≈ μ + team + judge ; team quality μ+team ; min-max -> 0..100
    auto       linkage if judge-team graph connected else zscore
Aggregate per team: mean or trimmed (drop hi+lo when >=4 judges). Rank desc.
"""
from statistics import mean


def _sample_std(xs):
    n = len(xs)
    if n < 2:
        return 0.0
    m = mean(xs)
    return (sum((x - m) ** 2 for x in xs) / (n - 1)) ** 0.5


def _group(rows, key):
    g = {}
    for r in rows:
        g.setdefault(r[key], []).append(r)
    return g


def normalize_criteria(criteria):
    out = []
    for c in criteria:
        c = dict(c)
        c.setdefault("type", "adder")
        c.setdefault("weight", 1.0)
        c.setdefault("min_score", 0)
        c.setdefault("max_score", 10)
        if c["type"] == "multiplier":
            c.setdefault("map_min", 0.0)
            c.setdefault("map_max", 1.0)
        out.append(c)
    return out


def raw_score(rows, criteria):
    adders = [c for c in criteria if c["type"] == "adder"]
    mults = [c for c in criteria if c["type"] == "multiplier"]
    for o in rows:
        A = sum(float(o.get(c["id"], 0) or 0) * float(c["weight"]) for c in adders)
        M = 1.0
        for c in mults:
            lo, hi = float(c["min_score"]), float(c["max_score"])
            mlo, mhi = float(c["map_min"]), float(c["map_max"])
            s = float(o.get(c["id"], 0) or 0)
            m = (mlo + (s - lo) / (hi - lo) * (mhi - mlo)) if hi != lo else mlo
            m = min(max(m, min(mlo, mhi)), max(mlo, mhi))
            M *= m
        o["adder_sum"] = round(A, 4)
        o["raw"] = A * M


def _zscore(rows):
    for _, g in _group(rows, "judge").items():
        raws = [o["raw"] for o in g]
        m, sd = mean(raws), _sample_std(raws)
        for o in g:
            z = (o["raw"] - m) / sd if len(g) > 1 and sd > 0 else 0.0
            o["score_norm"] = round(min(max((z + 3) / 6 * 100, 0), 100), 2)


def _percentile(rows):
    for _, g in _group(rows, "judge").items():
        n = len(g)
        if n < 2:
            for o in g:
                o["score_norm"] = 50.0
            continue
        srt = sorted(g, key=lambda o: o["raw"])
        i = 0
        while i < n:
            j = i
            while j + 1 < n and srt[j + 1]["raw"] == srt[i]["raw"]:
                j += 1
            avg_rank = (i + j) / 2 + 1
            for k in range(i, j + 1):
                srt[k]["score_norm"] = round(avg_rank / n * 100, 2)
            i = j + 1


def _linkage(rows, iters=300, tol=1e-12):
    mu = mean([o["raw"] for o in rows])
    teams = list({o["team_id"] for o in rows})
    judges = list({o["judge"] for o in rows})
    by_team, by_judge = _group(rows, "team_id"), _group(rows, "judge")
    teff = {t: 0.0 for t in teams}
    jeff = {j: 0.0 for j in judges}
    for _ in range(iters):
        nt = {t: mean([o["raw"] - jeff[o["judge"]] - mu for o in by_team[t]]) for t in teams}
        nj = {j: mean([o["raw"] - nt[o["team_id"]] - mu for o in by_judge[j]]) for j in judges}
        jm = mean(list(nj.values()))
        nj = {j: v - jm for j, v in nj.items()}
        d = max(max(abs(nt[t] - teff[t]) for t in teams),
                max(abs(nj[j] - jeff[j]) for j in judges))
        teff, jeff = nt, nj
        if d < tol:
            break
    q = {t: mu + teff[t] for t in teams}
    lo, hi = min(q.values()), max(q.values())
    for o in rows:
        o["score_norm"] = 50.0 if hi == lo else round((q[o["team_id"]] - lo) / (hi - lo) * 100, 2)


def components(rows):
    """Union-find over judge<->team bipartite graph -> (#components, {team_id: comp})."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for o in rows:
        parent[find(("J", o["judge"]))] = find(("T", o["team_id"]))
    roots, team_comp = {}, {}
    for t in {o["team_id"] for o in rows}:
        r = find(("T", t))
        roots.setdefault(r, len(roots))
        team_comp[t] = roots[r]
    return len(roots), team_comp


def _batch_ranks(rows):
    for _, g in _group(rows, "judge").items():
        srt = sorted(g, key=lambda o: -o["raw"])
        for i, o in enumerate(srt):
            r = i
            while r > 0 and srt[r - 1]["raw"] == o["raw"]:
                r -= 1
            o["batch_rank"] = r + 1


def aggregate(rows, agg, team_comp):
    out = []
    for tid, g in _group(rows, "team_id").items():
        vals = [o["score_norm"] for o in g]
        if agg == "trimmed" and len(vals) >= 4:
            vals_s = sorted(vals)[1:-1]
            final = mean(vals_s)
        else:
            final = mean(vals)
        out.append({
            "team_id": tid,
            "team_name": g[0].get("team_name", tid),
            "avg_raw": round(mean([o["raw"] for o in g]), 2),
            "normalized": round(final, 2),
            "num_judges": len(g),
            "component": team_comp[tid],
            "judge_scores": [{"judge": o["judge"], "raw": round(o["raw"], 2),
                              "normalized": round(o["score_norm"], 2)} for o in g],
        })
    out.sort(key=lambda r: r["normalized"], reverse=True)
    for i, r in enumerate(out):
        r["rank"] = i + 1
    return out


METHODS = {"zscore": _zscore, "percentile": _percentile, "linkage": _linkage,
           "none": lambda rows: [o.__setitem__("score_norm", o["raw"]) for o in rows]}


def run(rows, criteria, method="auto", agg="mean", topk=3):
    """Full pipeline. Returns dict: ranking, shortlist, combined, meta."""
    criteria = normalize_criteria(criteria)
    if not rows:
        raise ValueError("No score rows to process.")
    raw_score(rows, criteria)
    ncomp, team_comp = components(rows)
    connected = ncomp == 1
    note = ""
    used = method
    if method == "auto":
        used = "linkage" if connected else "zscore"
        note = ("auto -> linkage (judges overlap)." if connected
                else "auto -> zscore (judging is disjoint; batches assumed equally strong).")
    METHODS[used](rows)
    _batch_ranks(rows)
    ranking = aggregate(rows, agg, team_comp)
    shortlist = sorted([o for o in rows if o["batch_rank"] <= topk],
                       key=lambda o: (str(o["judge"]), o["batch_rank"]))
    return {
        "ranking": ranking,
        "shortlist": shortlist,
        "combined": rows,
        "criteria": criteria,
        "meta": {"method": used, "requested": method, "agg": agg, "topk": topk,
                 "ncomp": ncomp, "connected": connected, "note": note,
                 "judges": len({o["judge"] for o in rows}),
                 "teams": len({o["team_id"] for o in rows})},
    }
