# 🏥 Triage-IA — Sistema de Triaje Clínico Asistido por Inteligencia Artificial

> Sistema integral de triaje hospitalario que combina una API REST en Flask,
> frontend Streamlit con IA generativa (GroqCloud / Llama 3), panel React,
> automatización con n8n y persistencia en PostgreSQL.

---

## 📐 Arquitectura del sistema

```mermaid
graph TB
    subgraph FE ["🖥️ Frontend"]
        ST["Streamlit\n:8501"]
        RE["React\n:3000"]
    end

    subgraph API ["⚙️ API REST"]
        FL["Flask API\n:8000\nBasic Auth · CRUD · Auditoría"]
    end

    subgraph ORCH ["🔄 Orquestación"]
        N8["n8n\n:5678\nWorkflows automáticos"]
    end

    subgraph DB ["🗄️ Base de datos"]
        PG[("PostgreSQL\n:5432")]
    end

    subgraph IA ["🤖 IA Generativa"]
        GR["GroqCloud\nLlama 3 70B"]
    end

    subgraph EXT ["🏥 Sistemas externos"]
        HC["Mock HCE\n:8100"]
        SMTP["SMTP\nAlertas y reportes"]
    end

    ST  -->|"HTTP REST"| FL
    ST  -->|"API Key (HTTPS)"| GR
    ST  -->|"HTTP"| HC
    RE  -->|"HTTP REST + Basic Auth"| FL
    FL  -->|"psycopg2 pool"| PG
    N8  -->|"SQL directo"| PG
    N8  -->|"HTTP POST webhook"| HC
    N8  -->|"SMTP"| SMTP
```

---

## 🗂️ Diagrama Entidad-Relación

```mermaid
erDiagram
    USUARIOS {
        UUID id PK
        VARCHAR nombre
        VARCHAR apellido
        VARCHAR email UK
        TEXT contrasena_hash
        VARCHAR rol
        BOOLEAN activo
        TIMESTAMPTZ creado_en
        TIMESTAMPTZ actualizado_en
    }

    PACIENTES {
        UUID id PK
        VARCHAR numero_historia UK
        VARCHAR nombres
        VARCHAR apellidos
        DATE fecha_nacimiento
        CHAR sexo
        VARCHAR documento_tipo
        VARCHAR documento_numero UK
        VARCHAR telefono
        VARCHAR email
        VARCHAR grupo_sanguineo
        TEXT alergias_conocidas
        TIMESTAMPTZ creado_en
    }

    TRIAJES {
        UUID id PK
        UUID paciente_id FK
        UUID usuario_id FK
        TIMESTAMPTZ fecha_triaje
        TEXT motivo_consulta
        NUMERIC temperatura_c
        SMALLINT presion_sistolica
        SMALLINT presion_diastolica
        SMALLINT frecuencia_cardiaca
        SMALLINT frecuencia_resp
        NUMERIC saturacion_o2
        SMALLINT escala_dolor
        NUMERIC peso_kg
        NUMERIC talla_cm
        SMALLINT nivel_triaje
        VARCHAR descripcion_nivel
        VARCHAR estado
        TEXT observaciones
    }

    RESULTADOS_IA {
        UUID id PK
        UUID triaje_id FK
        VARCHAR modelo_version
        SMALLINT nivel_sugerido
        NUMERIC confianza
        TEXT diagnostico_prov
        TEXT recomendaciones
        JSONB payload_entrada
        JSONB payload_salida
        INTEGER tiempo_respuesta_ms
        BOOLEAN aceptado_por_clinico
        TIMESTAMPTZ creado_en
    }

    LOGS_AUDITORIA {
        BIGINT id PK
        UUID usuario_id FK
        VARCHAR accion
        VARCHAR tabla_afectada
        TEXT registro_id
        JSONB datos_anteriores
        JSONB datos_nuevos
        INET ip_origen
        TEXT user_agent
        VARCHAR resultado
        TEXT mensaje
        TIMESTAMPTZ creado_en
    }

    PACIENTES     ||--o{ TRIAJES        : "tiene"
    USUARIOS      ||--o{ TRIAJES        : "realiza"
    TRIAJES       ||--o| RESULTADOS_IA  : "genera"
    USUARIOS      ||--o{ LOGS_AUDITORIA : "genera"
```

---

## 📁 Estructura del proyecto

