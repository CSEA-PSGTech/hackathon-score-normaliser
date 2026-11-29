import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getEvents, deleteEvent, exportEvent } from "../api.js";

export default function SavedResults() {
  const [runs, setRuns] = useState([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    getEvents().then((d) => setRuns(d.runs)).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  async function del(id) {
    if (!confirm("Delete this saved result? This cannot be undone.")) return;
    await deleteEvent(id); load();
  }

  return (
    <div>
      <h1 style={{ fontFamily: "var(--display)", fontWeight: 600, fontSize: "1.85rem", letterSpacing: "-.02em", margin: "0 0 1.1rem" }}>Saved results</h1>
      {err && <div className="flash error">{err}</div>}
      {loading ? <div className="center-note">Loading…</div> : runs.length === 0 ? (
        <div className="empty">No saved results yet. <Link to="/">Run a normalization</Link> and it will be stored here under its event name.</div>
      ) : (
        <div className="tablewrap" style={{ maxHeight: "none" }}>
          <table className="tbl">
            <thead><tr><th>Event</th><th>Saved</th><th className="num">Judges</th><th className="num">Teams</th><th>Method</th><th></th></tr></thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id}>
                  <td><Link to={`/events/${run.id}`} style={{ color: "var(--ink)", fontWeight: 600, textDecoration: "none" }}>{run.event}</Link></td>
                  <td className="num">{run.created_at}</td>
                  <td className="num">{run.judges}</td>
                  <td className="num">{run.teams}</td>
                  <td>{run.method}</td>
                  <td><div className="acts">
                    <Link to={`/events/${run.id}`}>View</Link>
                    <button onClick={() => exportEvent(run.id)}>Excel</button>
                    <button className="del" onClick={() => del(run.id)}>Delete</button>
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
