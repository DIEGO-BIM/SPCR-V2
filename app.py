"""Servidor local — riesgo eléctrico y apantallamiento IEC 62305."""

from __future__ import annotations

import base64
import json
import math
import os
import re
import sys
import traceback
from datetime import datetime
from io import BytesIO
from pathlib import Path

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix

from db import (
    authenticate_user,
    count_users,
    create_user,
    get_user_by_id,
    init_db,
    is_production,
)

from engine.constants import (
    CD_EMPLAZAMIENTO,
    CE_AMBIENTE,
    CI_LINEA,
    CIUDADES_NG,
    COLOCACION_TORRES,
    CT_LINEA,
    FORMAS_GRADERIA,
    HZ_PELIGRO,
    MATERIALES,
    MATERIALES_CUBIERTA,
    METODOS_CAPTACION,
    NIVELES_LPS,
    PTA_MEDIDAS,
    RA_PISO,
    RF_INCENDIO,
    RP_INCENDIO,
    TIERRA_TIPO,
    TIPOS_CONSTRUCCION,
    TIPOS_CUBIERTA,
)
from engine.branding import cargar_perfil, guardar_perfil
from engine.design import analizar
from engine.dxf import generar_dxf, generar_dxf_3d
from engine.esfera3d import modelo_esferas_3d
from engine.ifc import generar_ifc
from engine.report import generar_memoria
from engine.spd_apu import generar_excel_apu

if getattr(sys, "frozen", False):
    ROOT = Path(sys._MEIPASS)
    CWD = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent
    CWD = ROOT

REPORTS = CWD / "reports"
REPORTS.mkdir(exist_ok=True)

app = Flask(__name__, static_folder=str(ROOT / "static"), template_folder=str(ROOT / "templates"))
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

APP_URL = (
    os.environ.get("APP_URL")
    or os.environ.get("BETTER_AUTH_URL")
    or "https://spcr.bimgeniero.com"
).rstrip("/")

TRUSTED_ORIGINS = [
    o.rstrip("/")
    for o in [
        os.environ.get("APP_URL"),
        os.environ.get("BETTER_AUTH_URL"),
        "https://spcr.bimgeniero.com",
    ]
    if o
]

app.secret_key = (
    os.environ.get("SECRET_KEY")
    or os.environ.get("BETTER_AUTH_SECRET")
    or "dev-spcr-local-secret-change-in-production"
)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if is_production():
    app.config["SESSION_COOKIE_SECURE"] = True

_db_initialized_for: str | None = None


def _ensure_db_init() -> None:
    global _db_initialized_for
    key = os.environ.get("DATABASE_URL") or os.environ.get("SPCR_SQLITE_PATH") or "default"
    if _db_initialized_for != key:
        init_db()
        _db_initialized_for = key


def _allow_registration() -> bool:
    flag = (os.environ.get("ALLOW_REGISTRATION") or "true").strip().lower()
    if flag in ("1", "true", "yes", "on"):
        return True
    return count_users() == 0


def _safe_next(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("index")


def _origin_allowed(origin: str) -> bool:
    clean = origin.rstrip("/")
    host_origin = request.host_url.rstrip("/")
    if clean == host_origin or clean in TRUSTED_ORIGINS:
        return True
    if not is_production() and clean.startswith(("http://127.0.0.1", "http://localhost")):
        return True
    return False


_PUBLIC_PATHS = {"/login", "/register", "/logout", "/health", "/favicon.ico"}


@app.before_request
def _protect_routes():
    _ensure_db_init()

    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("Origin")
        if origin and not _origin_allowed(origin):
            return jsonify({"ok": False, "error": "Origen no permitido."}), 403

    path = request.path
    if (
        path in _PUBLIC_PATHS
        or path.startswith("/static/")
        or path.startswith("/api/auth/")
    ):
        uid = session.get("user_id")
        g.current_user = get_user_by_id(int(uid)) if uid else None
        return None

    uid = session.get("user_id")
    user = get_user_by_id(int(uid)) if uid else None
    if not user:
        session.pop("user_id", None)
        if path.startswith("/api/"):
            return jsonify({"ok": False, "error": "No autenticado."}), 401
        return redirect(url_for("login", next=path))

    g.current_user = user
    return None


def _json_safe(obj):
    if obj is None or isinstance(obj, (str, int, bool)):
        return obj
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)


def _slug(s: str) -> str:
    s = (s or "spcr").strip().lower()
    s = re.sub(r"[^a-z0-9áéíóúñü]+", "-", s, flags=re.IGNORECASE)
    s = re.sub(r"-+", "-", s).strip("-")
    return (s[:60] or "spcr")


