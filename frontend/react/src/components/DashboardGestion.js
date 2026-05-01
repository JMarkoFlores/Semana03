// =============================================================================
// src/components/DashboardGestion.js  —  Dashboard de gestión  |  triage-ia
// =============================================================================
// Muestra: KPIs del período, tendencia mensual, ranking de profesionales,
// e indicadores de calidad.
// =============================================================================

import React, { useCallback, useEffect, useMemo, useState } from "react";
import MetricCard from "./MetricCard";
import { MonthlyTrendLine, ProfessionalBarChart } from "./Charts";
import { agruparPorMes, getTriajes, getPacientes } from "../services/api";
import { exportGestionPDF } from "../utils/pdfReports";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function msToDate(ms) {
  return new Date(Date.now() - ms).toISOString().split("T")[0];
}

function addDays(dateStr, days) {
  const d = new Date(dateStr);
  d.setDate(d.getDate() + days);
  return d.toISOString().split("T")[0];
}

function groupByProfesional(triajes) {
  const map = {};
  triajes.forEach((t) => {
    const key = t.usuario_id || "desconocido";
    if (!map[key]) {
      map[key] = {
        profesional: t.usuario_nombres_apellidos || t.usuario_id || "Desconocido",
        total_triajes: 0,
        urgentes: 0,
      };
    }
    map[key].total_triajes += 1;
    if ((t.nivel_triaje || 5) <= 2) map[key].urgentes += 1;
  });
  return Object.values(map).sort((a, b) => b.total_triajes - a.total_triajes);
}

const PERIODOS = [
  { label: "Últimos 30 días",  ms: 30  * 86_400_000 },
  { label: "Últimos 90 días",  ms: 90  * 86_400_000 },
  { label: "Últimos 6 meses",  ms: 180 * 86_400_000 },
  { label: "Último año",       ms: 365 * 86_400_000 },
];

