# =============================================================================
# api/app.py  —  API REST principal  |  Sistema de Triaje Clínico IA
# =============================================================================
# Servidor Flask que gestiona pacientes y triajes sobre PostgreSQL.
# Autenticación: HTTP Basic Auth contra la tabla `usuarios`.
# Auditoría:     Cada acción queda registrada en `logs_auditoria`.
# =============================================================================

import json
import logging
import os
import sys
import uuid
from datetime import date, datetime
from decimal import Decimal
from functools import wraps
from typing import Optional

import psycopg2
import psycopg2.errors
import psycopg2.extras
import psycopg2.pool
from dotenv import load_dotenv
from flask import Flask, Response, g, request
from flask_cors import CORS
from werkzeug.security import check_password_hash

# -----------------------------------------------------------------------------
# Carga de variables de entorno
# -----------------------------------------------------------------------------
load_dotenv()

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("triage-ia.api")

# -----------------------------------------------------------------------------
# Aplicación Flask
# -----------------------------------------------------------------------------
app = Flask(__name__)
CORS(app)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")

# =============================================================================
# POOL DE CONEXIONES POSTGRESQL
# =============================================================================
_pool: Optional[psycopg2.pool.ThreadedConnectionPool] = None


def _crear_pool() -> psycopg2.pool.ThreadedConnectionPool:
    """Crea el pool de conexiones a PostgreSQL a partir de variables de entorno."""
    pool = psycopg2.pool.ThreadedConnectionPool(
        minconn=2,
        maxconn=10,
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        dbname=os.getenv("POSTGRES_DB", "triage_db"),
        user=os.getenv("POSTGRES_USER", "triage_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=5,
        options="-c client_encoding=UTF8",
    )
    log.info("Pool de conexiones PostgreSQL creado.")
    return pool


def obtener_pool() -> psycopg2.pool.ThreadedConnectionPool:
    """Devuelve el pool global; lo crea si no existe o está cerrado."""
    global _pool
    if _pool is None or _pool.closed:
        _pool = _crear_pool()
    return _pool


class ConexionBD:
    """
    Context manager que toma/devuelve una conexión del pool.
    Hace rollback automático si ocurre cualquier excepción.
    """

    def __enter__(self):
        try:
            self.conn = obtener_pool().getconn()
        except psycopg2.pool.PoolError as exc:
            raise psycopg2.OperationalError(
                f"Pool de conexiones agotado o cerrado: {exc}"
            ) from exc
        self.conn.autocommit = False
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            try:
                self.conn.rollback()
            except Exception:  # pylint: disable=broad-except
                pass
        else:
            self.conn.commit()
        obtener_pool().putconn(self.conn)
        return False  # propaga la excepción original


# =============================================================================
# SERIALIZACIÓN JSON  (UUID, datetime, date, Decimal)
# =============================================================================
class _EncoderJSON(json.JSONEncoder):
    """Encoder personalizado para tipos Python no serializables por defecto."""

    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, date):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def _respuesta(datos: dict, codigo: int = 200) -> Response:
    """Construye una respuesta JSON con el encoder personalizado."""
    return Response(
        response=json.dumps(datos, cls=_EncoderJSON, ensure_ascii=False),
        status=codigo,
        mimetype="application/json",
    )


