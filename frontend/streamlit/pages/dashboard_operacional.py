# =============================================================================
# frontend/streamlit/pages/dashboard_operacional.py
# Dashboard Operacional  |  Sistema de Triaje Clínico IA
# =============================================================================
# Muestra: triajes del día, distribución por nivel, tiempos de IA, exporta PDF.
# =============================================================================

import io
import os
import sys
from datetime import date, timedelta

import matplotlib
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from fpdf import FPDF

matplotlib.use("Agg")  # backend sin interfaz gráfica

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils import (
    get_conn,
    registrar_auditoria,
    requiere_login,
    usuario_activo,
    set_custom_css,
    mostrar_sidebar,
    actualizar_estado_triaje,
)

import psycopg2.extras

# -----------------------------------------------------------------------------
requiere_login()
_U = usuario_activo()

# Inyectar estilos y mostrar sidebar
set_custom_css()
mostrar_sidebar()

# =============================================================================
# COLORES POR NIVEL
# =============================================================================
_COLOR_NIVEL = {1: "#e74c3c", 2: "#e67e22", 3: "#f1c40f", 4: "#2ecc71", 5: "#3498db"}
_LABEL_NIVEL = {1: "1-Critico", 2: "2-Alto", 3: "3-Moderado", 4: "4-Menos Urgente", 5: "5-No Urgente"}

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


def cargar_triajes_dia(fecha_sel: date) -> list:
    return _query(
        """
        SELECT t.id,
               TO_CHAR(t.fecha_triaje AT TIME ZONE 'America/Lima', 'HH24:MI') AS hora,
               p.nombres || ' ' || p.apellidos               AS paciente,
               p.documento_numero,
               t.nivel_triaje,
               COALESCE(t.descripcion_nivel, '—')            AS nivel_desc,
               t.estado,
               t.motivo_consulta,
               t.temperatura_c,
               t.presion_sistolica,
               t.presion_diastolica,
               t.frecuencia_cardiaca,
               t.saturacion_o2,
               t.escala_dolor,
               u.nombre || ' ' || u.apellido                 AS profesional
        FROM   triajes t
        JOIN   pacientes p ON p.id = t.paciente_id
        JOIN   usuarios  u ON u.id = t.usuario_id
        WHERE  t.fecha_triaje::date = %s
        ORDER  BY t.fecha_triaje DESC
        """,
        (fecha_sel,),
    )


def cargar_distribucion_nivel(fecha_sel: date) -> list:
    return _query(
        """
        SELECT nivel_triaje,
               COALESCE(descripcion_nivel, 'Sin nivel') AS descripcion,
               COUNT(*) AS total
        FROM   triajes
        WHERE  fecha_triaje::date = %s AND nivel_triaje IS NOT NULL
        GROUP  BY nivel_triaje, descripcion_nivel
        ORDER  BY nivel_triaje
        """,
        (fecha_sel,),
    )


def cargar_distribucion_estado(fecha_sel: date) -> list:
    return _query(
        """
        SELECT estado, COUNT(*) AS total
        FROM   triajes
        WHERE  fecha_triaje::date = %s
        GROUP  BY estado
        ORDER  BY total DESC
        """,
        (fecha_sel,),
    )


def cargar_stats_ia(fecha_sel: date) -> dict:
    rows = _query(
        """
        SELECT ROUND(AVG(r.tiempo_respuesta_ms))            AS avg_ms,
               MAX(r.tiempo_respuesta_ms)                   AS max_ms,
               MIN(r.tiempo_respuesta_ms)                   AS min_ms,
               ROUND(AVG(r.confianza::numeric) * 100, 1)   AS confianza_pct,
               COUNT(r.id)                                  AS total_ia
        FROM   resultados_ia r
        JOIN   triajes t ON t.id = r.triaje_id
        WHERE  t.fecha_triaje::date = %s
        """,
        (fecha_sel,),
    )
    return rows[0] if rows else {}


# =============================================================================
# GENERACIÓN DE PDF
# =============================================================================
def _fig_matplotlib_a_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    buf.seek(0)
    return buf.read()


