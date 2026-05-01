// =============================================================================
// src/utils/pdfReports.js  —  Generadores de reportes PDF estructurados
// =============================================================================
// Usa jsPDF + jspdf-autotable para construir PDFs con tablas reales de datos.
// NO usa html2canvas (no es una captura de pantalla).
//
// Exporta:
//   exportOperativoPDF({ metrics, triajsHoy, distNivel, distEstado })
//   exportGestionPDF({ kpis, tendencia, porProfesional, periodo })
// =============================================================================

import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";

// ---------------------------------------------------------------------------
// Colores institucionales
// ---------------------------------------------------------------------------
const C_PRIMARY = [30, 58, 95];    // #1E3A5F — azul oscuro
const C_ACCENT  = [37, 99, 235];   // #2563EB — azul acento
const C_WHITE   = [255, 255, 255];
const C_GRAY    = [107, 114, 128];
const C_LIGHT   = [241, 245, 249]; // #F1F5F9
const C_OK      = [22, 163, 74];   // verde
const C_WARN    = [220, 38, 38];   // rojo
const C_ORANGE  = [234, 88, 12];

// ---------------------------------------------------------------------------
// Normalizar texto para evitar caracteres no soportados por las fuentes PDF
// Descompone acentos (NFD) y elimina marcas diacríticas combinadas.
// ---------------------------------------------------------------------------
function n(str) {
  return String(str ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "") // quita acentos: á→a, é→e, ñ→n, ü→u...
    .replace(/[^\x20-\x7E]/g, "");   // elimina emojis y cualquier no-ASCII
}

// ---------------------------------------------------------------------------
// Encabezado institucional
// ---------------------------------------------------------------------------
function addHeader(pdf, title, subtitle) {
  const pageW  = pdf.internal.pageSize.getWidth();
  const margin = 12;

  // Barra azul superior
  pdf.setFillColor(...C_PRIMARY);
  pdf.rect(0, 0, pageW, 24, "F");

  // Franja acento lateral izquierda
  pdf.setFillColor(...C_ACCENT);
  pdf.rect(0, 0, 6, 24, "F");

  // Título
  pdf.setTextColor(...C_WHITE);
  pdf.setFontSize(13);
  pdf.setFont("helvetica", "bold");
  pdf.text(n(title), 12, 11);

  // Subtítulo
  if (subtitle) {
    pdf.setFontSize(8);
    pdf.setFont("helvetica", "normal");
    pdf.text(n(subtitle), 12, 18);
  }

  // Fecha / hora — esquina superior derecha
  const now     = new Date();
  const fecha   = now.toLocaleDateString("es-PE", { day: "2-digit", month: "long", year: "numeric" });
  const hora    = now.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" });
  pdf.setFontSize(7);
  pdf.text(`Generado: ${n(fecha)}  ${hora}`, pageW - margin, 11, { align: "right" });

  return 30; // Y inicial del contenido
}

// ---------------------------------------------------------------------------
// Título de sección
// ---------------------------------------------------------------------------
function addSection(pdf, title, y) {
  const margin = 12;
  const pageW  = pdf.internal.pageSize.getWidth();

  pdf.setFillColor(...C_LIGHT);
  pdf.rect(margin, y, pageW - 2 * margin, 7, "F");

  pdf.setFillColor(...C_ACCENT);
  pdf.rect(margin, y, 2, 7, "F");

  pdf.setTextColor(...C_PRIMARY);
  pdf.setFontSize(9);
  pdf.setFont("helvetica", "bold");
  pdf.text(n(title), margin + 5, y + 5);

  return y + 11;
}

// ---------------------------------------------------------------------------
// Pie de página en todas las páginas
// ---------------------------------------------------------------------------
function addFooter(pdf) {
  const total  = pdf.internal.getNumberOfPages();
  const pageW  = pdf.internal.pageSize.getWidth();
  const pageH  = pdf.internal.pageSize.getHeight();
  const margin = 12;

  for (let i = 1; i <= total; i++) {
    pdf.setPage(i);
    pdf.setFillColor(...C_LIGHT);
    pdf.rect(0, pageH - 8, pageW, 8, "F");
    pdf.setDrawColor(...C_ACCENT);
    pdf.setLineWidth(0.3);
    pdf.line(0, pageH - 8, pageW, pageH - 8);
    pdf.setTextColor(...C_GRAY);
    pdf.setFontSize(6.5);
    pdf.setFont("helvetica", "normal");
    pdf.text(
      "Sistema Triage-IA — Documento generado automaticamente. Uso interno hospitalario.",
      margin, pageH - 3
    );
    pdf.text(`${i} / ${total}`, pageW - margin, pageH - 3, { align: "right" });
  }
}

