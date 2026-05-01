// =============================================================================
// src/components/Charts.js  —  Componentes de gráficos (Recharts)  |  triage-ia
// =============================================================================
// Exporta 4 componentes reutilizables:
//   TriageLevelPie      — distribución por nivel de urgencia (dona)
//   MonthlyTrendLine    — evolución mensual total + urgentes (líneas)
//   StatusBarChart      — distribución por estado (barras horizontales)
//   ProfessionalBarChart— ranking de profesionales (barras verticales)
// =============================================================================

import React from "react";
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  LineChart,
  Line,
} from "recharts";

// ---------------------------------------------------------------------------
// Paletas
// ---------------------------------------------------------------------------
const LEVEL_COLORS = {
  1: "#EF4444",
  2: "#F97316",
  3: "#EAB308",
  4: "#22C55E",
  5: "#3B82F6",
};

const STATUS_COLORS = {
  pendiente:   "#3B82F6",
  en_atencion: "#F59E0B",
  atendido:    "#22C55E",
  derivado:    "#8B5CF6",
  alta:        "#94A3B8",
};

const CHART_PALETTE = [
  "#3B82F6", "#10B981", "#F59E0B", "#EF4444",
  "#8B5CF6", "#EC4899", "#14B8A6",
];

// ---------------------------------------------------------------------------
// Tooltip personalizado
// ---------------------------------------------------------------------------
function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div
      style={{
        background: "#1F2937",
        color: "#F9FAFB",
        padding: "8px 14px",
        borderRadius: 8,
        fontSize: 13,
        boxShadow: "0 4px 12px rgba(0,0,0,0.3)",
      }}
    >
      {label && <p style={{ margin: "0 0 4px", fontWeight: 600 }}>{label}</p>}
      {payload.map((entry, i) => (
        <p key={i} style={{ margin: "2px 0", color: entry.color || "#F9FAFB" }}>
          {entry.name}: <b>{entry.value}</b>
        </p>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Etiqueta personalizada para gráfico de dona
// ---------------------------------------------------------------------------
function PieLabel({ cx, cy, midAngle, innerRadius, outerRadius, percent }) {
  if (percent < 0.04) return null;
  const RADIAN = Math.PI / 180;
  const radius = innerRadius + (outerRadius - innerRadius) * 0.6;
  const x = cx + radius * Math.cos(-midAngle * RADIAN);
  const y = cy + radius * Math.sin(-midAngle * RADIAN);
  return (
    <text x={x} y={y} fill="white" textAnchor="middle" dominantBaseline="central"
      fontSize={12} fontWeight={700}>
      {`${(percent * 100).toFixed(0)}%`}
    </text>
  );
}

// ===========================================================================
// 1. DISTRIBUCIÓN POR NIVEL (DONA)
// ===========================================================================
/**
 * @param {Array} data — [{ nivel, descripcion, total, color }]
 */
export function TriageLevelPie({ data = [] }) {
  if (!data.length) return <EmptyChart mensaje="Sin datos de niveles" />;

  const enriched = data.map((d) => ({
    ...d,
    name: d.descripcion,
    value: d.total,
    fill: LEVEL_COLORS[d.nivel] || "#94A3B8",
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <PieChart>
        <Pie
          data={enriched}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          innerRadius={65}
          outerRadius={110}
          labelLine={false}
          label={PieLabel}
        >
          {enriched.map((entry, i) => (
            <Cell key={i} fill={entry.fill} stroke="white" strokeWidth={2} />
          ))}
        </Pie>
        <Tooltip content={<CustomTooltip />} />
        <Legend
          iconType="circle"
          iconSize={10}
          formatter={(value) => (
            <span style={{ fontSize: 12, color: "#374151" }}>{value}</span>
          )}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}

// ===========================================================================
// 2. TENDENCIA MENSUAL (LÍNEAS)
// ===========================================================================
/**
 * @param {Array} data — [{ mes, total, urgentes }]
 */
export function MonthlyTrendLine({ data = [] }) {
  if (!data.length) return <EmptyChart mensaje="Sin datos de tendencia mensual" />;

  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={data} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#F3F4F6" />
        <XAxis
          dataKey="mes"
          tick={{ fontSize: 11, fill: "#6B7280" }}
          tickLine={false}
        />
        <YAxis tick={{ fontSize: 11, fill: "#6B7280" }} tickLine={false} axisLine={false} />
        <Tooltip content={<CustomTooltip />} />
        <Legend
          formatter={(v) => <span style={{ fontSize: 12, color: "#374151" }}>{v}</span>}
        />
        <Line
          type="monotone"
          dataKey="total"
          name="Total triajes"
          stroke="#3B82F6"
          strokeWidth={2.5}
          dot={{ r: 4, fill: "#3B82F6" }}
          activeDot={{ r: 6 }}
        />
        <Line
          type="monotone"
          dataKey="urgentes"
          name="Críticos / Altos"
          stroke="#EF4444"
          strokeWidth={2}
          strokeDasharray="5 3"
          dot={{ r: 3, fill: "#EF4444" }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

// ===========================================================================
// 3. DISTRIBUCIÓN POR ESTADO (BARRAS VERTICALES)
// ===========================================================================
/**
 * @param {Array} data — [{ estado, total }]
 */
export function StatusBarChart({ data = [] }) {
  if (!data.length) return <EmptyChart mensaje="Sin datos de estado" />;

  const enriched = data.map((d, i) => ({
    ...d,
    name: d.estado,
    value: d.total,
    fill: STATUS_COLORS[d.estado] || CHART_PALETTE[i % CHART_PALETTE.length],
  }));

  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={enriched} margin={{ top: 5, right: 10, bottom: 20, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#F3F4F6" vertical={false} />
        <XAxis
          dataKey="name"
          tick={{ fontSize: 11, fill: "#6B7280" }}
          tickLine={false}
          angle={-20}
          textAnchor="end"
        />
        <YAxis tick={{ fontSize: 11, fill: "#6B7280" }} tickLine={false} axisLine={false} />
        <Tooltip content={<CustomTooltip />} />
        <Bar dataKey="value" name="Triajes" radius={[6, 6, 0, 0]} maxBarSize={60}>
          {enriched.map((entry, i) => (
            <Cell key={i} fill={entry.fill} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

// ===========================================================================
// 4. RANKING DE PROFESIONALES (BARRAS HORIZONTALES)
// ===========================================================================
/**
 * @param {Array} data — [{ profesional, total_triajes, urgentes }]
 */
export function ProfessionalBarChart({ data = [] }) {
  if (!data.length) return <EmptyChart mensaje="Sin datos de profesionales" />;

  const top8 = [...data]
    .sort((a, b) => b.total_triajes - a.total_triajes)
    .slice(0, 8)
    .map((d) => ({ ...d, name: d.profesional }));

  return (
    <ResponsiveContainer width="100%" height={Math.max(220, top8.length * 44)}>
      <BarChart
        data={top8}
        layout="vertical"
        margin={{ top: 5, right: 30, bottom: 5, left: 10 }}
      >
        <CartesianGrid strokeDasharray="3 3" stroke="#F3F4F6" horizontal={false} />
        <XAxis
          type="number"
          tick={{ fontSize: 11, fill: "#6B7280" }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          dataKey="name"
          type="category"
          width={140}
          tick={{ fontSize: 11, fill: "#374151" }}
          tickLine={false}
        />
        <Tooltip content={<CustomTooltip />} />
        <Bar dataKey="total_triajes" name="Total triajes"
          fill="#3B82F6" radius={[0, 6, 6, 0]} maxBarSize={28} />
        <Bar dataKey="urgentes" name="Urgentes"
          fill="#EF4444" radius={[0, 6, 6, 0]} maxBarSize={28} />
        <Legend
          formatter={(v) => <span style={{ fontSize: 12, color: "#374151" }}>{v}</span>}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

// ---------------------------------------------------------------------------
// Placeholder cuando no hay datos
// ---------------------------------------------------------------------------
function EmptyChart({ mensaje }) {
  return (
    <div
      style={{
        height: 260,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        color: "#9CA3AF",
        fontSize: 14,
        border: "2px dashed #E5E7EB",
        borderRadius: 12,
      }}
    >
      {mensaje}
    </div>
  );
}
