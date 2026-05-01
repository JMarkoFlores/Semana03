# =============================================================================
# frontend/streamlit/app.py  —  Pantalla principal  |  triage-ia
# =============================================================================
# Página de inicio: formulario de login y panel de bienvenida.
# La navegación multi-página la gestiona Streamlit automáticamente
# a través de la carpeta pages/.
# =============================================================================

import streamlit as st
from utils import migrar_confianza_nula, registrar_auditoria, verificar_login

st.set_page_config(
    page_title="Triaje Clínico IA",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Inicialización del estado de sesión
# -----------------------------------------------------------------------------
if "usuario" not in st.session_state:
    st.session_state.usuario = None

# Corrige automaticamente registros con confianza=NULL de versiones anteriores
# Es idempotente: no hace nada si ya estan correctos.
if "_migracion_ok" not in st.session_state:
    migrar_confianza_nula()
    st.session_state["_migracion_ok"] = True

# =============================================================================
# BARRA LATERAL  —  visible en todas las páginas
# =============================================================================
with st.sidebar:
    st.image(
        "https://img.icons8.com/color/96/hospital.png",
        width=64,
    )
    st.markdown("## 🏥 Triaje Clínico IA")
    st.markdown("---")

    if st.session_state.usuario:
        u = st.session_state.usuario
        st.success(f"👤 **{u['nombre']} {u['apellido']}**")
        st.caption(f"Rol: `{u['rol']}`")
        st.markdown("---")
        st.page_link("app.py", label="🏠 Inicio")
        st.page_link("pages/nuevo_triaje.py", label="➕ Nuevo Triaje")
        st.markdown("---")
        if st.button("🔒 Cerrar Sesión", use_container_width=True):
            registrar_auditoria(
                usuario_id=u["id"],
                accion="LOGOUT",
                mensaje=f"Sesión cerrada: {u['email']}",
            )
            st.session_state.usuario = None
            st.rerun()
    else:
        st.info("Inicia sesión para continuar.")


# =============================================================================
# FORMULARIO DE LOGIN
# =============================================================================
def _mostrar_login() -> None:
    col_izq, col_cen, col_der = st.columns([1, 2, 1])
    with col_cen:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("## Iniciar Sesión")
        with st.form("form_login", clear_on_submit=False):
            email = st.text_input(
                "Correo electrónico",
                placeholder="medico@hospital.com",
            )
            contrasena = st.text_input(
                "Contraseña",
                type="password",
            )
            ingresar = st.form_submit_button(
                "Ingresar",
                use_container_width=True,
                type="primary",
            )

        if ingresar:
            if not email or not contrasena:
                st.error("Ingresa correo y contraseña.")
                return

            with st.spinner("Verificando credenciales…"):
                usuario = verificar_login(email.strip(), contrasena)

            if usuario:
                st.session_state.usuario = usuario
                registrar_auditoria(
                    usuario_id=usuario["id"],
                    accion="LOGIN",
                    mensaje=f"Sesión iniciada: {usuario['email']}",
                )
                st.rerun()
            else:
                st.error("Credenciales inválidas o usuario inactivo.")


# =============================================================================
# PANTALLA DE BIENVENIDA
# =============================================================================
def _mostrar_bienvenida() -> None:
    u = st.session_state.usuario
    st.title(f"Bienvenido, {u['nombre']} 👋")
    st.markdown(f"**Rol:** `{u['rol']}` &nbsp;|&nbsp; **Email:** {u['email']}")
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            ### ➕ Nuevo Triaje
            Registra un nuevo paciente, captura los signos vitales
            y obtén una evaluación de urgencia asistida por IA.
            """
        )
        st.page_link("pages/nuevo_triaje.py", label="Abrir formulario →")
    with col2:
        st.markdown(
            """
            ### ℹ️ Niveles de triaje (Manchester)
            | Nivel | Descripción | Tiempo |
            |-------|-------------|--------|
            | 🔴 1 | Inmediato / Crítico | 0 min |
            | 🟠 2 | Muy urgente | < 15 min |
            | 🟡 3 | Urgente | < 30 min |
            | 🟢 4 | Menos urgente | < 60 min |
            | 🔵 5 | No urgente | < 120 min |
            """
        )


# =============================================================================
# PUNTO DE ENTRADA
# =============================================================================
if st.session_state.usuario is None:
    _mostrar_login()
else:
    _mostrar_bienvenida()
