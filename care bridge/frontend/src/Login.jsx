import { useRef, useState } from "react";
import { api } from "./lib";
import { LanguageSwitch } from "./i18n";
import { useLang } from "./useLang";
import {
  AlertCircleIcon,
  BrandCrossIcon,
  CalendarIcon,
  CheckCircleIcon,
  EyeIcon,
  EyeOffIcon,
  FileTextIcon,
  HeartPulseIcon,
  ShieldCheckIcon,
  UsersIcon,
} from "./components/Icons";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function Login({ onLogin }) {
  const { t } = useLang();
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState("patient");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const submittingRef = useRef(false);

  function switchMode(next) {
    if (submittingRef.current) return;
    setMode(next);
    setError("");
    setSuccess("");
    setPassword("");
    setName("");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (submittingRef.current || loading) return;

    setError("");
    setSuccess("");

    const trimmedEmail = email.trim();
    const trimmedName = name.trim();

    if (mode === "signup" && !trimmedName) {
      setError(t("login.nameRequired"));
      return;
    }
    if (!EMAIL_RE.test(trimmedEmail)) {
      setError(t("login.invalidEmail"));
      return;
    }
    if (password.length < 6) {
      setError(t("login.shortPassword"));
      return;
    }

    submittingRef.current = true;
    setLoading(true);

    try {
      const json = { "Content-Type": "application/json" };

      if (mode === "signup") {
        await api("/auth/signup", {
          method: "POST",
          headers: json,
          body: JSON.stringify({
            name: trimmedName,
            email: trimmedEmail.toLowerCase(),
            password,
            role,
          }),
        });
        setSuccess(t("login.created"));
        setMode("login");
        setName("");
        setEmail(trimmedEmail.toLowerCase());
      } else {
        const data = await api("/auth/login", {
          method: "POST",
          headers: json,
          body: JSON.stringify({
            email: trimmedEmail,
            password,
          }),
        });
        if (!data?.access_token || !data?.user) {
          throw new Error("generic");
        }
        localStorage.setItem("carebridge_token", data.access_token);
        localStorage.setItem("carebridge_user", JSON.stringify(data.user));
        onLogin(data.user);
      }
    } catch (err) {
      if (err?.message === "network") setError(t("common.errorNetwork"));
      else if (err?.message === "timeout") setError(t("common.errorTimeout"));
      else if (err?.message === "server") setError(t("common.errorServer"));
      else if (mode === "login") {
        setError(
          err?.status === 401
            ? t("login.invalid")
            : err?.message === "generic"
            ? t("common.errorGeneric")
            : err?.message || t("common.errorGeneric")
        );
      } else {
        setError(
          err?.message === "generic"
            ? t("login.signupFailed")
            : err?.message || t("login.signupFailed")
        );
      }
    } finally {
      submittingRef.current = false;
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-side">
        <div className="auth-brand">
          <div className="logo-icon">
            <BrandCrossIcon size={20} />
          </div>
          <div>
            <span>{t("app.name")}</span>
            <p className="auth-brand-sub">{t("app.tagline")}</p>
          </div>
        </div>

        <div className="auth-hero-copy">
          <h1>{t("login.tagline")}</h1>
        </div>

        <ul className="auth-feature-list">
          <li>
            <span className="auth-feature-icon"><FileTextIcon size={18} /></span>
            <span>{t("login.feature1")}</span>
          </li>
          <li>
            <span className="auth-feature-icon"><CalendarIcon size={18} /></span>
            <span>{t("login.feature2")}</span>
          </li>
          <li>
            <span className="auth-feature-icon"><UsersIcon size={18} /></span>
            <span>{t("login.feature3")}</span>
          </li>
        </ul>
      </div>

      <div className="auth-main">
        <div className="auth-card">
          <div className="auth-top-bar">
            <div className="auth-mobile-brand">
              <div className="logo-icon logo-icon-sm">
                <BrandCrossIcon size={16} />
              </div>
              <span>{t("app.name")}</span>
            </div>
            <LanguageSwitch />
          </div>

          <div className="auth-heading">
            <h2>{mode === "login" ? t("login.login") : t("login.signup")}</h2>
            <p className="auth-subtitle">{t("app.tagline")}</p>
          </div>

          <div className="auth-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={mode === "login" ? "auth-tab active" : "auth-tab"}
              onClick={() => switchMode("login")}
              disabled={loading}
            >
              {t("login.login")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "signup"}
              className={mode === "signup" ? "auth-tab active" : "auth-tab"}
              onClick={() => switchMode("signup")}
              disabled={loading}
            >
              {t("login.signup")}
            </button>
          </div>

          <form onSubmit={handleSubmit} noValidate>
            {mode === "signup" && (
              <label className="field">
                <span>{t("login.fullName")}</span>
                <input
                  type="text"
                  placeholder={t("login.enterName")}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  autoComplete="name"
                  disabled={loading}
                />
              </label>
            )}

            {mode === "signup" && (
              <div className="field">
                <span>{t("login.accountType")}</span>
                <div className="role-grid">
                  <button
                    type="button"
                    className={role === "patient" ? "role-btn active" : "role-btn"}
                    onClick={() => setRole("patient")}
                    disabled={loading}
                  >
                    <HeartPulseIcon size={17} />
                    <span>{t("login.patient")}</span>
                  </button>
                  <button
                    type="button"
                    className={role === "caregiver" ? "role-btn active" : "role-btn"}
                    onClick={() => setRole("caregiver")}
                    disabled={loading}
                  >
                    <UsersIcon size={17} />
                    <span>{t("login.caregiver")}</span>
                  </button>
                </div>
              </div>
            )}

            <label className="field">
              <span>{t("login.email")}</span>
              <input
                type="email"
                placeholder={t("login.enterEmail")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                disabled={loading}
              />
            </label>

            <label className="field">
              <span>{t("login.password")}</span>
              <div className="password-wrap">
                <input
                  type={showPassword ? "text" : "password"}
                  placeholder={t("login.enterPassword")}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={6}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  disabled={loading}
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? t("login.hidePassword") : t("login.showPassword")}
                  tabIndex={-1}
                >
                  {showPassword ? <EyeOffIcon size={17} /> : <EyeIcon size={17} />}
                </button>
              </div>
            </label>

            {error && (
              <div className="auth-error" role="alert">
                <AlertCircleIcon size={17} className="inline-icon" />
                <span>{error}</span>
              </div>
            )}
            {success && (
              <div className="auth-success" role="status">
                <CheckCircleIcon size={17} className="inline-icon" />
                <span>{success}</span>
              </div>
            )}

            <button className="btn btn-primary btn-lg btn-block" type="submit" disabled={loading}>
              {loading
                ? mode === "login"
                  ? t("login.wait")
                  : t("login.creatingWait")
                : mode === "login"
                ? t("login.loginBtn")
                : t("login.createBtn")}
            </button>
          </form>

          <div className="security-note">
            <span className="security-note-icon">
              <ShieldCheckIcon size={16} />
            </span>
            <div>
              <strong>{t("login.secureTitle")}</strong>
              <p>{t("login.secureDesc")}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Login;
