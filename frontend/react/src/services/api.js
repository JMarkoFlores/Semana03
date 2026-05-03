// =============================================================================
// src/services/api.js  —  Capa de acceso a la API Flask  |  triage-ia
// =============================================================================
// Todas las llamadas HTTP pasan por `_request()`, que añade Basic Auth,
// maneja errores HTTP y deserializa JSON automáticamente.
// Las credenciales se guardan en localStorage como base64(email:password).
// =============================================================================

const BASE_URL = process.env.REACT_APP_API_BASE_URL || "http://localhost:8000";

// ---------------------------------------------------------------------------
// Gestión de credenciales
// ---------------------------------------------------------------------------
const CREDS_KEY = "triage_creds";

export const saveCredentials = (email, password) =>
  localStorage.setItem(CREDS_KEY, btoa(`${email}:${password}`));

export const getCredentials = () => localStorage.getItem(CREDS_KEY);

export const clearCredentials = () => localStorage.removeItem(CREDS_KEY);

export const isAuthenticated = () => Boolean(getCredentials());

// ---------------------------------------------------------------------------
// Función base de petición
// ---------------------------------------------------------------------------
async function _request(path, options = {}) {
  const creds = getCredentials();

  const headers = {
    "Content-Type": "application/json",
    ...(creds ? { Authorization: `Basic ${creds}` } : {}),
    ...(options.headers || {}),
  };

  let response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch (networkError) {
    throw new Error(
      `No se pudo conectar con la API (${BASE_URL}). Verifique que el servidor esté activo.`,
    );
  }

  // Sesión expirada o credenciales inválidas
  if (response.status === 401) {
    clearCredentials();
    throw new Error("Sesión expirada o credenciales inválidas.");
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(
      `Respuesta inválida del servidor (HTTP ${response.status}).`,
    );
  }

  if (!response.ok) {
    throw new Error(
      data?.error || `Error del servidor (HTTP ${response.status}).`,
    );
  }

  return data;
}

// ---------------------------------------------------------------------------
// Helpers internos
// ---------------------------------------------------------------------------
function _buildQS(params = {}) {
  const filtered = Object.fromEntries(
    Object.entries(params).filter(
      ([, v]) => v !== undefined && v !== null && v !== "",
    ),
  );
  const qs = new URLSearchParams(filtered).toString();
  return qs ? `?${qs}` : "";
}

// ===========================================================================
// AUTENTICACIÓN
// ===========================================================================

/**
 * Verifica credenciales llamando a /health.
 * Si el servidor responde 200, guarda las credenciales en localStorage.
 */
export async function login(email, password) {
  saveCredentials(email, password);
  try {
    const data = await _request("/health");
    return data;
  } catch (err) {
    clearCredentials();
    throw err;
  }
}

export async function checkHealth() {
  return _request("/health");
}

// ===========================================================================
// PACIENTES
// ===========================================================================

/**
 * Lista pacientes.
 * @param {Object} params - Filtros opcionales: apellidos, documento_numero, limite, offset
 */
export async function getPacientes(params = {}) {
  return _request(`/pacientes${_buildQS(params)}`);
}

/**
 * Obtiene un paciente por UUID.
 */
export async function getPaciente(id) {
  return _request(`/pacientes/${id}`);
}

/**
 * Crea un nuevo paciente.
 * @param {Object} data - Campos del paciente (nombres, apellidos, etc.)
 */
export async function createPaciente(data) {
  return _request("/pacientes", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ===========================================================================
// TRIAJES
// ===========================================================================

/**
 * Lista triajes.
 * @param {Object} params - Filtros: paciente_id, estado, nivel_triaje, limite, offset
 */
export async function getTriajes(params = {}) {
  return _request(`/triajes${_buildQS(params)}`);
}

/**
 * Obtiene un triaje con datos del paciente asociado.
 */
export async function getTriaje(id) {
  return _request(`/triajes/${id}`);
}

/**
 * Registra un nuevo triaje.
 * @param {Object} data - Campos del triaje (paciente_id, motivo_consulta, signos vitales…)
 */
export async function createTriaje(data) {
  return _request("/triajes", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

/**
 * Actualiza el estado de un triaje.
 * @param {string} id    - UUID del triaje
 * @param {string} estado - Nuevo estado: pendiente | en_atencion | atendido | derivado | alta
 */
export async function updateTriajeEstado(id, estado) {
  return _request(`/triajes/${id}/estado`, {
    method: "PATCH",
    body: JSON.stringify({ estado }),
  });
}

// ===========================================================================
// UTILIDADES DE DATOS
// ===========================================================================

/**
 * Agrupa una lista de triajes por nivel y devuelve conteos para gráficos.
 * @param {Array} triajes
 * @returns {Array} [{ nivel, descripcion, total, color }]
 */
export function agruparPorNivel(triajes) {
  const LABELS = {
    1: "Crítico",
    2: "Alto",
    3: "Moderado",
    4: "Menos urgente",
    5: "No urgente",
  };
  const COLORS = {
    1: "#EF4444",
    2: "#F97316",
    3: "#EAB308",
    4: "#22C55E",
    5: "#3B82F6",
  };

  const conteos = {};
  triajes.forEach((t) => {
    const n = t.nivel_triaje;
    if (n) {
      conteos[n] = (conteos[n] || 0) + 1;
    }
  });

  return Object.entries(conteos)
    .map(([n, total]) => ({
      nivel: Number(n),
      descripcion: LABELS[n] || `Nivel ${n}`,
      total,
      color: COLORS[n] || "#94A3B8",
    }))
    .sort((a, b) => a.nivel - b.nivel);
}

/**
 * Agrupa triajes por mes (campo fecha_triaje) para tendencias.
 * @param {Array} triajes
 * @returns {Array} [{ mes, total, urgentes }]
 */
export function agruparPorMes(triajes) {
  const meses = {};
  triajes.forEach((t) => {
    if (!t.fecha_triaje) return;
    const mes = t.fecha_triaje.substring(0, 7); // "YYYY-MM"
    if (!meses[mes]) meses[mes] = { mes, total: 0, urgentes: 0 };
    meses[mes].total += 1;
    if ((t.nivel_triaje || 5) <= 2) meses[mes].urgentes += 1;
  });
  return Object.values(meses).sort((a, b) => a.mes.localeCompare(b.mes));
}
