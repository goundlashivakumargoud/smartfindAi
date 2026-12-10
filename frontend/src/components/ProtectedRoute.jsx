import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children, adminOnly = false }) {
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

  return children;
}