def generar_pdf(fecha_sel: date, triajes: list, dist_nivel: list,
                dist_estado: list, stats_ia: dict) -> bytes:
    """Genera el reporte PDF operacional con fpdf2."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(15, 15, 15)
    pdf.add_page()

    # --- Encabezado ---
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Reporte Operacional de Triaje", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, f"Fecha: {fecha_sel.strftime('%d/%m/%Y')}   |   Total triajes: {len(triajes)}",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    # --- Resumen ejecutivo ---
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Resumen Ejecutivo", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)

    urgentes = sum(1 for t in triajes if (t.get("nivel_triaje") or 0) <= 2)
    atendidos = sum(1 for t in triajes if t.get("estado") == "atendido")
    tasa = f"{urgentes / len(triajes) * 100:.1f}%" if triajes else "0%"

    for linea in [
        f"Total de triajes del dia: {len(triajes)}",
        f"Casos criticos/altos: {urgentes} ({tasa})",
        f"Pacientes atendidos: {atendidos}",
        f"Evaluaciones IA realizadas: {stats_ia.get('total_ia', 0)}",
        f"Tiempo promedio IA: {stats_ia.get('avg_ms', 'N/D')} ms",
        f"Confianza promedio IA: {stats_ia.get('confianza_pct', 'N/D')}%",
    ]:
        pdf.cell(0, 7, f"  - {linea}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # --- Grafico distribucion nivel ---
    if dist_nivel:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "2. Distribucion por Nivel de Urgencia", new_x="LMARGIN", new_y="NEXT")

        niveles = [str(r["nivel_triaje"]) for r in dist_nivel]
        totales = [r["total"] for r in dist_nivel]
        colores = [_COLOR_NIVEL.get(r["nivel_triaje"], "#95a5a6") for r in dist_nivel]

        fig, ax = plt.subplots(figsize=(6, 3))
        bars = ax.bar(niveles, totales, color=colores, edgecolor="white", linewidth=0.8)
        ax.set_xlabel("Nivel de Triaje")
        ax.set_ylabel("Cantidad")
        ax.set_title("Triajes por nivel")
        for bar, val in zip(bars, totales):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.1,
                    str(val), ha="center", va="bottom", fontsize=9)
        plt.tight_layout()
        img_bytes = _fig_matplotlib_a_bytes(fig)
        plt.close(fig)

        img_buf = io.BytesIO(img_bytes)
        pdf.image(img_buf, x=20, w=130)
        pdf.ln(4)

    # --- Grafico estado ---
    if dist_estado:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "3. Distribucion por Estado", new_x="LMARGIN", new_y="NEXT")

        estados = [r["estado"] for r in dist_estado]
        totales_e = [r["total"] for r in dist_estado]
        fig2, ax2 = plt.subplots(figsize=(5, 3))
        ax2.pie(totales_e, labels=estados, autopct="%1.0f%%",
                colors=["#3498db", "#2ecc71", "#e74c3c", "#e67e22", "#9b59b6"])
        ax2.set_title("Estado de triajes")
        plt.tight_layout()
        img2_bytes = _fig_matplotlib_a_bytes(fig2)
        plt.close(fig2)

        img2_buf = io.BytesIO(img2_bytes)
        pdf.image(img2_buf, x=35, w=110)
        pdf.ln(4)

    # --- Tabla triajes ---
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "4. Detalle de Triajes del Dia", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 8)

    cols = [("Hora", 16), ("Paciente", 52), ("Nivel", 22), ("Estado", 24), ("Profesional", 46)]
    for nombre, ancho in cols:
        pdf.cell(ancho, 7, nombre, border=1, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    for t in triajes[:60]:
        hora = str(t.get("hora", "—"))
        pac = str(t.get("paciente", "—"))[:28]
        nivel = str(t.get("nivel_triaje") or "—")
        estado = str(t.get("estado", "—"))
        prof = str(t.get("profesional", "—"))[:24]
        for val, ancho in [(hora, 16), (pac, 52), (nivel, 22), (estado, 24), (prof, 46)]:
            pdf.cell(ancho, 6, val, border=1)
        pdf.ln()

    return bytes(pdf.output())


# =============================================================================
# INTERFAZ STREAMLIT
# =============================================================================
st.markdown(
    """
    <div style="margin-bottom: 2rem;">
        <h1 style="margin-bottom: 0.5rem;">📊 Dashboard Operacional</h1>
        <p style="color: #64748b; font-size: 1.1rem;">Monitoreo en tiempo real de los triajes realizados hoy.</p>
    </div>
    """,
    unsafe_allow_html=True
)

# Selector de fecha en un container estilizado
with st.container():
    col_fecha, col_refresh, _ = st.columns([2, 1, 2])
    with col_fecha:
        fecha_sel = st.date_input("Consultar fecha específica", value=date.today(), max_value=date.today())
    with col_refresh:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🔄 Actualizar", use_container_width=True):
            st.rerun()

# Cargar datos
with st.spinner("Cargando datos operativos..."):
    triajes     = cargar_triajes_dia(fecha_sel)
    dist_nivel  = cargar_distribucion_nivel(fecha_sel)
    dist_estado = cargar_distribucion_estado(fecha_sel)
    stats_ia    = cargar_stats_ia(fecha_sel)

# --- Métricas resumen ---
st.markdown("<br>", unsafe_allow_html=True)
urgentes  = sum(1 for t in triajes if (t.get("nivel_triaje") or 0) <= 2)
atendidos = sum(1 for t in triajes if t.get("estado") == "atendido")

m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    st.metric("Total triajes", len(triajes))
with m2:
    st.metric("Críticos / Altos", urgentes, delta=None)
with m3:
    st.metric("Atendidos", atendidos)
with m4:
    st.metric("Tiempo prom. IA", f"{stats_ia.get('avg_ms', '—')} ms" if stats_ia.get('avg_ms') else "—")
with m5:
    st.metric("Confianza IA", f"{stats_ia.get('confianza_pct', '—')}%" if stats_ia.get('confianza_pct') else "—")

st.markdown("---")

# --- Gráficos ---
col_izq, col_der = st.columns(2)

with col_izq:
    st.markdown("### Distribución por Nivel")
    if dist_nivel:
        labels = [_LABEL_NIVEL.get(r["nivel_triaje"], str(r["nivel_triaje"])) for r in dist_nivel]
        values = [r["total"] for r in dist_nivel]
        colors = [_COLOR_NIVEL.get(r["nivel_triaje"], "#95a5a6") for r in dist_nivel]
        fig = go.Figure(go.Pie(
            labels=labels, values=values, marker_colors=colors,
            hole=0.4, textinfo="label+value+percent",
        ))
        fig.update_layout(
            margin=dict(t=20, b=20, l=10, r=10), 
            height=350,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("ℹ️ Sin datos de niveles para esta fecha.")

with col_der:
    st.markdown("### Distribución por Estado")
    if dist_estado:
        df_e = {"Estado": [r["estado"].capitalize() for r in dist_estado],
                "Total":  [r["total"]  for r in dist_estado]}
        fig2 = px.bar(df_e, x="Estado", y="Total",
                      color="Estado", text="Total",
                      color_discrete_sequence=px.colors.qualitative.Safe)
        fig2.update_layout(
            showlegend=False, 
            margin=dict(t=20, b=20), 
            height=350,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        fig2.update_traces(textposition="outside")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("ℹ️ Sin datos de estado para esta fecha.")

# --- Tabla interactiva con gestión de estados ---
st.markdown("---")
st.markdown(f"### 🗂️ Detalle de Triajes ({len(triajes)} registros)")

_ESTADOS_OPCIONES = ["pendiente", "en_atencion", "atendido", "derivado", "alta"]
_ESTADO_EMOJI = {
    "pendiente":   "⏳",
    "en_atencion": "🔵",
    "atendido":    "✅",
    "derivado":    "🔀",
    "alta":        "🏠",
}
_NIVEL_ICONO = {1: "🔴", 2: "🟠", 3: "🟡", 4: "🟢", 5: "🔵"}

if triajes:
    # Cabecera de la tabla
    hdr = st.columns([1, 2.5, 1.2, 1.5, 2.5, 2, 1.8])
    for col, label in zip(hdr, ["Hora", "Paciente", "Nivel", "Estado actual", "Cambiar estado", "Motivo", "Signos vitales"]):
        col.markdown(f"**{label}**")
    st.markdown("<hr style='margin:4px 0 8px'>", unsafe_allow_html=True)

    for idx, t in enumerate(triajes):
        nivel_n  = t.get("nivel_triaje")
        icono_n  = _NIVEL_ICONO.get(nivel_n, "⚪")
        estado   = t.get("estado", "pendiente")
        emoji_e  = _ESTADO_EMOJI.get(estado, "❓")
        triaje_id = str(t.get("id", ""))

        c_hora, c_pac, c_nivel, c_estado, c_cambio, c_motivo, c_vitales = st.columns([1, 2.5, 1.2, 1.5, 2.5, 2, 1.8])

        c_hora.write(t.get("hora", "—"))
        c_pac.write(f"**{t.get('paciente','—')}**")
        c_nivel.write(f"{icono_n} {t.get('nivel_desc','—')}")
        c_estado.write(f"{emoji_e} {estado.replace('_',' ').capitalize()}")

        with c_cambio:
            nuevo = st.selectbox(
                label="",
                options=_ESTADOS_OPCIONES,
                index=_ESTADOS_OPCIONES.index(estado) if estado in _ESTADOS_OPCIONES else 0,
                key=f"sel_{triaje_id}_{idx}",
                label_visibility="collapsed",
            )
            if nuevo != estado:
                if st.button("💾 Guardar", key=f"btn_{triaje_id}_{idx}", type="primary", use_container_width=True):
                    ok = actualizar_estado_triaje(
                        triaje_id=triaje_id,
                        nuevo_estado=nuevo,
                        usuario_id=_U["id"],
                    )
                    if ok:
                        st.success(f"✅ Estado actualizado a **{nuevo}**")
                        st.rerun()

        c_motivo.write((t.get("motivo_consulta") or "—")[:45])
        c_vitales.caption(
            f"PA {t.get('presion_sistolica','—')}/{t.get('presion_diastolica','—')} · "
            f"FC {t.get('frecuencia_cardiaca','—')} · "
            f"T° {t.get('temperatura_c','—')}"
        )

    st.markdown("<hr style='margin:8px 0'>", unsafe_allow_html=True)
else:
    st.info(f"No hay triajes registrados para el {fecha_sel.strftime('%d/%m/%Y')}.")

# --- Exportar PDF ---
st.markdown("<br>", unsafe_allow_html=True)
with st.container():
    st.markdown(
        """
        <div style="background: white; padding: 2rem; border-radius: 12px; border: 1px solid #e2e8f0; text-align: center;">
            <h3 style="margin-top: 0;">📄 Reporte PDF</h3>
            <p style="color: #64748b; margin-bottom: 1.5rem;">Genera un informe detallado con todas las métricas y el listado de triajes del día.</p>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    col_pdf, _ = st.columns([1, 1])
    with col_pdf:
        if st.button("Generar y Descargar Reporte PDF", type="primary", use_container_width=True):
            with st.spinner("Generando PDF..."):
                pdf_bytes = generar_pdf(fecha_sel, triajes, dist_nivel, dist_estado, stats_ia)
            registrar_auditoria(
                usuario_id=_U["id"],
                accion="EXPORTAR_PDF_OPERACIONAL",
                mensaje=f"PDF operacional exportado para {fecha_sel}",
            )
            st.download_button(
                label="⬇️ Descargar Archivo",
                data=pdf_bytes,
                file_name=f"reporte_operacional_{fecha_sel.strftime('%Y%m%d')}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
