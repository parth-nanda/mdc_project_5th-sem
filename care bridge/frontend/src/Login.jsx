import { useState } from "react";
import { api } from "./lib";
import { useLang, LanguageSwitch } from "./i18n";

function Login({ onLogin }) {
  const { t } = useLang();
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("patient");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function switchMode(next) {
    setMode(next);
    setError("");
    setSuccess("");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      const json = { "Content-Type": "application/json" };

      if (mode === "signup") {
        await api("/auth/signup", {
          method: "POST",
          headers: json,
          body: JSON.stringify({ name, email, password, role }),
        });
        setSuccess(t("login.created"));
        setMode("login");
        setName("");
      } else {
        const data = await api("/auth/login", {
          method: "POST",
          headers: json,
          body: JSON.stringify({ email, password }),
        });
        localStorage.setItem("carebridge_token", data.access_token);
        localStorage.setItem("carebridge_user", JSON.stringify(data.user));
        onLogin(data.user);
      }
    } catch (err) {
      if (err.message === "network") setError(t("common.errorNetwork"));
      else if (mode === "login") setError(err.status === 401 ? t("login.invalid") : err.message === "generic" ? t("common.errorGeneric") : err.message);
      else setError(err.message === "generic" ? t("login.signupFailed") : err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-side">
        <div className="auth-brand">
          <div className="logo-icon">+</div>
          <span>{t("app.name")}</span>
        </div>
        <h1>{t("login.tagline")}</h1>
        <ul>
          <li>📄 {t("login.feature1")}</li>
          <li>💊 {t("login.feature2")}</li>
          <li>👨‍👩‍👧 {t("login.feature3")}</li>
        </ul>
      </div>

      <div className="auth-main">
        <div className="auth-card">
          <div className="auth-lang"><LanguageSwitch /></div>

          <div className="auth-logo">+</div>
          <h2>{t("app.name")}</h2>
          <p className="auth-subtitle">{t("app.tagline")}</p>

          <div className="auth-tabs">
            <button type="button" className={mode === "login" ? "auth-tab active" : "auth-tab"} onClick={() => switchMode("login")}>
              {t("login.login")}
            </button>
            <button type="button" className={mode === "signup" ? "auth-tab active" : "auth-tab"} onClick={() => switchMode("signup")}>
              {t("login.signup")}
            </button>
          </div>

          <form onSubmit={handleSubmit}>
            {mode === "signup" && (
              <label className="field">
                <span>{t("login.fullName")}</span>
                <input type="text" placeholder={t("login.enterName")} value={name}
                  onChange={(e) => setName(e.target.value)} required />
              </label>
            )}

            {mode === "signup" && (
              <div className="field">
                <span>{t("login.accountType")}</span>
                <div className="role-grid">
                  <button type="button" className={role === "patient" ? "role-btn active" : "role-btn"} onClick={() => setRole("patient")}>
                    🧑‍⚕️ {t("login.patient")}
                  </button>
                  <button type="button" className={role === "caregiver" ? "role-btn active" : "role-btn"} onClick={() => setRole("caregiver")}>
                    👨‍👩‍👧 {t("login.caregiver")}
                  </button>
                </div>
              </div>
            )}

            <label className="field">
              <span>{t("login.email")}</span>
              <input type="email" placeholder={t("login.enterEmail")} value={email}
                onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            </label>

            <label className="field">
              <span>{t("login.password")}</span>
              <input type="password" placeholder={t("login.enterPassword")} value={password}
                onChange={(e) => setPassword(e.target.value)} required minLength={6}
                autoComplete={mode === "login" ? "current-password" : "new-password"} />
            </label>

            {error && <div className="auth-error">⚠️ {error}</div>}
            {success && <div className="auth-success">✓ {success}</div>}

            <button className="btn btn-primary btn-lg btn-block" type="submit" disabled={loading}>
              {loading ? t("login.wait") : mode === "login" ? t("login.loginBtn") : t("login.createBtn")}
            </button>
          </form>

          <div className="security-note">
            <span>✓</span>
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
