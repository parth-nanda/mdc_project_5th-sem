import { useEffect, useRef, useState } from "react";
import { initials } from "../lib";
import { ChevronDownIcon, LogOutIcon } from "./Icons";

/** Header profile: shows who is logged in, with a menu (details + sign out). */
export default function ProfileMenu({ app, onLogout }) {
  const { t, user, patient, authorizedPatients, selectedPatientId } = app;
  const [open, setOpen] = useState(false);
  const box = useRef(null);

  const isCaregiver = user.role === "caregiver";
  const roleLabel = isCaregiver ? t("common.role.caregiver") : t("common.role.patient");
  const watching = isCaregiver
    ? authorizedPatients.find((p) => p.patient_id === selectedPatientId)?.name || patient?.name
    : null;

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

  return (
    <div className="profile-menu" ref={box}>
      <button
        type="button"
        className="profile profile-btn"
        aria-expanded={open}
        aria-label={`${t("profile.account")}: ${user.name}`}
        onClick={() => setOpen((v) => !v)}
      >
        <span className="avatar">{initials(user.name)}</span>
        <span className="profile-text">
          <strong>{user.name}</strong>
          <p>{roleLabel}</p>
        </span>
        <span className="profile-caret" aria-hidden="true">
          <ChevronDownIcon size={14} />
        </span>
      </button>

      {open && (
        <div className="profile-pop" role="dialog" aria-label={t("profile.account")}>
          <div className="profile-card">
            <span className="avatar avatar-lg">{initials(user.name)}</span>
            <div>
              <strong>{user.name}</strong>
              {user.email && <p className="profile-email">{user.email}</p>}
              <span className="role-tag">{roleLabel}</span>
            </div>
          </div>

          {watching && (
            <p className="profile-row">
              <span>{t("profile.viewing")}</span>
              <strong>{watching}</strong>
            </p>
          )}

          <button
            type="button"
            className="profile-logout"
            onClick={() => {
              setOpen(false);
              onLogout();
            }}
          >
            <LogOutIcon size={16} />
            <span>{t("common.logout")}</span>
          </button>
        </div>
      )}
    </div>
  );
}
