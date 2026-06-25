# Proyecto: Hombres de Conquista — Administración Segura de Datos
# ITCR — Erick Hernández B. — Abril 2026

## Estructura del proyecto

```
proyecto_iglesia/
├── docker-compose.yml          ← orquesta todos los servicios
├── data/                       ← tus CSVs (reales + protegidos)
├── ontology/                   ← archivos OWL (.ttl)
├── scripts/                    ← jobs PySpark
│   ├── 01_protect_data.py      ← ofuscación / permutación / interpolación
│   ├── 02_load_ontology.py     ← carga la ontología en Spark
│   └── 03_aggregations.py      ← 4 agregaciones → PostgreSQL
├── postgres/
│   └── init.sql                ← crea tablas con pgcrypto automáticamente
└── flask/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py                  ← web app con autenticación
```

---

## Paso 1 — Instalar Docker en Linux

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker $USER
newgrp docker
docker run hello-world          # debe imprimir "Hello from Docker!"
```

---

## Paso 2 — Copiar tus datos reales

Copia el archivo inscripReu.xlsx (y cualquier otro) a la carpeta data/:
```bash
cp /ruta/a/tu/archivo/inscripReu.xlsx data/
```

---

## Paso 3 — Proteger los datos (ofuscación + permutación + interpolación)

```bash
# Instalar dependencias locales para correr el script
pip install pandas openpyxl cryptography numpy faker

# Correr el script de protección
python scripts/01_protect_data.py
# Genera: data/miembros_protected.csv, data/asistencias_protected.csv
```

---

## Paso 4 — Levantar todos los servicios

```bash
docker compose up -d
# Esto levanta: spark-master, spark-worker-1, spark-worker-2, postgres, flask
```

Verificar que todo esté corriendo:
```bash
docker compose ps
```

---

## Paso 5 — Cargar ontología y correr agregaciones en Spark

```bash
# Cargar ontología
docker exec spark-master spark-submit \
  --master spark://spark-master:7077 \
  /opt/spark/scripts/02_load_ontology.py

# Correr las 4 agregaciones (escribe resultados a PostgreSQL)
docker exec spark-master spark-submit \
  --master spark://spark-master:7077 \
  --packages org.postgresql:postgresql:42.7.3 \
  /opt/spark/scripts/03_aggregations.py
```

---

## Paso 6 — Acceder a la app web

| Servicio         | URL                        | Credenciales         |
|------------------|----------------------------|----------------------|
| Flask Web App    | http://localhost:5000       | admin / admin2026    |
| Spark Master UI  | http://localhost:8080       | —                    |
| PostgreSQL       | localhost:5432              | iglesia_user / iglesia_pass_2026 |

---

## Comandos útiles

```bash
# Ver logs de un servicio
docker compose logs -f spark-master
docker compose logs -f flask-app
docker compose logs -f postgres

# Apagar todo
docker compose down

# Apagar y borrar volúmenes (cuidado: borra la DB)
docker compose down -v

# Entrar a la consola de PostgreSQL
docker exec -it postgres-iglesia psql -U iglesia_user -d iglesia_db

# Ver las tablas creadas
docker exec -it postgres-iglesia psql -U iglesia_user -d iglesia_db -c "\dt"
```

---

## Arquitectura de seguridad

| Capa               | Técnica                        | Campos                        |
|--------------------|--------------------------------|-------------------------------|
| Ofuscación         | AES-256-GCM                    | nombre, teléfono, email       |
| Permutación        | Fisher-Yates shuffle           | filas de asistencia           |
| Interpolación      | Ruido gaussiano controlado     | fecha_nacimiento, coordenadas |
| Spark in-transit   | TLS 1.3 + RPC encryption       | comunicación entre nodos      |
| Spark at-rest      | Local storage encryption       | datos temporales en disco     |
| PostgreSQL at-rest | pgcrypto (AES via crypt())     | columnas PII en DB            |
| App web            | bcrypt (rounds=12)             | contraseñas de usuarios       |
