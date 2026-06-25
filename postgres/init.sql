-- ══════════════════════════════════════════════════════════════════
--  init.sql  —  Inicialización de la base de datos iglesia_db
--  Se ejecuta automáticamente al crear el contenedor PostgreSQL
-- ══════════════════════════════════════════════════════════════════

-- Habilitar extensión pgcrypto (encriptación at-rest)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ── Tabla: reuniones ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS reuniones (
    reunion_id      SERIAL PRIMARY KEY,
    nombre          TEXT NOT NULL,
    fecha           DATE NOT NULL,
    mes             INT,
    anio            INT,
    trimestre       INT,
    tema            TEXT,
    lugar           TEXT,
    ciudad          TEXT,
    tipo            TEXT,
    capacidad       INT,
    total_inscritos INT,
    total_asistentes INT,
    fue_online      BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Tabla: miembros (PII encriptado con pgcrypto) ────────────────────
-- Los campos sensibles se guardan como BYTEA (bytes encriptados)
CREATE TABLE IF NOT EXISTS miembros (
    miembro_id      SERIAL PRIMARY KEY,
    -- Campos encriptados (PII directa)
    nombre_enc      BYTEA,          -- AES via pgcrypto
    apellidos_enc   BYTEA,
    celular_enc     BYTEA,
    email_enc       BYTEA,
    -- Campos ofuscados (PII indirecta)
    anio_nacimiento INT,            -- solo el año, no la fecha exacta
    rango_edad      TEXT,           -- ej: "30-40"
    -- Campos públicos (sin PII)
    provincia       TEXT,
    canton          TEXT,
    iglesia_actual  TEXT,
    estado          TEXT,
    estado_civil    TEXT,
    num_hijos       INT,
    ocupacion       TEXT,
    es_lider        BOOLEAN,
    grupo_celula    TEXT,
    fecha_primer_registro DATE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Tabla: agregacion_asistencia_mensual ─────────────────────────────
CREATE TABLE IF NOT EXISTS agg_asistencia_mensual (
    id              SERIAL PRIMARY KEY,
    anio            INT NOT NULL,
    mes             INT NOT NULL,
    total_asistentes BIGINT,
    promedio_por_reunion NUMERIC(10,2),
    num_reuniones   INT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (anio, mes)
);

-- ── Tabla: agregacion_nuevos_vs_recurrentes ───────────────────────────
CREATE TABLE IF NOT EXISTS agg_nuevos_vs_recurrentes (
    id              SERIAL PRIMARY KEY,
    reunion_id      INT REFERENCES reuniones(reunion_id),
    fecha           DATE,
    total_nuevos    BIGINT,
    total_recurrentes BIGINT,
    pct_nuevos      NUMERIC(5,2),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Tabla: agregacion_canal_invitacion ───────────────────────────────
CREATE TABLE IF NOT EXISTS agg_canal_invitacion (
    id              SERIAL PRIMARY KEY,
    canal           TEXT NOT NULL,
    total           BIGINT,
    pct_del_total   NUMERIC(5,2),
    anio            INT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Tabla: agregacion_retencion ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS agg_retencion (
    id              SERIAL PRIMARY KEY,
    trimestre       TEXT,           -- ej: "2025-Q3"
    total_miembros_activos BIGINT,
    miembros_retenidos     BIGINT,
    tasa_retencion  NUMERIC(5,2),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Tabla: usuarios de la app web ────────────────────────────────────
CREATE TABLE IF NOT EXISTS usuarios_app (
    id              SERIAL PRIMARY KEY,
    username        TEXT UNIQUE NOT NULL,
    password_hash   TEXT NOT NULL,  -- bcrypt
    rol             TEXT DEFAULT 'viewer',  -- viewer | admin
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Usuario admin por defecto ─────────────────────────────────────────
-- Contraseña: admin2026 (hasheada con bcrypt rounds=12)
INSERT INTO usuarios_app (username, password_hash, rol)
VALUES (
    'admin',
    crypt('admin2026', gen_salt('bf', 12)),
    'admin'
) ON CONFLICT (username) DO NOTHING;

-- ── Índices para performance ──────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_agg_asistencia_anio_mes ON agg_asistencia_mensual(anio, mes);
CREATE INDEX IF NOT EXISTS idx_agg_nuevos_reunion ON agg_nuevos_vs_recurrentes(reunion_id);
CREATE INDEX IF NOT EXISTS idx_agg_canal_anio ON agg_canal_invitacion(anio);
CREATE INDEX IF NOT EXISTS idx_retencion_trimestre ON agg_retencion(trimestre);

-- Confirmar
DO $$ BEGIN
  RAISE NOTICE 'Base de datos iglesia_db inicializada con pgcrypto ✓';
END $$;
