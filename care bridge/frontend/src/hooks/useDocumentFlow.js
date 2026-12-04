import { useCallback, useState } from "react";
import { api } from "../lib";

const ALLOWED = [".pdf", ".png", ".jpg", ".jpeg"];
const MAX_UPLOAD_BYTES = 15 * 1024 * 1024; // 15 MB

function planFrom(carePlan = {}) {
  return {
    medicines: (carePlan.medicines || []).map((m) => ({
      name: m.name || "",
      dosage: m.dosage || "",
      schedule: m.schedule || "",
      duration: m.duration || "",
    })),
    followups: (carePlan.followups || []).map((f) => ({
      title: f.title || "",
      date: f.date && f.date !== "None" ? f.date : "",
    })),
    instructions: carePlan.instructions || [],
  };
}

export function useDocumentFlow({ user, t, notify, reload, errorText }) {
  const [analysis, setAnalysis] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null); // { name, size }
  const [uploadError, setUploadError] = useState("");
  const [plan, setPlan] = useState({ medicines: [], followups: [], instructions: [] });
  const [saving, setSaving] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [viewing, setViewing] = useState(null);
  const [draftText, setDraftText] = useState("");
  const [reanalyzing, setReanalyzing] = useState(false);

  const reset = useCallback(() => {
    setAnalysis(null);
    setUploading(false);
    setSelectedFile(null);
    setUploadError("");
    setPlan({ medicines: [], followups: [], instructions: [] });
    setSaving(false);
    setConfirmed(false);
    setViewing(null);
    setDraftText("");
    setReanalyzing(false);
  }, []);

  async function upload(file) {
    if (!file || uploading) return;

    setUploadError("");
    setSelectedFile({ name: file.name, size: file.size });

    const lower = file.name.toLowerCase();
    if (!ALLOWED.some((ext) => lower.endsWith(ext))) {
      const msg = t("docs.badPdf");
      setUploadError(msg);
      notify(msg, "error");
      return;
    }

    if (file.size === 0) {
      const msg = t("docs.emptyFile");
      setUploadError(msg);
      notify(msg, "error");
      return;
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      const msg = t("docs.tooLarge");
      setUploadError(msg);
      notify(msg, "error");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      setUploading(true);
      setAnalysis(null);
      setViewing(null);
      setConfirmed(false);
      setPlan({ medicines: [], followups: [], instructions: [] });

      const data = await api(`/documents/upload/${user.id}`, { method: "POST", body: formData });

      setAnalysis(data);
      setDraftText(data.extracted_text || "");
      setPlan(planFrom(data.care_plan));
      await reload();
    } catch (err) {
      const msg = errorText(err);
      setUploadError(msg);
      notify(msg, "error");
    } finally {
      setUploading(false);
    }
  }

  async function confirm() {
    if (!analysis?.document_id) {
      notify(t("docs.uploadFirst"), "error");
      return;
    }
    if (plan.medicines.some((m) => !m.name.trim())) {
      notify(t("docs.needMedName"), "error");
      return;
    }
    if (plan.followups.some((f) => !f.title.trim())) {
      notify(t("docs.needFuName"), "error");
      return;
    }

    try {
      setSaving(true);
      await api(`/documents/confirm/${analysis.document_id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          medicines: plan.medicines.map((m) => ({
            name: m.name.trim(),
            dosage: m.dosage.trim(),
            schedule: [m.schedule.trim(), m.duration.trim()].filter(Boolean).join(" · "),
          })),
          followups: plan.followups.map((f) => ({ title: f.title.trim(), date: f.date.trim() })),
        }),
      });
      setConfirmed(true);
      notify(t("docs.savedToast"));
      await reload();
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setSaving(false);
    }
  }

  async function reanalyze(documentId, text) {
    try {
      setReanalyzing(true);
      const data = await api(`/documents/reanalyze/${documentId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      return data;
    } catch (err) {
      notify(errorText(err), "error");
      return null;
    } finally {
      setReanalyzing(false);
    }
  }

  async function reanalyzeUpload() {
    const data = await reanalyze(analysis.document_id, draftText);
    if (!data) return;
    setAnalysis((prev) => ({ ...prev, ...data }));
    setPlan(planFrom(data.care_plan));
    setConfirmed(false);
  }

  async function reanalyzeViewing() {
    const data = await reanalyze(viewing.id, viewing.text);
    if (!data) return;
    setViewing((v) => ({ ...v, explanation: data.explanation, quality: data.ocr_quality, text: data.extracted_text }));
  }

  const setViewingText = (text) => setViewing((v) => ({ ...v, text }));

  async function openExisting(doc) {
    try {
      const data = await api(`/documents/explain/${doc.id}`);
      setViewing({
        id: data.document_id,
        filename: data.filename,
        explanation: data.explanation,
        text: data.extracted_text || "",
        quality: data.ocr_quality,
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  const editMed = (i, field, value) =>
    setPlan((p) => ({ ...p, medicines: p.medicines.map((m, n) => (n === i ? { ...m, [field]: value } : m)) }));
  const removeMed = (i) => setPlan((p) => ({ ...p, medicines: p.medicines.filter((_, n) => n !== i) }));
  const addMed = () =>
    setPlan((p) => ({ ...p, medicines: [...p.medicines, { name: "", dosage: "", schedule: "", duration: "" }] }));

  const editFu = (i, field, value) =>
    setPlan((p) => ({ ...p, followups: p.followups.map((f, n) => (n === i ? { ...f, [field]: value } : f)) }));
  const removeFu = (i) => setPlan((p) => ({ ...p, followups: p.followups.filter((_, n) => n !== i) }));
  const addFu = () => setPlan((p) => ({ ...p, followups: [...p.followups, { title: "", date: "" }] }));

  return {
    analysis, uploading, selectedFile, uploadError, plan, saving, confirmed, viewing, setViewing,
    draftText, setDraftText, reanalyzing, reanalyzeUpload, reanalyzeViewing, setViewingText,
    upload, confirm, openExisting, editMed, removeMed, addMed, editFu, removeFu, addFu, reset,
  };
}