def _payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("El cuerpo debe ser JSON.")
    perfil = cargar_perfil(CWD)
    for k in ("empresa_diseno", "ingeniero", "matricula_profesional", "logo_b64"):
        if not str(data.get(k) or "").strip() and perfil.get(k):
            data[k] = perfil[k]
    if not str(data.get("moneda") or "").strip() and perfil.get("moneda"):
        data["moneda"] = perfil["moneda"]
    return data


@app.get("/health")
def health():
    return jsonify({"ok": True, "status": "healthy", "app_url": APP_URL})


@app.route("/login", methods=["GET", "POST"])
def login():
    next_url = _safe_next(request.args.get("next") or request.form.get("next"))
    if getattr(g, "current_user", None):
        return redirect(next_url)
    error = None
    form_email = ""
    if request.method == "POST":
        form_email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        user = authenticate_user(form_email, password)
        if user:
            session["user_id"] = user["id"]
            return redirect(next_url)
        error = "Correo o contraseña incorrectos."
    return render_template(
        "login.html",
        mode="login",
        error=error,
        form_email=form_email,
        next_url=next_url,
        allow_registration=_allow_registration(),
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    next_url = _safe_next(request.args.get("next") or request.form.get("next"))
    if not _allow_registration():
        return redirect(url_for("login", next=next_url))
    if getattr(g, "current_user", None):
        return redirect(next_url)
    error = None
    form_name = ""
    form_email = ""
    if request.method == "POST":
        form_name = (request.form.get("name") or "").strip()
        form_email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        try:
            role = "admin" if count_users() == 0 else "user"
            user = create_user(form_email, form_name, password, role=role)
            session["user_id"] = user["id"]
            return redirect(next_url)
        except ValueError as e:
            error = str(e)
    return render_template(
        "login.html",
        mode="register",
        error=error,
        form_name=form_name,
        form_email=form_email,
        next_url=next_url,
        allow_registration=True,
    )


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/api/auth/session")
def api_auth_session():
    user = getattr(g, "current_user", None)
    return jsonify({"ok": True, "authenticated": bool(user), "user": user})


@app.get("/")
def index():
    return render_template(
        "index.html",
        current_user=getattr(g, "current_user", None),
        tipos=TIPOS_CONSTRUCCION,
        ciudades=CIUDADES_NG,
        emplazamientos=CD_EMPLAZAMIENTO,
        ambientes=CE_AMBIENTE,
        pisos=RA_PISO,
        incendios=RF_INCENDIO,
        rp=RP_INCENDIO,
        hz=HZ_PELIGRO,
        pta=PTA_MEDIDAS,
        metodos=METODOS_CAPTACION,
        materiales=MATERIALES,
        cubiertas=TIPOS_CUBIERTA,
        materiales_cubierta=MATERIALES_CUBIERTA,
        formas_graderia=FORMAS_GRADERIA,
        colocacion_torres=COLOCACION_TORRES,
        tierras=TIERRA_TIPO,
        lineas_ci=CI_LINEA,
        lineas_ct=CT_LINEA,
        niveles=NIVELES_LPS,
        hoy=datetime.now().strftime("%Y-%m-%d"),
    )


@app.get("/favicon.ico")
def favicon():
    for name, mime in (("icono.ico", "image/x-icon"), ("icono.png", "image/png")):
        p = CWD / name
        if not p.exists():
            p = ROOT / name
        if p.exists():
            return send_file(p, mimetype=mime)
    return ("", 204)


@app.post("/api/analizar")
def api_analizar():
    try:
        res = analizar(_payload())
        return jsonify({"ok": True, "resultado": _json_safe(res)})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"Error interno: {e}"}), 500


def _exportar_documento(
    etiqueta_doc: str,
    prefijo: str,
    extension: str,
    mimetype: str,
    generador_fn,
):
    try:
        data = _payload()
        for campo, et in (
            ("nombre_proyecto", "el nombre del proyecto"),
            ("nombre_cliente", "el cliente"),
            ("direccion", "la dirección"),
            ("ciudad", "la ciudad"),
        ):
            if not str(data.get(campo) or "").strip():
                return jsonify({"ok": False, "error": f"Indique {et} para {etiqueta_doc}."}), 400
        res = analizar(data)
        blob = generador_fn(res)
        nombre = f"{prefijo}_{_slug(data.get('nombre_proyecto'))}.{extension}"
        (REPORTS / nombre).write_bytes(blob)
        return send_file(
            BytesIO(blob),
            as_attachment=True,
            download_name=nombre,
            mimetype=mimetype,
        )
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"No se pudo generar {etiqueta_doc}: {e}"}), 500


