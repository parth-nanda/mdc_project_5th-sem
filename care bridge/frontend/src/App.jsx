import { useCallback, useEffect, useRef, useState } from "react";
import "./App.css";
import Login from "./Login";
import { LanguageSwitch } from "./i18n";
import { useLang } from "./useLang";
import { api, normalizeCoordinator } from "./lib";
import { useDocumentFlow } from "./hooks/useDocumentFlow";
import { Toasts } from "./components/common";
import {
  ActivityIcon,
  BrandCrossIcon,
  CalendarIcon,
  FileTextIcon,
  HeartPulseIcon,
  HomeIcon,
  LogOutIcon,
  MenuIcon,
  PillIcon,
  ShieldCheckIcon,
  UsersIcon,
} from "./components/Icons";
import Notifications from "./components/Notifications";
import PatientSwitcher from "./components/PatientSwitcher";
import ProfileMenu from "./components/ProfileMenu";
import Dashboard from "./pages/Dashboard";
import Documents from "./pages/Documents";
import Medicines from "./pages/Medicines";
import Recovery from "./pages/Recovery";
import Followups from "./pages/Followups";
import Coordinator from "./pages/Coordinator";
import Caregiver from "./pages/Caregiver";

const PATIENT_PAGES = [
  { id: "Dashboard", Icon: HomeIcon, nav: "nav.dashboard", title: "page.dashboard" },
  { id: "Documents", Icon: FileTextIcon, nav: "nav.documents", title: "page.documents" },
  { id: "Medicines", Icon: PillIcon, nav: "nav.medicines", title: "page.medicines" },
  { id: "Recovery", Icon: HeartPulseIcon, nav: "nav.recovery", title: "page.recovery" },
  { id: "Follow-ups", Icon: CalendarIcon, nav: "nav.followups", title: "page.followups" },
  { id: "Care Coordinator", Icon: ActivityIcon, nav: "nav.coordinator", title: "page.coordinator" },
];