// ---------------------------------------------------------------------------
// Estilos base de tabla
// ---------------------------------------------------------------------------
const tableBase = {
  headStyles: {
    fillColor: C_PRIMARY,
    textColor: C_WHITE,
    fontSize: 8.5,
    fontStyle: "bold",
    halign: "left",
  },
  bodyStyles: { fontSize: 8 },
  alternateRowStyles: { fillColor: [248, 250, 252] },
  margin: { left: 12, right: 12 },
};

// =============================================================================
// REPORTE: DASHBOARD OPERATIVO
// =============================================================================
export function exportOperativoPDF({ metrics, triajsHoy, distNivel, distEstado }) {
  const pdf    = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const margin = 12;
  const now    = new Date();
  const todayStr = now.toLocaleDateString("es-PE", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });

  let y = addHeader(
    pdf,
    "Dashboard Operativo — Triage IA",
    `Reporte del dia: ${n(todayStr)}`
  );

  // ── 1. Indicadores del día ──────────────────────────────────────────────
  y = addSection(pdf, "1. Indicadores del dia", y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Indicador", "Valor", "Descripcion"]],
    body: [
      ["Total triajes hoy",          String(metrics.total),     "Triajes registrados en el dia de hoy"],
      ["Casos criticos / altos",     String(metrics.urgentes),  "Niveles de urgencia 1 (critico) y 2 (alto)"],
      ["Triajes atendidos",          String(metrics.atendidos), "Con estado 'atendido'"],
      ["Triajes pendientes",         String(metrics.pendientes),"Con estado 'pendiente'"],
    ],
    columnStyles: {
      0: { fontStyle: "bold", cellWidth: 65 },
      1: { halign: "center", cellWidth: 20 },
      2: { cellWidth: "auto" },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 1) {
        const row = data.row.index;
        if (row === 1 && metrics.urgentes > 0) data.cell.styles.textColor = C_WARN;
        if (row === 2) data.cell.styles.textColor = C_OK;
        if (row === 3 && metrics.pendientes > 0) data.cell.styles.textColor = C_ORANGE;
      }
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 2. Distribución por nivel de urgencia ───────────────────────────────
  y = addSection(pdf, "2. Distribucion por nivel de urgencia (triajes de hoy)", y);

  const NIVEL_LABEL = {
    1: "Critico",
    2: "Alto",
    3: "Moderado",
    4: "Menos urgente",
    5: "No urgente",
  };

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Nivel", "Descripcion", "Cantidad", "% del total de hoy"]],
    body: distNivel.length
      ? distNivel.map((d) => [
          `Nivel ${d.nivel}`,
          NIVEL_LABEL[d.nivel] || `Nivel ${d.nivel}`,
          String(d.total),
          triajsHoy.length
            ? `${((d.total / triajsHoy.length) * 100).toFixed(1)}%`
            : "0%",
        ])
      : [["—", "Sin triajes registrados hoy", "0", "0%"]],
    columnStyles: {
      0: { cellWidth: 18, fontStyle: "bold" },
      1: { cellWidth: 50 },
      2: { halign: "center", cellWidth: 22 },
      3: { halign: "center", cellWidth: 36 },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 0) {
        const raw = data.cell.raw;
        if (raw === "Nivel 1") data.cell.styles.textColor = C_WARN;
        else if (raw === "Nivel 2") data.cell.styles.textColor = C_ORANGE;
        else if (raw === "Nivel 3") data.cell.styles.textColor = [161, 98, 7];
        else if (raw === "Nivel 4") data.cell.styles.textColor = C_OK;
      }
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 3. Distribución por estado ──────────────────────────────────────────
  y = addSection(pdf, "3. Distribucion por estado (triajes de hoy)", y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Estado", "Cantidad", "% del total de hoy"]],
    body: distEstado.length
      ? distEstado.map((d) => [
          d.estado,
          String(d.total),
          triajsHoy.length
            ? `${((d.total / triajsHoy.length) * 100).toFixed(1)}%`
            : "0%",
        ])
      : [["Sin datos", "0", "0%"]],
    columnStyles: {
      0: { fontStyle: "bold", cellWidth: 50 },
      1: { halign: "center", cellWidth: 22 },
      2: { halign: "center" },
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 4. Listado completo de triajes del día ──────────────────────────────
  if (y > 215) { pdf.addPage(); y = 16; }
  y = addSection(pdf, `4. Listado de triajes del dia (${triajsHoy.length} registros)`, y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Hora", "Paciente", "Nivel", "Estado", "Motivo de consulta", "PA / FC / Temp"]],
    body: triajsHoy.length
      ? triajsHoy.map((t) => {
          const hora = t.fecha_triaje
            ? new Date(t.fecha_triaje).toLocaleTimeString("es-PE", {
                hour: "2-digit", minute: "2-digit",
              })
            : "--";
          const paciente = n(
            t.paciente_apellidos
              ? `${t.paciente_apellidos}, ${t.paciente_nombres || ""}`.trim()
              : t.paciente_nombres_apellidos || t.paciente_id || "--"
          );
          const nivel = t.nivel_triaje
            ? `N${t.nivel_triaje} - ${NIVEL_LABEL[t.nivel_triaje] || ""}`
            : "--";
          const motivo = n((t.motivo_consulta || "--").slice(0, 55));
          const vitales = [
            `${t.presion_sistolica ?? "--"}/${t.presion_diastolica ?? "--"} mmHg`,
            `${t.frecuencia_cardiaca ?? "--"} lpm`,
            `${t.temperatura_c ?? "--"} C`,
          ].join("  ");
          return [hora, paciente, nivel, t.estado || "--", motivo, vitales];
        })
      : [["--", "--", "--", "--", "Sin triajes registrados hoy", "--"]],
    headStyles: { ...tableBase.headStyles, fontSize: 7.5 },
    bodyStyles: { fontSize: 7 },
    columnStyles: {
      0: { cellWidth: 13 },
      1: { cellWidth: 42 },
      2: { cellWidth: 25 },
      3: { cellWidth: 20 },
      4: { cellWidth: "auto" },
      5: { cellWidth: 32 },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 2) {
        const raw = String(data.cell.raw || "");
        if (raw.startsWith("N1")) data.cell.styles.textColor = C_WARN;
        else if (raw.startsWith("N2")) data.cell.styles.textColor = C_ORANGE;
        else if (raw.startsWith("N3")) data.cell.styles.textColor = [161, 98, 7];
        else if (raw.startsWith("N4")) data.cell.styles.textColor = C_OK;
      }
    },
  });

  addFooter(pdf);
  pdf.save(`dashboard_operativo_${now.toISOString().slice(0, 10)}.pdf`);
}

