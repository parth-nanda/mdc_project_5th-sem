import { useCallback, useEffect, useRef, useState } from "react";
import "./App.css";
import Login from "./Login";
import { useLang, LanguageSwitch } from "./i18n";
import { api, initials, normalizeCoordinator } from "./lib";
import { Toasts } from "./components/common";
import Notifications from "./components/Notifications";
import PatientSwitcher from "./components/PatientSwitcher";
import ProfileMenu from "./components/ProfileMenu";
import Dashboard from "./pages/Dashboard";
import Documents, { useDocumentFlow } from "./pages/Documents";
import Medicines from "./pages/Medicines";
import Recovery from "./pages/Recovery";
import Followups from "./pages/Followups";
import Coordinator from "./pages/Coordinator";
import Caregiver from "./pages/Caregiver";

const PATIENT_PAGES = [
  { id: "Dashboard", icon: "⌂", nav: "nav.dashboard", title: "page.dashboard" },
  { id: "Documents", icon: "📄", nav: "nav.documents", title: "page.documents" },
  { id: "Medicines", icon: "💊", nav: "nav.medicines", title: "page.medicines" },
  { id: "Recovery", icon: "♥", nav: "nav.recovery", title: "page.recovery" },
  { id: "Follow-ups", icon: "📅", nav: "nav.followups", title: "page.followups" },
  { id: "Care Coordinator", icon: "✦", nav: "nav.coordinator", title: "page.coordinator" },
];
const CAREGIVER_PAGES = [
  { id: "Caregiver", icon: "👥", nav: "nav.caregiver", title: "page.caregiver" },
];

function readSavedUser() {
  try {
    if (!localStorage.getItem("carebridge_token")) return null;
    return JSON.parse(localStorage.getItem("carebridge_user")) || null;
  } catch {
    return null;
  }
}

