-- ============================================================
-- Sistema de Triaje Clínico Asistido por IA — triage-ia
-- Esquema de base de datos (PostgreSQL)
-- ============================================================

-- Extensión para UUIDs
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ------------------------------------------------------------
-- TABLA: usuarios
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuarios (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    nombre          VARCHAR(120) NOT NULL,
    apellido        VARCHAR(120) NOT NULL,
    email           VARCHAR(255) NOT NULL UNIQUE,
    contrasena_hash TEXT        NOT NULL,
    rol             VARCHAR(50) NOT NULL CHECK (rol IN ('medico', 'enfermero', 'admin', 'recepcion')),
    activo          BOOLEAN     NOT NULL DEFAULT TRUE,
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_usuarios_email  ON usuarios (email);
CREATE INDEX idx_usuarios_rol    ON usuarios (rol);

-- ------------------------------------------------------------
-- TABLA: pacientes
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pacientes (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    numero_historia     VARCHAR(30) UNIQUE,
    nombres             VARCHAR(120) NOT NULL,
    apellidos           VARCHAR(120) NOT NULL,
    fecha_nacimiento    DATE        NOT NULL,
    sexo                CHAR(1)     NOT NULL CHECK (sexo IN ('M', 'F', 'O')),
    documento_tipo      VARCHAR(20) NOT NULL DEFAULT 'DNI',
    documento_numero    VARCHAR(30) NOT NULL,
    telefono            VARCHAR(30),
    email               VARCHAR(255),
    direccion           TEXT,
    grupo_sanguineo     VARCHAR(5),
    alergias_conocidas  TEXT,
    creado_en           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (documento_tipo, documento_numero)
);

CREATE INDEX idx_pacientes_documento   ON pacientes (documento_tipo, documento_numero);
CREATE INDEX idx_pacientes_apellidos   ON pacientes (apellidos);
CREATE INDEX idx_pacientes_hist        ON pacientes (numero_historia);

-- ------------------------------------------------------------
-- TABLA: triajes
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS triajes (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    paciente_id         UUID        NOT NULL REFERENCES pacientes (id) ON DELETE RESTRICT,
    usuario_id          UUID        NOT NULL REFERENCES usuarios (id) ON DELETE RESTRICT,
    fecha_triaje        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    motivo_consulta     TEXT        NOT NULL,
    -- Signos vitales
    temperatura_c       NUMERIC(4,1),
    presion_sistolica   SMALLINT,
    presion_diastolica  SMALLINT,
    frecuencia_cardiaca SMALLINT,
    frecuencia_resp     SMALLINT,
    saturacion_o2       NUMERIC(5,2),
    peso_kg             NUMERIC(5,2),
    talla_cm            NUMERIC(5,1),
    escala_dolor        SMALLINT CHECK (escala_dolor BETWEEN 0 AND 10),
    -- Nivel de triaje manual (puede diferir del IA)
    nivel_triaje        SMALLINT CHECK (nivel_triaje BETWEEN 1 AND 5),
    descripcion_nivel   VARCHAR(50),  -- ej. 'Inmediato', 'Urgente', 'Menos urgente', etc.
    estado              VARCHAR(30) NOT NULL DEFAULT 'pendiente'
                            CHECK (estado IN ('pendiente', 'en_atencion', 'atendido', 'derivado', 'alta')),
    observaciones       TEXT,
    creado_en           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_triajes_paciente    ON triajes (paciente_id);
CREATE INDEX idx_triajes_usuario     ON triajes (usuario_id);
CREATE INDEX idx_triajes_fecha       ON triajes (fecha_triaje DESC);
CREATE INDEX idx_triajes_nivel       ON triajes (nivel_triaje);
CREATE INDEX idx_triajes_estado      ON triajes (estado);

-- ------------------------------------------------------------
-- TABLA: resultados_ia
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resultados_ia (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    triaje_id           UUID        NOT NULL REFERENCES triajes (id) ON DELETE CASCADE,
    modelo_version      VARCHAR(60) NOT NULL,
    nivel_sugerido      SMALLINT    NOT NULL CHECK (nivel_sugerido BETWEEN 1 AND 5),
    confianza           NUMERIC(5,4) CHECK (confianza BETWEEN 0 AND 1),
    diagnostico_prov    TEXT,
    recomendaciones     TEXT,
    payload_entrada     JSONB,       -- síntomas enviados al modelo
    payload_salida      JSONB,       -- respuesta cruda del modelo
    tiempo_respuesta_ms INTEGER,
    aceptado_por_clinico BOOLEAN     DEFAULT NULL,
    creado_en           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_resultados_triaje   ON resultados_ia (triaje_id);
CREATE INDEX idx_resultados_nivel    ON resultados_ia (nivel_sugerido);
CREATE INDEX idx_resultados_modelo   ON resultados_ia (modelo_version);
CREATE INDEX idx_resultados_payload  ON resultados_ia USING gin (payload_salida);

-- ------------------------------------------------------------
-- TABLA: logs_auditoria
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS logs_auditoria (
    id              BIGSERIAL   PRIMARY KEY,
    usuario_id      UUID        REFERENCES usuarios (id) ON DELETE SET NULL,
    accion          VARCHAR(80) NOT NULL,
    tabla_afectada  VARCHAR(60),
    registro_id     TEXT,
    datos_anteriores JSONB,
    datos_nuevos    JSONB,
    ip_origen       INET,
    user_agent      TEXT,
    resultado       VARCHAR(20) NOT NULL DEFAULT 'exito'
                        CHECK (resultado IN ('exito', 'fallo', 'advertencia')),
    mensaje         TEXT,
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_usuario    ON logs_auditoria (usuario_id);
CREATE INDEX idx_audit_accion     ON logs_auditoria (accion);
CREATE INDEX idx_audit_tabla      ON logs_auditoria (tabla_afectada);
CREATE INDEX idx_audit_fecha      ON logs_auditoria (creado_en DESC);
CREATE INDEX idx_audit_resultado  ON logs_auditoria (resultado);

-- ------------------------------------------------------------
-- TRIGGER: actualizar columna actualizado_en automáticamente
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_actualizar_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_usuarios_ts
    BEFORE UPDATE ON usuarios
    FOR EACH ROW EXECUTE FUNCTION fn_actualizar_timestamp();

CREATE TRIGGER trg_pacientes_ts
    BEFORE UPDATE ON pacientes
    FOR EACH ROW EXECUTE FUNCTION fn_actualizar_timestamp();

CREATE TRIGGER trg_triajes_ts
    BEFORE UPDATE ON triajes
    FOR EACH ROW EXECUTE FUNCTION fn_actualizar_timestamp();
