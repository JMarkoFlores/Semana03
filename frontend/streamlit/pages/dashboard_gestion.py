# =============================================================================
# frontend/streamlit/pages/dashboard_gestion.py
# Dashboard de Gestión  |  Sistema de Triaje Clínico IA
# =============================================================================
# Muestra: métricas mensuales, tendencias, rendimiento por profesional,
# indicadores de calidad de IA. Exporta PDF de gestión.
# =============================================================================

import io
import os
import sys
import unicodedata
from datetime import date, timedelta

import matplotlib
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from fpdf import FPDF

matplotlib.use("Agg")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils import get_conn, registrar_auditoria, requiere_login, usuario_activo, set_custom_css, mostrar_sidebar

import psycopg2.extras

# ---------------------------------------------------------------------------
# Normaliza texto para fpdf/helvetica (solo soporta latin-1 + ASCII)
# ---------------------------------------------------------------------------
def _safe(text) -> str:
    """Convierte el texto a latin-1 seguro para fpdf con fuente helvetica."""
    text = str(text) if text is not None else ""
    replacements = {
        "\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u00b7": ".", "\u2022": "-",
    }
    for char, replacement in replacements.items():
        text = text.replace(char, replacement)
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.encode("latin-1", errors="replace").decode("latin-1")

# -----------------------------------------------------------------------------
requiere_login()
_U = usuario_activo()

# Inyectar estilos y mostrar sidebar
set_custom_css()
mostrar_sidebar()

# =============================================================================
# CONSULTAS SQL
# =============================================================================
def _query(sql: str, params=None) -> list:
    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows
    except Exception as exc:
        st.error(f"Error de base de datos: {exc}")
        return []


def cargar_tendencia_mensual(meses: int = 12) -> list:
    """
    FIX: INTERVAL '%s months' no funciona con psycopg2 porque el %s queda
    dentro de la cadena literal de PostgreSQL. Se usa aritmética de intervalos
    correcta: NOW() - (INTERVAL '1 month' * %s)
    """
    return _query(
        """
        SELECT TO_CHAR(DATE_TRUNC('month', fecha_triaje), 'MM/YYYY')  AS mes,
               DATE_TRUNC('month', fecha_triaje)                       AS mes_ord,
               COUNT(*)                                                AS total,
               COUNT(CASE WHEN nivel_triaje <= 2 THEN 1 END)          AS urgentes,
               COUNT(CASE WHEN nivel_triaje = 3 THEN 1 END)           AS moderados,
               COUNT(CASE WHEN estado = 'atendido' THEN 1 END)        AS atendidos
        FROM   triajes
        WHERE  fecha_triaje >= NOW() - (INTERVAL '1 month' * %s)
        GROUP  BY DATE_TRUNC('month', fecha_triaje)
        ORDER  BY mes_ord
        """,
        (meses,),
    )


def cargar_por_profesional(dias: int = 30) -> list:
    """
    FIX: INTERVAL '%s days' mismo problema. Se usa (INTERVAL '1 day' * %s).
    FIX: confianza es NUMERIC(5,4) → 0.0 a 1.0, se multiplica por 100 en Python
         porque AVG sobre NUMERIC(5,4) puede devolver NULL si no hay datos de IA.
    """
    return _query(
        """
        SELECT u.nombre || ' ' || u.apellido          AS profesional,
               u.rol,
               COUNT(t.id)                            AS total_triajes,
               COUNT(CASE WHEN t.nivel_triaje <= 2 THEN 1 END) AS urgentes,
               ROUND(AVG(r.confianza::numeric) * 100, 1)       AS confianza_ia_pct,
               COUNT(r.id)                            AS evaluaciones_ia
        FROM   triajes t
        JOIN   usuarios u   ON u.id = t.usuario_id
        LEFT JOIN resultados_ia r ON r.triaje_id = t.id
        WHERE  t.fecha_triaje >= NOW() - (INTERVAL '1 day' * %s)
        GROUP  BY u.id, u.nombre, u.apellido, u.rol
        ORDER  BY total_triajes DESC
        """,
        (dias,),
    )


