// =============================================================================
// src/components/DashboardOperativo.js  —  Dashboard del día  |  triage-ia
// =============================================================================
// Muestra: métricas del día, distribución por nivel (dona), estado (barras),
// y tabla interactiva de triajes recientes.
// =============================================================================

import React, { useCallback, useEffect, useState } from "react";
import MetricCard from "./MetricCard";
import { StatusBarChart, TriageLevelPie } from "./Charts";
import {
  agruparPorNivel,
  getTriajes,
  updateTriajeEstado,
} from "../services/api";
import { exportOperativoPDF } from "../utils/pdfReports";

// ---------------------------------------------------------------------------
// Constantes de UI
// ---------------------------------------------------------------------------
const NIVEL_ICON = { 1: "🔴", 2: "🟠", 3: "🟡", 4: "🟢", 5: "🔵" };
const NIVEL_LABEL = {
  1: "Crítico",
  2: "Alto",
  3: "Moderado",
  4: "Menos urgente",
  5: "No urgente",
};
const ESTADOS_OPCIONES = [
  "pendiente",
  "en_atencion",
  "atendido",
  "derivado",
  "alta",
];

const ESTADO_LABEL = {
  pendiente: "Pendiente",
  en_atencion: "En atención",
  atendido: "Atendido",
  derivado: "Derivado",
  alta: "Alta",
};