function App() {
  const { t, lang } = useLang();

  const [user, setUser] = useState(readSavedUser);
  const [activePage, setActivePage] = useState(() =>
    readSavedUser()?.role === "caregiver" ? "Caregiver" : "Dashboard"
  );

  const [patient, setPatient] = useState(null);
  const [medicines, setMedicines] = useState([]);
  const [recovery, setRecovery] = useState([]);
  const [followups, setFollowups] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [coordinator, setCoordinator] = useState(null);
  const [coordSource, setCoordSource] = useState("patient");

  const [authorizedPatients, setAuthorizedPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState(null);

  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [menuOpen, setMenuOpen] = useState(false);

  // ---------- helpers ----------
  const toastId = useRef(0);

  const notify = useCallback((message, type = "success") => {
    const id = ++toastId.current;
    setToasts((list) => [...list, { id, message, type }]);
    setTimeout(() => setToasts((list) => list.filter((x) => x.id !== id)), 6000);
  }, []);

  const closeToast = (id) => setToasts((list) => list.filter((x) => x.id !== id));

  function resetAccountData() {
    setPatient(null); setMedicines([]); setRecovery([]); setFollowups([]);
    setDocuments([]); setCoordinator(null); setCoordSource("patient");
    setAuthorizedPatients([]); setSelectedPatientId(null);
    setMenuOpen(false);
  }

  function logout() {
    localStorage.removeItem("carebridge_user");
    localStorage.removeItem("carebridge_token");
    resetAccountData();
    setUser(null);
  }

  const errorText = useCallback(
    (err) => {
      if (err?.message === "network") return t("common.errorNetwork");
      if (err?.status === 401) return t("common.sessionExpired");
      if (!err?.message || err.message === "generic") return t("common.errorGeneric");
      return err.message; // readable message from the server
    },
    [t]
  );

  // ---------- load data ----------
  const loadCaregiverPatient = useCallback(async (patientId) => {
    const data = await api(`/caregiver/patient/${patientId}`);
    setPatient(data.patient || null);
    setMedicines(data.medication?.data || []);
    setRecovery(data.recovery?.data || []);
    setFollowups(data.followups?.data || []);
    setCoordinator(data);
    setCoordSource("caregiver");
  }, []);

  const loadData = useCallback(async () => {
    if (!user?.id) return;

    try {
      setLoading(true);
      const id = user.id;

      if (user.role === "caregiver") {
        const list = await api("/caregiver/patients");
        const patients = list.patients || [];
        setAuthorizedPatients(patients);

        if (patients.length === 0) {
          setPatient(null); setMedicines([]); setRecovery([]); setFollowups([]);
          setCoordinator(null); setSelectedPatientId(null);
          return;
        }

        const current = patients.some((p) => p.patient_id === selectedPatientId)
          ? selectedPatientId
          : patients[0].patient_id;
        setSelectedPatientId(current);
        await loadCaregiverPatient(current);
        return;
      }

      const [p, m, r, f, d, c] = await Promise.all([
        api(`/patients/${id}`),
        api(`/medicines/${id}`),
        api(`/recovery/${id}`),
        api(`/followups/${id}`),
        api(`/documents/${id}`),
        api(`/coordinator/${id}`).catch(() => null),
      ]);

      setPatient(p);
      setMedicines(m.medicines || []);
      setRecovery(r.recovery_data || []);
      setFollowups(f.followups || []);
      setDocuments(d.documents || []);
      setCoordinator(c);
      setCoordSource("patient");
    } catch (err) {
      notify(errorText(err), "error");
      if (err?.status === 401) logout();
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, selectedPatientId, errorText, notify, loadCaregiverPatient]);

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  async function selectCaregiverPatient(patientId) {
    try {
      setLoading(true);
      setSelectedPatientId(patientId);
      await loadCaregiverPatient(patientId);
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setLoading(false);
    }
  }

  async function markTaken(id) {
    try {
      await api(`/medicines/${id}/taken`, { method: "PUT" });
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  async function completeFollowup(id) {
    try {
      await api(`/followups/${id}/complete`, { method: "PUT" });
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  function handleLogin(u) {
    resetAccountData();
    setUser(u);
    setActivePage(u?.role === "caregiver" ? "Caregiver" : "Dashboard");
  }

  const doc = useDocumentFlow({ user: user || {}, t, notify, reload: loadData, errorText });

  if (!user) return <Login onLogin={handleLogin} />;

  const pages = user.role === "caregiver" ? CAREGIVER_PAGES : PATIENT_PAGES;
  const current = pages.find((p) => p.id === activePage) || pages[0];
  const agents = normalizeCoordinator(coordinator, coordSource);

  const go = (id) => { setActivePage(id); setMenuOpen(false); window.scrollTo({ top: 0 }); };

  const app = {
    t, lang, user, patient, medicines, recovery, followups, documents, agents,
    authorizedPatients, selectedPatientId, selectCaregiverPatient,
    go, markTaken, completeFollowup, reload: loadData, notify, errorText, doc,
  };

  const pageMap = {
    Dashboard: <Dashboard app={app} />,
    Documents: <Documents app={app} />,
    Medicines: <Medicines app={app} />,
    Recovery: <Recovery app={app} />,
    "Follow-ups": <Followups app={app} />,
    "Care Coordinator": <Coordinator app={app} />,
    Caregiver: <Caregiver app={app} />,
  };

  return (
    <div className="app">
      {menuOpen && <div className="scrim" onClick={() => setMenuOpen(false)} />}

      {/* ================= SIDEBAR (desktop) / DRAWER (mobile) ================= */}
      <aside className={menuOpen ? "sidebar open" : "sidebar"}>
        <div className="logo">
          <div className="logo-icon">+</div>
          <div>
            <h2>{t("app.name")}</h2>
            <span>{t("app.tagline")}</span>
          </div>
        </div>

        <nav>
          {pages.map((page) => (
            <button key={page.id} type="button"
              className={current.id === page.id ? "nav-item active" : "nav-item"}
              onClick={() => go(page.id)}>
              <span className="nav-icon" aria-hidden="true">{page.icon}</span>
              {t(page.nav)}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="security-box">
            <div className="security-icon">✓</div>
            <div>
              <strong>{t("common.secure")}</strong>
              <p>{t("common.secureNote")}</p>
            </div>
          </div>
          <button type="button" className="logout" onClick={logout}>↪ {t("common.logout")}</button>
        </div>
      </aside>

      {/* ================= MAIN ================= */}
      <main className="main">
        <header className="header">
          <div className="header-left">
            <button type="button" className="menu-btn" onClick={() => setMenuOpen(true)} aria-label="Menu">☰</button>
            <div>
              <p className="welcome-small">{t("common.welcomeBack")}</p>
              <h1>{t(current.title)}</h1>
            </div>
          </div>

          <div className="header-right">
            <LanguageSwitch />
            <PatientSwitcher app={app} />
            <Notifications app={app} />
            <ProfileMenu app={app} onLogout={logout} />
          </div>
        </header>

        {loading && <div className="loading-bar"><span /></div>}

        {pageMap[current.id]}
      </main>

      <Toasts toasts={toasts} onClose={closeToast} />
    </div>
  );
}

export default App;