```
triage-ia/
├── api/
│   ├── app.py                    # Flask API REST (auth, CRUD, auditoría)
│   └── requirements.txt
├── backend/
│   ├── mock-hce/
│   │   └── mock_hce.py           # HCE simulada (GET paciente, POST triaje)
│   ├── n8n-workflows/
│   │   ├── workflow_notificacion.json
│   │   ├── workflow_sincronizacion_hce.json
│   │   └── workflow_reporte_diario.json
│   └── sql/
│       └── schema.sql            # DDL completo de PostgreSQL
├── frontend/
│   ├── streamlit/
│   │   ├── app.py                # Login + bienvenida
│   │   ├── utils.py              # DB, HCE, Groq, auth, persistencia
│   │   └── pages/
│   │       ├── nuevo_triaje.py   # Formulario triaje + IA
│   │       ├── dashboard_operacional.py
│   │       └── dashboard_gestion.py
│   └── react/
│       ├── App.js                # Rutas + Login + Layout
│       ├── package.json
│       └── src/
│           ├── index.js
│           ├── index.css
│           ├── components/
│           │   ├── MetricCard.js
│           │   ├── Charts.js
│           │   ├── DashboardOperativo.js
│           │   └── DashboardGestion.js
│           └── services/
│               └── api.js
├── docker-compose.yml
├── .env.example
├── requirements.txt
└── README.md
```

---

## ✅ Prerrequisitos

