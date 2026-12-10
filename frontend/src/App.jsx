import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { LanguageProvider } from "./context/LanguageContext";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import ProtectedRoute from "./components/ProtectedRoute";
import ChatbotWidget from "./components/ChatbotWidget";

import HomePage from "./pages/HomePage";
import ReportLostPage from "./pages/ReportLostPage";
import ReportFoundPage from "./pages/ReportFoundPage";
import BrowseItemsPage from "./pages/BrowseItemsPage";
import ItemDetailPage from "./pages/ItemDetailPage";
import MatchingDashboardPage from "./pages/MatchingDashboardPage";
import VerificationPage from "./pages/VerificationPage";
import NotificationsPage from "./pages/NotificationsPage";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import AuthPage from "./pages/AuthPage";
import CampusMapPage from "./pages/CampusMapPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import StudentDashboardPage from "./pages/StudentDashboardPage";
import StaffDashboardPage from "./pages/StaffDashboardPage";
import SupportPage from "./pages/SupportPage";

export default function App() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <AuthProvider>
          <BrowserRouter>
            <div className="app-shell">
              <Navbar />
              <main className="main-content">
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/report-lost" element={<ReportLostPage />} />
                  <Route path="/report-found" element={<ReportFoundPage />} />
                  <Route path="/browse" element={<BrowseItemsPage />} />
                  <Route path="/items/:type/:id" element={<ItemDetailPage />} />
                  <Route path="/matching" element={<MatchingDashboardPage />} />
                  <Route path="/verify" element={<VerificationPage />} />
                  <Route path="/verify/:matchId" element={<VerificationPage />} />
                  <Route path="/notifications" element={<NotificationsPage />} />
                  <Route path="/campus-map" element={<CampusMapPage />} />
                  <Route path="/analytics" element={<AnalyticsPage />} />
                  <Route path="/support" element={<SupportPage />} />
                  <Route path="/auth" element={<AuthPage />} />
                  <Route
                    path="/dashboard"
                    element={
                      <ProtectedRoute>
                        <StudentDashboardPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/staff"
                    element={
                      <ProtectedRoute allowedRoles={["staff", "admin"]}>
                        <StaffDashboardPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/admin"
                    element={
                      <ProtectedRoute adminOnly>
                        <AdminDashboardPage />
                      </ProtectedRoute>
                    }
                  />
                </Routes>
              </main>
              <Footer />
              <ChatbotWidget />
            </div>
          </BrowserRouter>
        </AuthProvider>
      </LanguageProvider>
    </ThemeProvider>
  );
}
