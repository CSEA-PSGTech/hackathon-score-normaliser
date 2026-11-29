import { useEffect, useState } from "react";
import { useParams, useLocation } from "react-router-dom";
import { getEvent, exportEvent } from "../api.js";

export default function Results() {
  const { id } = useParams();
  const loc = useLocation();
  const [data, setData] = useState(loc.state?.result ? { result: loc.state.result } : null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(!loc.state?.result);
  const canExport = id && id !== "unsaved";

  useEffect(() => {
    if (loc.state?.result) return;
    setLoading(true);
    getEvent(id).then(setData).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="center-note">Loading…</div>;
  if (err) return <div className="flash error">{err}</div>;
  if (!data) return null;

  const r = data.result;
  const m = r.meta;
  const connected = m.connected;

  return (
    <div>
      {loc.state?.saveError && <div className="flash error">{loc.state.saveError}</div>}
      <div className="res-head">
        <div><h1>{m.event || "Results"}</h1><p>Normalized scores across all judges</p></div>
        {canExport && <button className="btn" onClick={() => exportEvent(id)}>⭳ Export to Excel</button>}
      </div>

      <div className="meta-chips">
        {m.saved_at && <span className="chip">saved {m.saved_at}</span>}
        <span className="chip">{m.judges} judges</span>
        <span className="chip">{m.teams} teams</span>
        <span className="chip">method: {m.method}</span>
        <span className="chip">aggregate: {m.agg}</span>
        {m.note && <span className="chip">{m.note}</span>}
      </div>

      {connected ? (
        <div className="banner good"><b>Connected judging graph</b>
          Judges share teams, so cross-judge comparison is well-founded{m.method === "linkage" ? " and judge bias is modelled out directly" : ""}. Normalized score is on a 0–100 scale.</div>
      ) : (
        <div className="banner warn"><b>Disjoint judging — {m.ncomp} separate groups</b>
          Each judge scored their own teams with no overlap, so judge harshness and batch strength can't be separated from these numbers. This overall ranking is trustworthy only if teams were assigned to judges randomly. Otherwise use it to shortlist each judge's top teams (below) and run one common-panel round over the shortlist.</div>
      )}

      {m.notes?.length > 0 && (
        <details style={{ fontSize: ".75rem", color: "var(--muted)", marginBottom: "1rem" }}>
          <summary style={{ cursor: "pointer" }}>Processing notes ({m.notes.length})</summary>
          {m.notes.map((n, i) => <div key={i}>• {n}</div>)}
        </details>
      )}

      <div className="tablewrap">
        <table className="tbl">
          <thead><tr>
            <th>Rank</th><th>Team</th><th className="num">Avg Raw</th><th className="num">Normalized</th><th className="num">Judges</th>
            {!connected && <th className="num">Group</th>}
          </tr></thead>
          <tbody>
            {r.ranking.map((t) => (
              <tr key={t.team_id}>
                <td><span className={`rankbadge ${t.rank === 1 ? "g1" : t.rank === 2 ? "g2" : t.rank === 3 ? "g3" : ""}`}>{t.rank}</span></td>
                <td>
                  <span className="team">{t.team_name}{t.team_id !== t.team_name && <span className="tid">{t.team_id}</span>}</span>
                  <div className="jbreak">{t.judge_scores.map((j, i) => <span key={i}>{j.judge}: {j.normalized}</span>)}</div>
                </td>
                <td className="num">{t.avg_raw.toFixed(2)}</td>
                <td className="scorecell"><div className="val">{t.normalized.toFixed(2)}</div>
                  <div className="bar" style={{ width: Math.max(4, t.normalized * 1.2) + "px" }} /></td>
                <td className="num">{t.num_judges}</td>
                {!connected && <td className="num"><span className="grp">{t.component + 1}</span></td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="sec-h">Shortlist — each judge's top {m.topk}</div>
      <div className="tablewrap">
        <table className="tbl">
          <thead><tr><th>Judge</th><th className="num">Batch rank</th><th>Team</th><th className="num">Raw</th><th className="num">Normalized</th></tr></thead>
          <tbody>
            {r.shortlist.map((o, i) => (
              <tr key={i}>
                <td>{o.judge}</td><td className="num">{o.batch_rank}</td>
                <td><span className="team">{o.team_name}</span></td>
                <td className="num">{o.raw.toFixed(2)}</td><td className="num">{o.score_norm.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
