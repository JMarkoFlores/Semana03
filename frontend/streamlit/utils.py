# =============================================================================
# frontend/streamlit/utils.py  —  Utilidades compartidas  |  triage-ia
# =============================================================================

import json
import os
import time
from typing import Optional

import psycopg2
import psycopg2.extras
import requests
import streamlit as st
from dotenv import load_dotenv
from werkzeug.security import check_password_hash

load_dotenv()

# =============================================================================
# UI / ESTILOS
# =============================================================================
def set_custom_css() -> None:
    """Inyecta CSS personalizado para mejorar la UI/UX."""
    st.markdown(
        """
        <style>
        /* Importar fuentes modernas */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        /* Reset y fuentes globales */
        html, body, [class*="css"] {
            font-family: 'Inter', sans-serif;
        }

        /* Ocultar la navegación automática de Streamlit (la lista de páginas) */
        [data-testid="stSidebarNav"] {
            display: none;
        }

        /* Estilo de la barra lateral */
        [data-testid="stSidebar"] {
            background-color: #f8f9fa;
            border-right: 1px solid #e9ecef;
        }
        [data-testid="stSidebar"] .stMarkdown h2 {
            color: #1e293b;
            font-weight: 700;
        }

        /* Botones personalizados */
        .stButton > button {
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.2s ease;
            border: 1px solid #e2e8f0;
        }
        .stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }
        .stButton > button[kind="primary"] {
            background-color: #2563eb;
            border: none;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #1d4ed8;
        }

        /* Contenedores y Cards */
        div.stMetric {
            background-color: #ffffff;
            padding: 15px;
            border-radius: 12px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            border: 1px solid #f1f5f9;
        }

        /* Inputs y Selects */
        .stTextInput > div > div > input,
        .stSelectbox > div > div > div {
            border-radius: 8px !important;
        }

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background-color: transparent;
        }
        .stTabs [data-baseweb="tab"] {
            height: 40px;
            border-radius: 8px 8px 0 0;
            padding: 0 16px;
            background-color: #f1f5f9;
            border: none;
            color: #64748b;
        }
        .stTabs [aria-selected="true"] {
            background-color: #ffffff !important;
            color: #2563eb !important;
            font-weight: 600 !important;
        }

        /* Títulos y Headers */
        h1 {
            color: #0f172a;
            font-weight: 800 !important;
            letter-spacing: -0.025em;
        }
        h2, h3 {
            color: #1e293b;
            font-weight: 700 !important;
        }

        /* Alertas */
        .stAlert {
            border-radius: 12px;
            border: none;
        }

        /* Tablas */
        .stTable {
            border-radius: 12px;
            overflow: hidden;
            border: 1px solid #e2e8f0;
        }

        /* Divisores */
        hr {
            margin: 2rem 0;
            border-color: #e2e8f0;
        }

        /* Badges personalizados */
        .badge {
            padding: 4px 8px;
            border-radius: 6px;
            font-size: 0.85em;
            font-weight: 600;
        }
        .badge-critico { background-color: #fee2e2; color: #991b1b; }
        .badge-alto { background-color: #ffedd5; color: #9a3412; }
        .badge-moderado { background-color: #fef9c3; color: #854d0e; }
        .badge-bajo { background-color: #dcfce7; color: #166534; }

        /* Footer o info */
        .stCaption {
            color: #64748b;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def mostrar_sidebar() -> None:
    """Muestra la barra lateral personalizada con navegación."""
    with st.sidebar:
        st.image(
            "https://img.icons8.com/color/96/hospital.png",
            width=64,
        )
        st.markdown("## 🏥 Triaje Clínico IA")
        st.markdown("---")

        if st.session_state.get("usuario"):
            u = st.session_state.usuario
            st.success(f"👤 **{u['nombre']} {u['apellido']}**")
            st.caption(f"Rol: `{u['rol']}`")
            st.markdown("---")
            
            # Navegación manual (ya que ocultamos la automática)
            st.page_link("app.py", label="🏠 Inicio")
            st.page_link("pages/nuevo_triaje.py", label="➕ Nuevo Triaje")
            st.page_link("pages/dashboard_operacional.py", label="📊 Dashboard Operativo")
            st.page_link("pages/dashboard_gestion.py", label="📈 Dashboard de Gestión")
            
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
# BASE DE DATOS
# =============================================================================
def get_conn() -> psycopg2.extensions.connection:
    """Abre y retorna una conexión directa a PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        dbname=os.getenv("POSTGRES_DB", "triage_db"),
        user=os.getenv("POSTGRES_USER", "triage_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=5,
        options="-c client_encoding=UTF8",
    )


# =============================================================================
# AUTENTICACIÓN
# =============================================================================
def verificar_login(email: str, contrasena: str) -> Optional[dict]:
    """
    Verifica credenciales contra la tabla `usuarios`.
    Retorna el dict del usuario o None si falla.
    """
    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, nombre, apellido, email, contrasena_hash, rol, activo
                FROM   usuarios
                WHERE  email = %s
                """,
                (email,),
            )
            usuario = cur.fetchone()
        conn.close()
    except psycopg2.Error as exc:
        st.error(f"Error de conexión a la base de datos: {exc}")
        return None

    if not usuario or not usuario["activo"]:
        return None
    if not check_password_hash(usuario["contrasena_hash"], contrasena):
        return None
    return dict(usuario)


def usuario_activo() -> Optional[dict]:
    """Retorna el usuario de sesión o None si no está autenticado."""
    return st.session_state.get("usuario")


def requiere_login() -> bool:
    """
    Verifica sesión activa. Si no hay sesión, muestra aviso y retorna False.
    Usar al inicio de cada página protegida.
    """
    if not usuario_activo():
        st.warning("Debes iniciar sesión para acceder a esta página.")
        st.stop()
        return False
    return True


# =============================================================================
# MOCK HCE
# =============================================================================
_HCE_BASE = os.getenv("MOCK_HCE_BASE_URL", "http://localhost:8100")


def get_hce_paciente(paciente_id: str) -> Optional[dict]:
    """
    Consulta la HCE mock por ID interno (HCE-001) o número de documento.
    Retorna el dict del paciente o None si no se encuentra o hay error.
    """
    try:
        r = requests.get(
            f"{_HCE_BASE}/hce/paciente/{paciente_id}",
            timeout=5,
        )
        if r.status_code == 200:
            return r.json().get("paciente")
        return None
    except requests.exceptions.ConnectionError:
        st.warning("No se pudo conectar a la HCE mock. Verifique que esté activa.")
        return None
    except requests.exceptions.Timeout:
        st.warning("La HCE mock no respondió a tiempo.")
        return None
    except Exception as exc:
        st.warning(f"Error al consultar HCE: {exc}")
        return None


def post_hce_triaje(payload: dict) -> bool:
    """Envía el resultado del triaje a la HCE mock (webhook/callback)."""
    try:
        r = requests.post(
            f"{_HCE_BASE}/hce/triaje",
            json=payload,
            timeout=5,
        )
        return r.status_code == 200
    except Exception:
        return False


# =============================================================================
# N8N — disparar webhooks de automatización
# =============================================================================
# La URL base viene del .env: N8N_WEBHOOK_URL=http://localhost:5678/
# (incluye la barra final; por eso concatenamos sin "/" extra)
_N8N_BASE = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/")


def _n8n_post(path: str, payload: dict) -> bool:
    """
    Envía un POST al webhook de n8n en la ruta indicada.
    Falla silenciosamente: si n8n no está disponible no interrumpe el flujo.
    """
    url = f"{_N8N_BASE.rstrip('/')}/webhook/{path}"
    try:
        r = requests.post(url, json=payload, timeout=10)
        return r.status_code == 200
    except requests.exceptions.ConnectionError:
        # n8n no disponible — no interrumpir el flujo clínico
        return False
    except requests.exceptions.Timeout:
        return False
    except Exception:
        return False


def n8n_sincronizar_hce(triaje_id: str) -> bool:
    """
    Dispara el workflow 'Sincronización con HCE' en n8n.
    El workflow consulta PostgreSQL con el triaje_id y lo envía al mock HCE.
    """
    return _n8n_post("sincronizar-hce", {"triaje_id": triaje_id})


def n8n_alerta_critica(triaje_id: str, nivel_triaje: int) -> bool:
    """
    Dispara el workflow 'Notificación Alertas Críticas' en n8n.
    Solo lo dispara si nivel_triaje <= 2 (crítico o alto).
    El workflow filtra internamente, pero lo hacemos también aquí para eficiencia.
    """
    if nivel_triaje <= 2:
        return _n8n_post("triaje-alerta", {
            "triaje_id": triaje_id,
            "nivel_triaje": nivel_triaje,
        })
    return False


# =============================================================================
# GROQCLOUD — IA de triaje
# =============================================================================
_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def construir_prompt_triaje(datos: dict) -> str:
    """
    Construye el prompt médico estructurado para el modelo de lenguaje.
    `datos` debe contener: edad, sexo, antecedentes, alergias, medicacion,
    pa_sis, pa_dia, fc, temp, spo2, dolor, motivo, sintomas, observaciones.
    """
    antecedentes = datos.get("antecedentes") or "Sin antecedentes conocidos"
    alergias = datos.get("alergias") or "Sin alergias conocidas"
    medicacion = datos.get("medicacion") or "Sin medicación actual"
    sintomas = datos.get("sintomas") or "No especificados"
    observaciones = datos.get("observaciones") or "Ninguna"

    return f"""Eres un médico experto en triaje de urgencias hospitalarias.
Analiza los siguientes datos clínicos y emite una evaluación de triaje estructurada.

=== DATOS DEL PACIENTE ===
Edad: {datos.get('edad', 'No indicada')} años | Sexo: {datos.get('sexo', 'No indicado')}
Antecedentes patológicos: {antecedentes}
Alergias: {alergias}
Medicación actual: {medicacion}

=== SIGNOS VITALES ===
Presión arterial: {datos.get('pa_sis', '---')}/{datos.get('pa_dia', '---')} mmHg
Frecuencia cardíaca: {datos.get('fc', '---')} lpm
Temperatura: {datos.get('temp', '---')} °C
Saturación O₂: {datos.get('spo2', '---')} %
Escala de dolor: {datos.get('dolor', '---')} / 10

=== MOTIVO DE CONSULTA ===
{datos.get('motivo', 'No especificado')}

=== SÍNTOMAS PRESENTES ===
{sintomas}

=== OBSERVACIONES ADICIONALES ===
{observaciones}

INSTRUCCIÓN CRÍTICA: Responde ÚNICAMENTE con el objeto JSON puro indicado abajo.
- NO uses bloques de código markdown (no uses ```json ni ```).
- NO incluyas HTML, etiquetas ni formato adicional.
- NO incluyas texto antes ni después del JSON.
- Los valores del JSON deben ser texto plano, sin HTML ni markdown.

{{
  "nivel_urgencia": "critico|alto|moderado|bajo",
  "tiempo_atencion_sugerido": "descripción del tiempo máximo de espera",
  "justificacion": "explicación clínica breve del nivel asignado",
  "diagnosticos_diferenciales": ["diagnóstico 1", "diagnóstico 2", "diagnóstico 3"],
  "recomendaciones": ["acción 1", "acción 2", "acción 3"],
  "signos_alarma": ["signo 1", "signo 2"]
}}"""


def _limpiar_html(texto: str) -> str:
    """Elimina etiquetas HTML de un string de texto."""
    import re
    if not isinstance(texto, str):
        return texto
    # Eliminar etiquetas HTML
    limpio = re.sub(r"<[^>]+>", "", texto)
    # Decodificar entidades HTML comunes
    limpio = limpio.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ").replace("&#39;", "'").replace("&quot;", '"')
    return limpio.strip()


def _limpiar_resultado(resultado: dict) -> dict:
    """Limpia valores HTML de los campos de texto del resultado de la IA."""
    campos_texto = ["justificacion", "nivel_urgencia", "tiempo_atencion_sugerido"]
    campos_lista = ["diagnosticos_diferenciales", "recomendaciones", "signos_alarma"]
    limpio = dict(resultado)
    for campo in campos_texto:
        if campo in limpio and isinstance(limpio[campo], str):
            limpio[campo] = _limpiar_html(limpio[campo])
    for campo in campos_lista:
        if campo in limpio and isinstance(limpio[campo], list):
            limpio[campo] = [_limpiar_html(item) if isinstance(item, str) else item for item in limpio[campo]]
    return limpio


def llamar_groq(prompt: str) -> tuple[Optional[dict], int]:
    """
    Envía el prompt a la API de GroqCloud.
    Retorna (resultado_dict, tiempo_ms). En caso de error, resultado_dict
    contendrá la clave "error".
    """
    import re

    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        return {"error": "GROQ_API_KEY no configurada en variables de entorno."}, 0

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": _GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 1024,
    }

    t0 = time.time()
    try:
        r = requests.post(_GROQ_URL, headers=headers, json=body, timeout=30)
        r.raise_for_status()
        tiempo_ms = int((time.time() - t0) * 1000)

        contenido = r.json()["choices"][0]["message"]["content"].strip()

        # 1. Intentar extraer JSON de bloques de código markdown: ```json ... ``` o ``` ... ```
        match_md = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", contenido, re.DOTALL)
        if match_md:
            contenido = match_md.group(1)

        # 2. Si el contenido empieza con HTML, intentar buscar JSON embebido en atributos data-* o en comentarios
        if contenido.strip().startswith("<"):
            # Buscar JSON dentro del HTML (p.ej. en data-json o en texto oculto)
            json_en_html = re.search(r"\{[^<>]+\}", contenido, re.DOTALL)
            if json_en_html:
                contenido = json_en_html.group(0)

        # 3. Extraer el bloque JSON con llaves balanceadas
        inicio = contenido.find("{")
        fin = contenido.rfind("}") + 1
        if inicio >= 0 and fin > inicio:
            try:
                resultado = json.loads(contenido[inicio:fin])
                # Limpiar cualquier HTML residual en los valores del JSON
                resultado = _limpiar_resultado(resultado)
                return resultado, tiempo_ms
            except json.JSONDecodeError:
                pass

        return {"error": "La IA no devolvió un JSON válido.", "raw": contenido}, tiempo_ms

    except requests.exceptions.Timeout:
        return {"error": "Tiempo de espera agotado al llamar a GroqCloud (30 s)."}, 0
    except requests.exceptions.HTTPError as exc:
        return {"error": f"Error HTTP GroqCloud: {exc}"}, 0
    except json.JSONDecodeError as exc:
        return {"error": f"No se pudo parsear JSON de la respuesta: {exc}"}, 0
    except Exception as exc:
        return {"error": f"Error inesperado: {exc}"}, 0


# =============================================================================
# PERSISTENCIA EN POSTGRESQL
# =============================================================================
_NIVEL_URGENCIA_MAP = {"critico": 1, "alto": 2, "moderado": 3, "bajo": 4}


def guardar_triaje(datos: dict) -> Optional[str]:
    """
    Inserta un registro en la tabla `triajes`.
    Retorna el UUID del triaje creado o None si falla.
    """
    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO triajes
                    (paciente_id, usuario_id, motivo_consulta,
                     temperatura_c, presion_sistolica, presion_diastolica,
                     frecuencia_cardiaca, saturacion_o2, escala_dolor,
                     nivel_triaje, descripcion_nivel, estado, observaciones)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    datos["paciente_id"],
                    datos["usuario_id"],
                    datos["motivo_consulta"],
                    datos.get("temperatura_c"),
                    datos.get("presion_sistolica"),
                    datos.get("presion_diastolica"),
                    datos.get("frecuencia_cardiaca"),
                    datos.get("saturacion_o2"),
                    datos.get("escala_dolor"),
                    datos.get("nivel_triaje"),
                    datos.get("descripcion_nivel"),
                    datos.get("estado", "pendiente"),
                    datos.get("observaciones"),
                ),
            )
            triaje_id = str(cur.fetchone()["id"])
        conn.commit()
        conn.close()
        return triaje_id
    except psycopg2.Error as exc:
        st.error(f"Error al guardar triaje en BD: {exc}")
        return None


def guardar_resultado_ia(
    triaje_id: str,
    resultado: dict,
    payload_entrada: dict,
    tiempo_ms: int,
) -> bool:
    """Inserta el resultado de la IA en `resultados_ia`.

    GroqCloud no retorna un campo 'confianza' explicito.
    Se estima segun la completitud de la respuesta del modelo:
      - 5 campos presentes (justificacion+diagnosticos+
        recomendaciones+signos_alarma+tiempo) -> 0.90
      - 3-4 campos presentes                 -> 0.75
      - 1-2 campos presentes                 -> 0.60
      - sin campos                           -> 0.50
    El campo `confianza` en la BD es NUMERIC(5,4), rango 0.0000-1.0000.
    Guardarlo correctamente es esencial para que los
    Indicadores de Calidad de IA del dashboard de gestion muestren datos.
    """
    nivel_str = resultado.get("nivel_urgencia", "moderado").lower()
    nivel_num = _NIVEL_URGENCIA_MAP.get(nivel_str, 3)
    modelo    = _GROQ_MODEL

    # --- Estimar confianza segun completitud de la respuesta ---
    campos_clave = [
        resultado.get("justificacion"),
        resultado.get("diagnosticos_diferenciales"),
        resultado.get("recomendaciones"),
        resultado.get("signos_alarma"),
        resultado.get("tiempo_atencion_sugerido"),
    ]
    n_presentes = sum(1 for c in campos_clave if c)
    if n_presentes == 5:
        confianza = 0.9000
    elif n_presentes >= 3:
        confianza = 0.7500
    elif n_presentes >= 1:
        confianza = 0.6000
    else:
        confianza = 0.5000

    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO resultados_ia
                    (triaje_id, modelo_version, nivel_sugerido,
                     confianza,
                     diagnostico_prov, recomendaciones,
                     payload_entrada, payload_salida, tiempo_respuesta_ms)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    triaje_id,
                    modelo,
                    nivel_num,
                    confianza,
                    json.dumps(
                        resultado.get("diagnosticos_diferenciales", []),
                        ensure_ascii=False,
                    ),
                    json.dumps(
                        resultado.get("recomendaciones", []),
                        ensure_ascii=False,
                    ),
                    json.dumps(payload_entrada, ensure_ascii=False),
                    json.dumps(resultado, ensure_ascii=False),
                    tiempo_ms,
                ),
            )
        conn.commit()
        conn.close()
        return True
    except psycopg2.Error as exc:
        st.error(f"Error al guardar resultado IA: {exc}")
        return False


def migrar_confianza_nula() -> int:
    """Corrige registros historicos de resultados_ia que tienen confianza = NULL.

    Esto ocurre cuando la aplicacion se ejecuto con la version anterior del codigo
    que no guardaba el campo confianza. Se asigna 0.75 como valor por defecto
    (respuesta parcialmente completa), que es un estimado conservador razonable.
    Retorna el numero de filas actualizadas (0 si no habia registros con NULL).
    Esta funcion es segura para ejecutar multiples veces (idempotente).
    """
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE resultados_ia
                SET    confianza = 0.7500
                WHERE  confianza IS NULL
                """
            )
            filas = cur.rowcount
        conn.commit()
        conn.close()
        return filas
    except Exception:  # pylint: disable=broad-except
        return 0