# =============================================================================
# AUTENTICACIÓN  —  HTTP Basic Auth contra tabla `usuarios`
# =============================================================================
def _autenticar(email: str, contrasena: str) -> Optional[dict]:
    """
    Busca al usuario por email y verifica la contraseña hasheada.
    Retorna el dict del usuario si es válido, o None en caso contrario.
    """
    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT id, nombre, apellido, email,
                           contrasena_hash, rol, activo
                    FROM   usuarios
                    WHERE  email = %s
                    """,
                    (email,),
                )
                usuario = cur.fetchone()
    except psycopg2.Error as exc:
        log.error("Error BD al autenticar usuario: %s", exc)
        return None

    if usuario is None or not usuario["activo"]:
        return None
    if not check_password_hash(usuario["contrasena_hash"], contrasena):
        return None

    return dict(usuario)


def requiere_auth(f):
    """
    Decorador que exige HTTP Basic Auth en el endpoint.
    El usuario autenticado queda disponible en flask.g.usuario.
    """
    @wraps(f)
    def _decorado(*args, **kwargs):
        auth = request.authorization
        if not auth or not auth.username or not auth.password:
            return _respuesta(
                {"error": "Se requiere autenticación (HTTP Basic Auth)"},
                401,
            )

        usuario = _autenticar(auth.username, auth.password)
        if usuario is None:
            _auditar(
                usuario_id=None,
                accion="LOGIN_FALLIDO",
                tabla="usuarios",
                resultado="fallo",
                mensaje=f"Intento fallido para email: {auth.username}",
            )
            return _respuesta({"error": "Credenciales inválidas"}, 401)

        g.usuario = usuario
        return f(*args, **kwargs)

    return _decorado


def _uid() -> Optional[str]:
    """UUID del usuario autenticado en la petición actual, o None."""
    usuario = getattr(g, "usuario", None)
    return str(usuario["id"]) if usuario else None


# =============================================================================
# AUDITORÍA
# =============================================================================
def _auditar(
    *,
    usuario_id,
    accion: str,
    tabla: str = None,
    registro_id: str = None,
    datos_ant: dict = None,
    datos_nvo: dict = None,
    resultado: str = "exito",
    mensaje: str = None,
) -> None:
    """
    Inserta un registro en `logs_auditoria`.
    Los errores de auditoría se logean internamente; nunca interrumpen
    el flujo principal de la petición.
    """
    try:
        ip = request.remote_addr
        ua = (request.user_agent.string or "")[:255]
    except RuntimeError:
        # Fuera de contexto de petición (tests, etc.)
        ip, ua = None, None

    try:
        with ConexionBD() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO logs_auditoria
                        (usuario_id, accion, tabla_afectada, registro_id,
                         datos_anteriores, datos_nuevos,
                         ip_origen, user_agent, resultado, mensaje)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::inet, %s, %s, %s)
                    """,
                    (
                        usuario_id,
                        accion,
                        tabla,
                        registro_id,
                        json.dumps(datos_ant, cls=_EncoderJSON) if datos_ant else None,
                        json.dumps(datos_nvo, cls=_EncoderJSON) if datos_nvo else None,
                        ip,
                        ua,
                        resultado,
                        mensaje,
                    ),
                )
    except Exception as exc:  # pylint: disable=broad-except
        log.warning("No se pudo registrar auditoría [%s]: %s", accion, exc)


# =============================================================================
# HELPERS DE VALIDACIÓN
# =============================================================================
def _es_uuid(valor: str) -> bool:
    """Devuelve True si la cadena es un UUID válido."""
    try:
        uuid.UUID(str(valor))
        return True
    except (ValueError, AttributeError):
        return False


def _faltantes(datos: dict, campos: list) -> list:
    """Lista de campos requeridos que están ausentes o vacíos."""
    return [c for c in campos if not datos.get(c)]


def _paginacion() -> tuple:
    """
    Lee y valida los parámetros `limite` y `offset` de la query string.
    Devuelve (limite, offset) o lanza ValueError.
    """
    limite = max(1, min(int(request.args.get("limite", 50)), 200))
    offset = max(0, int(request.args.get("offset", 0)))
    return limite, offset


# =============================================================================
# ENDPOINT: /health
# =============================================================================
@app.route("/health", methods=["GET"])
def health():
    """Verifica disponibilidad de la API y conectividad con PostgreSQL."""
    try:
        with ConexionBD() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        db_ok = True
    except Exception:  # pylint: disable=broad-except
        db_ok = False

    codigo = 200 if db_ok else 503
    return _respuesta(
        {"status": "ok" if db_ok else "degradado",
         "servicio": "triage-ia API",
         "db_conectada": db_ok},
        codigo,
    )