const CAREGIVER_PAGES = [
  { id: "Caregiver", Icon: UsersIcon, nav: "nav.caregiver", title: "page.caregiver" },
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

  // Caregiver & access-approval state
  const [authorizedPatients, setAuthorizedPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState(null);
  const [allPatients, setAllPatients] = useState([]);
  const [myRequests, setMyRequests] = useState([]);
  const [caregiverRequests, setCaregiverRequests] = useState([]);
  const [authorizedCaregivers, setAuthorizedCaregivers] = useState([]);

  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [menuOpen, setMenuOpen] = useState(false);

  const toastId = useRef(0);

  const notify = useCallback((message, type = "success") => {
    const id = ++toastId.current;
    setToasts((list) => [...list, { id, message, type }]);
    setTimeout(() => setToasts((list) => list.filter((x) => x.id !== id)), 6000);
  }, []);

  const closeToast = (id) => setToasts((list) => list.filter((x) => x.id !== id));

  const errorText = useCallback(
    (err) => {
      if (err?.message === "network") return t("common.errorNetwork");
      if (err?.message === "timeout") return t("common.errorTimeout");
      if (err?.message === "server") return t("common.errorServer");
      if (err?.status === 401) return t("common.sessionExpired");
      if (!err?.message || err.message === "generic") return t("common.errorGeneric");
      return err.message;
    },
    [t]
  );

  function resetAccountData() {
    setPatient(null);
    setMedicines([]);
    setRecovery([]);
    setFollowups([]);
    setDocuments([]);
    setCoordinator(null);
    setCoordSource("patient");
    setAuthorizedPatients([]);
    setSelectedPatientId(null);
    setAllPatients([]);
    setMyRequests([]);
    setCaregiverRequests([]);
    setAuthorizedCaregivers([]);
    setMenuOpen(false);
    setToasts([]);
  }

  // Forward ref so loadData can reset document state on 401 logout cleanly
  const resetDocRef = useRef(() => {});

  const logout = useCallback(() => {
    localStorage.removeItem("carebridge_user");
    localStorage.removeItem("carebridge_token");
    resetAccountData();
    resetDocRef.current();
    setUser(null);
  }, []);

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
        const [list, pts, sent] = await Promise.all([
          api("/caregiver/patients"),
          api("/patients/").catch(() => []),
          api("/caregiver/my-requests").catch(() => ({ requests: [] })),
        ]);
        const patients = list.patients || [];
        setAuthorizedPatients(patients);
        setAllPatients(Array.isArray(pts) ? pts : []);
        setMyRequests(sent?.requests || []);

        if (patients.length === 0) {
          setPatient(null);
          setMedicines([]);
          setRecovery([]);
          setFollowups([]);
          setCoordinator(null);
          setSelectedPatientId(null);
          return;
        }

        const current = patients.some((p) => p.patient_id === selectedPatientId)
          ? selectedPatientId
          : patients[0].patient_id;
        setSelectedPatientId(current);
        await loadCaregiverPatient(current);
        return;
      }

      const [p, m, r, f, d, c, cgReq, cgAuth] = await Promise.all([
        api(`/patients/${id}`),
        api(`/medicines/${id}`),
        api(`/recovery/${id}`),
        api(`/followups/${id}`),
        api(`/documents/${id}`),
        api(`/coordinator/${id}`).catch(() => null),
        api("/caregiver/requests").catch(() => ({ requests: [] })),
        api("/caregiver/authorized").catch(() => ({ caregivers: [] })),
      ]);

      setPatient(p);
      setMedicines(m.medicines || []);
      setRecovery(r.recovery_data || []);
      setFollowups(f.followups || []);
      setDocuments(d.documents || []);
      setCoordinator(c);
      setCoordSource("patient");
      setCaregiverRequests(cgReq?.requests || []);
      setAuthorizedCaregivers(cgAuth?.caregivers || []);
    } catch (err) {
      notify(errorText(err), "error");
      if (err?.status === 401) logout();
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, selectedPatientId, errorText, notify, loadCaregiverPatient, logout]);

  const doc = useDocumentFlow({ user: user || {}, t, notify, reload: loadData, errorText });

  useEffect(() => {
    resetDocRef.current = doc.reset;
  }, [doc.reset]);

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
      notify(t("meds.takenToast"));
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  async function completeFollowup(id) {
    try {
      await api(`/followups/${id}/complete`, { method: "PUT" });
      notify(t("fu.completedToast"));
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  async function approveCaregiver(requestId) {
    try {
      await api(`/caregiver/approve/${requestId}`, { method: "PUT" });
      notify(t("access.approvedToast"));
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  async function revokeCaregiver(requestId) {
    try {
      await api(`/caregiver/revoke/${requestId}`, { method: "PUT" });
      notify(t("access.revokedToast"));
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  async function requestPatientAccess(patientId) {
    try {
      const res = await api(`/caregiver/request/${patientId}`, { method: "POST" });
      notify(res?.message || "Access request sent.");
      await loadData();
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  function handleLogin(u) {
    resetAccountData();
    doc.reset();
    setUser(u);
    setActivePage(u?.role === "caregiver" ? "Caregiver" : "Dashboard");
  }

  if (!user) return <Login onLogin={handleLogin} />;

  const pages = user.role === "caregiver" ? CAREGIVER_PAGES : PATIENT_PAGES;
  const current = pages.find((p) => p.id === activePage) || pages[0];
  const agents = normalizeCoordinator(coordinator, coordSource);

  const go = (id) => {
    setActivePage(id);
    setMenuOpen(false);
    window.scrollTo({ top: 0 });
  };

  const app = {
    t,
    lang,
    user,
    patient,
    medicines,
    recovery,
    followups,
    documents,
    agents,
    authorizedPatients,
    selectedPatientId,
    selectCaregiverPatient,
    allPatients,
    myRequests,
    caregiverRequests,
    authorizedCaregivers,
    approveCaregiver,
    revokeCaregiver,
    requestPatientAccess,
    go,
    markTaken,
    completeFollowup,
    reload: loadData,
    notify,
    errorText,
    doc,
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

      {/* ================= SIDEBAR ================= */}
      <aside className={menuOpen ? "sidebar open" : "sidebar"}>
        <div className="logo">
          <div className="logo-icon">
            <BrandCrossIcon size={20} />
          </div>
          <div>
            <h2>{t("app.name")}</h2>
            <span>{t("app.tagline")}</span>
          </div>
        </div>

        <nav aria-label="Primary navigation">
          {pages.map((page) => {
            const NavIcon = page.Icon;
            return (
              <button
                key={page.id}
                type="button"
                className={current.id === page.id ? "nav-item active" : "nav-item"}
                onClick={() => go(page.id)}
              >
                <span className="nav-icon" aria-hidden="true">
                  <NavIcon size={18} />
                </span>
                <span>{t(page.nav)}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="security-box">
            <div className="security-icon">
              <ShieldCheckIcon size={16} />
            </div>
            <div>
              <strong>{t("common.secure")}</strong>
              <p>{t("common.secureNote")}</p>
            </div>
          </div>
          <button type="button" className="logout" onClick={logout}>
            <LogOutIcon size={16} />
            <span>{t("common.logout")}</span>
          </button>
        </div>
      </aside>

      {/* ================= MAIN ================= */}
      <main className="main">
        <header className="header">
          <div className="header-left">
            <button
              type="button"
              className="menu-btn"
              onClick={() => setMenuOpen(true)}
              aria-label="Open navigation menu"
            >
              <MenuIcon size={20} />
            </button>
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

        {loading && (
          <div className="loading-bar" aria-label={t("common.loading")}>
            <span />
          </div>
        )}

        {pageMap[current.id]}
      </main>

      <Toasts toasts={toasts} onClose={closeToast} />
    </div>
  );
}

export default App;
