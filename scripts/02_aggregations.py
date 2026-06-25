from pyspark.sql import SparkSession
from pyspark.sql import functions as F

POSTGRES_URL = "jdbc:postgresql://postgres:5432/iglesia_db"
POSTGRES_PROPS = {
    "user": "iglesia_user",
    "password": "iglesia_pass_2026",
    "driver": "org.postgresql.Driver"
}

spark = SparkSession.builder \
    .appName("HombresConquista_Agregaciones") \
    .config("spark.sql.shuffle.partitions", "4") \
    .getOrCreate()

spark.sparkContext.setLogLevel("WARN")
print("=" * 55)
print("  Spark Aggregations - Hombres de Conquista")
print("=" * 55)

df = spark.read.csv("/opt/spark/data/asistencias_clean.csv", header=True, inferSchema=True)
print(f"Registros cargados: {df.count()}")

df = df.withColumn("timestamp_dt", F.to_timestamp("timestamp")) \
       .withColumn("mes", F.month("timestamp_dt")) \
       .withColumn("anio", F.year("timestamp_dt"))

# Agregacion 1: Asistencia mensual
print("\n[1/4] Asistencia mensual...")
agg1 = df.groupBy("anio", "mes", "reunion") \
    .agg(
        F.count("*").alias("total_asistentes"),
        F.countDistinct("reunion").alias("num_reuniones")
    ) \
    .withColumn("promedio_por_reunion",
        (F.col("total_asistentes") / F.col("num_reuniones")).cast("decimal(10,2)")) \
    .orderBy("anio", "mes")
agg1.show(20, truncate=False)
agg1.write.jdbc(url=POSTGRES_URL, table="agg_asistencia_mensual", mode="overwrite", properties=POSTGRES_PROPS)
print("   OK -> agg_asistencia_mensual")

# Agregacion 2: Nuevos vs Recurrentes
print("\n[2/4] Nuevos vs recurrentes...")
agg2 = df.groupBy("reunion") \
    .agg(
        F.count(F.when(F.col("ha_venido_antes") == "NO", 1)).alias("total_nuevos"),
        F.count(F.when(F.col("ha_venido_antes") != "NO", 1)).alias("total_recurrentes"),
        F.count("*").alias("total")
    ) \
    .withColumn("pct_nuevos",
        (F.col("total_nuevos") * 100 / F.col("total")).cast("decimal(5,2)")) \
    .orderBy("reunion")
agg2.show(20, truncate=False)
agg2.write.jdbc(url=POSTGRES_URL, table="agg_nuevos_vs_recurrentes", mode="overwrite", properties=POSTGRES_PROPS)
print("   OK -> agg_nuevos_vs_recurrentes")

# Agregacion 3: Canal de invitacion
print("\n[3/4] Canal de invitacion...")
total_rows = df.count()
agg3 = df.filter(F.col("canal_invitacion").isNotNull()) \
    .groupBy("canal_invitacion") \
    .agg(F.count("*").alias("total")) \
    .withColumn("pct_del_total",
        (F.col("total") * 100 / total_rows).cast("decimal(5,2)")) \
    .orderBy(F.desc("total"))
agg3.show(20, truncate=False)
agg3.write.jdbc(url=POSTGRES_URL, table="agg_canal_invitacion", mode="overwrite", properties=POSTGRES_PROPS)
print("   OK -> agg_canal_invitacion")

# Agregacion 4: Tasa de retencion
print("\n[4/4] Tasa de retencion...")
df_trim = df.withColumn("trimestre",
    F.concat(F.col("anio").cast("string"), F.lit("-Q"), F.ceil(F.col("mes") / 3).cast("string")))
agg4 = df_trim.groupBy("trimestre") \
    .agg(
        F.count("*").alias("total_miembros_activos"),
        F.count(F.when(F.col("ha_venido_antes") != "NO", 1)).alias("miembros_retenidos")
    ) \
    .withColumn("tasa_retencion",
        (F.col("miembros_retenidos") * 100 / F.col("total_miembros_activos")).cast("decimal(5,2)")) \
    .orderBy("trimestre")
agg4.show(20, truncate=False)
agg4.write.jdbc(url=POSTGRES_URL, table="agg_retencion", mode="overwrite", properties=POSTGRES_PROPS)
print("   OK -> agg_retencion")

print("\n" + "=" * 55)
print("  4 agregaciones escritas en PostgreSQL")
print("=" * 55)
spark.stop()