// =============================================================================
// REPORTE: DASHBOARD DE GESTIÓN
// =============================================================================
export function exportGestionPDF({ kpis, tendencia, porProfesional, periodo }) {
  const pdf    = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const margin = 12;
  const now    = new Date();

  let y = addHeader(
    pdf,
    "Dashboard de Gestion — Triage IA",
    `Periodo: ${n(periodo.label)}`
  );

  // ── 1. Resumen de KPIs ──────────────────────────────────────────────────
  y = addSection(pdf, "1. Indicadores del periodo", y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Indicador", "Valor", "Detalle"]],
    body: [
      ["Total de triajes",            String(kpis.total),      n(periodo.label)],
      ["Pacientes unicos atendidos",  String(kpis.pacUnicos),  "Pacientes distintos con al menos 1 triaje"],
      ["Casos urgentes (nivel 1-2)",  String(kpis.urgentes),   `Representa el ${kpis.tasaUrg}% del total`],
      ["Triajes atendidos",           String(kpis.atendidos),  `Tasa de resolucion: ${kpis.tasaAten}%`],
      ["Tasa de urgencia",            `${kpis.tasaUrg}%`,      `Objetivo: < 30%  →  ${Number(kpis.tasaUrg) < 30 ? "CUMPLE" : "NO CUMPLE"}`],
      ["Tasa de resolucion",          `${kpis.tasaAten}%`,     `Objetivo: > 70%  →  ${Number(kpis.tasaAten) > 70 ? "CUMPLE" : "NO CUMPLE"}`],
      ["Promedio triajes / mes",
        tendencia.length ? String(Math.round(kpis.total / tendencia.length)) : "--",
        "Media mensual en el periodo seleccionado"],
    ],
    columnStyles: {
      0: { fontStyle: "bold", cellWidth: 68 },
      1: { halign: "center", cellWidth: 22 },
      2: { cellWidth: "auto" },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 1) {
        const label = data.row.raw?.[0] || "";
        if (label.includes("urgentes") && kpis.urgentes > 0)
          data.cell.styles.textColor = C_WARN;
        if (label.includes("atendidos"))
          data.cell.styles.textColor = C_OK;
      }
      if (data.section === "body" && data.column.index === 2) {
        const raw = String(data.cell.raw || "");
        if (raw.includes("CUMPLE") && !raw.includes("NO"))
          data.cell.styles.textColor = C_OK;
        if (raw.includes("NO CUMPLE"))
          data.cell.styles.textColor = C_WARN;
      }
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 2. Tendencia mensual ────────────────────────────────────────────────
  y = addSection(pdf, "2. Tendencia mensual de triajes", y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Mes", "Total triajes", "Casos urgentes", "% Urgencia"]],
    body: tendencia.length
      ? tendencia.map((t) => [
          t.mes,
          String(t.total),
          String(t.urgentes),
          t.total ? `${((t.urgentes / t.total) * 100).toFixed(1)}%` : "0%",
        ])
      : [["--", "Sin datos en el periodo", "--", "--"]],
    columnStyles: {
      0: { fontStyle: "bold", cellWidth: 30 },
      1: { halign: "center" },
      2: { halign: "center" },
      3: { halign: "center" },
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 3. Ranking de profesionales ─────────────────────────────────────────
  if (y > 225) { pdf.addPage(); y = 16; }
  y = addSection(pdf, "3. Ranking de profesionales", y);

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["#", "Profesional / ID", "Total triajes", "Casos urgentes", "% Urgencia"]],
    body: porProfesional.length
      ? porProfesional.map((p, i) => [
          String(i + 1),
          n(p.profesional),
          String(p.total_triajes),
          String(p.urgentes),
          p.total_triajes
            ? `${((p.urgentes / p.total_triajes) * 100).toFixed(0)}%`
            : "0%",
        ])
      : [["--", "Sin actividad en el periodo", "--", "--", "--"]],
    columnStyles: {
      0: { halign: "center", cellWidth: 10 },
      1: { cellWidth: "auto" },
      2: { halign: "center", cellWidth: 28 },
      3: { halign: "center", cellWidth: 30 },
      4: { halign: "center", cellWidth: 22 },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 0) {
        const idx = data.row.index;
        if (idx === 0) data.cell.styles.fontStyle = "bold";
      }
    },
  });
  y = pdf.lastAutoTable.finalY + 6;

  // ── 4. Indicadores de calidad ───────────────────────────────────────────
  if (y > 225) { pdf.addPage(); y = 16; }
  y = addSection(pdf, "4. Indicadores de calidad del periodo", y);

  const cumpleUrg  = Number(kpis.tasaUrg)  < 30;
  const cumpleAten = Number(kpis.tasaAten) > 70;
  const promMes    = tendencia.length
    ? Math.round(kpis.total / tendencia.length)
    : "--";

  autoTable(pdf, {
    ...tableBase,
    startY: y,
    head: [["Indicador", "Valor obtenido", "Objetivo", "Estado", "Descripcion"]],
    body: [
      [
        "Tasa de urgencia",
        `${kpis.tasaUrg}%`,
        "< 30%",
        cumpleUrg ? "CUMPLE" : "NO CUMPLE",
        "Porcentaje de triajes niveles 1-2 sobre el total",
      ],
      [
        "Tasa de resolucion",
        `${kpis.tasaAten}%`,
        "> 70%",
        cumpleAten ? "CUMPLE" : "NO CUMPLE",
        "Porcentaje de triajes con estado 'atendido'",
      ],
      [
        "Promedio triajes / mes",
        String(promMes),
        "—",
        "—",
        "Media de triajes mensuales en el periodo seleccionado",
      ],
    ],
    columnStyles: {
      0: { fontStyle: "bold", cellWidth: 38 },
      1: { halign: "center", cellWidth: 24 },
      2: { halign: "center", cellWidth: 18 },
      3: { halign: "center", fontStyle: "bold", cellWidth: 24 },
      4: { cellWidth: "auto" },
    },
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 3) {
        if (data.cell.raw === "CUMPLE")    data.cell.styles.textColor = C_OK;
        if (data.cell.raw === "NO CUMPLE") data.cell.styles.textColor = C_WARN;
      }
    },
  });

  addFooter(pdf);
  pdf.save(`dashboard_gestion_${now.toISOString().slice(0, 10)}.pdf`);
}