def cargar_calidad_ia(fecha_desde: date, fecha_hasta: date) -> list:
    """
    FIX: la tabla resultados_ia tiene campo 'confianza' NUMERIC(5,4)
    que va de 0.0 a 1.0, NO de 0 a 100. Se multiplica por 100.
    FIX: 'aceptado_por_clinico' puede ser NULL (DEFAULT NULL en schema).
    Se usa IS TRUE / IS FALSE para manejar NULLs correctamente.
    """
    return _query(
        """
        SELECT TO_CHAR(DATE_TRUNC('month', t.fecha_triaje), 'MM/YYYY') AS mes,
               DATE_TRUNC('month', t.fecha_triaje)                      AS mes_ord,
               COUNT(r.id)                                              AS evaluaciones,
               ROUND(AVG(r.confianza) * 100, 1)                        AS confianza_pct,
               ROUND(AVG(r.tiempo_respuesta_ms))                        AS avg_tiempo_ms,
               COUNT(CASE WHEN r.aceptado_por_clinico IS TRUE  THEN 1 END) AS aceptadas,
               COUNT(CASE WHEN r.aceptado_por_clinico IS FALSE THEN 1 END) AS rechazadas
        FROM   resultados_ia r
        JOIN   triajes t ON t.id = r.triaje_id
        WHERE  t.fecha_triaje::date BETWEEN %s AND %s
        GROUP  BY DATE_TRUNC('month', t.fecha_triaje)
        ORDER  BY mes_ord
        """,
        (fecha_desde, fecha_hasta),
    )


def cargar_kpis_periodo(fecha_desde: date, fecha_hasta: date) -> dict:
    """
    FIX: confianza es NUMERIC(5,4) → se multiplica por 100 para mostrar %.
    """
    rows = _query(
        """
        SELECT COUNT(DISTINCT t.id)                                AS total_triajes,
               COUNT(DISTINCT t.paciente_id)                      AS pacientes_unicos,
               COUNT(CASE WHEN t.nivel_triaje <= 2 THEN 1 END)    AS urgentes,
               COUNT(CASE WHEN t.estado = 'atendido' THEN 1 END)  AS atendidos,
               ROUND(AVG(r.confianza) * 100, 1)                   AS confianza_pct,
               ROUND(AVG(r.tiempo_respuesta_ms))                   AS avg_ia_ms
        FROM   triajes t
        LEFT JOIN resultados_ia r ON r.triaje_id = t.id
        WHERE  t.fecha_triaje::date BETWEEN %s AND %s
        """,
        (fecha_desde, fecha_hasta),
    )
    return rows[0] if rows else {}


# =============================================================================
# GENERACIÓN DE PDF
# =============================================================================
def _fig_a_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    buf.seek(0)
    return buf.read()


