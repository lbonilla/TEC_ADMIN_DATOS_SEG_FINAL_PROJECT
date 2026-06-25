import os
from flask import Flask, render_template, redirect, url_for, request, session, flash
from functools import wraps
import psycopg2, psycopg2.extras

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "iglesia_secret_2026")
DB_URL = os.environ.get("DATABASE_URL", "postgresql://iglesia_user:iglesia_pass_2026@postgres:5432/iglesia_db")

def get_db():
    return psycopg2.connect(DB_URL)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]
        try:
            conn = get_db()
            cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            cur.execute("SELECT * FROM usuarios_app WHERE username=%s AND password_hash=crypt(%s, password_hash)", (u, p))
            user = cur.fetchone()
            conn.close()
            if user:
                session["user"] = u
                return redirect(url_for("dashboard"))
            flash("Invalid credentials")
        except Exception as e:
            flash(f"DB error: {e}")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    try:
        conn = get_db()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cur.execute("SELECT anio,mes,reunion,total_asistentes FROM agg_asistencia_mensual WHERE anio IS NOT NULL ORDER BY anio,mes")
        asistencia = cur.fetchall()
        cur.execute("SELECT reunion,total_nuevos,total_recurrentes,total FROM agg_nuevos_vs_recurrentes ORDER BY reunion")
        nuevos = cur.fetchall()
        cur.execute("SELECT canal_invitacion,total,pct_del_total FROM agg_canal_invitacion ORDER BY total DESC LIMIT 10")
        canales = cur.fetchall()
        cur.execute("SELECT trimestre,total_miembros_activos,miembros_retenidos,tasa_retencion FROM agg_retencion WHERE trimestre IS NOT NULL ORDER BY trimestre")
        retencion = cur.fetchall()
        conn.close()
        return render_template("dashboard.html", asistencia=asistencia, nuevos=nuevos, canales=canales, retencion=retencion)
    except Exception as e:
        return f"<h2>Error: {e}</h2>"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