const ESTADO_BADGE = {
  pendiente: { bg: "#DBEAFE", color: "#1E40AF" },
  en_atencion: { bg: "#FEF9C3", color: "#713F12" },
  atendido: { bg: "#DCFCE7", color: "#166534" },
  derivado: { bg: "#F3E8FF", color: "#6B21A8" },
  alta: { bg: "#F1F5F9", color: "#475569" },
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function today() {
  return new Date().toISOString().split("T")[0];
}

function isToday(fechaStr) {
  return fechaStr && fechaStr.startsWith(today());
}

function computeMetrics(triajes) {
  const hoy = triajes.filter((t) => isToday(t.fecha_triaje));
  const urgentes = hoy.filter((t) => (t.nivel_triaje || 5) <= 2).length;
  const atendidos = hoy.filter((t) => t.estado === "atendido").length;
  const pendientes = hoy.filter((t) => t.estado === "pendiente").length;
  return { total: hoy.length, urgentes, atendidos, pendientes };
}

function groupByEstado(triajes) {
  const map = {};
  triajes.forEach((t) => {
    const e = t.estado || "sin_estado";
    map[e] = (map[e] || 0) + 1;
  });
  return Object.entries(map).map(([estado, total]) => ({ estado, total }));
}

// ===========================================================================
// COMPONENTE PRINCIPAL
// ===========================================================================
export default function DashboardOperativo() {
  const [triajes, setTriajes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [exporting, setExporting] = useState(false);
  const [updatingIds, setUpdatingIds] = useState(new Set());
  const [toast, setToast] = useState(null);

  const showToast = (msg, tipo = "ok") => {
    setToast({ msg, tipo });
    setTimeout(() => setToast(null), 3000);
  };

  const handleEstadoChange = async (triaje_id, nuevoEstado) => {
    if (updatingIds.has(triaje_id)) return;
    setUpdatingIds((prev) => new Set(prev).add(triaje_id));
    try {
      await updateTriajeEstado(triaje_id, nuevoEstado);
      setTriajes((prev) =>
        prev.map((t) =>
          t.id === triaje_id ? { ...t, estado: nuevoEstado } : t,
        ),
      );
      showToast(`Estado actualizado a "${ESTADO_LABEL[nuevoEstado]}"`, "ok");
    } catch (err) {
      showToast(err.message || "Error al actualizar", "err");
    } finally {
      setUpdatingIds((prev) => {
        const s = new Set(prev);
        s.delete(triaje_id);
        return s;
      });
    }
  };

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Trae los 200 triajes más recientes
      const data = await getTriajes({ limite: 200 });
      setTriajes(Array.isArray(data.datos) ? data.datos : []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    // Auto-refresh cada 90 segundos
    const id = setInterval(fetchData, 90_000);
    return () => clearInterval(id);
  }, [fetchData]);

  // Solo triajes del día para las métricas y gráficos
  const triajsHoy = triajes.filter((t) => isToday(t.fecha_triaje));
  const metrics = computeMetrics(triajes);
  const distNivel = agruparPorNivel(triajsHoy);
  const distEstado = groupByEstado(triajsHoy);

  // Filtro de búsqueda en la tabla
  const filtrados = triajsHoy.filter((t) => {
    const q = search.toLowerCase();
    return (
      !q ||
      (t.paciente_nombres_apellidos || "").toLowerCase().includes(q) ||
      (t.motivo_consulta || "").toLowerCase().includes(q) ||
      (t.estado || "").toLowerCase().includes(q)
    );
  });

  if (error) {
    return (
      <div style={styles.errorBox}>
        <span style={{ fontSize: 24 }}>⚠️</span>
        <p style={{ margin: "8px 0 12px" }}>{error}</p>
        <button style={styles.btnPrimary} onClick={fetchData}>
          Reintentar
        </button>
      </div>
    );
  }

  return (
    <div style={styles.page}>
      {toast && (
        <div
          style={{
            position: "fixed",
            top: 20,
            right: 24,
            zIndex: 9999,
            background: toast.tipo === "ok" ? "#166534" : "#991B1B",
            color: "white",
            padding: "10px 18px",
            borderRadius: 10,
            fontSize: 13,
            fontWeight: 500,
            boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
            display: "flex",
            alignItems: "center",
            gap: 8,
            animation: "fadeIn 0.2s ease",
          }}
        >
          {toast.tipo === "ok" ? "✅" : "❌"} {toast.msg}
        </div>
      )}
      {/* Encabezado */}
      <div style={styles.header}>
        <div>
          <h1 style={styles.h1}>📊 Dashboard Operativo</h1>
          <p style={styles.sub}>
            Vista del día ·{" "}
            {new Date().toLocaleDateString("es-PE", {
              weekday: "long",
              day: "numeric",
              month: "long",
            })}
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button
            style={styles.btnSecondary}
            onClick={fetchData}
            disabled={loading}
          >
            {loading ? "Cargando…" : "🔄 Actualizar"}
          </button>
          <button
            style={{
              ...styles.btnPdf,
              opacity: exporting ? 0.7 : 1,
              cursor: exporting ? "not-allowed" : "pointer",
            }}
            onClick={() => {
              setExporting(true);
              try {
                exportOperativoPDF({
                  metrics,
                  triajsHoy,
                  distNivel,
                  distEstado,
                });
              } finally {
                setExporting(false);
              }
            }}
            disabled={exporting || loading}
          >
            {exporting ? "⏳ Generando…" : "📄 Exportar PDF"}
          </button>
        </div>
      </div>

      {/* Métricas KPI */}
      <div style={styles.grid4}>
        <MetricCard
          title="Total triajes hoy"
          value={metrics.total}
          icon="📋"
          color="blue"
          loading={loading}
        />
        <MetricCard
          title="Críticos / Altos"
          value={metrics.urgentes}
          icon="🚨"
          color="red"
          loading={loading}
          subtitle="Niveles 1 y 2"
        />
        <MetricCard
          title="Atendidos"
          value={metrics.atendidos}
          icon="✅"
          color="green"
          loading={loading}
        />
        <MetricCard
          title="Pendientes"
          value={metrics.pendientes}
          icon="⏳"
          color="orange"
          loading={loading}
        />
      </div>

      {/* Gráficos */}
      <div style={styles.grid2}>
        <div style={styles.card}>
          <h2 style={styles.h2}>Distribución por nivel de urgencia</h2>
          {loading ? <ChartSkeleton /> : <TriageLevelPie data={distNivel} />}
        </div>
        <div style={styles.card}>
          <h2 style={styles.h2}>Distribución por estado</h2>
          {loading ? <ChartSkeleton /> : <StatusBarChart data={distEstado} />}
        </div>
      </div>

      {/* Tabla de triajes */}
      <div style={styles.card}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 12,
          }}
        >
          <h2 style={{ ...styles.h2, margin: 0 }}>
            Triajes del día ({filtrados.length})
          </h2>
          <input
            type="text"
            placeholder="Buscar paciente, motivo…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={styles.input}
          />
        </div>

        {loading ? (
          <TableSkeleton />
        ) : filtrados.length === 0 ? (
          <p style={{ color: "#9CA3AF", textAlign: "center", padding: 32 }}>
            Sin triajes registrados hoy.
          </p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={styles.table}>
              <thead>
                <tr>
                  {[
                    "Hora",
                    "Paciente",
                    "Nivel",
                    "Estado actual",
                    "Cambiar estado",
                    "Motivo",
                    "PA / FC / Temp",
                  ].map((h) => (
                    <th key={h} style={styles.th}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtrados.map((t) => {
                  const n = t.nivel_triaje;
                  const badge = ESTADO_BADGE[t.estado] || ESTADO_BADGE.alta;
                  const hora = t.fecha_triaje
                    ? new Date(t.fecha_triaje).toLocaleTimeString("es-PE", {
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "—";
                  return (
                    <tr key={t.id} style={styles.tr}>
                      <td style={styles.td}>{hora}</td>
                      <td style={styles.td}>
                        <span style={{ fontWeight: 500 }}>
                          {t.paciente_nombres_apellidos || t.paciente_id || "—"}
                        </span>
                      </td>
                      <td style={styles.td}>
                        <span
                          style={{
                            ...styles.badge,
                            background: n ? `${NIVEL_ICON[n]} ` : "",
                          }}
                        >
                          {NIVEL_ICON[n] || "⚪"} {NIVEL_LABEL[n] || n || "—"}
                        </span>
                      </td>
                      <td style={styles.td}>
                        <span
                          style={{
                            ...styles.badge,
                            background: badge.bg,
                            color: badge.color,
                          }}
                        >
                          {ESTADO_LABEL[t.estado] || t.estado || "—"}
                        </span>
                      </td>
                      <td style={styles.td}>
                        <select
                          value={t.estado || "pendiente"}
                          disabled={updatingIds.has(t.id)}
                          onChange={(e) =>
                            handleEstadoChange(t.id, e.target.value)
                          }
                          style={{
                            ...styles.selectEstado,
                            opacity: updatingIds.has(t.id) ? 0.5 : 1,
                            cursor: updatingIds.has(t.id)
                              ? "not-allowed"
                              : "pointer",
                            borderColor:
                              badge.bg === ESTADO_BADGE.pendiente.bg
                                ? "#93C5FD"
                                : badge.bg === ESTADO_BADGE.en_atencion.bg
                                  ? "#FDE68A"
                                  : badge.bg === ESTADO_BADGE.atendido.bg
                                    ? "#86EFAC"
                                    : "#D1D5DB",
                          }}
                        >
                          {ESTADOS_OPCIONES.map((op) => (
                            <option key={op} value={op}>
                              {ESTADO_LABEL[op]}
                            </option>
                          ))}
                        </select>
                        {updatingIds.has(t.id) && (
                          <span
                            style={{
                              fontSize: 10,
                              color: "#9CA3AF",
                              marginLeft: 4,
                            }}
                          >
                            ⏳
                          </span>
                        )}
                      </td>
                      <td style={{ ...styles.td, maxWidth: 220 }}>
                        <span style={{ fontSize: 12, color: "#374151" }}>
                          {(t.motivo_consulta || "—").slice(0, 60)}
                          {(t.motivo_consulta || "").length > 60 ? "…" : ""}
                        </span>
                      </td>
                      <td style={styles.td}>
                        <span
                          style={{
                            fontSize: 11,
                            color: "#6B7280",
                            whiteSpace: "nowrap",
                          }}
                        >
                          {t.presion_sistolica ?? "—"}/
                          {t.presion_diastolica ?? "—"} mmHg &nbsp;·&nbsp;
                          {t.frecuencia_cardiaca ?? "—"} lpm &nbsp;·&nbsp;
                          {t.temperatura_c ?? "—"} °C
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Skeletons
// ---------------------------------------------------------------------------
function ChartSkeleton() {
  return (
    <div
      style={{
        height: 280,
        background: "#F3F4F6",
        borderRadius: 10,
        animation: "pulse 1.5s ease-in-out infinite",
      }}
    />
  );
}
function TableSkeleton() {
  return (
    <div>
      {[...Array(5)].map((_, i) => (
        <div
          key={i}
          style={{
            height: 40,
            background: "#F9FAFB",
            borderRadius: 6,
            marginBottom: 6,
            animation: "pulse 1.5s ease-in-out infinite",
          }}
        />
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Estilos
// ---------------------------------------------------------------------------
const styles = {
  page: { padding: "24px 28px", maxWidth: 1280, margin: "0 auto" },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    marginBottom: 24,
  },
  h1: { margin: 0, fontSize: 24, fontWeight: 700, color: "#111827" },
  h2: { fontSize: 15, fontWeight: 600, color: "#374151", marginBottom: 12 },
  sub: { margin: "4px 0 0", color: "#6B7280", fontSize: 13 },
  grid4: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
    gap: 16,
    marginBottom: 24,
  },
  grid2: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: 20,
    marginBottom: 24,
  },
  card: {
    background: "white",
    borderRadius: 14,
    padding: 20,
    boxShadow: "0 1px 6px rgba(0,0,0,0.07)",
    marginBottom: 20,
  },
  table: { width: "100%", borderCollapse: "collapse", fontSize: 13 },
  th: {
    textAlign: "left",
    padding: "10px 12px",
    borderBottom: "2px solid #E5E7EB",
    color: "#6B7280",
    fontWeight: 600,
    fontSize: 12,
    whiteSpace: "nowrap",
  },
  td: {
    padding: "10px 12px",
    borderBottom: "1px solid #F3F4F6",
    verticalAlign: "middle",
  },
  tr: { transition: "background 0.1s" },
  badge: {
    display: "inline-block",
    padding: "3px 10px",
    borderRadius: 20,
    fontSize: 12,
    fontWeight: 500,
  },
  input: {
    border: "1px solid #D1D5DB",
    borderRadius: 8,
    padding: "7px 12px",
    fontSize: 13,
    outline: "none",
    width: 220,
  },
  btnPrimary: {
    background: "#3B82F6",
    color: "white",
    border: "none",
    borderRadius: 8,
    padding: "9px 18px",
    cursor: "pointer",
    fontSize: 13,
    fontWeight: 600,
  },
  btnSecondary: {
    background: "#F3F4F6",
    color: "#374151",
    border: "1px solid #D1D5DB",
    borderRadius: 8,
    padding: "8px 16px",
    cursor: "pointer",
    fontSize: 13,
  },
  btnPdf: {
    background: "#1E3A5F",
    color: "white",
    border: "none",
    borderRadius: 8,
    padding: "8px 16px",
    fontSize: 13,
    fontWeight: 600,
    display: "flex",
    alignItems: "center",
    gap: 6,
  },
  errorBox: { textAlign: "center", padding: 48, color: "#DC2626" },
  selectEstado: {
    border: "1px solid #D1D5DB",
    borderRadius: 8,
    padding: "5px 28px 5px 10px",
    fontSize: 12,
    outline: "none",
    background: "white",
    cursor: "pointer",
    minWidth: 130,
    appearance: "none",
    backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%236B7280' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'%3E%3C/polyline%3E%3C/svg%3E")`,
    backgroundRepeat: "no-repeat",
    backgroundPosition: "right 8px center",
  },
};