| Herramienta      | Versión mínima | Verificar                                    |
| ---------------- | -------------- | -------------------------------------------- |
| Docker Desktop   | 24.x           | `docker --version`                           |
| Docker Compose   | 2.x (incluido) | `docker compose version`                     |
| Python           | 3.10+          | `python --version`                           |
| Node.js          | 18+            | `node --version`                             |
| npm              | 9+             | `npm --version`                              |
| Cuenta GroqCloud | —              | [console.groq.com](https://console.groq.com) |

---

## 🚀 Despliegue desde cero

### 1. Clonar y configurar variables de entorno

```bash
git clone <repo-url>
cd triage-ia

# Copiar plantilla y completar valores reales
cp .env.example .env
```

Editar `.env` con al menos:

```env
POSTGRES_PASSWORD=tu_password_seguro
FLASK_SECRET_KEY=cadena_aleatoria_32_chars
GROQ_API_KEY=gsk_...tu_clave_de_groqcloud...
SMTP_FROM=noreply@tudominio.com
ALERT_EMAIL_TO=equipo@hospital.com
REPORT_EMAIL_TO=director@hospital.com
```

---

### 2. Levantar PostgreSQL y n8n con Docker Compose

```bash
docker compose up -d
```

Verifica que ambos contenedores estén activos:

```bash
docker compose ps
```

| Servicio   | Puerto | URL                   |
| ---------- | ------ | --------------------- |
| PostgreSQL | 5432   | `localhost:5432`      |
| n8n        | 5678   | http://localhost:5678 |

---

### 3. Inicializar la base de datos

```bash
docker compose exec postgres psql \
  -U triage_user -d triage_db \
  -f /docker-entrypoint-initdb.d/schema.sql
```

> **Alternativa (psql local):**
>
> ```bash
> psql -h localhost -U triage_user -d triage_db -f backend/sql/schema.sql
> ```

Insertar un usuario de prueba (password: `admin123`):

```sql
INSERT INTO usuarios (nombre, apellido, email, contrasena_hash, rol)
VALUES (
  'Admin', 'Sistema',
  'admin@hospital.com',
  -- werkzeug: generate_password_hash('admin123', method='pbkdf2:sha256')
  'pbkdf2:sha256:600000$...',
  'admin'
);
```

> Generar el hash desde Python:
>
> ```python
> from werkzeug.security import generate_password_hash
> print(generate_password_hash('admin123'))
> ```

---

### 4. Ejecutar la API Flask

```bash
cd api
pip install -r requirements.txt
python app.py
```

La API queda disponible en `http://localhost:8000`.

Verificar:

```bash
curl -u admin@hospital.com:admin123 http://localhost:8000/health
```

Respuesta esperada: `{"estado": "ok", "version": "1.0.0"}`

---

### 5. Ejecutar el Mock HCE

```bash
pip install flask python-dotenv
python backend/mock-hce/mock_hce.py
```

Disponible en `http://localhost:8100`.

Probar:

```bash
curl http://localhost:8100/hce/paciente/47291830
```

---

### 6. Ejecutar la aplicación Streamlit

```bash
cd frontend/streamlit
pip install -r ../../requirements.txt

streamlit run app.py
```

Abrir http://localhost:8501 en el navegador.

> **Variables requeridas en `.env`:** `POSTGRES_*`, `GROQ_API_KEY`, `MOCK_HCE_BASE_URL`

---

### 7. Ejecutar el frontend React

```bash
cd frontend/react
npm install
npm start
```

Abrir http://localhost:3000 en el navegador.

> La variable `REACT_APP_API_BASE_URL=http://localhost:8000` debe estar en
> `frontend/react/.env` (crearlo con ese contenido si no existe).

---

### 8. Importar los workflows de n8n

1. Abrir http://localhost:5678 e iniciar sesión (credenciales del `.env`).
2. Ir a **Workflows → Import from file**.
3. Importar en este orden:
   - `backend/n8n-workflows/workflow_notificacion.json`
   - `backend/n8n-workflows/workflow_sincronizacion_hce.json`
   - `backend/n8n-workflows/workflow_reporte_diario.json`
4. Para cada workflow, configurar las **Credenciales**:
   - Crear credencial tipo **PostgreSQL** con nombre `PostgreSQL Triage`.
   - Crear credencial tipo **SMTP** con nombre `SMTP Triage`.
5. Configurar las **Variables de entorno** de n8n (Settings → Variables):
   - `MOCK_HCE_BASE_URL` → `http://localhost:8100`
   - `SMTP_FROM`, `ALERT_EMAIL_TO`, `ALERT_EMAIL_CC`, `REPORT_EMAIL_TO`
6. Activar cada workflow con el toggle **Active**.

---

## 🔌 Referencia de la API REST

Base URL: `http://localhost:8000`  
Autenticación: **HTTP Basic Auth** (`email:password`)

| Método | Endpoint          | Descripción                                                            |
| ------ | ----------------- | ---------------------------------------------------------------------- |
| `GET`  | `/health`         | Estado del servidor                                                    |
| `GET`  | `/pacientes`      | Listar pacientes (`?apellidos=&documento_numero=&limite=&offset=`)     |
| `POST` | `/pacientes`      | Crear paciente                                                         |
| `GET`  | `/pacientes/<id>` | Obtener paciente por UUID                                              |
| `GET`  | `/triajes`        | Listar triajes (`?paciente_id=&estado=&nivel_triaje=&limite=&offset=`) |
| `POST` | `/triajes`        | Registrar triaje                                                       |
| `GET`  | `/triajes/<id>`   | Obtener triaje con datos del paciente                                  |

---

## 🤖 Configuración de GroqCloud

1. Crear cuenta gratuita en https://console.groq.com
2. Generar una API Key en **API Keys → Create API Key**
3. Copiar la clave a `.env`:
   ```env
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx
   GROQ_MODEL=llama3-70b-8192
   ```
4. Modelos disponibles (actualizar `GROQ_MODEL` según disponibilidad):
   - `llama3-70b-8192` — recomendado (mayor calidad)
   - `llama3-8b-8192` — más rápido
   - `mixtral-8x7b-32768` — contexto más largo

---

## 🔄 Flujo completo de un triaje

```
Usuario Streamlit
      │
      ▼
1. Login (verificar contra tabla usuarios)
      │
      ▼
2. Buscar / registrar paciente (tabla pacientes)
      │
      ▼
3. Consultar HCE mock (GET /hce/paciente/<id>)
      │
      ▼
4. Ingresar signos vitales y síntomas
      │
      ▼
5. Llamar GroqCloud con prompt estructurado
      │
      ▼ JSON: nivel_urgencia, diagnósticos, recomendaciones
      │
      ▼
6. Guardar en triajes + resultados_ia + logs_auditoria
      │
      ├──▶ POST /webhook/triaje-alerta  (n8n: email si nivel ≤ 2)
      └──▶ POST /webhook/sincronizar-hce (n8n: sincronizar HCE)
```

---

## 🛠️ Comandos de desarrollo útiles

```bash
# Ver logs en tiempo real
docker compose logs -f postgres
docker compose logs -f n8n

# Acceder a la BD directamente
docker compose exec postgres psql -U triage_user -d triage_db

# Verificar logs de auditoría
SELECT * FROM logs_auditoria ORDER BY creado_en DESC LIMIT 20;

# Contar triajes por nivel hoy
SELECT nivel_triaje, COUNT(*) FROM triajes
WHERE fecha_triaje::date = CURRENT_DATE
GROUP BY nivel_triaje ORDER BY nivel_triaje;

# Instalar dependencias Python completas
pip install -r requirements.txt

# Build de producción React
cd frontend/react && npm run build
```

---

## 🔒 Seguridad

- Las contraseñas se almacenan con hash `pbkdf2:sha256` (Werkzeug).
- La API usa HTTP Basic Auth; en producción, colocar detrás de un proxy HTTPS (nginx/caddy).
- El `FLASK_SECRET_KEY` debe tener al menos 32 caracteres aleatorios.
- La `GROQ_API_KEY` **nunca** debe commitearse al repositorio.
- El archivo `.env` está excluido en `.gitignore`.

---

## 📄 Licencia

Proyecto académico — uso exclusivo para fines educativos.
