import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children, adminOnly = false, allowedRoles = null }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="container page-section">
        <div className="card">Loading session...</div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/auth" replace />;
  }

  if (adminOnly && user.role !== "admin") {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">
          Administrator privileges are required to view this page.
        </div>
      </div>
    );
  }

  if (Array.isArray(allowedRoles) && !allowedRoles.includes(user.role)) {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">
          You do not have permission to access this dashboard.
        </div>
      </div>
    );
  }

  return children;
}