def registrar_auditoria(
    usuario_id,
    accion: str,
    tabla: str = None,
    registro_id: str = None,
    mensaje: str = None,
) -> None:
    """
    Inserta en `logs_auditoria`. Falla silenciosamente para no interrumpir
    el flujo de la aplicación.
    """
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO logs_auditoria
                    (usuario_id, accion, tabla_afectada, registro_id, mensaje)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (usuario_id, accion, tabla, registro_id, mensaje),
            )
        conn.commit()
        conn.close()
    except Exception:  # pylint: disable=broad-except
        pass


# =============================================================================
# PACIENTES — búsqueda y creación
# =============================================================================
def buscar_paciente_por_documento(doc_tipo: str, doc_numero: str) -> Optional[dict]:
    """Busca un paciente en BD por tipo y número de documento."""
    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT * FROM pacientes
                WHERE  documento_tipo = %s AND documento_numero = %s
                """,
                (doc_tipo, doc_numero),
            )
            resultado = cur.fetchone()
        conn.close()
        return dict(resultado) if resultado else None
    except psycopg2.Error as exc:
        st.error(f"Error al buscar paciente: {exc}")
        return None


def crear_paciente(datos: dict) -> Optional[dict]:
    """Inserta un nuevo paciente y retorna el registro completo."""
    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO pacientes
                    (nombres, apellidos, fecha_nacimiento, sexo,
                     documento_tipo, documento_numero, telefono,
                     email, grupo_sanguineo, alergias_conocidas)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    datos["nombres"].strip(),
                    datos["apellidos"].strip(),
                    datos["fecha_nacimiento"],
                    datos["sexo"].upper(),
                    datos.get("documento_tipo", "DNI").strip(),
                    datos["documento_numero"].strip(),
                    datos.get("telefono"),
                    datos.get("email"),
                    datos.get("grupo_sanguineo"),
                    datos.get("alergias_conocidas"),
                ),
            )
            nuevo = dict(cur.fetchone())
        conn.commit()
        conn.close()
        return nuevo
    except psycopg2.errors.UniqueViolation:
        st.error("Ya existe un paciente con ese tipo y número de documento.")
        return None
    except psycopg2.Error as exc:
        st.error(f"Error al crear paciente: {exc}")
        return None


# =============================================================================
# TRIAJES — actualización de estado
# =============================================================================
_ESTADOS_VALIDOS = ("pendiente", "en_atencion", "atendido", "derivado", "alta")


def actualizar_estado_triaje(
    triaje_id: str,
    nuevo_estado: str,
    usuario_id=None,
) -> bool:
    """
    Actualiza el campo `estado` de un triaje directamente en PostgreSQL.
    Registra el cambio en logs_auditoria.
    Retorna True si se actualizó correctamente, False en caso de error.
    """
    if nuevo_estado not in _ESTADOS_VALIDOS:
        st.error(f"Estado inválido: {nuevo_estado}")
        return False

    try:
        conn = get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # Obtener estado anterior para auditoría
            cur.execute(
                "SELECT estado FROM triajes WHERE id = %s",
                (triaje_id,),
            )
            fila = cur.fetchone()
            if not fila:
                st.error("Triaje no encontrado.")
                conn.close()
                return False
            estado_anterior = fila["estado"]

            # Actualizar estado
            cur.execute(
                """
                UPDATE triajes
                SET    estado = %s
                WHERE  id = %s
                """,
                (nuevo_estado, triaje_id),
            )

            # Registrar en auditoría
            if usuario_id:
                cur.execute(
                    """
                    INSERT INTO logs_auditoria
                        (usuario_id, accion, tabla_afectada, registro_id, mensaje)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        usuario_id,
                        "CAMBIAR_ESTADO_TRIAJE",
                        "triajes",
                        str(triaje_id),
                        f"Estado cambiado: {estado_anterior} → {nuevo_estado}",
                    ),
                )

        conn.commit()
        conn.close()
        return True

    except psycopg2.Error as exc:
        st.error(f"Error al actualizar estado: {exc}")
        return False