# =============================================================================
# ENDPOINTS: /pacientes
# =============================================================================
@app.route("/pacientes", methods=["GET"])
@requiere_auth
def listar_pacientes():
    """
    GET /pacientes
    Query params opcionales: apellidos, documento_numero, limite, offset
    """
    try:
        limite, offset = _paginacion()
    except ValueError:
        return _respuesta({"error": "Parámetros 'limite'/'offset' deben ser enteros"}, 400)

    apellidos = request.args.get("apellidos", "").strip()
    doc_num = request.args.get("documento_numero", "").strip()

    condiciones, params = [], []
    if apellidos:
        condiciones.append("apellidos ILIKE %s")
        params.append(f"%{apellidos}%")
    if doc_num:
        condiciones.append("documento_numero = %s")
        params.append(doc_num)

    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT id, numero_historia, nombres, apellidos,
                           fecha_nacimiento, sexo, documento_tipo,
                           documento_numero, telefono, email,
                           grupo_sanguineo, creado_en
                    FROM   pacientes
                    {where}
                    ORDER  BY apellidos, nombres
                    LIMIT  %s OFFSET %s
                    """,
                    params + [limite, offset],
                )
                pacientes = [dict(r) for r in cur.fetchall()]

    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — GET /pacientes: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — GET /pacientes: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    _auditar(
        usuario_id=_uid(),
        accion="LISTAR_PACIENTES",
        tabla="pacientes",
        mensaje=f"{len(pacientes)} registros retornados",
    )
    return _respuesta({"total": len(pacientes), "datos": pacientes})


@app.route("/pacientes", methods=["POST"])
@requiere_auth
def crear_paciente():
    """POST /pacientes — Registra un nuevo paciente."""
    datos = request.get_json(silent=True)
    if not datos:
        return _respuesta({"error": "El cuerpo debe ser JSON"}, 400)

    requeridos = ["nombres", "apellidos", "fecha_nacimiento",
                  "sexo", "documento_tipo", "documento_numero"]
    faltantes = _faltantes(datos, requeridos)
    if faltantes:
        return _respuesta(
            {"error": "Campos requeridos faltantes", "campos": faltantes}, 400
        )

    if datos["sexo"].upper() not in ("M", "F", "O"):
        return _respuesta({"error": "El campo 'sexo' debe ser M, F u O"}, 400)

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    INSERT INTO pacientes
                        (nombres, apellidos, fecha_nacimiento, sexo,
                         documento_tipo, documento_numero, telefono,
                         email, direccion, grupo_sanguineo, alergias_conocidas)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                        datos.get("direccion"),
                        datos.get("grupo_sanguineo"),
                        datos.get("alergias_conocidas"),
                    ),
                )
                nuevo = dict(cur.fetchone())

    except psycopg2.errors.UniqueViolation:
        return _respuesta(
            {"error": "Ya existe un paciente con ese tipo y número de documento"}, 409
        )
    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — POST /pacientes: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — POST /pacientes: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    _auditar(
        usuario_id=_uid(),
        accion="CREAR_PACIENTE",
        tabla="pacientes",
        registro_id=str(nuevo["id"]),
        datos_nvo=nuevo,
    )
    return _respuesta({"mensaje": "Paciente creado exitosamente", "datos": nuevo}, 201)


@app.route("/pacientes/<paciente_id>", methods=["GET"])
@requiere_auth
def obtener_paciente(paciente_id: str):
    """GET /pacientes/<id> — Retorna un paciente por su UUID."""
    if not _es_uuid(paciente_id):
        return _respuesta({"error": "ID de paciente inválido"}, 400)

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM pacientes WHERE id = %s",
                    (paciente_id,),
                )
                paciente = cur.fetchone()

    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — GET /pacientes/<id>: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — GET /pacientes/<id>: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    if paciente is None:
        return _respuesta({"error": "Paciente no encontrado"}, 404)

    _auditar(
        usuario_id=_uid(),
        accion="VER_PACIENTE",
        tabla="pacientes",
        registro_id=paciente_id,
    )
    return _respuesta({"datos": dict(paciente)})


# =============================================================================
# ENDPOINTS: /triajes
# =============================================================================
@app.route("/triajes", methods=["GET"])
@requiere_auth
def listar_triajes():
    """
    GET /triajes
    Query params opcionales: paciente_id, estado, nivel_triaje, limite, offset
    """
    try:
        limite, offset = _paginacion()
    except ValueError:
        return _respuesta({"error": "Parámetros 'limite'/'offset' deben ser enteros"}, 400)

    paciente_id = request.args.get("paciente_id", "").strip()
    estado = request.args.get("estado", "").strip()
    nivel = request.args.get("nivel_triaje", "").strip()

    if paciente_id and not _es_uuid(paciente_id):
        return _respuesta({"error": "paciente_id inválido"}, 400)

    estados_validos = ("pendiente", "en_atencion", "atendido", "derivado", "alta")
    if estado and estado not in estados_validos:
        return _respuesta(
            {"error": f"estado debe ser uno de: {', '.join(estados_validos)}"}, 400
        )

    condiciones, params = [], []
    if paciente_id:
        condiciones.append("t.paciente_id = %s")
        params.append(paciente_id)
    if estado:
        condiciones.append("t.estado = %s")
        params.append(estado)
    if nivel:
        condiciones.append("t.nivel_triaje = %s")
        params.append(nivel)

    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT t.*,
                           p.nombres   AS paciente_nombres,
                           p.apellidos AS paciente_apellidos
                    FROM   triajes t
                    JOIN   pacientes p ON p.id = t.paciente_id
                    {where}
                    ORDER  BY t.fecha_triaje DESC
                    LIMIT  %s OFFSET %s
                    """,
                    params + [limite, offset],
                )
                triajes = [dict(r) for r in cur.fetchall()]

    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — GET /triajes: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — GET /triajes: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    _auditar(
        usuario_id=_uid(),
        accion="LISTAR_TRIAJES",
        tabla="triajes",
        mensaje=f"{len(triajes)} registros retornados",
    )
    return _respuesta({"total": len(triajes), "datos": triajes})


