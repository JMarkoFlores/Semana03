// =============================================================================
// frontend/react/App.js  —  Punto de entrada React  |  triage-ia
// =============================================================================
// Gestiona autenticación con localStorage (Basic Auth base64) y monta
// las rutas protegidas con React Router v6.
// =============================================================================

import React, { useCallback, useEffect, useState } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import DashboardOperativo from "./src/components/DashboardOperativo";
import DashboardGestion from "./src/components/DashboardGestion";
import {
  clearCredentials,
  getCredentials,
  isAuthenticated,
  login,
} from "./src/services/api";

// ===========================================================================
// PANTALLA DE LOGIN
// ===========================================================================
function LoginPage({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password) {
      setError("Completa los dos campos.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await login(email.trim(), password);
      onLogin();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={loginStyles.bg}>
      <div style={loginStyles.card}>
        <div style={loginStyles.logo}>🏥</div>
        <h1 style={loginStyles.title}>Triaje Clínico IA</h1>
        <p style={loginStyles.sub}>
          Sistema de triaje asistido por inteligencia artificial
        </p>

        {error && <div style={loginStyles.error}>{error}</div>}

        <form onSubmit={handleSubmit}>
          <label style={loginStyles.label}>Correo electrónico</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="medico@hospital.com"
            style={loginStyles.input}
            autoFocus
          />
          <label style={loginStyles.label}>Contraseña</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            style={loginStyles.input}
          />
          <button type="submit" disabled={loading} style={loginStyles.btn}>
            {loading ? "Verificando…" : "Ingresar"}
          </button>
        </form>

        <p
          style={{
            textAlign: "center",
            fontSize: 11,
            color: "#9CA3AF",
            marginTop: 24,
          }}
        >
          Acceso restringido al personal autorizado
        </p>
      </div>
    </div>
  );
}

const loginStyles = {
  bg: {
    minHeight: "100vh",
    background: "linear-gradient(135deg,#1E3A5F 0%,#2563EB 100%)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
  },
  card: {
    background: "white",
    borderRadius: 16,
    padding: "40px 36px",
    width: 380,
    boxShadow: "0 20px 60px rgba(0,0,0,0.25)",
  },
  logo: { fontSize: 52, textAlign: "center", marginBottom: 8 },
  title: {
    textAlign: "center",
    fontSize: 22,
    fontWeight: 700,
    color: "#111827",
    margin: 0,
  },
  sub: {
    textAlign: "center",
    fontSize: 13,
    color: "#6B7280",
    margin: "6px 0 24px",
  },
  error: {
    background: "#FEF2F2",
    color: "#DC2626",
    borderRadius: 8,
    padding: "10px 14px",
    fontSize: 13,
    marginBottom: 16,
    border: "1px solid #FECACA",
  },
  label: {
    display: "block",
    fontSize: 13,
    fontWeight: 600,
    color: "#374151",
    marginBottom: 4,
  },
  input: {
    width: "100%",
    padding: "10px 12px",
    border: "1px solid #D1D5DB",
    borderRadius: 8,
    fontSize: 14,
    marginBottom: 16,
    boxSizing: "border-box",
    outline: "none",
  },
  btn: {
    width: "100%",
    padding: "11px",
    background: "#2563EB",
    color: "white",
    border: "none",
    borderRadius: 8,
    fontSize: 15,
    fontWeight: 600,
    cursor: "pointer",
  },
};

// ===========================================================================
// LAYOUT PRINCIPAL (sidebar + contenido)
// ===========================================================================
function Layout({ onLogout }) {
  const location = useLocation();

  const navLinks = [
    { to: "/", label: "📊 Dashboard Operativo", exact: true },
    { to: "/gestion", label: "📈 Dashboard de Gestión", exact: false },
  ];

  return (
    <div style={layout.root}>
      {/* Sidebar */}
      <aside style={layout.sidebar}>
        <div style={layout.brand}>
          <span style={{ fontSize: 28 }}>🏥</span>
          <div>
            <p style={layout.brandTitle}>Triaje IA</p>
            <p style={layout.brandSub}>Panel de control</p>
          </div>
        </div>

        <nav style={{ flex: 1 }}>
          {navLinks.map((link) => {
            const active = link.exact
              ? location.pathname === link.to
              : location.pathname.startsWith(link.to);
            return (
              <Link key={link.to} to={link.to} style={layout.navLink(active)}>
                {link.label}
              </Link>
            );
          })}
        </nav>

        <button onClick={onLogout} style={layout.logoutBtn}>
          🔒 Cerrar sesión
        </button>
      </aside>

      {/* Contenido */}
      <main style={layout.main}>
        <Routes>
          <Route path="/" element={<DashboardOperativo />} />
          <Route path="/gestion" element={<DashboardGestion />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

const layout = {
  root: { display: "flex", minHeight: "100vh", background: "#F1F5F9" },
  sidebar: {
    width: 220,
    background: "#1E3A5F",
    display: "flex",
    flexDirection: "column",
    padding: "20px 0",
    position: "sticky",
    top: 0,
    height: "100vh",
    flexShrink: 0,
  },
  brand: {
    display: "flex",
    alignItems: "center",
    gap: 10,
    padding: "0 18px 24px",
    borderBottom: "1px solid rgba(255,255,255,0.1)",
  },
  brandTitle: { margin: 0, color: "white", fontWeight: 700, fontSize: 15 },
  brandSub: { margin: 0, color: "rgba(255,255,255,0.5)", fontSize: 11 },
  navLink: (active) => ({
    display: "block",
    padding: "11px 20px",
    margin: "2px 8px",
    borderRadius: 8,
    textDecoration: "none",
    fontSize: 13,
    fontWeight: active ? 600 : 400,
    background: active ? "rgba(255,255,255,0.15)" : "transparent",
    color: active ? "white" : "rgba(255,255,255,0.7)",
    transition: "all 0.15s",
  }),
  main: { flex: 1, overflowY: "auto" },
  logoutBtn: {
    margin: "0 12px",
    padding: "10px 14px",
    background: "rgba(255,255,255,0.08)",
    color: "rgba(255,255,255,0.7)",
    border: "1px solid rgba(255,255,255,0.15)",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 13,
    textAlign: "left",
  },
};

// ===========================================================================
// RUTAS PROTEGIDAS
// ===========================================================================
function ProtectedRoutes({ onLogout }) {
  return (
    <BrowserRouter>
      <Layout onLogout={onLogout} />
    </BrowserRouter>
  );
}

// ===========================================================================
// APP RAÍZ
// ===========================================================================
export default function App() {
  const [authed, setAuthed] = useState(isAuthenticated());

  const handleLogin = useCallback(() => setAuthed(true), []);
  const handleLogout = useCallback(() => {
    clearCredentials();
    setAuthed(false);
  }, []);

  if (!authed) return <LoginPage onLogin={handleLogin} />;
  return <ProtectedRoutes onLogout={handleLogout} />;
}
