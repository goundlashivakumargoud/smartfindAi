import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Upload, AlertCircle, CheckCircle2, Sparkles, Mic, MapPin, AlertTriangle } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { useVoiceInput } from "../hooks/useVoiceInput";
import { CAMPUS_LOCATIONS, ITEM_CATEGORIES } from "../constants";
import CampusMapPicker from "../components/CampusMapPicker";

export default function ReportLostPage() {
  const { user, refreshNotificationsCount } = useAuth();
  const { language, t } = useLanguage();
  const [searchParams] = useSearchParams();

  const [formData, setFormData] = useState({
    item_name: "",
    category: ITEM_CATEGORIES[0],
    description: "",
    lost_date: new Date().toISOString().slice(0, 10),
    lost_location: searchParams.get("location") || "",
    location_id: searchParams.get("locationId") || "",
    contact_email: user?.email || "",
  });
  const [imageFile, setImageFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [aiRecognition, setAiRecognition] = useState(null);
  const [analyzingImg, setAnalyzingImg] = useState(false);
  const [showMap, setShowMap] = useState(false);
  const [duplicates, setDuplicates] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const { supported: voiceSupported, listening, error: voiceErr, startListening } = useVoiceInput(
    language,
    (transcript) => {
      setFormData((prev) => ({
        ...prev,
        description: prev.description ? `${prev.description} ${transcript}` : transcript,
      }));
    }
  );

  const handleImageChange = async (e) => {
    const file = e.target.files?.[0];
    setError("");
    setAiRecognition(null);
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

    setAnalyzingImg(true);
    try {
      const fd = new FormData();
      fd.append("image", file);
      const aiRes = await apiRequest("/api/ai/analyze-image", { method: "POST", body: fd });
      setAiRecognition(aiRes);
    } catch {
      // Non-blocking: submission will still run server-side analysis
    } finally {
      setAnalyzingImg(false);
    }
  };

  const applyAiSuggestion = () => {
    if (!aiRecognition) return;
    setFormData((prev) => ({
      ...prev,
      item_name: prev.item_name || aiRecognition.suggested_title || "",
      category: ITEM_CATEGORIES.includes(aiRecognition.suggested_category)
        ? aiRecognition.suggested_category
        : prev.category,
    }));
  };

  const submitReport = async (forceSubmit = false) => {
    setError("");
    setResult(null);
    setSubmitting(true);

    try {
      const payload = new FormData();
      Object.entries(formData).forEach(([k, v]) => payload.append(k, v));
      if (forceSubmit) payload.append("force_submit", "true");
      if (imageFile) payload.append("image", imageFile);

      const data = await apiRequest("/api/lost-items", {
        method: "POST",
        body: payload,
      });
      setDuplicates([]);
      setResult(data);
      refreshNotificationsCount();
      setFormData({
        item_name: "",
        category: ITEM_CATEGORIES[0],
        description: "",
        lost_date: new Date().toISOString().slice(0, 10),
        lost_location: "",
        location_id: "",
        contact_email: user?.email || "",
      });
      setImageFile(null);
      setPreviewUrl("");
      setAiRecognition(null);
    } catch (err) {
      if (err.message.toLowerCase().includes("similar lost item")) {
        // Re-fetch with fetch directly if we need duplicate list, or handle cleanly:
        try {
          const payload = new FormData();
          Object.entries(formData).forEach(([k, v]) => payload.append(k, v));
          if (imageFile) payload.append("image", imageFile);
          const rawResp = await fetch("/api/lost-items", {
            method: "POST",
            headers: localStorage.getItem("smartfind_token")
              ? { Authorization: `Bearer ${localStorage.getItem("smartfind_token")}` }
              : undefined,
            body: payload,
          });
          const rawJson = await rawResp.json();
          if (rawJson.duplicates?.length) {
            setDuplicates(rawJson.duplicates);
          }
        } catch {
          // ignore
        }
      }
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    submitReport(false);
  };

  return (
    <div className="container page-section">
      <div className="form-card">
        <div style={{ marginBottom: "22px" }}>
          <span className="badge badge-lost" style={{ marginBottom: "10px" }}>Lost Item Report</span>
          <h1 className="section-title">{t("report_lost_title")}</h1>
          <p className="section-subtitle">
            Upload a photo for AI recognition, dictate details by voice, or pick a building on the Campus Map.
          </p>
        </div>

        {(error || voiceErr) && (
          <div className="alert alert-danger">
            <AlertCircle size={18} />
            <span>{error || voiceErr}</span>
          </div>
        )}

        {duplicates.length > 0 && (
          <div className="alert alert-warning" style={{ flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
              <AlertTriangle size={18} /> Possible Duplicate Report Detected
            </div>
            <div style={{ display: "grid", gap: 6, width: "100%" }}>
              {duplicates.map((d) => (
                <div key={d.id} style={{ background: "var(--bg-surface)", padding: "8px 12px", borderRadius: 8, fontSize: "0.86rem" }}>
                  <Link to={`/items/lost/${d.id}`} style={{ fontWeight: 700, color: "var(--primary-dark)" }}>
                    #{d.id} {d.item_name} ({d.similarity_score}% similar)
                  </Link>
                  <div style={{ color: "var(--text-muted)" }}>{d.location} &bull; {d.date}</div>
                </div>
              ))}
            </div>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => submitReport(true)} disabled={submitting}>
              Submit Anyway (Not a Duplicate)
            </button>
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
            <div className="form-group full-width">
              <label className="form-label" htmlFor="lost-image">Upload Item Image (Optional — AI Recognition runs automatically)</label>
              <label htmlFor="lost-image" className="upload-dropzone">
                <Upload size={26} color="#2563eb" style={{ marginInline: "auto", marginBottom: "8px" }} />
                <div style={{ fontWeight: 600, color: "var(--primary-dark)" }}>
                  {imageFile ? imageFile.name : "Click to choose a photo (PNG, JPG, WEBP, GIF — max 5 MB)"}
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

              {analyzingImg && (
                <div className="alert alert-info" style={{ marginTop: 10, marginBottom: 0 }}>
                  Running Image Recognition Agent...
                </div>
              )}

              {aiRecognition && (
                <div className="alert alert-info" style={{ marginTop: 10, marginBottom: 0, flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%", flexWrap: "wrap", gap: 8 }}>
                    <strong><Sparkles size={15} style={{ verticalAlign: "text-bottom" }} /> AI Image Recognition ({aiRecognition.analysis_mode})</strong>
                    <button type="button" className="btn btn-primary btn-sm" onClick={applyAiSuggestion}>
                      Apply Suggested Title &amp; Category
                    </button>
                  </div>
                  <div style={{ fontSize: "0.86rem" }}>{aiRecognition.visual_summary}</div>
                  <div style={{ fontSize: "0.82rem" }}>
                    Suggested: <strong>{aiRecognition.suggested_title}</strong> ({aiRecognition.suggested_category})
                  </div>
                </div>
              )}
            </div>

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
              <div style={{ display: "flex", gap: 8 }}>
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
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setShowMap((s) => !s)}
                  title="Pick from Campus Map"
                >
                  <MapPin size={15} /> Map
                </button>
              </div>
              <datalist id="campus-locations-lost">
                {CAMPUS_LOCATIONS.map((loc) => (
                  <option key={loc} value={loc} />
                ))}
              </datalist>
            </div>

            {showMap && (
              <div className="form-group full-width">
                <CampusMapPicker
                  selectedId={formData.location_id}
                  selectedName={formData.lost_location}
                  onSelect={(b) => {
                    setFormData((prev) => ({ ...prev, lost_location: b.name, location_id: b.id }));
                    setShowMap(false);
                  }}
                />
              </div>
            )}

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
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <label className="form-label" htmlFor="lost-desc">Item Description *</label>
                {voiceSupported && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={startListening}
                    style={listening ? { borderColor: "#ef4444", color: "#ef4444" } : undefined}
                  >
                    <Mic size={14} /> {listening ? "Listening..." : "Dictate Description"}
                  </button>
                )}
              </div>
              <textarea
                id="lost-desc"
                className="form-control"
                placeholder="Describe color, brand, size, stickers, scratches, or accessories. Do NOT enter passwords, PINs, or ID numbers."
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                required
              />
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