@app.post("/api/reporte")
def api_reporte():
    return _exportar_documento(
        "la memoria",
        "Memoria_SPCR",
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        generar_memoria,
    )


@app.post("/api/dxf")
def api_dxf():
    return _exportar_documento("el plano", "Plano_SPCR", "dxf", "application/dxf", generar_dxf)


@app.post("/api/dxf3d")
def api_dxf3d():
    return _exportar_documento("el modelo 3D", "Modelo3D_SPCR", "dxf", "application/dxf", generar_dxf_3d)


@app.post("/api/ifc")
def api_ifc():
    return _exportar_documento("el modelo IFC", "Modelo_SPCR", "ifc", "application/x-step", generar_ifc)


@app.post("/api/excel")
def api_excel():
    return _exportar_documento(
        "el presupuesto Excel",
        "Presupuesto_SPCR",
        "xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        generar_excel_apu,
    )


@app.post("/api/modelo3d")
def api_modelo3d():
    try:
        res = analizar(_payload())
        m3 = modelo_esferas_3d(res)
        return jsonify({"ok": True, "modelo": _json_safe(m3)})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"No se pudo generar el modelo 3D web: {e}"}), 500


@app.get("/api/perfil")
def api_get_perfil():
    return jsonify({"ok": True, "perfil": cargar_perfil(CWD)})


@app.post("/api/perfil")
def api_post_perfil():
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("El cuerpo debe ser JSON.")
        perfil = guardar_perfil(CWD, data)
        return jsonify({"ok": True, "perfil": perfil})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"No se pudo guardar el perfil: {e}"}), 500


@app.post("/api/guardar")
def api_guardar():
    try:
        data = _payload()
        if not str(data.get("nombre_proyecto") or "").strip():
            return jsonify({"ok": False, "error": "Indique el nombre del proyecto."}), 400
        res = analizar(data)
        blob = generar_memoria(res)
        slug = _slug(data.get("nombre_proyecto"))
        docx_name = f"Memoria_SPCR_{slug}.docx"
        pack = {
            "formato": "appi-electrico-spcr",
            "version": 1,
            "nombre_proyecto": str(data.get("nombre_proyecto") or "").strip(),
            "guardado_en": datetime.now().isoformat(timespec="seconds"),
            "entrada": data,
            "resultado": _json_safe(res),
            "memoria_docx_nombre": docx_name,
            "memoria_docx_b64": base64.b64encode(blob).decode("ascii"),
        }
        raw = json.dumps(pack, ensure_ascii=False, indent=2).encode("utf-8")
        fname = f"{slug}.spcr"
        (REPORTS / fname).write_bytes(raw)
        (REPORTS / docx_name).write_bytes(blob)
        return send_file(BytesIO(raw), as_attachment=True, download_name=fname, mimetype="application/json")
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"No se pudo guardar: {e}"}), 500


@app.get("/api/proyectos")
def api_proyectos():
    items = []
    for p in sorted(REPORTS.glob("*.spcr"), key=lambda x: x.stat().st_mtime, reverse=True):
        nombre, guardado = p.stem, ""
        try:
            pack = json.loads(p.read_text(encoding="utf-8-sig"))
            nombre = pack.get("nombre_proyecto") or p.stem
            guardado = pack.get("guardado_en") or ""
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            pass
        items.append({"archivo": p.name, "nombre_proyecto": nombre, "guardado_en": guardado,
                      "mtime": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})
    return jsonify({"ok": True, "proyectos": items})


@app.get("/api/proyectos/<path:filename>")
def api_descargar(filename):
    safe = Path(filename).name
    if not safe.endswith(".spcr"):
        return jsonify({"ok": False, "error": "Archivo no permitido."}), 400
    path = REPORTS / safe
    if not path.exists():
        return jsonify({"ok": False, "error": "No encontrado."}), 404
    return send_file(path, as_attachment=True, download_name=safe, mimetype="application/json")


if __name__ == "__main__":
    from waitress import serve

    port = int(os.environ.get("PORT", 5001))
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    print()
    print("  Appi eléctrico v2  ·  IEC 62305 / NTC 4552 / RETIE")
    print(f"  Servidor WSGI (waitress):  http://{host}:{port}")
    print()
    serve(app, host=host, port=port, threads=8)
