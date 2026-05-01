// =============================================================================
// src/components/MetricCard.js  —  Tarjeta de métrica reutilizable  |  triage-ia
// =============================================================================

import React from "react";

// Paleta de colores por variante semántica
const PALETTE = {
  red:    { bg: "#FEF2F2", border: "#EF4444", text: "#991B1B", sub: "#FCA5A5" },
  orange: { bg: "#FFF7ED", border: "#F97316", text: "#9A3412", sub: "#FDBA74" },
  yellow: { bg: "#FEFCE8", border: "#EAB308", text: "#713F12", sub: "#FDE047" },
  green:  { bg: "#F0FDF4", border: "#22C55E", text: "#166534", sub: "#86EFAC" },
  blue:   { bg: "#EFF6FF", border: "#3B82F6", text: "#1E40AF", sub: "#93C5FD" },
  purple: { bg: "#FAF5FF", border: "#A855F7", text: "#6B21A8", sub: "#D8B4FE" },
  gray:   { bg: "#F8FAFC", border: "#94A3B8", text: "#334155", sub: "#CBD5E1" },
};

/**
 * MetricCard — tarjeta de indicador KPI.
 *
 * Props:
 *   title    {string}  Etiqueta de la métrica
 *   value    {string|number}  Valor principal
 *   subtitle {string}  Texto descriptivo pequeño (opcional)
 *   icon     {string}  Emoji o carácter (opcional)
 *   color    {string}  Variante: red|orange|yellow|green|blue|purple|gray
 *   trend    {number}  Variación porcentual (positivo=verde, negativo=rojo, opcional)
 *   loading  {boolean} Muestra skeleton si está cargando
 */
export default function MetricCard({
  title,
  value,
  subtitle,
  icon,
  color = "blue",
  trend,
  loading = false,
}) {
  const c = PALETTE[color] || PALETTE.blue;

  if (loading) {
    return (
      <div style={styles.card(c)}>
        <div style={styles.skeleton(120, 14)} />
        <div style={{ ...styles.skeleton(80, 32), marginTop: 8 }} />
        <div style={{ ...styles.skeleton(100, 11), marginTop: 6 }} />
      </div>
    );
  }

  return (
    <div style={styles.card(c)}>
      {/* Fila superior: título + icono */}
      <div style={styles.row}>
        <p style={styles.title}>{title}</p>
        {icon && <span style={styles.icon}>{icon}</span>}
      </div>

      {/* Valor principal */}
      <p style={styles.value(c)}>{value ?? "—"}</p>

      {/* Subtítulo y tendencia */}
      {(subtitle || trend !== undefined) && (
        <div style={styles.row}>
          {subtitle && <p style={styles.subtitle}>{subtitle}</p>}
          {trend !== undefined && (
            <span
              style={{
                fontSize: 12,
                fontWeight: 600,
                color: trend >= 0 ? "#16A34A" : "#DC2626",
                marginLeft: "auto",
              }}
            >
              {trend >= 0 ? "▲" : "▼"} {Math.abs(trend).toFixed(1)}%
            </span>
          )}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Estilos
// ---------------------------------------------------------------------------
const styles = {
  card: (c) => ({
    backgroundColor: c.bg,
    borderLeft: `4px solid ${c.border}`,
    borderRadius: 12,
    padding: "16px 18px",
    boxShadow: "0 1px 6px rgba(0,0,0,0.07)",
    flex: 1,
    minWidth: 150,
    transition: "transform 0.15s ease, box-shadow 0.15s ease",
    cursor: "default",
  }),
  row: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
  },
  title: {
    color: "#6B7280",
    fontSize: 13,
    margin: 0,
    fontWeight: 500,
    letterSpacing: 0.2,
  },
  icon: { fontSize: 26, lineHeight: 1 },
  value: (c) => ({
    color: c.text,
    fontSize: 30,
    fontWeight: 700,
    margin: "4px 0 2px",
    lineHeight: 1.1,
  }),
  subtitle: {
    color: "#9CA3AF",
    fontSize: 11,
    margin: 0,
    marginTop: 2,
  },
  skeleton: (w, h) => ({
    width: w,
    height: h,
    backgroundColor: "#E5E7EB",
    borderRadius: 6,
    animation: "pulse 1.5s ease-in-out infinite",
  }),
};
