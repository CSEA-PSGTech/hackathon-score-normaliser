import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getDefaults, normalize } from "../api.js";

const BLANK = { name: "", type: "adder", weight: 1, min_score: 0, max_score: 10, map_min: 0.1, map_max: 1.2 };

export default function NewRun() {
  const nav = useNavigate();
  const [criteria, setCriteria] = useState([{ ...BLANK }]);
  const [event, setEvent] = useState("");
  const [source, setSource] = useState("upload");
  const [method, setMethod] = useState("auto");
  const [agg, setAgg] = useState("mean");
  const [topk, setTopk] = useState(3);
  const [mongo, setMongo] = useState({ uri: "", db: "", coll: "" });
  const [files, setFiles] = useState([]);
  const [pasteName, setPasteName] = useState("");
  const [pasteText, setPasteText] = useState("");
  const [hot, setHot] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const pickerRef = useRef();

  useEffect(() => {
    getDefaults().then((d) => setCriteria(d.criteria.map((c) => ({ map_min: 0.1, map_max: 1.2, ...c }))))
      .catch(() => {});
  }, []);

  const setRow = (i, patch) => setCriteria((cs) => cs.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const addRow = () => setCriteria((cs) => [...cs, { ...BLANK }]);
  const rmRow = (i) => setCriteria((cs) => (cs.length > 1 ? cs.filter((_, j) => j !== i) : cs));

  const addFiles = (list) => {
    // copy to a real array NOW — a FileList is live and gets emptied when we reset the input
    const arr = Array.from(list).filter((x) => x && x.name);
    if (arr.length) setFiles((f) => [...f, ...arr]);
  };
  const onDrop = (e) => { e.preventDefault(); setHot(false); if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files); };
  const onPaste = (e) => {
    const fs = [...(e.clipboardData?.items || [])].filter((it) => it.kind === "file");
    if (fs.length) { e.preventDefault(); addFiles(fs.map((it) => it.getAsFile()).filter(Boolean)); }
  };
  const addPasted = () => {
    if (!pasteText.trim()) return alert("Paste some rows first.");
    if (!pasteName.trim()) return alert("Enter the judge name.");
    const isTab = pasteText.split("\n")[0].includes("\t");
    const f = new File([new Blob([pasteText], { type: "text/plain" })],
      pasteName.replace(/[^\w.-]/g, "_") + (isTab ? ".tsv" : ".csv"), { type: "text/plain" });
    setFiles((x) => [...x, f]); setPasteText(""); setPasteName("");
  };

  async function submit(e) {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      const fd = new FormData();
      fd.append("criteria", JSON.stringify(criteria.filter((c) => c.name.trim())));
      fd.append("event", event);
      fd.append("method", method); fd.append("agg", agg); fd.append("topk", String(topk));
      fd.append("source", source);
      if (source === "mongo") {
        fd.append("mongo_uri", mongo.uri); fd.append("mongo_db", mongo.db); fd.append("mongo_collection", mongo.coll);
      } else {
        if (!files.length) throw new Error("Upload at least one sheet.");
        files.forEach((f) => fd.append("sheets", f, f.name));
      }
      const res = await normalize(fd);
      const id = res.saved_id || "unsaved";
      nav(`/events/${id}`, { state: { result: res.result, saveError: res.save_error } });
    } catch (ex) { setErr(ex.message); }
    finally { setBusy(false); }
  }

  return (
    <form onSubmit={submit}>
      {err && <div className="flash error">{err}</div>}

      <div className="card">
        <h2><span className="n">0</span> Event</h2>
        <label>Event name — this run is saved under it</label>
        <input value={event} onChange={(e) => setEvent(e.target.value)} placeholder="e.g. Compute 50 — Round 1" required />
      </div>

      <div className="card">
        <h2><span className="n">1</span> Criteria — match your sheet / collection fields</h2>
        <div style={{ overflowX: "auto" }}>
          <table className="crit-table">
            <thead><tr>
              <th className="w-name">Field name (as in your sheet)</th><th>Type</th>
              <th>Weight</th><th>Min</th><th>Max</th><th>Map min</th><th>Map max</th><th></th>
            </tr></thead>
            <tbody>
              {criteria.map((c, i) => {
                const mult = c.type === "multiplier";
                return (
                  <tr key={i}>
                    <td><input className="w-name" value={c.name} onChange={(e) => setRow(i, { name: e.target.value })} /></td>
                    <td><select value={c.type} onChange={(e) => setRow(i, { type: e.target.value })}>
                      <option value="adder">adder</option><option value="multiplier">multiplier</option></select></td>
                    <td><input className="num" type="number" step="0.1" value={c.weight} disabled={mult} onChange={(e) => setRow(i, { weight: e.target.value })} /></td>
                    <td><input className="num" type="number" value={c.min_score} onChange={(e) => setRow(i, { min_score: e.target.value })} /></td>
                    <td><input className="num" type="number" value={c.max_score} onChange={(e) => setRow(i, { max_score: e.target.value })} /></td>
                    <td><input className="num" type="number" step="0.1" value={mult ? c.map_min : ""} disabled={!mult} onChange={(e) => setRow(i, { map_min: e.target.value })} /></td>
                    <td><input className="num" type="number" step="0.1" value={mult ? c.map_max : ""} disabled={!mult} onChange={(e) => setRow(i, { map_max: e.target.value })} /></td>
                    <td><button type="button" className="rm" onClick={() => rmRow(i)}>✕</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div style={{ marginTop: ".8rem", display: "flex", gap: ".6rem", alignItems: "center", flexWrap: "wrap" }}>
          <button type="button" className="btn ghost sm" onClick={addRow}>+ Add criterion</button>
          <span className="hint">Adders are summed (×weight). Multipliers map [Min,Max] onto [Map min,Map max] and multiply the total. Field names are matched case/space/typo-tolerantly.</span>
        </div>
      </div>

      <div className="card">
        <h2><span className="n">2</span> Input</h2>
        <div className="tabs">
          <button type="button" className={`tab ${source === "upload" ? "active" : ""}`} onClick={() => setSource("upload")}>Sheet upload</button>
          <button type="button" className={`tab ${source === "mongo" ? "active" : ""}`} onClick={() => setSource("mongo")}>MongoDB</button>
        </div>
        {source === "upload" ? (
          <div onPaste={onPaste}>
            <label>Judge sheets (CSV / XLSX / TSV — one per judge)</label>
            <div className={`drop ${hot ? "hot" : ""}`} tabIndex={0}
              onClick={() => pickerRef.current.click()}
              onDragOver={(e) => { e.preventDefault(); setHot(true); }}
              onDragLeave={() => setHot(false)} onDrop={onDrop}>
              <b>Drag &amp; drop</b> files here · click to choose · or paste (Ctrl/Cmd-V) a copied file
            </div>
            <input ref={pickerRef} type="file" multiple accept=".csv,.xlsx,.xls,.tsv" style={{ display: "none" }}
              onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
            <div className="staged">
              {files.map((f, i) => (
                <div className="item" key={i}>
                  <span className="nm">{f.name}</span>
                  <span className="meta">{f.size > 1024 ? (f.size / 1024).toFixed(1) + " KB" : f.size + " B"}</span>
                  <button type="button" onClick={() => setFiles((x) => x.filter((_, j) => j !== i))}>remove</button>
                </div>
              ))}
            </div>
            <details style={{ marginTop: "1rem" }}>
              <summary style={{ cursor: "pointer", fontSize: ".82rem", color: "var(--muted)", fontWeight: 600 }}>Or paste copied cells (from Google Sheets / Excel)</summary>
              <div style={{ marginTop: ".6rem" }}><label>Judge name</label>
                <input value={pasteName} onChange={(e) => setPasteName(e.target.value)} placeholder="e.g. Arulkumara B R" /></div>
              <div style={{ marginTop: ".6rem" }}><label>Paste rows — include header row and Team Name column</label>
                <textarea value={pasteText} onChange={(e) => setPasteText(e.target.value)} /></div>
              <button type="button" className="btn ghost sm" style={{ marginTop: ".6rem" }} onClick={addPasted}>Add as judge sheet</button>
            </details>
            <div className="hint">No judge column? The filename (or pasted judge name) becomes the judge id. XLSX “Scoresheet” tab is read automatically.</div>
          </div>
        ) : (
          <div>
            <div style={{ marginBottom: ".9rem" }}><label>Connection URI</label>
              <input value={mongo.uri} onChange={(e) => setMongo({ ...mongo, uri: e.target.value })} placeholder="mongodb+srv://… or mongodb://localhost:27017" /></div>
            <div className="grid">
              <div><label>Database</label><input value={mongo.db} onChange={(e) => setMongo({ ...mongo, db: e.target.value })} /></div>
              <div><label>Collection</label><input value={mongo.coll} onChange={(e) => setMongo({ ...mongo, coll: e.target.value })} /></div>
            </div>
            <div className="hint">Each document = one judge scoring one team, with judge / team / metric fields.</div>
          </div>
        )}
      </div>

      <div className="card">
        <h2><span className="n">3</span> Options</h2>
        <div className="grid">
          <div><label>Bias method</label>
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="auto">auto</option><option value="zscore">zscore</option>
              <option value="percentile">percentile</option><option value="linkage">linkage (needs overlap)</option>
              <option value="none">none</option></select></div>
          <div><label>Aggregate</label>
            <select value={agg} onChange={(e) => setAgg(e.target.value)}><option value="mean">mean</option><option value="trimmed">trimmed mean</option></select></div>
          <div><label>Shortlist top-K / judge</label>
            <input type="number" min="1" value={topk} onChange={(e) => setTopk(e.target.value)} /></div>
        </div>
      </div>

      <button className="btn" disabled={busy}>{busy ? "Normalizing…" : "Normalize scores"}</button>
    </form>
  );
}