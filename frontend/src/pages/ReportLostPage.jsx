import { useState } from "react";
import { Link } from "react-router-dom";
import { Upload, AlertCircle, CheckCircle2, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { CAMPUS_LOCATIONS, ITEM_CATEGORIES } from "../constants";

export default function ReportLostPage() {
  const { user, refreshNotificationsCount } = useAuth();
  const [formData, setFormData] = useState({
    item_name: "",
    category: ITEM_CATEGORIES[0],
    description: "",
    lost_date: new Date().toISOString().slice(0, 10),
    lost_location: "",
    contact_email: user?.email || "",
  });
  const [imageFile, setImageFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleImageChange = (e) => {
    const file = e.target.files?.[0];
    setError("");
    if (!file) {
      setImageFile(null);
      setPreviewUrl("");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Image file must be 5 MB or smaller.");
      return;
    }
    setImageFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);
    setSubmitting(true);

    try {
      const payload = new FormData();
      Object.entries(formData).forEach(([k, v]) => payload.append(k, v));
      if (imageFile) {
        payload.append("image", imageFile);
      }

      const data = await apiRequest("/api/lost-items", {
        method: "POST",
        body: payload,
      });
      setResult(data);
      refreshNotificationsCount();
      setFormData({
        item_name: "",
        category: ITEM_CATEGORIES[0],
        description: "",
        lost_date: new Date().toISOString().slice(0, 10),
        lost_location: "",
        contact_email: user?.email || "",
      });
      setImageFile(null);
      setPreviewUrl("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container page-section">
      <div className="form-card">
        <div style={{ marginBottom: "22px" }}>
          <span className="badge badge-lost" style={{ marginBottom: "10px" }}>Lost Item Report</span>
          <h1 className="section-title">Report a Lost Item</h1>
          <p className="section-subtitle">
            Provide clear details so SmartFind AI agents can scan existing found reports immediately. Your email is kept private.
          </p>
        </div>

        {error && (
          <div className="alert alert-danger">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {result && (
          <div className="alert alert-success" style={{ flexDirection: "column", gap: "8px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700 }}>
              <CheckCircle2 size={18} /> {result.message}
            </div>
            <div>
              Our Coordinator Agent scanned found reports and identified{" "}
              <strong>{result.matches_found}</strong> potential match(es).
            </div>
            <div style={{ display: "flex", gap: "10px", marginTop: "4px", flexWrap: "wrap" }}>
              <Link to="/matching" className="btn btn-primary btn-sm">
                <Sparkles size={14} /> View AI Matches
              </Link>
              <Link to={`/items/lost/${result.item.id}`} className="btn btn-secondary btn-sm">
                View Report Details
              </Link>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="lost-name">Item Name *</label>
              <input
                id="lost-name"
                type="text"
                className="form-control"
                placeholder="e.g. Sony Wireless Headphones"
                value={formData.item_name}
                onChange={(e) => setFormData({ ...formData, item_name: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="lost-category">Item Category *</label>
              <select
                id="lost-category"
                className="form-control"
                value={formData.category}
                onChange={(e) => setFormData({ ...formData, category: e.target.value })}
              >
                {ITEM_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="lost-date">Lost Date *</label>
              <input
                id="lost-date"
                type="date"
                className="form-control"
                value={formData.lost_date}
                onChange={(e) => setFormData({ ...formData, lost_date: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="lost-location">Lost Location *</label>
              <input
                id="lost-location"
                type="text"
                list="campus-locations-lost"
                className="form-control"
                placeholder="e.g. Central Library 2nd Floor"
                value={formData.lost_location}
                onChange={(e) => setFormData({ ...formData, lost_location: e.target.value })}
                required
              />
              <datalist id="campus-locations-lost">
                {CAMPUS_LOCATIONS.map((loc) => (
                  <option key={loc} value={loc} />
                ))}
              </datalist>
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="lost-email">Your Email (kept private) *</label>
              <input
                id="lost-email"
                type="email"
                className="form-control"
                placeholder="student@campus.edu"
                value={formData.contact_email}
                onChange={(e) => setFormData({ ...formData, contact_email: e.target.value })}
                required
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="lost-desc">Item Description *</label>
              <textarea
                id="lost-desc"
                className="form-control"
                placeholder="Describe color, brand, size, stickers, scratches, or accessories. Do NOT enter passwords, PINs, or ID numbers."
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                required
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="lost-image">Upload Item Image (PNG, JPG, WEBP, GIF — max 5 MB)</label>
              <label htmlFor="lost-image" className="upload-dropzone">
                <Upload size={26} color="#2563eb" style={{ marginInline: "auto", marginBottom: "8px" }} />
                <div style={{ fontWeight: 600, color: "var(--primary-dark)" }}>
                  {imageFile ? imageFile.name : "Click to choose a photo of your item (optional)"}
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginTop: "4px" }}>
                  Analyzed by SmartFind Image Intelligence Agent
                </div>
                <input
                  id="lost-image"
                  type="file"
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  style={{ display: "none" }}
                  onChange={handleImageChange}
                />
                {previewUrl && <img src={previewUrl} alt="Upload preview" className="upload-preview" />}
              </label>
            </div>
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            {submitting ? "Submitting & Running AI Match Scan..." : "Submit Lost Item Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
