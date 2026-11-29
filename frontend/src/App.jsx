import { Routes, Route, Navigate, Link, NavLink, useNavigate } from "react-router-dom";
import { isAuthed, getUser, logout } from "./api.js";
import Login from "./pages/Login.jsx";
import NewRun from "./pages/NewRun.jsx";
import Results from "./pages/Results.jsx";
import SavedResults from "./pages/SavedResults.jsx";

const LOGO = "https://res.cloudinary.com/drxmhgudx/image/upload/v1795955070/csea-logo_1_ribh0x.png";

function Shell({ children }) {
  const nav = useNavigate();
  const authed = isAuthed();
  return (
    <div className="container">
      <div className="topbar">
        <Link to="/" className="brand" style={{ textDecoration: "none" }}>
          <img className="logo" src={LOGO} alt="CSEA logo" onError={(e) => (e.currentTarget.style.display = "none")} />
          <span className="brand-txt">
            <span className="mark">CSEA</span>
            <span className="sub">Hackathon score normalisor</span>
          </span>
        </Link>
        {authed && (
          <div className="topnav">
            <NavLink to="/" end>New run</NavLink>
            <NavLink to="/saved">Saved results</NavLink>
            <span className="badge">{getUser()}</span>
            <button className="link" onClick={() => { logout(); nav("/login"); }}>Sign out</button>
          </div>
        )}
      </div>
      {children}
      <footer>CSEA · Hackathon score normalisor</footer>
    </div>
  );
}

function Protected({ children }) {
  return isAuthed() ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Shell><Login /></Shell>} />
      <Route path="/" element={<Shell><Protected><NewRun /></Protected></Shell>} />
      <Route path="/saved" element={<Shell><Protected><SavedResults /></Protected></Shell>} />
      <Route path="/events/:id" element={<Shell><Protected><Results /></Protected></Shell>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