def generar_pdf_gestion(
    fecha_desde: date, fecha_hasta: date,
    kpis: dict, tendencia: list, profesionales: list, calidad_ia: list,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(15, 15, 15)
    pdf.add_page()

    # Encabezado
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Reporte de Gestion - Sistema Triaje IA",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8,
             f"Periodo: {fecha_desde.strftime('%d/%m/%Y')} al {fecha_hasta.strftime('%d/%m/%Y')}",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(5)

    # KPIs
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Indicadores Clave del Periodo (KPIs)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    tasa_u = (
        f"{kpis.get('urgentes', 0) / kpis['total_triajes'] * 100:.1f}%"
        if kpis.get("total_triajes") else "0%"
    )
    conf = kpis.get("confianza_pct")
    avg_ms = kpis.get("avg_ia_ms")
    for linea in [
        f"Total de triajes          : {kpis.get('total_triajes', 0)}",
        f"Pacientes unicos atendidos: {kpis.get('pacientes_unicos', 0)}",
        f"Casos urgentes (niv 1-2)  : {kpis.get('urgentes', 0)} ({tasa_u})",
        f"Triajes atendidos         : {kpis.get('atendidos', 0)}",
        f"Confianza promedio IA     : {f'{conf}%' if conf is not None else 'Sin datos de IA'}",
        f"Tiempo promedio IA        : {f'{avg_ms} ms' if avg_ms is not None else 'Sin datos de IA'}",
    ]:
        pdf.cell(0, 7, _safe(f"  {linea}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Gráfico tendencia mensual
    if tendencia:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "2. Tendencia Mensual de Triajes", new_x="LMARGIN", new_y="NEXT")
        meses  = [r["mes"]      for r in tendencia]
        totals = [r["total"]    for r in tendencia]
        urgs   = [r["urgentes"] for r in tendencia]

        fig, ax = plt.subplots(figsize=(7, 3))
        ax.plot(meses, totals, "o-", color="#3498db", label="Total", linewidth=2)
        ax.plot(meses, urgs,   "s--", color="#e74c3c", label="Urgentes", linewidth=1.5)
        ax.set_xlabel("Mes")
        ax.set_ylabel("Cantidad")
        ax.set_title("Triajes por mes")
        ax.legend()
        ax.tick_params(axis="x", rotation=45)
        plt.tight_layout()
        pdf.image(io.BytesIO(_fig_a_bytes(fig)), x=15, w=165)
        plt.close(fig)
        pdf.ln(4)
    else:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "2. Tendencia Mensual de Triajes", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, "  Sin datos de tendencia en el periodo seleccionado.",
                 new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    # Tabla profesionales
    if profesionales:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "3. Rendimiento por Profesional", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 9)
        cabeceras = [("Profesional", 55), ("Rol", 28), ("Total", 18),
                     ("Urgentes", 22), ("Conf. IA %", 28), ("Eval. IA", 22)]
        for nom, ancho in cabeceras:
            pdf.cell(ancho, 7, nom, border=1, align="C")
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for p in profesionales:
            for val, ancho in [
                (_safe(str(p.get("profesional", "-")))[:26], 55),
                (_safe(str(p.get("rol", "-"))),              28),
                (_safe(str(p.get("total_triajes", 0))),      18),
                (_safe(str(p.get("urgentes", 0))),           22),
                (_safe(str(p.get("confianza_ia_pct") or "-")), 28),
                (_safe(str(p.get("evaluaciones_ia", 0))),    22),
            ]:
                pdf.cell(ancho, 6, val, border=1)
            pdf.ln()
        pdf.ln(4)

    # Gráfico calidad IA
    if calidad_ia:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "4. Indicadores de Calidad de IA", new_x="LMARGIN", new_y="NEXT")
        meses_ia = [r["mes"] for r in calidad_ia]
        conf_ia  = [float(r["confianza_pct"] or 0) for r in calidad_ia]
        fig2, ax2 = plt.subplots(figsize=(7, 3))
        ax2.bar(meses_ia, conf_ia, color="#9b59b6", edgecolor="white")
        ax2.axhline(y=70, color="red", linestyle="--", linewidth=1, label="Min. aceptable (70%)")
        ax2.set_xlabel("Mes")
        ax2.set_ylabel("Confianza promedio (%)")
        ax2.set_title("Confianza promedio IA por mes")
        ax2.set_ylim(0, 105)
        ax2.legend()
        ax2.tick_params(axis="x", rotation=45)
        plt.tight_layout()
        pdf.image(io.BytesIO(_fig_a_bytes(fig2)), x=15, w=165)
        plt.close(fig2)
    else:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "4. Indicadores de Calidad de IA", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, "  Sin evaluaciones de IA en el periodo seleccionado.",
                 new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


# =============================================================================
# INTERFAZ STREAMLIT
# =============================================================================
st.markdown(
    """
    <div style="margin-bottom: 2rem;">
        <h1 style="margin-bottom: 0.5rem;">📈 Dashboard de Gestión</h1>
        <p style="color: #64748b; font-size: 1.1rem;">Análisis estratégico, rendimiento y calidad del sistema de triaje.</p>
    </div>
    """,
    unsafe_allow_html=True
)

# Selector de período en la barra lateral
st.sidebar.markdown("### 🗓️ Período de Análisis")
fecha_hasta = st.sidebar.date_input("Hasta", value=date.today())
fecha_desde = st.sidebar.date_input(
    "Desde", value=date.today() - timedelta(days=365), max_value=fecha_hasta
)
st.sidebar.markdown("---")
st.sidebar.markdown("### ⚙️ Configuración")
meses_tendencia  = st.sidebar.slider("Meses de tendencia", 3, 24, 12)
dias_profesional = st.sidebar.slider("Ranking (días)", 7, 90, 30)