// ===========================================================================
// COMPONENTE PRINCIPAL
// ===========================================================================
export default function DashboardGestion() {
  const [triajes, setTriajes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState(null);
  const [periodoIdx, setPeriodoIdx] = useState(2);
  const [totalPacientes, setTotalPacientes] = useState(null);
  const [exporting, setExporting] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [tData, pData] = await Promise.all([
        getTriajes({ limite: 500 }),
        getPacientes({ limite: 1 }),
      ]);
      setTriajes(Array.isArray(tData.datos) ? tData.datos : []);
      setTotalPacientes(pData.total ?? null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  // Filtrar por período seleccionado
  const periodo = PERIODOS[periodoIdx];
  const fechaDesde = msToDate(periodo.ms);

  const triajesFiltrados = useMemo(
    () => triajes.filter((t) => t.fecha_triaje && t.fecha_triaje >= fechaDesde),
    [triajes, fechaDesde]
  );

  // KPIs
  const kpis = useMemo(() => {
    const total     = triajesFiltrados.length;
    const urgentes  = triajesFiltrados.filter((t) => (t.nivel_triaje || 5) <= 2).length;
    const atendidos = triajesFiltrados.filter((t) => t.estado === "atendido").length;
    const tasaUrg   = total ? ((urgentes / total) * 100).toFixed(1) : "0";
    const tasaAten  = total ? ((atendidos / total) * 100).toFixed(1) : "0";
    const pacUnicos = new Set(triajesFiltrados.map((t) => t.paciente_id)).size;
    return { total, urgentes, atendidos, tasaUrg, tasaAten, pacUnicos };
  }, [triajesFiltrados]);

  // Tendencia mensual
  const tendencia = useMemo(() => agruparPorMes(triajesFiltrados), [triajesFiltrados]);

  // Por profesional
  const porProfesional = useMemo(
    () => groupByProfesional(triajesFiltrados),
    [triajesFiltrados]
  );

  if (error) {
    return (
      <div style={styles.errorBox}>
        <span style={{ fontSize: 24 }}>⚠️</span>
        <p style={{ margin: "8px 0 12px" }}>{error}</p>
        <button style={styles.btnPrimary} onClick={fetchData}>Reintentar</button>
      </div>
    );
  }

  return (
    <div style={styles.page}>
      {/* Encabezado */}
      <div style={styles.header}>
        <div>
          <h1 style={styles.h1}>📈 Dashboard de Gestión</h1>
          <p style={styles.sub}>Métricas agregadas · {periodo.label}</p>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <select
            value={periodoIdx}
            onChange={(e) => setPeriodoIdx(Number(e.target.value))}
            style={styles.select}
          >
            {PERIODOS.map((p, i) => (
              <option key={i} value={i}>{p.label}</option>
            ))}
          </select>
          <button style={styles.btnSecondary} onClick={fetchData} disabled={loading}>
            {loading ? "Cargando…" : "🔄"}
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
                exportGestionPDF({ kpis, tendencia, porProfesional, periodo, triajesFiltrados });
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

      {/* KPIs */}
      <div style={styles.grid5}>
        <MetricCard title="Total triajes" value={kpis.total}
          icon="📋" color="blue" loading={loading} subtitle={periodo.label} />
        <MetricCard title="Pacientes únicos" value={kpis.pacUnicos}
          icon="👥" color="purple" loading={loading} />
        <MetricCard title="Casos urgentes" value={kpis.urgentes}
          icon="🚨" color="red" loading={loading} subtitle={`${kpis.tasaUrg}% del total`} />
        <MetricCard title="Atendidos" value={kpis.atendidos}
          icon="✅" color="green" loading={loading} subtitle={`${kpis.tasaAten}% del total`} />
        <MetricCard title="Total pacientes BD" value={totalPacientes ?? "—"}
          icon="🏥" color="gray" loading={loading} />
      </div>

      {/* Tendencia mensual */}
      <div style={styles.card}>
        <h2 style={styles.h2}>Tendencia mensual de triajes</h2>
        {loading ? <Skeleton h={280} /> : <MonthlyTrendLine data={tendencia} />}
      </div>

      {/* Ranking profesionales */}
      <div style={styles.grid2}>
        <div style={styles.card}>
          <h2 style={styles.h2}>Ranking de profesionales</h2>
          {loading ? <Skeleton h={300} /> : <ProfessionalBarChart data={porProfesional} />}
        </div>
        <div style={styles.card}>
          <h2 style={styles.h2}>Detalle por profesional</h2>
          {loading ? (
            <Skeleton h={300} />
          ) : porProfesional.length === 0 ? (
            <p style={{ color: "#9CA3AF", textAlign: "center", padding: 32 }}>
              Sin actividad en el período.
            </p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    {["Profesional", "Triajes", "Urgentes", "% Urgencia"].map((h) => (
                      <th key={h} style={styles.th}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {porProfesional.map((p, i) => (
                    <tr key={i} style={styles.trHover}>
                      <td style={styles.td}>
                        <span style={{ fontWeight: 500 }}>{p.profesional}</span>
                      </td>
                      <td style={{ ...styles.td, textAlign: "center", fontWeight: 600 }}>
                        {p.total_triajes}
                      </td>
                      <td style={{ ...styles.td, textAlign: "center", color: "#EF4444", fontWeight: 600 }}>
                        {p.urgentes}
                      </td>
                      <td style={{ ...styles.td, textAlign: "center" }}>
                        <span style={styles.pct(p.urgentes / p.total_triajes)}>
                          {p.total_triajes
                            ? `${((p.urgentes / p.total_triajes) * 100).toFixed(0)}%`
                            : "—"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Indicadores de calidad */}
      <div style={styles.card}>
        <h2 style={styles.h2}>Indicadores de calidad del período</h2>
        <div style={styles.grid3}>
          <KPIDetail
            label="Tasa de urgencia"
            value={`${kpis.tasaUrg}%`}
            ok={Number(kpis.tasaUrg) < 30}
            desc="Porcentaje de triajes niveles 1-2 sobre total. Objetivo: < 30%"
          />
          <KPIDetail
            label="Tasa de resolución"
            value={`${kpis.tasaAten}%`}
            ok={Number(kpis.tasaAten) > 70}
            desc="Porcentaje de triajes completados (estado atendido). Objetivo: > 70%"
          />
          <KPIDetail
            label="Promedio triajes / mes"
            value={tendencia.length
              ? Math.round(kpis.total / tendencia.length)
              : "—"}
            ok={null}
            desc="Media de triajes mensuales en el período seleccionado"
          />
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Sub-componentes
// ---------------------------------------------------------------------------
function KPIDetail({ label, value, ok, desc }) {
  const color = ok === null ? "#374151" : ok ? "#16A34A" : "#DC2626";
  return (
    <div style={{ background: "#F8FAFC", borderRadius: 10, padding: "16px 18px" }}>
      <p style={{ margin: 0, fontSize: 12, color: "#6B7280" }}>{label}</p>
      <p style={{ margin: "6px 0 4px", fontSize: 26, fontWeight: 700, color }}>{value}</p>
      <p style={{ margin: 0, fontSize: 11, color: "#9CA3AF" }}>{desc}</p>
    </div>
  );
}

function Skeleton({ h }) {
  return (
    <div style={{ height: h, background: "#F3F4F6", borderRadius: 10,
      animation: "pulse 1.5s ease-in-out infinite" }} />
  );
}

// ---------------------------------------------------------------------------
// Estilos
// ---------------------------------------------------------------------------
const styles = {
  page:    { padding: "24px 28px", maxWidth: 1280, margin: "0 auto" },
  header:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 24 },
  h1:      { margin: 0, fontSize: 24, fontWeight: 700, color: "#111827" },
  h2:      { fontSize: 15, fontWeight: 600, color: "#374151", marginBottom: 14, margin: "0 0 14px" },
  sub:     { margin: "4px 0 0", color: "#6B7280", fontSize: 13 },
  grid5:   { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 16, marginBottom: 24 },
  grid2:   { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 20 },
  grid3:   { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16 },
  card:    { background: "white", borderRadius: 14, padding: 20, boxShadow: "0 1px 6px rgba(0,0,0,0.07)", marginBottom: 20 },
  table:   { width: "100%", borderCollapse: "collapse", fontSize: 13 },
  th:      { textAlign: "left", padding: "9px 12px", borderBottom: "2px solid #E5E7EB", color: "#6B7280", fontWeight: 600, fontSize: 12 },
  td:      { padding: "9px 12px", borderBottom: "1px solid #F3F4F6", verticalAlign: "middle" },
  trHover: { transition: "background 0.1s" },
  pct:     (ratio) => ({
    display: "inline-block", padding: "2px 10px", borderRadius: 20, fontSize: 12, fontWeight: 600,
    background: ratio > 0.4 ? "#FEE2E2" : ratio > 0.2 ? "#FEF9C3" : "#DCFCE7",
    color:      ratio > 0.4 ? "#991B1B" : ratio > 0.2 ? "#713F12" : "#166534",
  }),
  select:  { border: "1px solid #D1D5DB", borderRadius: 8, padding: "7px 12px", fontSize: 13, background: "white", cursor: "pointer" },
  btnPrimary:   { background: "#3B82F6", color: "white", border: "none", borderRadius: 8, padding: "9px 18px", cursor: "pointer", fontSize: 13, fontWeight: 600 },
  btnSecondary: { background: "#F3F4F6", color: "#374151", border: "1px solid #D1D5DB", borderRadius: 8, padding: "8px 12px", cursor: "pointer", fontSize: 13 },
  btnPdf:       { background: "#1E3A5F", color: "white", border: "none", borderRadius: 8, padding: "8px 16px", fontSize: 13, fontWeight: 600, display: "flex", alignItems: "center", gap: 6 },
  errorBox: { textAlign: "center", padding: 48, color: "#DC2626" },
};
