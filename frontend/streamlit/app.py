# =============================================================================
# frontend/streamlit/app.py  —  Pantalla principal  |  triage-ia
# =============================================================================
# Página de inicio: formulario de login y panel de bienvenida.
# La navegación multi-página la gestiona Streamlit automáticamente
# a través de la carpeta pages/.
# =============================================================================

import streamlit as st
from utils import migrar_confianza_nula, registrar_auditoria, verificar_login, set_custom_css, mostrar_sidebar

st.set_page_config(
    page_title="Triaje Clínico IA",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inyectar estilos personalizados y mostrar sidebar
set_custom_css()
mostrar_sidebar()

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
# FORMULARIO DE LOGIN
# =============================================================================
def _mostrar_login() -> None:
    _, col_cen, _ = st.columns([1, 1.2, 1])
    with col_cen:
        st.markdown("<br><br>", unsafe_allow_html=True)
        # Card-like container for login
        with st.container():
            st.markdown(
                """
                <div style="text-align: center; margin-bottom: 2rem;">
                    <img src="https://img.icons8.com/color/96/hospital.png" width="80">
                    <h1 style="margin-top: 1rem;">Bienvenido</h1>
                    <p style="color: #64748b;">Sistema Inteligente de Triaje Clínico</p>
                </div>
                """,
                unsafe_allow_html=True
            )
            
            with st.form("form_login", clear_on_submit=False):
                st.markdown("### Iniciar Sesión")
                email = st.text_input(
                    "Correo electrónico",
                    placeholder="medico@hospital.com",
                )
                contrasena = st.text_input(
                    "Contraseña",
                    type="password",
                )
                st.markdown("<br>", unsafe_allow_html=True)
                ingresar = st.form_submit_button(
                    "Ingresar al Sistema",
                    use_container_width=True,
                    type="primary",
                )

            if ingresar:
                if not email or not contrasena:
                    st.error("⚠️ Por favor, ingresa correo y contraseña.")
                    return

                with st.spinner("Verificando credenciales..."):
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
                    st.error("❌ Credenciales incorrectas o cuenta inactiva.")


# =============================================================================
# PANTALLA DE BIENVENIDA
# =============================================================================
def _mostrar_bienvenida() -> None:
    u = st.session_state.usuario
    
    # Hero Section
    st.markdown(
        f"""
        <div style="background-color: #2563eb; padding: 2.5rem; border-radius: 16px; color: white; margin-bottom: 2rem;">
            <h1 style="color: white; margin: 0;">Bienvenido, {u['nombre']} 👋</h1>
            <p style="font-size: 1.1rem; opacity: 0.9; margin-top: 0.5rem;">
                Has iniciado sesión como <strong>{u['rol']}</strong>. ¿Qué deseas hacer hoy?
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; height: 100%;">
                <h3 style="margin-top: 0;">➕ Nuevo Triaje</h3>
                <p style="color: #64748b; font-size: 0.9rem;">
                    Registra un nuevo paciente, captura signos vitales y obtén evaluación de IA.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )
        st.page_link("pages/nuevo_triaje.py", label="Ir a Nuevo Triaje", icon="📝")

    with col2:
        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; height: 100%;">
                <h3 style="margin-top: 0;">📊 Dashboards</h3>
                <p style="color: #64748b; font-size: 0.9rem;">
                    Visualiza métricas operativas y de gestión en tiempo real.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )
        st.page_link("pages/dashboard_operacional.py", label="Dashboard Operativo", icon="📈")
        st.page_link("pages/dashboard_gestion.py", label="Dashboard de Gestión", icon="💼")

    with col3:
        st.markdown(
            """
            <div style="background: white; padding: 1.5rem; border-radius: 12px; border: 1px solid #e2e8f0; height: 100%;">
                <h3 style="margin-top: 0;">🏥 Guía Manchester</h3>
                <p style="color: #64748b; font-size: 0.9rem;">
                    Referencia rápida de tiempos y niveles de urgencia.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )
        with st.expander("Ver tabla de niveles"):
            st.markdown(
                """
                | Nivel | Descripción | Tiempo |
                | :--- | :--- | :--- |
                | 🔴 1 | Crítico | Inmediato |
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