# Cargar datos
with st.spinner("Procesando métricas de gestión..."):
    kpis          = cargar_kpis_periodo(fecha_desde, fecha_hasta)
    tendencia     = cargar_tendencia_mensual(meses_tendencia)
    profesionales = cargar_por_profesional(dias_profesional)
    calidad_ia    = cargar_calidad_ia(fecha_desde, fecha_hasta)

# --- KPIs ---
st.markdown("<br>", unsafe_allow_html=True)
st.markdown("### Indicadores Clave")
k1, k2, k3, k4, k5 = st.columns(5)

tasa_urg = (
    f"{kpis.get('urgentes', 0) / kpis['total_triajes'] * 100:.1f}%"
    if kpis.get("total_triajes") else "0%"
)
conf_val   = kpis.get("confianza_pct")
avg_ia_val = kpis.get("avg_ia_ms")

with k1:
    st.metric("Total Triajes", kpis.get("total_triajes", 0))
with k2:
    st.metric("Pacientes Únicos", kpis.get("pacientes_unicos", 0))
with k3:
    st.metric("Tasa Urgencia", tasa_urg)
with k4:
    st.metric("Confianza IA", f"{conf_val}%" if conf_val is not None else "—")
with k5:
    st.metric("Tiempo IA", f"{avg_ia_val} ms" if avg_ia_val is not None else "—")

st.markdown("---")

# --- Tendencia mensual ---
st.markdown("### Tendencia Mensual")
if tendencia:
    meses  = [r["mes"]       for r in tendencia]
    totals = [r["total"]     for r in tendencia]
    urgs   = [r["urgentes"]  for r in tendencia]
    atend  = [r["atendidos"] for r in tendencia]

    fig_tend = go.Figure()
    fig_tend.add_trace(go.Scatter(x=meses, y=totals, name="Total Triajes",
                                  mode="lines+markers", line=dict(color="#2563eb", width=3)))
    fig_tend.add_trace(go.Scatter(x=meses, y=urgs, name="Urgentes (1-2)",
                                  mode="lines+markers", line=dict(color="#ef4444", width=2, dash="dash")))
    fig_tend.add_trace(go.Bar(x=meses, y=atend, name="Atendidos",
                              marker_color="rgba(34,197,94,0.3)", yaxis="y2"))
    fig_tend.update_layout(
        yaxis=dict(title="Volumen de Triajes"),
        yaxis2=dict(title="Atenciones Realizadas", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.1, x=0),
        height=400, 
        margin=dict(t=40, b=20),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)'
    )
    st.plotly_chart(fig_tend, use_container_width=True)
else:
    st.info("ℹ️ Sin datos de tendencia para el período seleccionado.")

st.markdown("---")

# --- Por profesional ---
col_izq, col_der = st.columns([3, 2])

with col_izq:
    st.markdown(f"### Ranking de Profesionales (últimos {dias_profesional} días)")
    if profesionales:
        st.dataframe(
            [{
                "Profesional":    p.get("profesional", "-"),
                "Rol":            p.get("rol", "-"),
                "Triajes":        p.get("total_triajes", 0),
                "Urgentes":       p.get("urgentes", 0),
                "Confianza IA %": f"{p.get('confianza_ia_pct')}%" if p.get("confianza_ia_pct") is not None else "Sin IA",
                "Eval. IA":       p.get("evaluaciones_ia", 0),
            } for p in profesionales],
            use_container_width=True,
            height=350,
        )
    else:
        st.info("ℹ️ Sin actividad en el período seleccionado.")

