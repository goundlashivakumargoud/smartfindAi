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
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, unreadCount, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    setMenuOpen(false);
    navigate("/");
  };

  const closeMenu = () => setMenuOpen(false);

  return (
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
            <Search size={16} />
            Browse
          </NavLink>
          <NavLink to="/report-lost" className="nav-link" onClick={closeMenu}>
            <PlusCircle size={16} />
            Report Lost
          </NavLink>
          <NavLink to="/report-found" className="nav-link" onClick={closeMenu}>
            <CheckCircle2 size={16} />
            Report Found
          </NavLink>
          <NavLink to="/matching" className="nav-link" onClick={closeMenu}>
            <Cpu size={16} />
            AI Matching
          </NavLink>
          <NavLink to="/verify" className="nav-link" onClick={closeMenu}>
            <ShieldCheck size={16} />
            Verify
          </NavLink>
          <NavLink to="/notifications" className="nav-link" onClick={closeMenu}>
            <Bell size={16} />
            Alerts
            {unreadCount > 0 && <span className="nav-badge">{unreadCount}</span>}
          </NavLink>
          {user?.role === "admin" && (
            <NavLink to="/admin" className="nav-link" onClick={closeMenu}>
              <LayoutDashboard size={16} />
              Admin
            </NavLink>
          )}
        </nav>

        <div className="nav-actions">
          {user ? (
            <>
              <span className="user-pill" title={user.email}>
                <User size={15} />
                {user.name.split(" ")[0]}
              </span>
              <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
                <LogOut size={15} />
                Logout
              </button>
            </>
          ) : (
            <Link to="/auth" className="btn btn-primary btn-sm" onClick={closeMenu}>
              <LogIn size={15} />
              Login / Register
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
  );
}
