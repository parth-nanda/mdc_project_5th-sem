import { useEffect, useMemo, useRef, useState } from "react";
import { formatDate } from "../lib";
import {
  AlertTriangleIcon,
  BellIcon,
  CalendarIcon,
  CheckCircleIcon,
  FileTextIcon,
  PillIcon,
  UserCheckIcon,
} from "./Icons";

const PAGE_FOR_ALERT = { recovery: "Recovery", medication: "Medicines", followups: "Follow-ups" };

function daysUntil(value) {
  if (!value) return null;
  const target = new Date(`${String(value).slice(0, 10)}T00:00:00`);
  if (Number.isNaN(target.getTime())) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((target - today) / 86400000);
}

function readSet(key) {
  try {
    return new Set(JSON.parse(localStorage.getItem(key)) || []);
  } catch {
    return new Set();
  }
}

/** Bell icon + dropdown. Notifications are built from live care data. */
export default function Notifications({ app }) {
  const { t, lang, user, agents, medicines, followups, documents, caregiverRequests, go } = app;
  const storageKey = `carebridge_read_${user?.id || "x"}`;
  const [open, setOpen] = useState(false);
  const [read, setRead] = useState(() => readSet(storageKey));
  const box = useRef(null);
  const isPatient = user?.role !== "caregiver";

  const items = useMemo(() => {
    const list = [];

    if (isPatient && caregiverRequests?.length > 0) {
      caregiverRequests.forEach((req) => {
        list.push({
          id: `cgreq:${req.request_id}`,
          tone: "amber",
          icon: <UserCheckIcon size={16} />,
          text: t("notif.cgRequest", { name: req.caregiver_name }),
          page: "Dashboard",
        });
      });
    }

    agents.alerts.forEach((code) =>
      list.push({
        id: `alert:${code}`,
        tone: "red",
        icon: <AlertTriangleIcon size={16} />,
        text: t(`alert.${code}`),
        page: PAGE_FOR_ALERT[code],
      })
    );

    const pendingMeds = medicines.filter((m) => !m.taken);
    if (pendingMeds.length > 0) {
      list.push({
        id: `meds:${pendingMeds.map((m) => m.id).join(",")}`,
        tone: "amber",
        icon: <PillIcon size={16} />,
        text: t("notif.meds", { n: pendingMeds.length }),
        page: "Medicines",
      });
    }

    followups
      .filter((f) => !f.completed && f.date)
      .forEach((f) => {
        const d = daysUntil(f.date);
        if (d === null || d > 7) return;
        const when =
          d < 0
            ? null
            : d === 0
            ? t("notif.today")
            : d === 1
            ? t("notif.tomorrow")
            : t("notif.inDays", { n: d });
        list.push({
          id: `fu:${f.id}:${d < 0 ? "late" : "soon"}`,
          tone: d < 0 ? "red" : "amber",
          icon: <CalendarIcon size={16} />,
          text:
            d < 0
              ? t("notif.overdue", { title: f.title, date: formatDate(f.date, lang) })
              : t("notif.apptSoon", { title: f.title, when }),
          page: "Follow-ups",
        });
      });

    if (isPatient && documents?.length > 0) {
      const latest = documents[0];
      list.push({
        id: `doc:${latest.id}`,
        tone: "green",
        icon: <FileTextIcon size={16} />,
        text: t("notif.reportRead", { name: latest.filename }),
        page: "Documents",
      });
    }

    return list;
  }, [agents.alerts, caregiverRequests, medicines, followups, documents, isPatient, lang, t]);

  const unread = items.filter((item) => !read.has(item.id));

  function persist(next) {
    setRead(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify([...next]));
    } catch {
      /* ignore storage unavailable */
    }
  }

  function openItem(item) {
    persist(new Set(read).add(item.id));
    if (item.page && isPatient) go(item.page);
    setOpen(false);
  }

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (box.current && !box.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const hasRed = unread.some((item) => item.tone === "red");

  return (
    <div className="notif" ref={box}>
      <button
        type="button"
        className={`bell ${hasRed ? "has-alert" : ""}`}
        aria-label={t("notif.title")}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <BellIcon size={19} />
        {unread.length > 0 && <span className="bell-badge">{unread.length}</span>}
      </button>

      {open && (
        <div className="notif-pop" role="dialog" aria-label={t("notif.title")}>
          <div className="notif-head">
            <strong>{t("notif.title")}</strong>
            {unread.length > 0 && (
              <button
                type="button"
                className="btn-link"
                onClick={() => persist(new Set([...read, ...items.map((i) => i.id)]))}
              >
                {t("notif.markAll")}
              </button>
            )}
          </div>

          {items.length === 0 ? (
            <p className="notif-empty">
              <CheckCircleIcon size={18} className="inline-icon" />
              <span>{t("notif.empty")}</span>
            </p>
          ) : (
            <ul className="notif-list">
              {items.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    className={`notif-item tone-${item.tone} ${read.has(item.id) ? "is-read" : ""}`}
                    onClick={() => openItem(item)}
                  >
                    <span className="notif-icon" aria-hidden="true">
                      {item.icon}
                    </span>
                    <span className="notif-text">{item.text}</span>
                    {!read.has(item.id) && <i className="notif-dot" aria-hidden="true" />}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
