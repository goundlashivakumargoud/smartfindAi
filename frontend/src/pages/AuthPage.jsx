import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogIn, UserPlus, ShieldCheck, AlertCircle } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(name, email, password);
      }
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail, demoPass) => {
    setMode("login");
    setEmail(demoEmail);
    setPassword(demoPass);
    setError("");
  };

  return (
    <div className="container page-section">
      <div className="form-card" style={{ maxWidth: "520px" }}>
        <div className="tabs-row" style={{ justifyContent: "center" }}>
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            <LogIn size={15} style={{ marginRight: 6, verticalAlign: "text-bottom" }} />
            Sign In
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            <UserPlus size={15} style={{ marginRight: 6, verticalAlign: "text-bottom" }} />
            Create Account
          </button>
        </div>

        <h1 className="section-title" style={{ textAlign: "center", fontSize: "1.45rem" }}>
          {mode === "login" ? "Welcome Back to SmartFind AI" : "Join SmartFind AI Campus"}
        </h1>
        <p className="section-subtitle" style={{ textAlign: "center", marginBottom: "22px" }}>
          {mode === "login"
            ? "Sign in to track reports, receive match alerts, and submit ownership claims."
            : "Create a free student account with secure password hashing."}
        </p>

        {error && (
          <div className="alert alert-danger">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <div className="form-group">
              <label className="form-label" htmlFor="auth-name">Full Name</label>
              <input
                id="auth-name"
                type="text"
                className="form-control"
                placeholder="e.g. Alex Rivera"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label" htmlFor="auth-email">Campus Email</label>
            <input
              id="auth-email"
              type="email"
              className="form-control"
              placeholder="you@smartfind.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              className="form-control"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
            />
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            {submitting ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <div className="alert alert-info" style={{ marginTop: "22px", marginBottom: 0, flexDirection: "column", gap: "8px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700 }}>
            <ShieldCheck size={17} /> Quick Demo Accounts (for testing)
          </div>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => fillDemo("alex@smartfind.edu", "Student@123")}
            >
              Student: Alex
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => fillDemo("priya@smartfind.edu", "Student@123")}
            >
              Student: Priya
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => fillDemo("admin@smartfind.edu", "Admin@123")}
            >
              Admin Account
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
