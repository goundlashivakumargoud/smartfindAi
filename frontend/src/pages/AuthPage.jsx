import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogIn, UserPlus, ShieldCheck, AlertCircle, MailCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AuthPage() {
  const { login, register, refreshUser } = useAuth();
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [consentAccepted, setConsentAccepted] = useState(true);
  const [verifyStep, setVerifyStep] = useState(false);
  const [verifyCode, setVerifyCode] = useState("");
  const [devCodeHint, setDevCodeHint] = useState("");
  const [error, setError] = useState("");
  const [infoMsg, setInfoMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setInfoMsg("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
        navigate("/");
      } else {
        if (!consentAccepted) {
          setError("Please accept the campus privacy and data-handling policy.");
          setSubmitting(false);
          return;
        }
        const res = await register(name, email, password);
        setVerifyStep(true);
        if (res.dev_verification_code) {
          setDevCodeHint(res.dev_verification_code);
        }
        setInfoMsg("Account created! Enter the 6-digit verification code sent to your college email.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await apiRequest("/api/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ code: verifyCode }),
      });
      await refreshUser();
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail, demoPass) => {
    setMode("login");
    setVerifyStep(false);
    setEmail(demoEmail);
    setPassword(demoPass);
    setError("");
  };

  return (
    <div className="container page-section">
      <div className="form-card" style={{ maxWidth: "520px" }}>
        {!verifyStep ? (
          <>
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
                ? "Sign in to track reports, receive live alerts, and manage ownership claims."
                : "Register with your college email (.edu / .ac.in) and verify your student identity."}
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
                <label className="form-label" htmlFor="auth-email">College Email</label>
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

              {mode === "register" && (
                <label style={{ display: "flex", alignItems: "flex-start", gap: 8, fontSize: "0.84rem", color: "var(--text-secondary)", marginBottom: 16 }}>
                  <input
                    type="checkbox"
                    checked={consentAccepted}
                    onChange={(e) => setConsentAccepted(e.target.checked)}
                    style={{ marginTop: 3 }}
                  />
                  <span>
                    I consent to SmartFind AI processing my item report &amp; photo to suggest matches. My contact email will remain private until verified handover.
                  </span>
                </label>
              )}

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
                  onClick={() => fillDemo("staff@smartfind.edu", "Staff@123")}
                >
                  Desk Staff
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
          </>
        ) : (
          <>
            <div style={{ textAlign: "center", marginBottom: 16 }}>
              <MailCheck size={38} color="#2563eb" style={{ marginInline: "auto", marginBottom: 8 }} />
              <h1 className="section-title" style={{ fontSize: "1.4rem" }}>Verify Your College Email</h1>
              <p className="section-subtitle">{infoMsg}</p>
            </div>

            {error && (
              <div className="alert alert-danger">
                <AlertCircle size={18} />
                <span>{error}</span>
              </div>
            )}

            {devCodeHint && (
              <div className="alert alert-info">
                <span>
                  Local Dev Verification Code (SMTP not configured): <strong>{devCodeHint}</strong>
                </span>
              </div>
            )}

            <form onSubmit={handleVerifyCode}>
              <div className="form-group">
                <label className="form-label" htmlFor="verify-code-input">6-Digit Verification Code</label>
                <input
                  id="verify-code-input"
                  type="text"
                  className="form-control"
                  placeholder="Enter 6-digit code"
                  value={verifyCode}
                  onChange={(e) => setVerifyCode(e.target.value)}
                  required
                />
              </div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  Verify College Email
                </button>
                <button type="button" className="btn btn-secondary" onClick={() => navigate("/dashboard")}>
                  Verify Later in Dashboard
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
