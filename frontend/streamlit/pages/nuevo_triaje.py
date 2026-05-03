# =============================================================================
# frontend/streamlit/pages/nuevo_triaje.py  —  Formulario de triaje  |  triage-ia
# =============================================================================
# Flujo:
#   1. Identificar/registrar paciente (búsqueda por documento o creación).
#   2. Consultar antecedentes desde la HCE mock.
#   3. Registrar signos vitales y síntomas.
#   4. Llamar a GroqCloud para obtener evaluación de urgencia.
#   5. Confirmar y guardar en triajes + resultados_ia + logs_auditoria.
# =============================================================================

import sys
import os
from datetime import date

import streamlit as st

# Agregar el directorio padre al path para importar utils
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils import (
    buscar_paciente_por_documento,
    construir_prompt_triaje,
    crear_paciente,
    get_hce_paciente,
    guardar_resultado_ia,
    guardar_triaje,
    llamar_groq,
    post_hce_triaje,
    registrar_auditoria,
    requiere_login,
    usuario_activo,
    set_custom_css,
    mostrar_sidebar,
    n8n_sincronizar_hce,
    n8n_alerta_critica,
)

# -----------------------------------------------------------------------------
# Guardia de autenticación
# -----------------------------------------------------------------------------
requiere_login()
_U = usuario_activo()

# Inyectar estilos y mostrar sidebar
set_custom_css()
mostrar_sidebar()

# -----------------------------------------------------------------------------
# Constantes de UI
# -----------------------------------------------------------------------------
_COLORES_NIVEL = {
    "critico":  "🔴",
    "alto":     "🟠",
    "moderado": "🟡",
    "bajo":     "🟢",
}
_NIVEL_TRIAJE_NUM = {"critico": 1, "alto": 2, "moderado": 3, "bajo": 4}
_NIVEL_TRIAJE_DESC = {
    "critico":  "Inmediato",
    "alto":     "Muy urgente",
    "moderado": "Urgente",
    "bajo":     "Menos urgente",
}
_SINTOMAS_OPCIONES = [
    "Dolor torácico",
    "Dificultad respiratoria",
    "Cefalea intensa / súbita",
    "Pérdida de conciencia / síncope",
    "Confusión / desorientación",
    "Fiebre alta (> 39 °C)",
    "Vómitos persistentes",
    "Diarrea con sangre",
    "Dolor abdominal agudo",
    "Palpitaciones / taquicardia",
    "Mareos / vértigo",
    "Convulsiones",
    "Traumatismo craneal",
    "Hemorragia activa",
    "Dolor en extremidades / claudicación",
    "Rash / urticaria generalizada",
    "Alteraciones visuales súbitas",
    "Disminución de fuerza / parálisis",
]

# =============================================================================
# Inicialización de session_state
# =============================================================================
for _key, _val in {
    "paciente_seleccionado": None,
    "datos_hce": None,
    "resultado_ia": None,
    "tiempo_ia_ms": 0,
    "triaje_guardado": False,
    "triaje_id_guardado": None,
}.items():
    if _key not in st.session_state:
        st.session_state[_key] = _val


# =============================================================================
# ENCABEZADO
# =============================================================================
st.markdown(
    """
    <div style="margin-bottom: 2rem;">
        <h1 style="margin-bottom: 0.5rem;">➕ Nuevo Triaje Clínico</h1>
        <p style="color: #64748b; font-size: 1.1rem;">Completa el registro del paciente y signos vitales para la evaluación asistida por IA.</p>
    </div>
    """,
    unsafe_allow_html=True
)