@app.route("/triajes", methods=["POST"])
@requiere_auth
def crear_triaje():
    """POST /triajes — Registra un nuevo triaje para un paciente."""
    datos = request.get_json(silent=True)
    if not datos:
        return _respuesta({"error": "El cuerpo debe ser JSON"}, 400)

    requeridos = ["paciente_id", "motivo_consulta"]
    faltantes = _faltantes(datos, requeridos)
    if faltantes:
        return _respuesta(
            {"error": "Campos requeridos faltantes", "campos": faltantes}, 400
        )

    if not _es_uuid(datos["paciente_id"]):
        return _respuesta({"error": "paciente_id inválido"}, 400)

    # Validaciones de rango
    nivel = datos.get("nivel_triaje")
    if nivel is not None:
        try:
            if int(nivel) not in range(1, 6):
                raise ValueError
        except (ValueError, TypeError):
            return _respuesta({"error": "nivel_triaje debe ser un entero entre 1 y 5"}, 400)

    dolor = datos.get("escala_dolor")
    if dolor is not None:
        try:
            if int(dolor) not in range(0, 11):
                raise ValueError
        except (ValueError, TypeError):
            return _respuesta({"error": "escala_dolor debe ser un entero entre 0 y 10"}, 400)

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # Verificar existencia del paciente
                cur.execute(
                    "SELECT id FROM pacientes WHERE id = %s",
                    (datos["paciente_id"],),
                )
                if cur.fetchone() is None:
                    return _respuesta({"error": "Paciente no encontrado"}, 404)

                cur.execute(
                    """
                    INSERT INTO triajes
                        (paciente_id, usuario_id, motivo_consulta,
                         temperatura_c, presion_sistolica, presion_diastolica,
                         frecuencia_cardiaca, frecuencia_resp, saturacion_o2,
                         peso_kg, talla_cm, escala_dolor,
                         nivel_triaje, descripcion_nivel, estado, observaciones)
                    VALUES
                        (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                         %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (
                        datos["paciente_id"],
                        g.usuario["id"],
                        datos["motivo_consulta"].strip(),
                        datos.get("temperatura_c"),
                        datos.get("presion_sistolica"),
                        datos.get("presion_diastolica"),
                        datos.get("frecuencia_cardiaca"),
                        datos.get("frecuencia_resp"),
                        datos.get("saturacion_o2"),
                        datos.get("peso_kg"),
                        datos.get("talla_cm"),
                        datos.get("escala_dolor"),
                        datos.get("nivel_triaje"),
                        datos.get("descripcion_nivel"),
                        datos.get("estado", "pendiente"),
                        datos.get("observaciones"),
                    ),
                )
                nuevo = dict(cur.fetchone())

    except psycopg2.errors.ForeignKeyViolation:
        return _respuesta(
            {"error": "Referencia inválida (paciente o usuario inexistente)"}, 409
        )
    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — POST /triajes: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — POST /triajes: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    _auditar(
        usuario_id=_uid(),
        accion="CREAR_TRIAJE",
        tabla="triajes",
        registro_id=str(nuevo["id"]),
        datos_nvo=nuevo,
    )
    return _respuesta({"mensaje": "Triaje registrado exitosamente", "datos": nuevo}, 201)


@app.route("/triajes/<triaje_id>", methods=["GET"])
@requiere_auth
def obtener_triaje(triaje_id: str):
    """GET /triajes/<id> — Retorna un triaje con datos del paciente asociado."""
    if not _es_uuid(triaje_id):
        return _respuesta({"error": "ID de triaje inválido"}, 400)

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT t.*,
                           p.nombres            AS paciente_nombres,
                           p.apellidos          AS paciente_apellidos,
                           p.fecha_nacimiento   AS paciente_fecha_nacimiento,
                           p.grupo_sanguineo    AS paciente_grupo_sanguineo,
                           p.alergias_conocidas AS paciente_alergias
                    FROM   triajes t
                    JOIN   pacientes p ON p.id = t.paciente_id
                    WHERE  t.id = %s
                    """,
                    (triaje_id,),
                )
                triaje = cur.fetchone()

    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — GET /triajes/<id>: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — GET /triajes/<id>: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    if triaje is None:
        return _respuesta({"error": "Triaje no encontrado"}, 404)

    _auditar(
        usuario_id=_uid(),
        accion="VER_TRIAJE",
        tabla="triajes",
        registro_id=triaje_id,
    )
    return _respuesta({"datos": dict(triaje)})


