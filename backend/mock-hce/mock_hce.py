# =============================================================================
# backend/mock-hce/mock_hce.py  —  Historia Clínica Electrónica simulada
# =============================================================================
# Servidor Flask que imita una HCE externa. Expone:
#   GET  /hce/paciente/<id>  →  Datos demográficos + antecedentes del paciente.
#   POST /hce/triaje         →  Recibe el resultado de un triaje (webhook/callback).
#
# Los datos son ficticios y solo sirven para pruebas de integración.
# Puerto por defecto: 8100  (configurable con MOCK_HCE_PORT)
# =============================================================================

import json
import logging
import os
import sys
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, Response, request

# -----------------------------------------------------------------------------
# Configuración básica
# -----------------------------------------------------------------------------
load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] mock-hce: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("triage-ia.mock-hce")

app = Flask(__name__)

# =============================================================================
# BASE DE DATOS FICTICIA DE PACIENTES
# =============================================================================
# Identificadores: strings alfanuméricos cortos (como los usaría una HCE real).
# Cada entrada incluye:
#   - datos_demograficos : información básica del paciente
#   - antecedentes       : historial médico relevante para el triaje

_PACIENTES_HCE: dict = {
    "HCE-001": {
        "id_hce": "HCE-001",
        "datos_demograficos": {
            "nombres": "Carlos Alberto",
            "apellidos": "Quispe Mamani",
            "fecha_nacimiento": "1978-03-15",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "47291830",
            "telefono": "+51 987 654 321",
            "email": "c.quispe@correo.pe",
            "direccion": "Av. Arequipa 1240, Miraflores, Lima",
            "grupo_sanguineo": "O+",
        },
        "antecedentes": {
            "patologicos": ["Hipertensión arterial (dx 2015)", "Diabetes mellitus tipo 2 (dx 2019)"],
            "quirurgicos": ["Apendicectomía (2005)"],
            "alergias": ["Penicilina — urticaria generalizada"],
            "medicacion_actual": [
                {"medicamento": "Metformina 850 mg", "frecuencia": "2 veces al día"},
                {"medicamento": "Enalapril 10 mg", "frecuencia": "1 vez al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "ocasional", "actividad_fisica": "sedentario"},
            "antecedentes_familiares": ["Padre: infarto agudo de miocardio", "Madre: diabetes tipo 2"],
            "ultima_consulta": "2024-11-20",
        },
    },
    "HCE-002": {
        "id_hce": "HCE-002",
        "datos_demograficos": {
            "nombres": "María Elena",
            "apellidos": "Vargas Torres",
            "fecha_nacimiento": "1993-07-22",
            "sexo": "F",
            "documento_tipo": "DNI",
            "documento_numero": "72841056",
            "telefono": "+51 976 543 210",
            "email": "mvargas@gmail.com",
            "direccion": "Jr. Cusco 450, Cercado de Lima",
            "grupo_sanguineo": "A+",
        },
        "antecedentes": {
            "patologicos": ["Asma bronquial leve intermitente (dx 2008)"],
            "quirurgicos": [],
            "alergias": ["Ibuprofeno — broncoespasmo", "Polen de gramíneas — rinitis"],
            "medicacion_actual": [
                {"medicamento": "Salbutamol inhalador 100 mcg", "frecuencia": "a demanda"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "moderado"},
            "antecedentes_familiares": ["Madre: asma bronquial"],
            "ultima_consulta": "2025-01-08",
        },
    },
    "HCE-003": {
        "id_hce": "HCE-003",
        "datos_demograficos": {
            "nombres": "Roberto Jesús",
            "apellidos": "Huanca Flores",
            "fecha_nacimiento": "1955-11-03",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "08341927",
            "telefono": "+51 964 321 098",
            "email": None,
            "direccion": "Calle Los Alamos 230, San Miguel, Lima",
            "grupo_sanguineo": "B+",
        },
        "antecedentes": {
            "patologicos": [
                "Enfermedad coronaria crónica (dx 2018)",
                "Hipercolesterolemia (dx 2016)",
                "EPOC grado II (dx 2020)",
            ],
            "quirurgicos": ["Bypass coronario triple (2019)"],
            "alergias": [],
            "medicacion_actual": [
                {"medicamento": "Atorvastatina 40 mg", "frecuencia": "1 vez al día nocturna"},
                {"medicamento": "Aspirina 100 mg", "frecuencia": "1 vez al día"},
                {"medicamento": "Bisoprolol 5 mg", "frecuencia": "1 vez al día"},
                {"medicamento": "Tiotropio inhalador", "frecuencia": "1 vez al día"},
            ],
            "habitos": {"tabaquismo": "ex-fumador 30 paquetes-año", "alcohol": "no", "actividad_fisica": "leve"},
            "antecedentes_familiares": ["Padre: ACV isquémico", "Hermano: infarto agudo de miocardio"],
            "ultima_consulta": "2025-02-14",
        },
    },
    "HCE-004": {
        "id_hce": "HCE-004",
        "datos_demograficos": {
            "nombres": "Lucía Fernanda",
            "apellidos": "Poma Condori",
            "fecha_nacimiento": "2001-05-30",
            "sexo": "F",
            "documento_tipo": "DNI",
            "documento_numero": "75123489",
            "telefono": "+51 912 234 567",
            "email": "luciapoma@outlook.com",
            "direccion": "Av. Brasil 890, Jesús María, Lima",
            "grupo_sanguineo": "AB+",
        },
        "antecedentes": {
            "patologicos": ["Epilepsia focal (dx 2018) — bien controlada"],
            "quirurgicos": [],
            "alergias": [],
            "medicacion_actual": [
                {"medicamento": "Levetiracetam 500 mg", "frecuencia": "2 veces al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "activo"},
            "antecedentes_familiares": [],
            "ultima_consulta": "2024-10-05",
        },
    },
    "HCE-005": {
        "id_hce": "HCE-005",
        "datos_demograficos": {
            "nombres": "Andrés Miguel",
            "apellidos": "Salas Ríos",
            "fecha_nacimiento": "1965-09-18",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "25671834",
            "telefono": "+51 948 765 432",
            "email": "asalas@empresa.com",
            "direccion": "Calle Los Ficus 78, La Molina, Lima",
            "grupo_sanguineo": "O-",
        },
        "antecedentes": {
            "patologicos": [
                "Insuficiencia renal crónica estadio 3 (dx 2022)",
                "Gota (dx 2017)",
            ],
            "quirurgicos": ["Nefrolitotomía percutánea (2015)"],
            "alergias": ["Contraste yodado — anafilaxia"],
            "medicacion_actual": [
                {"medicamento": "Alopurinol 300 mg", "frecuencia": "1 vez al día"},
                {"medicamento": "Bicarbonato de sodio 500 mg", "frecuencia": "2 veces al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "ocasional", "actividad_fisica": "moderado"},
            "antecedentes_familiares": ["Madre: hipertensión", "Padre: diabetes tipo 2"],
            "ultima_consulta": "2025-03-01",
        },
    },
    "HCE-006": {
        "id_hce": "HCE-006",
        "datos_demograficos": {
            "nombres": "Isabel Cristina",
            "apellidos": "Nuñez Herrera",
            "fecha_nacimiento": "1988-12-10",
            "sexo": "F",
            "documento_tipo": "DNI",
            "documento_numero": "42983015",
            "telefono": "+51 956 789 012",
            "email": "icnunez@correo.pe",
            "direccion": "Jr. Huallaga 321, Breña, Lima",
            "grupo_sanguineo": "A-",
        },
        "antecedentes": {
            "patologicos": [
                "Lupus eritematoso sistémico (dx 2014) — en remisión",
                "Hipotiroidismo (dx 2016)",
            ],
            "quirurgicos": [],
            "alergias": ["Sulfonamidas — exantema"],
            "medicacion_actual": [
                {"medicamento": "Hidroxicloroquina 200 mg", "frecuencia": "1 vez al día"},
                {"medicamento": "Levotiroxina 75 mcg", "frecuencia": "en ayunas"},
                {"medicamento": "Prednisona 5 mg", "frecuencia": "1 vez al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "leve"},
            "antecedentes_familiares": ["Madre: artritis reumatoide"],
            "ultima_consulta": "2025-01-20",
        },
    },
    "HCE-007": {
        "id_hce": "HCE-007",
        "datos_demograficos": {
            "nombres": "Diego Alejandro",
            "apellidos": "Callañaupa Rojas",
            "fecha_nacimiento": "2010-04-02",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "90234781",
            "telefono": "+51 931 456 789",
            "email": None,
            "direccion": "Av. Universitaria 5600, Los Olivos, Lima",
            "grupo_sanguineo": "B-",
        },
        "antecedentes": {
            "patologicos": ["Rinitis alérgica perenne (dx 2016)"],
            "quirurgicos": ["Amigdalectomía (2018)"],
            "alergias": ["Ácaro del polvo doméstico"],
            "medicacion_actual": [
                {"medicamento": "Loratadina 5 mg", "frecuencia": "1 vez al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "activo"},
            "antecedentes_familiares": ["Padre: rinitis alérgica"],
            "ultima_consulta": "2024-08-30",
        },
    },
    "HCE-008": {
        "id_hce": "HCE-008",
        "datos_demograficos": {
            "nombres": "Carmen Rosa",
            "apellidos": "Apaza Villanueva",
            "fecha_nacimiento": "1942-02-25",
            "sexo": "F",
            "documento_tipo": "DNI",
            "documento_numero": "04127893",
            "telefono": "+51 963 012 345",
            "email": None,
            "direccion": "Av. Tacna 1120, Rimac, Lima",
            "grupo_sanguineo": "O+",
        },
        "antecedentes": {
            "patologicos": [
                "Fibrilación auricular permanente (dx 2019)",
                "Hipertensión arterial (dx 2000)",
                "Osteoporosis (dx 2018)",
            ],
            "quirurgicos": ["Prótesis total de cadera derecha (2021)"],
            "alergias": [],
            "medicacion_actual": [
                {"medicamento": "Warfarina 5 mg", "frecuencia": "según INR"},
                {"medicamento": "Amlodipino 10 mg", "frecuencia": "1 vez al día"},
                {"medicamento": "Calcio + Vitamina D3", "frecuencia": "1 vez al día"},
                {"medicamento": "Alendronato 70 mg", "frecuencia": "semanal"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "sedentario"},
            "antecedentes_familiares": ["Madre: ACV hemorrágico"],
            "ultima_consulta": "2025-02-28",
        },
    },
    "HCE-009": {
        "id_hce": "HCE-009",
        "datos_demograficos": {
            "nombres": "Fernando Luis",
            "apellidos": "Tapia Mendoza",
            "fecha_nacimiento": "1997-08-14",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "73456912",
            "telefono": "+51 944 678 901",
            "email": "ftapia@uni.pe",
            "direccion": "Jr. Lampa 890, Centro de Lima",
            "grupo_sanguineo": "A+",
        },
        "antecedentes": {
            "patologicos": [],
            "quirurgicos": [],
            "alergias": [],
            "medicacion_actual": [],
            "habitos": {"tabaquismo": False, "alcohol": "social", "actividad_fisica": "intenso"},
            "antecedentes_familiares": [],
            "ultima_consulta": "2023-06-15",
        },
    },
    "HCE-011": {
        "id_hce": "HCE-011",
        "datos_demograficos": {
            "nombres": "Jean Marko",
            "apellidos": "Flores",
            "fecha_nacimiento": "1995-01-01",
            "sexo": "M",
            "documento_tipo": "DNI",
            "documento_numero": "81713042",
            "telefono": None,
            "email": None,
            "direccion": "Lima, Perú",
            "grupo_sanguineo": "B+",
        },
        "antecedentes": {
            "patologicos": [],
            "quirurgicos": [],
            "alergias": [],
            "medicacion_actual": [],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "moderado"},
            "antecedentes_familiares": [],
            "ultima_consulta": "2026-04-30",
        },
    },
    "HCE-010": {
        "id_hce": "HCE-010",
        "datos_demograficos": {
            "nombres": "Gloria Patricia",
            "apellidos": "Chávez Bendezu",
            "fecha_nacimiento": "1971-01-09",
            "sexo": "F",
            "documento_tipo": "DNI",
            "documento_numero": "19834056",
            "telefono": "+51 920 234 567",
            "email": "gchavez@salud.gob.pe",
            "direccion": "Av. Benavides 3450, Surco, Lima",
            "grupo_sanguineo": "AB-",
        },
        "antecedentes": {
            "patologicos": [
                "Migraña con aura (dx 2005)",
                "Depresión mayor episódica (dx 2020) — en tratamiento",
            ],
            "quirurgicos": ["Colecistectomía laparoscópica (2013)"],
            "alergias": ["Codeína — náuseas severas"],
            "medicacion_actual": [
                {"medicamento": "Sumatriptán 50 mg", "frecuencia": "a demanda por crisis"},
                {"medicamento": "Sertralina 50 mg", "frecuencia": "1 vez al día"},
            ],
            "habitos": {"tabaquismo": False, "alcohol": "no", "actividad_fisica": "moderado"},
            "antecedentes_familiares": ["Madre: migraña crónica"],
            "ultima_consulta": "2025-03-10",
        },
    },
}

# Índice por número de documento para búsquedas alternativas
_INDICE_DOCUMENTO: dict = {
    p["datos_demograficos"]["documento_numero"]: k
    for k, p in _PACIENTES_HCE.items()
}

# Registro dinámico — pacientes nuevos recibidos via POST /hce/triaje
_REGISTRO_DINAMICO: dict = {}


# =============================================================================
# HELPERS
# =============================================================================
def _json(datos: dict, codigo: int = 200) -> Response:
    """Construye una respuesta JSON con indentación amigable."""
    return Response(
        response=json.dumps(datos, ensure_ascii=False, indent=2),
        status=codigo,
        mimetype="application/json",
    )


def _timestamp() -> str:
    """Timestamp ISO 8601 del momento actual."""
    return datetime.utcnow().isoformat() + "Z"


# =============================================================================
# ENDPOINT: GET /hce/paciente/<id>
# =============================================================================
@app.route("/hce/paciente/<paciente_id>", methods=["GET"])
def obtener_paciente_hce(paciente_id: str):
    """
    Retorna datos demográficos y antecedentes de un paciente de la HCE.

    El <id> puede ser:
      - Un ID de HCE interno  (p. ej. "HCE-001")
      - Un número de documento (p. ej. "47291830")
    """
    # Búsqueda por ID interno
    paciente = _PACIENTES_HCE.get(paciente_id.upper())

    # Búsqueda por número de documento si no se encontró por ID
    if paciente is None:
        id_interno = _INDICE_DOCUMENTO.get(paciente_id)
        if id_interno:
            paciente = _PACIENTES_HCE.get(id_interno)

    # Búsqueda en el registro dinámico (pacientes registrados vía triaje)
    if paciente is None:
        paciente = _REGISTRO_DINAMICO.get(paciente_id)

    if paciente is None:
        log.warning("HCE — paciente no encontrado: %s", paciente_id)
        return _json(
            {
                "error": "Paciente no encontrado en la HCE",
                "id_consultado": paciente_id,
            },
            404,
        )

    log.info("HCE — datos entregados para paciente: %s", paciente_id)
    return _json(
        {
            "fuente": "HCE-Mock v1.0",
            "timestamp": _timestamp(),
            "paciente": paciente,
        }
    )


# =============================================================================
# ENDPOINT: POST /hce/triaje
# =============================================================================
@app.route("/hce/triaje", methods=["POST"])
def recibir_triaje():
    """
    Webhook / callback que recibe el resultado de un triaje externo.
    Espera un JSON con al menos: triaje_id, paciente_id, nivel_triaje.
    Simula el registro del evento en la HCE y responde con confirmación.
    """
    datos = request.get_json(silent=True)
    if not datos:
        return _json({"error": "El cuerpo de la petición debe ser JSON"}, 400)

    # Campos mínimos esperados
    campos_requeridos = ["triaje_id", "paciente_id", "nivel_triaje"]
    faltantes = [c for c in campos_requeridos if not datos.get(c)]
    if faltantes:
        return _json(
            {"error": "Campos requeridos faltantes", "campos": faltantes},
            400,
        )

    # Validación básica de nivel de triaje
    try:
        nivel = int(datos["nivel_triaje"])
        if nivel not in range(1, 6):
            raise ValueError
    except (ValueError, TypeError):
        return _json(
            {"error": "nivel_triaje debe ser un entero entre 1 y 5"},
            400,
        )

    # Descripción del nivel según la Escala de Manchester
    _NIVELES_MANCHESTER = {
        1: "Inmediato (Rojo)",
        2: "Muy urgente (Naranja)",
        3: "Urgente (Amarillo)",
        4: "Menos urgente (Verde)",
        5: "No urgente (Azul)",
    }

    log.info(
        "HCE — triaje recibido: triaje_id=%s | paciente_id=%s | nivel=%s",
        datos.get("triaje_id"),
        datos.get("paciente_id"),
        nivel,
    )

    # Registrar paciente dinámicamente si viene con documento_numero y paciente_info
    doc_num = datos.get("documento_numero", "").strip()
    info = datos.get("paciente_info", {})
    if doc_num and info and doc_num not in _INDICE_DOCUMENTO:
        _REGISTRO_DINAMICO[doc_num] = {
            "id_hce": f"HCE-DYN-{doc_num}",
            "datos_demograficos": {
                "nombres": info.get("nombres", ""),
                "apellidos": info.get("apellidos", ""),
                "fecha_nacimiento": info.get("fecha_nacimiento", ""),
                "sexo": info.get("sexo", ""),
                "documento_tipo": "DNI",
                "documento_numero": doc_num,
                "telefono": None,
                "email": None,
                "direccion": None,
                "grupo_sanguineo": info.get("grupo_sanguineo", ""),
            },
            "antecedentes": datos.get("antecedentes", {
                "patologicos": [], "quirurgicos": [], "alergias": [],
                "medicacion_actual": [], "ultima_consulta": None,
            }),
        }
        log.info("HCE — paciente registrado dinámicamente: DNI=%s", doc_num)

    return _json(
        {
            "estado": "registrado",
            "mensaje": "Resultado de triaje integrado correctamente en la HCE",
            "fuente": "HCE-Mock v1.0",
            "timestamp": _timestamp(),
            "resumen": {
                "triaje_id": datos["triaje_id"],
                "paciente_id": datos["paciente_id"],
                "nivel_triaje": nivel,
                "descripcion_nivel": _NIVELES_MANCHESTER[nivel],
                "observaciones": datos.get("observaciones"),
            },
        },
        200,
    )


# =============================================================================
# MANEJADORES DE ERROR
# =============================================================================
@app.errorhandler(404)
def no_encontrado(e):
    return _json({"error": "Ruta no encontrada en la HCE Mock"}, 404)


@app.errorhandler(405)
def metodo_no_permitido(e):
    return _json({"error": "Método HTTP no permitido"}, 405)


# =============================================================================
# PUNTO DE ENTRADA
# =============================================================================
if __name__ == "__main__":
    app.run(
        host=os.getenv("MOCK_HCE_HOST", "0.0.0.0"),
        port=int(os.getenv("MOCK_HCE_PORT", 8100)),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
