import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, isAuthed } from "../api.js";

export default function Login() {
  const nav = useNavigate();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  if (isAuthed()) { nav("/"); }

  async function submit(e) {
    e.preventDefault();
    setErr(""); setBusy(true);
    try { await login(u.trim(), p); nav("/"); }
    catch (ex) { setErr(ex.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="loginwrap">
      <h1 className="lead">Organiser sign-in</h1>
      {err && <div className="flash error">{err}</div>}
      <div className="card">
        <form onSubmit={submit}>
          <div className="form-row"><label>Username</label>
            <input value={u} onChange={(e) => setU(e.target.value)} autoFocus autoComplete="username" /></div>
          <div className="form-row"><label>Password</label>
            <input type="password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" /></div>
          <button className="btn" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
      </div>
    </div>
  );
}
