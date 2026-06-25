import pandas as pd
import numpy as np
import hashlib
import base64
import os
import re
from datetime import datetime, timedelta
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PASSPHRASE = "iglesia_hombres_conquista_2026"
KEY = hashlib.sha256(PASSPHRASE.encode()).digest()

COL_MAP = {
    'Timestamp': 'timestamp',
    '¿Has venido a alguna de nuestras reuniones de "Hombres de Conquista"?': 'ha_venido_antes',
    '¿Has llenado una encuesta básica con tu información personal?': 'lleno_encuesta',
    'Elije tu Nombre aquí ... (Están ordenandos por Apellidos)': 'nombre_lista',
    'Nombre que le gusta que le llamen (Sin Apellido)': 'apodo',
    'Apellidos': 'apellidos',
    'Celular': 'celular',
    'Correo electrónico': 'email',
    'Fecha de Nacimiento (Mes, Dia, Año)': 'fecha_nacimiento',
    '¿Cómo fuiste invitado a la charla? (Puede señalar varias)': 'canal_invitacion',
    'Te reúnes en alguna iglesia en este momento?': 'congrega_iglesia',
    '¿Te gustaría ayudarnos con un aporte económico para el refrigerio?': 'desea_aportar',
    'Le gustaría apoyarnos para la cena y ofrenda de esta charla?': 'desea_aportar',
    'Monto con el que desea apoyarnos:': 'monto_aporte',
    'Nombre del Invitado (Sin Apellido)': 'invitado_nombre',
    'Apellido del Invitado': 'invitado_apellido',
    'Celular 2': 'invitado_celular',
    'Algún comentario especial acerca de él': 'comentario_invitado',
    'Nombre y Apellido de quién lo invita': 'invitado_por',
}

COLS_ENCRYPT = ['apodo', 'apellidos', 'nombre_lista', 'celular', 'email',
                'invitado_nombre', 'invitado_apellido', 'invitado_celular', 'invitado_por']

def encrypt_value(value):
    if pd.isna(value) or str(value).strip() == '':
        return ''
    aesgcm = AESGCM(KEY)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, str(value).encode('utf-8'), None)
    return base64.b64encode(nonce + ciphertext).decode('utf-8')

def obfuscate_fecha(fecha):
    if pd.isna(fecha) or str(fecha).strip() == '':
        return {'anio_nacimiento': None, 'rango_edad': None, 'fecha_interpolada': None}
    fecha_dt = None
    for fmt in ['%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d', '%m-%d-%Y']:
        try:
            fecha_dt = datetime.strptime(str(fecha).strip(), fmt)
            break
        except:
            continue
    if fecha_dt is None:
        try:
            fecha_dt = pd.to_datetime(fecha).to_pydatetime()
        except:
            return {'anio_nacimiento': None, 'rango_edad': None, 'fecha_interpolada': None}
    ruido_dias = int(np.clip(np.random.normal(0, 15), -30, 30))
    fecha_interpolada = fecha_dt + timedelta(days=ruido_dias)
    edad = (datetime.now() - fecha_dt).days // 365
    decada = (edad // 10) * 10
    return {
        'anio_nacimiento': fecha_dt.year,
        'rango_edad': f"{decada}-{decada+9}",
        'fecha_interpolada': fecha_interpolada.strftime('%Y-%m-%d'),
    }

def obfuscate_email(email):
    if pd.isna(email) or '@' not in str(email):
        return ''
    u, d = str(email).split('@', 1)
    return f"{u[0]}{'*' * (len(u)-1)}@{d}"

def obfuscate_celular(celular):
    if pd.isna(celular) or str(celular).strip() == '':
        return ''
    cel = re.sub(r'\D', '', str(celular))
    return cel[:-4] + '****' if len(cel) >= 4 else '****'

def process_sheet(df, reunion_name):
    df = df.rename(columns={k: v for k, v in COL_MAP.items() if k in df.columns})
    df['reunion'] = reunion_name
    # Permutacion Fisher-Yates
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)
    df['permutation_id'] = range(1, len(df) + 1)
    # Ofuscacion + interpolacion de fecha
    if 'fecha_nacimiento' in df.columns:
        fi = df['fecha_nacimiento'].apply(obfuscate_fecha)
        df['anio_nacimiento']   = fi.apply(lambda x: x['anio_nacimiento'])
        df['rango_edad']        = fi.apply(lambda x: x['rango_edad'])
        df['fecha_interpolada'] = fi.apply(lambda x: x['fecha_interpolada'])
    # CSV clean (sin PII)
    df_clean = df.copy()
    if 'email' in df_clean.columns:
        df_clean['email_ofuscado'] = df_clean['email'].apply(obfuscate_email)
    if 'celular' in df_clean.columns:
        df_clean['celular_ofuscado'] = df_clean['celular'].apply(obfuscate_celular)
    clean_cols = [c for c in ['timestamp','reunion','permutation_id','ha_venido_antes',
        'lleno_encuesta','canal_invitacion','congrega_iglesia','anio_nacimiento',
        'rango_edad','fecha_interpolada','email_ofuscado','celular_ofuscado',
        'desea_aportar','comentario_invitado'] if c in df_clean.columns]
    df_clean = df_clean[clean_cols]
    # CSV protected (PII encriptada)
    df_protected = df.copy()
    for col in COLS_ENCRYPT:
        if col in df_protected.columns:
            print(f"   Encriptando: {col}...")
            df_protected[f'{col}_enc'] = df_protected[col].apply(encrypt_value)
            df_protected.drop(columns=[col], inplace=True)
    # Eliminar columna NOTA (contiene telefonos reales)
    nota_cols = [c for c in df_protected.columns if 'NOTA' in c or 'nota_sinpe' in c]
    df_protected.drop(columns=nota_cols, errors='ignore', inplace=True)
    df_clean.drop(columns=nota_cols, errors='ignore', inplace=True)
    return df_clean, df_protected

def main():
    print("=" * 55)
    print("  Proteccion de datos — Hombres de Conquista")
    print("=" * 55)
    xl = pd.read_excel('data/inscripReu.xlsx', sheet_name=None)
    all_clean, all_protected = [], []
    for sheet_name, df in xl.items():
        print(f"\nProcesando hoja: {sheet_name} ({len(df)} registros)")
        c, p = process_sheet(df.copy(), sheet_name)
        all_clean.append(c)
        all_protected.append(p)
        print(f"   OK — {len(c)} filas procesadas")
    pd.concat(all_clean, ignore_index=True).to_csv('data/asistencias_clean.csv', index=False)
    pd.concat(all_protected, ignore_index=True).to_csv('data/asistencias_protected.csv', index=False)
    print("\n" + "=" * 55)
    print("  asistencias_clean.csv     -> listo")
    print("  asistencias_protected.csv -> listo (PII encriptada)")
    print("=" * 55)

if __name__ == '__main__':
    main()