# =============================================================================
# SECCIÓN 1: IDENTIFICACIÓN DEL PACIENTE
# =============================================================================
with st.container():
    st.markdown("### 1 · Identificación del Paciente")
    tab_buscar, tab_nuevo = st.tabs(["🔍 Buscar paciente existente", "👤 Registrar nuevo paciente"])

    with tab_buscar:
        col_tipo, col_num, col_btn = st.columns([1, 2, 1])
        with col_tipo:
            doc_tipo = st.selectbox("Tipo de documento", ["DNI", "CE", "Pasaporte", "RUC"], key="s_tipo")
        with col_num:
            doc_num = st.text_input("Número de documento", key="s_num", placeholder="Ej.: 47291830")
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            buscar = st.button("Buscar Paciente", use_container_width=True, key="btn_buscar", type="primary")

        if buscar:
            if not doc_num.strip():
                st.warning("⚠️ Ingresa el número de documento.")
            else:
                with st.spinner("Buscando en base de datos..."):
                    pac = buscar_paciente_por_documento(doc_tipo, doc_num.strip())
                if pac:
                    st.session_state.paciente_seleccionado = pac
                    st.success(f"✅ Paciente encontrado: **{pac['nombres']} {pac['apellidos']}**")
                else:
                    st.error("❌ Paciente no encontrado. Regístralo en la pestaña lateral.")

    with tab_nuevo:
        with st.form("form_nuevo_paciente", border=False):
            c1, c2 = st.columns(2)
            with c1:
                np_nombres = st.text_input("Nombres *", placeholder="Ej.: Carlos Alberto")
                np_fech = st.date_input(
                    "Fecha de nacimiento *",
                    min_value=date(1900, 1, 1),
                    max_value=date.today(),
                    value=date(1990, 1, 1),
                )
                np_doc_tipo = st.selectbox("Tipo de documento *", ["DNI", "CE", "Pasaporte", "RUC"])
                np_telefono = st.text_input("Teléfono", placeholder="+51 987 654 321")
                np_grupo = st.selectbox(
                    "Grupo sanguíneo",
                    ["", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
                )
            with c2:
                np_apellidos = st.text_input("Apellidos *", placeholder="Ej.: Quispe Mamani")
                np_sexo = st.radio("Sexo *", ["M", "F", "O"], horizontal=True)
                np_doc_num = st.text_input("Número de documento *", placeholder="Ej.: 47291830")
                np_email = st.text_input("Email", placeholder="paciente@correo.pe")
                np_alergias = st.text_area("Alergias conocidas", placeholder="Ej.: Penicilina, contraste yodado", height=68)

            st.markdown("<br>", unsafe_allow_html=True)
            guardar_pac = st.form_submit_button("Registrar Paciente", type="primary", use_container_width=True)

        if guardar_pac:
            campos_req = {
                "Nombres": np_nombres, "Apellidos": np_apellidos,
                "N.° documento": np_doc_num,
            }
            faltantes = [k for k, v in campos_req.items() if not v.strip()]
            if faltantes:
                st.error(f"⚠️ Campos obligatorios faltantes: {', '.join(faltantes)}")
            else:
                datos_pac = {
                    "nombres": np_nombres, "apellidos": np_apellidos,
                    "fecha_nacimiento": str(np_fech), "sexo": np_sexo,
                    "documento_tipo": np_doc_tipo, "documento_numero": np_doc_num,
                    "telefono": np_telefono or None, "email": np_email or None,
                    "grupo_sanguineo": np_grupo or None,
                    "alergias_conocidas": np_alergias or None,
                }
                with st.spinner("Registrando paciente..."):
                    nuevo_pac = crear_paciente(datos_pac)
                if nuevo_pac:
                    st.session_state.paciente_seleccionado = nuevo_pac
                    registrar_auditoria(
                        usuario_id=_U["id"],
                        accion="CREAR_PACIENTE",
                        tabla="pacientes",
                        registro_id=str(nuevo_pac["id"]),
                    )
                    st.success(f"✅ Paciente registrado: **{nuevo_pac['nombres']} {nuevo_pac['apellidos']}**")
                    st.rerun()

# Mostrar paciente activo con mejor diseño
pac_actual = st.session_state.paciente_seleccionado
if pac_actual:
    st.markdown(
        f"""
        <div style="background-color: #f8fafc; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; margin: 1.5rem 0;">
            <div style="display: flex; align-items: center; gap: 1rem; margin-bottom: 1rem;">
                <div style="background: #2563eb; color: white; padding: 0.5rem; border-radius: 50%; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; font-weight: bold;">
                    {pac_actual['nombres'][0]}
                </div>
                <div>
                    <h4 style="margin: 0;">{pac_actual['nombres']} {pac_actual['apellidos']}</h4>
                    <p style="margin: 0; color: #64748b; font-size: 0.9rem;">{pac_actual['documento_tipo']}: {pac_actual['documento_numero']}</p>
                </div>
            </div>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                <div><small style="color: #64748b;">Sexo</small><br><strong>{pac_actual['sexo']}</strong></div>
                <div><small style="color: #64748b;">Grupo Sanguíneo</small><br><strong>{pac_actual.get('grupo_sanguineo') or '—'}</strong></div>
                <div><small style="color: #64748b;">Alergias</small><br><strong style="color: #e11d48;">{pac_actual.get('alergias_conocidas') or 'Ninguna'}</strong></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


# =============================================================================
# SECCIÓN 2: CONSULTA A LA HCE
# =============================================================================
with st.container():
    st.markdown("### 2 · Antecedentes desde la HCE")

    if not pac_actual:
        st.info("ℹ️ Primero identifica o registra un paciente para consultar su historia clínica.")
    else:
        col_hce1, col_hce2 = st.columns([3, 1])
        with col_hce1:
            hce_id = st.text_input(
                "ID HCE o número de documento",
                value=pac_actual.get("documento_numero", ""),
                help="Puede ser un ID interno (HCE-001) o el número de documento del paciente.",
            )
        with col_hce2:
            st.markdown("<br>", unsafe_allow_html=True)
            btn_hce = st.button("Consultar HCE", use_container_width=True, type="secondary")

        if btn_hce and hce_id.strip():
            with st.spinner("Consultando Historia Clínica Electrónica..."):
                hce_data = get_hce_paciente(hce_id.strip())
            if hce_data:
                st.session_state.datos_hce = hce_data
                st.success("✅ Antecedentes obtenidos exitosamente de la HCE.")
            else:
                st.warning("⚠️ No se encontraron datos en la HCE para ese identificador.")

        if st.session_state.datos_hce:
            ant = st.session_state.datos_hce.get("antecedentes", {})
            with st.expander("📂 Ver Historial Clínico Importado", expanded=False):
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**🩺 Antecedentes patológicos:**")
                    for item in ant.get("patologicos", []) or ["Sin registro"]:
                        st.markdown(f"- {item}")
                    st.markdown("**🚫 Alergias:**")
                    for item in ant.get("alergias", []) or ["Sin registro"]:
                        st.markdown(f"- {item}")
                with c2:
                    st.markdown("**💊 Medicación actual:**")
                    for med in ant.get("medicacion_actual", []) or [{"medicamento": "Sin registro"}]:
                        frec = med.get("frecuencia", "")
                        st.markdown(f"- {med['medicamento']}" + (f" ({frec})" if frec else ""))
                    st.markdown("**🔪 Cirugías:**")
                    for item in ant.get("quirurgicos", []) or ["Sin registro"]:
                        st.markdown(f"- {item}")

st.markdown("---")


# =============================================================================
# SECCIÓN 3: SIGNOS VITALES Y SÍNTOMAS
# =============================================================================
with st.container():
    st.markdown("### 3 · Signos Vitales y Síntomas")

    with st.form("form_triaje", border=False):
        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; margin-bottom: 1.5rem;">
                <h5 style="margin-top: 0;">Motivo de consulta</h5>
            """,
            unsafe_allow_html=True
        )
        motivo = st.text_area(
            "Motivo de consulta *",
            placeholder="Describe brevemente por qué acude el paciente...",
            height=80,
            label_visibility="collapsed",
        )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; margin-bottom: 1.5rem;">
                <h5 style="margin-top: 0;">Signos vitales</h5>
            """,
            unsafe_allow_html=True
        )
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            pa_sis = st.number_input("PA sistólica (mmHg)", min_value=0, max_value=300, value=120)
            temp = st.number_input("Temperatura (°C)", min_value=30.0, max_value=45.0, value=36.5, step=0.1, format="%.1f")
        with c2:
            pa_dia = st.number_input("PA diastólica (mmHg)", min_value=0, max_value=200, value=80)
            spo2 = st.number_input("Saturación O₂ (%)", min_value=0.0, max_value=100.0, value=98.0, step=0.1, format="%.1f")
        with c3:
            fc = st.number_input("Frec. cardíaca (lpm)", min_value=0, max_value=300, value=80)
            peso = st.number_input("Peso (kg)", min_value=0.0, max_value=300.0, value=70.0, step=0.1, format="%.1f")
        with c4:
            dolor = st.slider("Escala de dolor", min_value=0, max_value=10, value=0)
            talla = st.number_input("Talla (cm)", min_value=0.0, max_value=250.0, value=170.0, step=0.5, format="%.1f")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; margin-bottom: 1.5rem;">
                <h5 style="margin-top: 0;">Síntomas presentes</h5>
            """,
            unsafe_allow_html=True
        )
        sintomas_sel = st.multiselect(
            "Selecciona los síntomas",
            options=_SINTOMAS_OPCIONES,
            label_visibility="collapsed",
        )
        sintomas_libre = st.text_area(
            "Síntomas adicionales (texto libre)",
            placeholder="Describe otros síntomas no listados arriba...",
            height=70,
        )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; margin-bottom: 1.5rem;">
                <h5 style="margin-top: 0;">Antecedentes adicionales y observaciones</h5>
            """,
            unsafe_allow_html=True
        )
        c1, c2 = st.columns(2)
        with c1:
            antec_manual = st.text_area(
                "Antecedentes patológicos (manual)",
                placeholder="Ej.: HTA, diabetes...",
                height=68,
            )
        with c2:
            alerg_manual = st.text_area(
                "Alergias (manual)",
                placeholder="Ej.: Penicilina, AINEs...",
                height=68,
            )
        med_manual = st.text_area(
            "Medicación actual (manual)",
            placeholder="Ej.: Metformina 850 mg c/12 h...",
            height=60,
        )

        observaciones = st.text_area(
            "Observaciones clínicas finales",
            placeholder="Cualquier otra información relevante...",
            height=68,
        )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        btn_ia = st.form_submit_button(
            "🤖 Realizar Evaluación con IA",
            type="primary",
            use_container_width=True,
        )

# =============================================================================
# LLAMADA A GROQCLOUD
# =============================================================================
if btn_ia:
    if not pac_actual:
        st.error("Debes identificar un paciente antes de realizar el triaje.")
        st.stop()
    if not motivo.strip():
        st.error("El motivo de consulta es obligatorio.")
        st.stop()

    # Obtener antecedentes: preferir HCE si disponible
    hce = st.session_state.datos_hce
    ant_hce = hce.get("antecedentes", {}) if hce else {}

    def _lista_a_texto(lst):
        return ", ".join(lst) if lst else None

    antecedentes_txt = (
        _lista_a_texto(ant_hce.get("patologicos")) or antec_manual.strip() or None
    )
    alergias_txt = (
        _lista_a_texto(ant_hce.get("alergias")) or alerg_manual.strip() or None
    )
    medicacion_txt = (
        _lista_a_texto(
            [f"{m['medicamento']}" for m in (ant_hce.get("medicacion_actual") or [])]
        )
        or med_manual.strip()
        or None
    )
    sintomas_completos = sintomas_sel + (
        [sintomas_libre.strip()] if sintomas_libre.strip() else []
    )

    # Calcular edad
    fecha_nac = pac_actual.get("fecha_nacimiento")
    try:
        if hasattr(fecha_nac, "year"):
            edad = date.today().year - fecha_nac.year
        else:
            from datetime import date as _d
            fn = _d.fromisoformat(str(fecha_nac))
            edad = date.today().year - fn.year
    except Exception:
        edad = "No indicada"

    payload_ia = {
        "edad": edad,
        "sexo": pac_actual.get("sexo", "—"),
        "antecedentes": antecedentes_txt,
        "alergias": alergias_txt,
        "medicacion": medicacion_txt,
        "pa_sis": pa_sis,
        "pa_dia": pa_dia,
        "fc": fc,
        "temp": temp,
        "spo2": spo2,
        "dolor": dolor,
        "motivo": motivo.strip(),
        "sintomas": ", ".join(sintomas_completos) if sintomas_completos else None,
        "observaciones": observaciones.strip() or None,
    }

    prompt = construir_prompt_triaje(payload_ia)

    with st.spinner("Consultando IA de triaje (GroqCloud)… puede tardar hasta 30 s"):
        resultado_ia, tiempo_ms = llamar_groq(prompt)

    st.session_state.resultado_ia = resultado_ia
    st.session_state.tiempo_ia_ms = tiempo_ms
    st.session_state.triaje_guardado = False
    st.session_state._payload_ia = payload_ia  # para guardar luego
    st.session_state._vitales = {
        "pa_sis": pa_sis, "pa_dia": pa_dia, "fc": fc,
        "temp": temp, "spo2": spo2, "dolor": dolor,
        "peso": peso, "talla": talla,
        "motivo": motivo.strip(), "observaciones": observaciones.strip() or None,
    }


# =============================================================================
# SECCIÓN 4: RESULTADO DE LA IA
# =============================================================================
resultado = st.session_state.resultado_ia

if resultado:
    st.markdown("---")
    st.subheader("4 · Resultado del Triaje IA")

    if "error" in resultado:
        st.error(f"❌ Error de la IA: {resultado['error']}")
        if "raw" in resultado:
            with st.expander("Respuesta cruda"):
                st.code(resultado["raw"])
    else:
        nivel = resultado.get("nivel_urgencia", "bajo").lower()
        nivel_desc = _NIVEL_TRIAJE_DESC.get(nivel, "Desconocido")
        color_emoji = _COLORES_NIVEL.get(nivel, "⚪")

        # Encabezado del resultado — SOLO variables seguras (nivel, emoji, ms)
        st.markdown(
            f"""
            <div style="background-color: white; padding: 1.5rem 2rem; border-radius: 16px;
                        border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);
                        display: flex; justify-content: space-between; align-items: center;
                        margin-bottom: 1rem;">
                <div>
                    <h2 style="margin: 0; color: #0f172a;">Resultado de Evaluaci&#243;n IA</h2>
                    <p style="color: #64748b; margin: 4px 0 0;">Procesado en {st.session_state.tiempo_ia_ms} ms</p>
                </div>
                <div style="background-color: #f8fafc; padding: 0.75rem 1.5rem;
                            border-radius: 12px; border: 1px solid #e2e8f0;
                            font-weight: 600; font-size: 1.05rem; color: #0f172a;">
                    {color_emoji}&nbsp; Nivel {nivel.capitalize()}: {nivel_desc}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # ── Justificación ── usando componentes nativos (sin HTML con datos de Groq)
        st.markdown("##### 📝 Justificación clínica")
        st.info(resultado.get("justificacion", "—"))

        # ── Columnas: Dx Diferenciales | Signos de Alarma ─────────────────
        col_dx, col_sa = st.columns(2)

        with col_dx:
            st.markdown("##### 🔍 Dx Diferenciales")
            dxs = resultado.get("diagnosticos_diferenciales", [])
            if isinstance(dxs, list) and dxs:
                for dx in dxs:
                    st.markdown(f"- {dx}")
            else:
                st.markdown("_Sin datos_")

        with col_sa:
            st.markdown("##### ⚠️ Signos de Alarma")
            signos = resultado.get("signos_alarma", [])
            if isinstance(signos, list) and signos:
                for sa in signos:
                    st.markdown(f"- :red[{sa}]")
            else:
                st.markdown("_Sin datos_")

        # ── Recomendaciones ────────────────────────────────────────────────
        st.markdown("##### ✅ Recomendaciones")
        recs = resultado.get("recomendaciones", [])
        if isinstance(recs, list) and recs:
            n_cols = min(len(recs), 3)
            cols_rec = st.columns(n_cols)
            for i, rec in enumerate(recs):
                with cols_rec[i % n_cols]:
                    st.success(f"→ {rec}")
        else:
            st.markdown("_Sin recomendaciones_")

        st.markdown("")  # espaciado


        # -----------------------------------------------------------------
        # GUARDAR RESULTADO
        # -----------------------------------------------------------------
        if not st.session_state.triaje_guardado:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("💾 Confirmar y Guardar en Sistema", type="primary", use_container_width=True):
                vitales = st.session_state.get("_vitales", {})
                payload_ia = st.session_state.get("_payload_ia", {})

                datos_triaje = {
                    "paciente_id": str(pac_actual["id"]),
                    "usuario_id": str(_U["id"]),
                    "motivo_consulta": vitales.get("motivo"),
                    "temperatura_c": vitales.get("temp"),
                    "presion_sistolica": vitales.get("pa_sis"),
                    "presion_diastolica": vitales.get("pa_dia"),
                    "frecuencia_cardiaca": vitales.get("fc"),
                    "saturacion_o2": vitales.get("spo2"),
                    "escala_dolor": vitales.get("dolor"),
                    "peso_kg": vitales.get("peso"),
                    "talla_cm": vitales.get("talla"),
                    "nivel_triaje": _NIVEL_TRIAJE_NUM.get(nivel, 3),
                    "descripcion_nivel": nivel_desc,
                    "estado": "pendiente",
                    "observaciones": vitales.get("observaciones"),
                }

                with st.spinner("Guardando triaje…"):
                    triaje_id = guardar_triaje(datos_triaje)

                if triaje_id:
                    guardar_resultado_ia(
                        triaje_id=triaje_id,
                        resultado=resultado,
                        payload_entrada=payload_ia,
                        tiempo_ms=st.session_state.tiempo_ia_ms,
                    )
                    _pia = st.session_state.get("_payload_ia", {})
                    post_hce_triaje({
                        "triaje_id": triaje_id,
                        "paciente_id": str(pac_actual["id"]),
                        "documento_numero": pac_actual.get("documento_numero", ""),
                        "nivel_triaje": _NIVEL_TRIAJE_NUM.get(nivel, 3),
                        "observaciones": vitales.get("observaciones"),
                        "paciente_info": {
                            "nombres": pac_actual.get("nombres", ""),
                            "apellidos": pac_actual.get("apellidos", ""),
                            "fecha_nacimiento": str(pac_actual.get("fecha_nacimiento", "")),
                            "sexo": pac_actual.get("sexo", ""),
                            "grupo_sanguineo": pac_actual.get("grupo_sanguineo", ""),
                        },
                        "antecedentes": {
                            "patologicos": [_pia["antecedentes"]] if _pia.get("antecedentes") else [],
                            "alergias": [_pia["alergias"]] if _pia.get("alergias") else [],
                            "medicacion_actual": (
                                [{"medicamento": _pia["medicacion"]}]
                                if _pia.get("medicacion") else []
                            ),
                            "quirurgicos": [],
                            "ultima_consulta": str(date.today()),
                        },
                    })
                    registrar_auditoria(
                        usuario_id=_U["id"],
                        accion="CREAR_TRIAJE_IA",
                        tabla="triajes",
                        registro_id=triaje_id,
                        mensaje=f"Triaje guardado con nivel IA: {nivel}",
                    )

                    # ── Disparar workflows de n8n ──────────────────────────
                    nivel_num = _NIVEL_TRIAJE_NUM.get(nivel, 3)

                    # Workflow 1: Sincronización con HCE (siempre)
                    sync_ok = n8n_sincronizar_hce(triaje_id)

                    # Workflow 2: Alerta crítica (solo si nivel 1 o 2)
                    alerta_ok = n8n_alerta_critica(triaje_id, nivel_num)

                    # Feedback visual (informativo, no bloquea)
                    if sync_ok:
                        st.toast("🔗 n8n: Sincronización HCE iniciada", icon="✅")
                    else:
                        st.toast("⚠️ n8n: Sincronización HCE no disponible", icon="ℹ️")

                    if alerta_ok:
                        st.toast("🚨 n8n: Alerta crítica enviada", icon="🚨")
                    # ── Fin n8n ────────────────────────────────────────────

                    st.session_state.triaje_guardado = True
                    st.session_state.triaje_id_guardado = triaje_id
                    st.rerun()

        else:
            tid = st.session_state.triaje_id_guardado
            st.success(f"✅ Triaje guardado correctamente. ID: `{tid}`")
            if st.button("🔄 Realizar nuevo triaje", use_container_width=True):
                for k in ["paciente_seleccionado", "datos_hce", "resultado_ia",
                          "triaje_guardado", "triaje_id_guardado", "_payload_ia", "_vitales"]:
                    st.session_state[k] = None if k != "triaje_guardado" else False
                st.rerun()
