import { useState } from "react";
import { NavLink, Link, useNavigate } from "react-router-dom";
import {
  Sparkles,
  Search,
  PlusCircle,
  CheckCircle2,
  Cpu,
  ShieldCheck,
  Bell,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  X,
  User,
  Map,
  BarChart3,
  Sun,
  Moon,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useLanguage } from "../context/LanguageContext";
import { LANGUAGES } from "../i18n/translations";

export default function Navbar() {
  const { user, unreadCount, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { language, setLanguage, t } = useLanguage();
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    setMenuOpen(false);
    navigate("/");
  };

  const closeMenu = () => setMenuOpen(false);

  return (
    <>
      <header className="navbar">
        <div className="container navbar-inner">
          <Link to="/" className="brand-logo" onClick={closeMenu}>
            <span className="brand-icon-wrap">
              <Sparkles size={20} />
            </span>
            <span>SmartFind</span>
            <span className="brand-ai-pill">AI</span>
          </Link>

          <nav className={`nav-links ${menuOpen ? "open" : ""}`} aria-label="Main Navigation">
            <NavLink to="/browse" className="nav-link" onClick={closeMenu}>
              <Search size={15} />
              {t("nav_browse")}
            </NavLink>
            <NavLink to="/report-lost" className="nav-link" onClick={closeMenu}>
              <PlusCircle size={15} />
              {t("nav_report_lost")}
            </NavLink>
            <NavLink to="/report-found" className="nav-link" onClick={closeMenu}>
              <CheckCircle2 size={15} />
              {t("nav_report_found")}
            </NavLink>
            <NavLink to="/matching" className="nav-link" onClick={closeMenu}>
              <Cpu size={15} />
              {t("nav_matching")}
            </NavLink>
            <NavLink to="/verify" className="nav-link" onClick={closeMenu}>
              <ShieldCheck size={15} />
              {t("nav_verify")}
            </NavLink>
            <NavLink to="/campus-map" className="nav-link" onClick={closeMenu}>
              <Map size={15} />
              {t("nav_map")}
            </NavLink>
            <NavLink to="/analytics" className="nav-link" onClick={closeMenu}>
              <BarChart3 size={15} />
              {t("nav_analytics")}
            </NavLink>
            <NavLink to="/notifications" className="nav-link" onClick={closeMenu}>
              <Bell size={15} />
              {t("nav_alerts")}
              {unreadCount > 0 && <span className="nav-badge">{unreadCount}</span>}
            </NavLink>
            {user && (
              <NavLink to="/dashboard" className="nav-link" onClick={closeMenu}>
                <User size={15} />
                My Hub
              </NavLink>
            )}
            {(user?.role === "staff" || user?.role === "admin") && (
              <NavLink to="/staff" className="nav-link" onClick={closeMenu}>
                <ShieldCheck size={15} />
                Staff
              </NavLink>
            )}
            {user?.role === "admin" && (
              <NavLink to="/admin" className="nav-link" onClick={closeMenu}>
                <LayoutDashboard size={15} />
                {t("nav_admin")}
              </NavLink>
            )}
          </nav>

          <div className="nav-actions">
            <select
              aria-label="Language"
              className="lang-select"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>{l.short} - {l.label}</option>
              ))}
            </select>

            <button
              type="button"
              className="icon-btn"
              onClick={toggleTheme}
              aria-label={theme === "light" ? t("dark_mode") : t("light_mode")}
              title={theme === "light" ? t("dark_mode") : t("light_mode")}
            >
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>

            {user ? (
              <>
                <Link to="/dashboard" className="user-pill" title={user.email} onClick={closeMenu}>
                  <User size={14} />
                  {user.name.split(" ")[0]}
                </Link>
                <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
                  <LogOut size={14} />
                  {t("nav_logout")}
                </button>
              </>
            ) : (
              <Link to="/auth" className="btn btn-primary btn-sm" onClick={closeMenu}>
                <LogIn size={14} />
                {t("nav_login")}
              </Link>
            )}

            <button
              type="button"
              className="mobile-menu-btn"
              aria-label="Toggle Menu"
              onClick={() => setMenuOpen((prev) => !prev)}
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
      </header>

      {user && user.is_verified === false && (
        <div className="verify-strip">
          <div className="container" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <span>{t("verify_banner")}</span>
            <Link to="/dashboard" className="btn btn-primary btn-sm" style={{ padding: "4px 10px", fontSize: "0.78rem" }}>
              {t("verify_now")}
            </Link>
          </div>
        </div>
      )}
    </>
  );
}
