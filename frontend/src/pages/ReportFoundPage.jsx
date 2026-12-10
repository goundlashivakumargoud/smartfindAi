import { useState } from "react";
import { Link } from "react-router-dom";
import { Upload, AlertCircle, CheckCircle2, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { CAMPUS_LOCATIONS, ITEM_CATEGORIES } from "../constants";

export default function ReportFoundPage() {
  const { user, refreshNotificationsCount } = useAuth();
  const [formData, setFormData] = useState({
    item_name: "",
    category: ITEM_CATEGORIES[0],
    description: "",
    found_date: new Date().toISOString().slice(0, 10),
    found_location: "",
    finder_contact: user?.email || "",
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

      const data = await apiRequest("/api/found-items", {
        method: "POST",
        body: payload,
      });
      setResult(data);
      refreshNotificationsCount();
      setFormData({
        item_name: "",
        category: ITEM_CATEGORIES[0],
        description: "",
        found_date: new Date().toISOString().slice(0, 10),
        found_location: "",
        finder_contact: user?.email || "",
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
          <span className="badge badge-found" style={{ marginBottom: "10px" }}>Found Item Report</span>
          <h1 className="section-title">Report a Found Item</h1>
          <p className="section-subtitle">
            Thank you for helping a fellow student! Your contact info is kept private and shared only after verified claim approval.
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
              Our Coordinator Agent compared this against lost reports and found{" "}
              <strong>{result.matches_found}</strong> potential match(es).
            </div>
            <div style={{ display: "flex", gap: "10px", marginTop: "4px", flexWrap: "wrap" }}>
              <Link to="/matching" className="btn btn-primary btn-sm">
                <Sparkles size={14} /> View AI Matches
              </Link>
              <Link to={`/items/found/${result.item.id}`} className="btn btn-secondary btn-sm">
                View Report Details
              </Link>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="found-name">Item Name *</label>
              <input
                id="found-name"
                type="text"
                className="form-control"
                placeholder="e.g. Dark Blue Over-Ear Headphones"
                value={formData.item_name}
                onChange={(e) => setFormData({ ...formData, item_name: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="found-category">Category *</label>
              <select
                id="found-category"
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
              <label className="form-label" htmlFor="found-date">Found Date *</label>
              <input
                id="found-date"
                type="date"
                className="form-control"
                value={formData.found_date}
                onChange={(e) => setFormData({ ...formData, found_date: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="found-location">Found Location *</label>
              <input
                id="found-location"
                type="text"
                list="campus-locations-found"
                className="form-control"
                placeholder="e.g. Main Library Reading Room"
                value={formData.found_location}
                onChange={(e) => setFormData({ ...formData, found_location: e.target.value })}
                required
              />
              <datalist id="campus-locations-found">
                {CAMPUS_LOCATIONS.map((loc) => (
                  <option key={loc} value={loc} />
                ))}
              </datalist>
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="finder-contact">Finder Contact Details (kept private) *</label>
              <input
                id="finder-contact"
                type="text"
                className="form-control"
                placeholder="Email or campus desk drop-off info"
                value={formData.finder_contact}
                onChange={(e) => setFormData({ ...formData, finder_contact: e.target.value })}
                required
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="found-desc">Description *</label>
              <textarea
                id="found-desc"
                className="form-control"
                placeholder="Describe visible details (color, brand, condition). Hold back one tiny detail if helpful for verification."
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                required
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="found-image">Upload Item Image (PNG, JPG, WEBP, GIF — max 5 MB)</label>
              <label htmlFor="found-image" className="upload-dropzone">
                <Upload size={26} color="#2563eb" style={{ marginInline: "auto", marginBottom: "8px" }} />
                <div style={{ fontWeight: 600, color: "var(--primary-dark)" }}>
                  {imageFile ? imageFile.name : "Click to upload a photo of the found item"}
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginTop: "4px" }}>
                  Analyzed by SmartFind Image Intelligence Agent
                </div>
                <input
                  id="found-image"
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
            {submitting ? "Submitting & Running AI Match Scan..." : "Submit Found Item Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