with col_der:
    st.markdown("### Carga de Trabajo")
    if profesionales:
        profs    = [p["profesional"]   for p in profesionales[:8]]
        totals_p = [p["total_triajes"] for p in profesionales[:8]]
        fig_p = px.bar(
            x=totals_p, y=profs, orientation="h",
            labels={"x": "Triajes", "y": "Profesional"},
            color=totals_p, color_continuous_scale="Blues",
            text=totals_p,
        )
        fig_p.update_layout(
            showlegend=False, 
            height=350, 
            margin=dict(t=20, b=20, l=10),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        fig_p.update_traces(textposition="outside")
        st.plotly_chart(fig_p, use_container_width=True)

st.markdown("---")

# --- Calidad IA ---
st.markdown("### Indicadores de Calidad de IA")
if calidad_ia:
    col_c1, col_c2 = st.columns(2)
    with col_c1:
        fig_conf = px.bar(
            x=[r["mes"] for r in calidad_ia],
            y=[float(r["confianza_pct"] or 0) for r in calidad_ia],
            labels={"x": "Mes", "y": "Confianza (%)"},
            title="Confianza promedio IA por mes",
            color_discrete_sequence=["#8b5cf6"],
            text=[f"{r['confianza_pct']}%" for r in calidad_ia],
        )
        fig_conf.add_hline(y=70, line_dash="dash", line_color="#ef4444",
                           annotation_text="Mín. aceptable (70%)")
        fig_conf.update_layout(
            height=350, 
            margin=dict(t=40, b=20),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        fig_conf.update_traces(textposition="outside")
        st.plotly_chart(fig_conf, use_container_width=True)
    with col_c2:
        fig_t = px.line(
            x=[r["mes"] for r in calidad_ia],
            y=[r["avg_tiempo_ms"] or 0 for r in calidad_ia],
            markers=True,
            labels={"x": "Mes", "y": "Tiempo (ms)"},
            title="Tiempo promedio de respuesta IA",
        )
        fig_t.update_traces(line_color="#f59e0b", line_width=3)
        fig_t.update_layout(
            height=350, 
            margin=dict(t=40, b=20),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        st.plotly_chart(fig_t, use_container_width=True)

    # Tabla resumen calidad
    st.markdown("#### Detalle Mensual de Calidad")
    st.dataframe(
        [{
            "Mes":           r["mes"],
            "Evaluaciones":  r["evaluaciones"],
            "Confianza %":   f"{r['confianza_pct']}%" if r["confianza_pct"] is not None else "N/D",
            "Tiempo prom (ms)": r["avg_tiempo_ms"] or 0,
            "Aceptadas":     r["aceptadas"],
            "Rechazadas":    r["rechazadas"],
        } for r in calidad_ia],
        use_container_width=True,
    )
else:
    st.info("ℹ️ Sin evaluaciones de IA en el período seleccionado.")

# --- Exportar PDF ---
st.markdown("<br>", unsafe_allow_html=True)
with st.container():
    st.markdown(
        f"""
        <div style="background: white; padding: 2rem; border-radius: 12px; border: 1px solid #e2e8f0; text-align: center;">
            <h3 style="margin-top: 0;">📄 Reporte de Gestión</h3>
            <p style="color: #64748b; margin-bottom: 0.5rem;">Genera un informe estratégico completo para el período seleccionado.</p>
            <p style="color: #94a3b8; font-size: 0.85rem; margin-bottom: 1.5rem;">Periodo: {fecha_desde.strftime('%d/%m/%Y')} - {fecha_hasta.strftime('%d/%m/%Y')}</p>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    col_pdf, _ = st.columns([1, 1])
    with col_pdf:
        if st.button("Generar y Descargar Reporte Estratégico", type="primary", use_container_width=True):
            with st.spinner("Generando PDF de gestión..."):
                pdf_bytes = generar_pdf_gestion(
                    fecha_desde, fecha_hasta, kpis, tendencia, profesionales, calidad_ia
                )
            registrar_auditoria(
                usuario_id=_U["id"],
                accion="EXPORTAR_PDF_GESTION",
                mensaje=f"PDF gestión exportado: {fecha_desde} a {fecha_hasta}",
            )
            st.download_button(
                label="⬇️ Descargar Archivo",
                data=pdf_bytes,
                file_name=f"reporte_gestion_{fecha_desde.strftime('%Y%m%d')}_{fecha_hasta.strftime('%Y%m%d')}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