@app.route("/triajes/<triaje_id>/estado", methods=["PATCH"])
@requiere_auth
def actualizar_estado_triaje(triaje_id: str):
    """
    PATCH /triajes/<id>/estado
    Body JSON: { "estado": "en_atencion" | "atendido" | "derivado" | "alta" | "pendiente" }
    Actualiza el estado de un triaje y registra la acción en auditoría.
    """
    if not _es_uuid(triaje_id):
        return _respuesta({"error": "ID de triaje inválido"}, 400)

    datos = request.get_json(silent=True)
    if not datos or "estado" not in datos:
        return _respuesta({"error": "El cuerpo debe ser JSON con el campo 'estado'"}, 400)

    nuevo_estado = datos["estado"].strip().lower()
    estados_validos = ("pendiente", "en_atencion", "atendido", "derivado", "alta")
    if nuevo_estado not in estados_validos:
        return _respuesta(
            {"error": f"Estado inválido. Debe ser uno de: {', '.join(estados_validos)}"}, 400
        )

    try:
        with ConexionBD() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                # Verificar que el triaje existe y obtener estado anterior
                cur.execute(
                    "SELECT id, estado FROM triajes WHERE id = %s",
                    (triaje_id,),
                )
                triaje_actual = cur.fetchone()
                if triaje_actual is None:
                    return _respuesta({"error": "Triaje no encontrado"}, 404)

                estado_anterior = triaje_actual["estado"]

                # Actualizar el estado
                cur.execute(
                    """
                    UPDATE triajes
                    SET    estado = %s
                    WHERE  id = %s
                    RETURNING id, estado, actualizado_en
                    """,
                    (nuevo_estado, triaje_id),
                )
                actualizado = dict(cur.fetchone())

    except psycopg2.OperationalError as exc:
        log.error("Conexión BD — PATCH /triajes/<id>/estado: %s", exc)
        return _respuesta({"error": "Error de conexión a la base de datos"}, 503)
    except psycopg2.Error as exc:
        log.error("Error BD — PATCH /triajes/<id>/estado: %s", exc)
        return _respuesta({"error": "Error interno de base de datos"}, 500)

    _auditar(
        usuario_id=_uid(),
        accion="CAMBIAR_ESTADO_TRIAJE",
        tabla="triajes",
        registro_id=triaje_id,
        datos_ant={"estado": estado_anterior},
        datos_nvo={"estado": nuevo_estado},
        mensaje=f"Estado cambiado: {estado_anterior} → {nuevo_estado}",
    )
    return _respuesta({
        "mensaje": f"Estado actualizado correctamente a '{nuevo_estado}'",
        "datos": actualizado,
    })


# =============================================================================
# MANEJADORES DE ERROR GLOBALES
# =============================================================================
@app.errorhandler(404)
def no_encontrado(e):
    return _respuesta({"error": "Ruta no encontrada"}, 404)


@app.errorhandler(405)
def metodo_no_permitido(e):
    return _respuesta({"error": "Método HTTP no permitido en este endpoint"}, 405)


@app.errorhandler(500)
def error_interno(e):
    log.exception("Error interno no controlado: %s", e)
    return _respuesta({"error": "Error interno del servidor"}, 500)


# =============================================================================
# PUNTO DE ENTRADA
# =============================================================================
if __name__ == "__main__":
    app.run(
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", 8000)),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
