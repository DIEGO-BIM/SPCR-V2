"""Estadio / recinto deportivo — geometría compuesta y apantallamiento.

Modelo: cancha a cota baja, graderías a cota intermedia y torres de iluminación
muy por encima (captadores aislados o naturales). Esfera rodante IEC 62305-3 Anexo A.

La cancha no es una estructura; se informa la cobertura de la esfera. Las graderías
sí lo son: si las torres no las cubren, se añade malla y puntas en coronación.
"""

from __future__ import annotations

import math
from typing import Any

from .constants import NIVELES_LPS, TIPOS_CUBIERTA
from .layout import puntos_perimetro_rect, xy_json


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _i(x, default=0) -> int:
    try:
        if x is None or x == "":
            return default
        return int(float(x))
    except (TypeError, ValueError):
        return default


def _bool(x) -> bool:
    if isinstance(x, bool):
        return x
    if x is None:
        return False
    return str(x).strip().lower() in ("1", "true", "on", "yes", "si", "sí")


def es_estadio(datos: dict | None) -> bool:
    if not datos:
        return False
    modo = str(datos.get("modo_geometria") or "").strip().lower()
    cub = str(datos.get("tipo_cubierta") or "").strip().lower()
    tipo = str(datos.get("tipo_construccion") or "").strip().lower()
    return modo == "estadio" or cub == "estadio" or tipo == "estadio"


def radio_proteccion_plano(h_punta: float, z_plano: float, R: float, fuste: bool) -> float:
    """Radio horizontal de un mástil sobre un plano a cota z (IEC 62305-3 Anexo A).

    Punta aislada: r = √[h·(2R − h)] si 0 < h < 2R, con h = h_punta − z_plano.
    Fuste metálico (torre natural): la esfera de radio R no puede acercarse al
    fuste; sobre un plano que el fuste atraviesa, r ≈ R.
    """
    R = max(R, 0.5)
    h = h_punta - z_plano
    if h <= 1e-6:
        return 0.0
    if fuste and z_plano <= h_punta + 1e-6:
        r_punta = 0.0
        if h < 2.0 * R:
            r_punta = math.sqrt(max(h * (2.0 * R - h), 0.0))
        return max(R, r_punta)
    if h >= 2.0 * R:
        return 0.0
    return math.sqrt(max(h * (2.0 * R - h), 0.0))


def _parse_torres_manual(raw) -> list[tuple[float, float, float | None]]:
    out: list[tuple[float, float, float | None]] = []
    if raw is None:
        return out
    if isinstance(raw, list):
        for p in raw:
            if isinstance(p, dict):
                x, y = _f(p.get("x")), _f(p.get("y"))
                h = p.get("h") or p.get("H") or p.get("z")
                out.append((x, y, _f(h) if h not in (None, "") else None))
            elif isinstance(p, (list, tuple)) and len(p) >= 2:
                h = p[2] if len(p) >= 3 else None
                out.append((_f(p[0]), _f(p[1]), _f(h) if h is not None else None))
        return out
    for line in str(raw).replace(";", "\n").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [t for t in line.replace("\t", ",").replace(" ", ",").split(",") if t]
        if len(parts) < 2:
            continue
        x, y = _f(parts[0]), _f(parts[1])
        h = _f(parts[2]) if len(parts) >= 3 else None
        out.append((x, y, h if h and h > 0 else None))
    return out


def _lados_graderia(forma: str) -> set[str]:
    """Lados con gradería: S, N (laterales / largo) y W, E (testeros / ancho)."""
    forma = (forma or "4_lados").strip().lower()
    if forma in ("ninguna", "no", "cancha"):
        return set()
    if forma in ("2_laterales", "laterales"):
        return {"S", "N"}
    if forma in ("2_testeros", "testeros"):
        return {"W", "E"}
    if forma in ("U", "u", "tres_lados"):
        return {"S", "N", "W"}
    return {"S", "N", "E", "W"}


def _colocar_n_perimetro(x0, y0, x1, y1, n: int) -> list[tuple[float, float]]:
    L = max(x1 - x0, 0.5)
    W = max(y1 - y0, 0.5)
    n = max(int(n), 1)
    pts = puntos_perimetro_rect(L, W, max(2.0 * (L + W) / n, 0.5))
    # puntos_perimetro_rect includes corners and may exceed n; subsample keeping corners
    if len(pts) == n:
        return [(x0 + x, y0 + y) for x, y in pts]
    if n <= 4:
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return corners[:n]
    # take n points equally along perimeter
    per = 2.0 * (L + W)
    out = []
    for i in range(n):
        s = (i * per / n) % per
        if s <= L:
            out.append((x0 + s, y0))
        elif s <= L + W:
            out.append((x1, y0 + (s - L)))
        elif s <= 2 * L + W:
            out.append((x1 - (s - L - W), y1))
        else:
            out.append((x0, y1 - (s - 2 * L - W)))
    return out


def _posiciones_torres(datos: dict, field: dict, rec: dict) -> list[dict[str, Any]]:
    n = max(_i(datos.get("n_torres"), 4), 1)
    H0 = max(_f(datos.get("H_torre"), 45.0), 5.0)
    hp = max(_f(datos.get("h_punta"), 1.5), 0.0)
    modo = (datos.get("colocacion_torres") or "exteriores").strip().lower()
    retiro = max(_f(datos.get("retiro_torres_m"), 8.0), 0.0)
    fuste = _bool(datos.get("torre_natural") if datos.get("torre_natural") is not None else True)
    manual = _parse_torres_manual(datos.get("torres_manual") or datos.get("torres"))

    fx0, fy0, fx1, fy1 = field["x0"], field["y0"], field["x1"], field["y1"]
    rx0, ry0, rx1, ry1 = rec["x0"], rec["y0"], rec["x1"], rec["y1"]

    xy: list[tuple[float, float]] = []
    if modo == "manual" or (manual and modo in ("manual", "coordenadas")):
        xy = [(p[0], p[1]) for p in manual]
        n = max(len(xy), 1)
    elif modo in ("esquinas_cancha", "cancha_esquinas"):
        xy = [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)]
        if n > 4:
            xy = _colocar_n_perimetro(fx0, fy0, fx1, fy1, n)
        else:
            xy = xy[:n]
    elif modo in ("esquinas_recinto", "recinto_esquinas"):
        xy = [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)]
        if n > 4:
            xy = _colocar_n_perimetro(rx0, ry0, rx1, ry1, n)
        else:
            xy = xy[:n]
    elif modo in ("centros_cancha", "centros_lados_cancha"):
        mx, my = (fx0 + fx1) / 2.0, (fy0 + fy1) / 2.0
        xy = [(mx, fy0), (fx1, my), (mx, fy1), (fx0, my)]
        if n > 4:
            xy = _colocar_n_perimetro(fx0, fy0, fx1, fy1, n)
        elif n < 4:
            xy = xy[:n]
    elif modo in ("centros_recinto", "centros_lados", "centros_lados_recinto"):
        mx, my = (rx0 + rx1) / 2.0, (ry0 + ry1) / 2.0
        xy = [(mx, ry0), (rx1, my), (mx, ry1), (rx0, my)]
        if n > 4:
            xy = _colocar_n_perimetro(rx0, ry0, rx1, ry1, n)
        elif n < 4:
            xy = xy[:n]
    elif modo in ("perimetro_cancha",):
        xy = _colocar_n_perimetro(fx0, fy0, fx1, fy1, n)
    elif modo in ("perimetro_recinto", "perimetro"):
        xy = _colocar_n_perimetro(rx0, ry0, rx1, ry1, n)
    else:  # exteriores: rectángulo fuera de las graderías
        xy = _colocar_n_perimetro(rx0 - retiro, ry0 - retiro, rx1 + retiro, ry1 + retiro, n)

    hs_manual = {(round(p[0], 3), round(p[1], 3)): p[2] for p in manual if p[2]}
    torres = []
    for i, (x, y) in enumerate(xy, 1):
        h = hs_manual.get((round(x, 3), round(y, 3))) or H0
        h = max(h, 5.0)
        torres.append({
            "tag": f"T{i}",
            "x": x,
            "y": y,
            "h": h,
            "h_punta": hp,
            "z_punta": h + hp,
            "fuste": fuste,
        })
    return torres


def _shift_all(field, rec, torres, dx, dy):
    field["x0"] += dx
    field["x1"] += dx
    field["y0"] += dy
    field["y1"] += dy
    rec["x0"] += dx
    rec["x1"] += dx
    rec["y0"] += dy
    rec["y1"] += dy
    for t in torres:
        t["x"] += dx
        t["y"] += dy


def geometria_estadio(datos: dict) -> dict[str, Any]:
    cancha_L = max(_f(datos.get("cancha_L"), 105.0), 10.0)
    cancha_W = max(_f(datos.get("cancha_W"), 68.0), 8.0)
    H_cancha = max(_f(datos.get("H_cancha"), 0.0), 0.0)
    offset = max(_f(datos.get("offset_cancha_m"), 8.0), 0.0)
    prof = max(_f(datos.get("profundidad_graderia_m"), 28.0), 0.0)
    H_frente = max(_f(datos.get("H_frente_graderia"), 3.0), 0.0)
    H_fondo = max(_f(datos.get("H_fondo_graderia"), 18.0), H_frente)
    forma = (datos.get("forma_graderia") or "4_lados").strip().lower()
    lados = _lados_graderia(forma)

    pad_s = (offset + prof) if "S" in lados else 0.0
    pad_n = (offset + prof) if "N" in lados else 0.0
    pad_w = (offset + prof) if "W" in lados else 0.0
    pad_e = (offset + prof) if "E" in lados else 0.0

    field = {
        "x0": pad_w,
        "y0": pad_s,
        "x1": pad_w + cancha_L,
        "y1": pad_s + cancha_W,
        "L": cancha_L,
        "W": cancha_W,
        "H": H_cancha,
    }
    rec = {
        "x0": 0.0,
        "y0": 0.0,
        "x1": pad_w + cancha_L + pad_e,
        "y1": pad_s + cancha_W + pad_n,
    }
    torres = _posiciones_torres(datos, field, rec)

    xs = [field["x0"], field["x1"], rec["x0"], rec["x1"]] + [t["x"] for t in torres]
    ys = [field["y0"], field["y1"], rec["y0"], rec["y1"]] + [t["y"] for t in torres]
    xmin, ymin = min(xs), min(ys)
    if xmin < 0 or ymin < 0:
        _shift_all(field, rec, torres, -min(xmin, 0.0), -min(ymin, 0.0))
        xs = [field["x0"], field["x1"], rec["x0"], rec["x1"]] + [t["x"] for t in torres]
        ys = [field["y0"], field["y1"], rec["y0"], rec["y1"]] + [t["y"] for t in torres]

    L = max(xs) - min(0.0, min(xs))
    W = max(ys) - min(0.0, min(ys))
    L = max(L, rec["x1"] - rec["x0"], 1.0)
    W = max(W, rec["y1"] - rec["y0"], 1.0)
    # origin at 0,0 of bounding box
    xmin, ymin = min(0.0, min(xs)), min(0.0, min(ys))
    if xmin != 0.0 or ymin != 0.0:
        _shift_all(field, rec, torres, -xmin, -ymin)
        L = max(t["x"] for t in torres + [{"x": rec["x1"]}]) - min(t["x"] for t in torres + [{"x": rec["x0"]}])
        W = max(t["y"] for t in torres + [{"y": rec["y1"]}]) - min(t["y"] for t in torres + [{"y": rec["y0"]}])
        # after shift, min should be 0
        xs2 = [field["x0"], field["x1"], rec["x0"], rec["x1"]] + [t["x"] for t in torres]
        ys2 = [field["y0"], field["y1"], rec["y0"], rec["y1"]] + [t["y"] for t in torres]
        L = max(xs2)
        W = max(ys2)

    H_torre_max = max((t["z_punta"] for t in torres), default=45.0)
    H_grad = H_fondo
    area_cancha = cancha_L * cancha_W
    area_graderias = 0.0
    if "S" in lados:
        area_graderias += cancha_L * prof
    if "N" in lados:
        area_graderias += cancha_L * prof
    if "W" in lados:
        area_graderias += cancha_W * prof
    if "E" in lados:
        area_graderias += cancha_W * prof
    # corners of a full ring
    n_esq = len({"S", "W"} & lados) + len({"S", "E"} & lados) + len({"N", "W"} & lados) + len({"N", "E"} & lados)
    if forma in ("4_lados",):
        area_graderias = (rec["x1"] - rec["x0"]) * (rec["y1"] - rec["y0"]) - (cancha_L + 2 * offset) * (cancha_W + 2 * offset)
        area_graderias = max(area_graderias, 0.0)

    perfil = _perfil_transversal(field, rec, H_cancha, H_frente, H_fondo, offset, prof, lados, W)

    info = TIPOS_CUBIERTA.get("estadio") or {
        "nombre": "Estadio / recinto con torres",
        "nota": "Cancha, graderías y torres de iluminación a distinta cota.",
    }
    natural = {
        "solicitada": False,
        "valida": False,
        "mat_id": datos.get("material_cubierta") or "concreto",
        "nota": "En estadio la captación principal son las torres; la cubierta de graderías no se usa como captador natural salvo malla añadida.",
    }

    st = {
        "cancha_L": cancha_L,
        "cancha_W": cancha_W,
        "H_cancha": H_cancha,
        "offset_m": offset,
        "profundidad_m": prof,
        "H_frente": H_frente,
        "H_fondo": H_fondo,
        "forma": forma,
        "lados": sorted(lados),
        "field": field,
        "recinto": rec,
        "torres": torres,
        "n_torres": len(torres),
        "H_torre_max": H_torre_max,
        "colocacion": (datos.get("colocacion_torres") or "exteriores"),
        "retiro_torres_m": max(_f(datos.get("retiro_torres_m"), 8.0), 0.0),
        "torre_natural": _bool(datos.get("torre_natural") if datos.get("torre_natural") is not None else True),
        "malla_graderias": _bool(datos.get("malla_graderias") if datos.get("malla_graderias") is not None else True),
        "area_cancha": area_cancha,
        "area_graderias": area_graderias,
    }

    desarrollo = (
        f"Estadio: cancha {cancha_L:.1f} × {cancha_W:.1f} m a cota {H_cancha:.2f} m. "
        f"Graderías ({info['nombre'] if False else forma}, lados {', '.join(sorted(lados)) or 'ninguno'}): "
        f"profundidad {prof:.1f} m, H frente {H_frente:.2f} m → H coronación {H_fondo:.2f} m, "
        f"separación a cancha {offset:.1f} m. "
        f"{len(torres)} torres de iluminación, H máx de punta {H_torre_max:.2f} m "
        f"({'fuste metálico = captador natural' if st['torre_natural'] else 'solo punta captor'}). "
        f"Envolvente de cálculo L × W = {L:.1f} × {W:.1f} m. "
        f"Ad usa H = {H_torre_max:.2f} m (punto más alto: torres)."
    )

    return {
        "tipo": "estadio",
        "tipo_nombre": info.get("nombre") or "Estadio / recinto con torres",
        "tipo_nota": info.get("nota") or "",
        "L": L,
        "W": W,
        "H": H_torre_max,
        "H_alero": H_grad,
        "H_cumbrera": H_torre_max,
        "H_max": H_torre_max,
        "H_estructura": H_grad,
        "beta_rad": math.atan((H_fondo - H_frente) / max(prof, 0.05)) if prof > 0 else 0.0,
        "beta_deg": math.degrees(math.atan((H_fondo - H_frente) / max(prof, 0.05))) if prof > 0 else 0.0,
        "beta_pct": 100.0 * (H_fondo - H_frente) / max(prof, 0.05) if prof > 0 else 0.0,
        "pendiente_eje": "L",
        "voladizo_m": 0.0,
        "n_faldones": max(len(lados), 1),
        "n_dientes": 1,
        "ell_faldon": [math.hypot(prof, H_fondo - H_frente)] * max(len(lados), 1),
        "d_plan": [prof] * max(len(lados), 1),
        "L_cumbrera": 0.0,
        "aleros_m": 2.0 * (L + W),
        "hastiales_m": 0.0,
        "limatesas_m": 0.0,
        "limatesas": [],
        "area_planta": L * W,
        "area_desarrollada": area_graderias / max(math.cos(math.atan((H_fondo - H_frente) / max(prof, 0.05))), 0.2) if area_graderias else area_cancha,
        "flecha_m": 0.0,
        "radio_arco_m": 0.0,
        "arco_m": 0.0,
        "asimetrico": False,
        "perfil": perfil,
        "natural": natural,
        "n_salientes": len(torres),
        "h_saliente_m": H_torre_max - H_grad,
        "a": L,
        "b": W,
        "desarrollo": desarrollo,
        "estadio": st,
        "torres": torres,
    }


def _perfil_transversal(field, rec, H_cancha, H_frente, H_fondo, offset, prof, lados, W_total) -> list[tuple[float, float]]:
    """Corte N-S (eje y): gradería S, pista, cancha, pista, gradería N."""
    pts: list[tuple[float, float]] = []
    y0 = 0.0
    y_max = max(W_total, rec["y1"], field["y1"])
    if "S" in lados and prof > 0:
        pts.append((rec["y0"], H_fondo))
        pts.append((field["y0"] - offset, H_frente))
        pts.append((field["y0"], H_cancha))
    else:
        pts.append((0.0, H_cancha))
        pts.append((field["y0"], H_cancha))
    pts.append((field["y1"], H_cancha))
    if "N" in lados and prof > 0:
        pts.append((field["y1"] + offset, H_frente))
        pts.append((rec["y1"], H_fondo))
    else:
        pts.append((y_max, H_cancha))
    # unique increasing s
    out = []
    for s, z in pts:
        s = max(s, 0.0)
        if out and abs(s - out[-1][0]) < 1e-6:
            out[-1] = (s, z)
        elif not out or s >= out[-1][0] - 1e-9:
            out.append((s, z))
    if out and out[-1][0] < y_max - 1e-6:
        out.append((y_max, out[-1][1]))
    return out


def _en_rect(x, y, r) -> bool:
    return r["x0"] - 1e-9 <= x <= r["x1"] + 1e-9 and r["y0"] - 1e-9 <= y <= r["y1"] + 1e-9


def _banda(x, y, field, rec, offset, prof, lado: str) -> float | None:
    """Profundidad 0..1 dentro de la gradería del lado, o None."""
    if prof <= 1e-9:
        return None
    fx0, fy0, fx1, fy1 = field["x0"], field["y0"], field["x1"], field["y1"]
    if lado == "S":
        y_in, y_out = fy0 - offset, rec["y0"]
        if y_out > y_in:
            return None
        if not (y_out - 1e-9 <= y <= y_in + 1e-9):
            return None
        if x < rec["x0"] - 1e-9 or x > rec["x1"] + 1e-9:
            return None
        return (y_in - y) / prof
    if lado == "N":
        y_in, y_out = fy1 + offset, rec["y1"]
        if y_out < y_in:
            return None
        if not (y_in - 1e-9 <= y <= y_out + 1e-9):
            return None
        if x < rec["x0"] - 1e-9 or x > rec["x1"] + 1e-9:
            return None
        return (y - y_in) / prof
    if lado == "W":
        x_in, x_out = fx0 - offset, rec["x0"]
        if x_out > x_in:
            return None
        if not (x_out - 1e-9 <= x <= x_in + 1e-9):
            return None
        if y < rec["y0"] - 1e-9 or y > rec["y1"] + 1e-9:
            return None
        return (x_in - x) / prof
    if lado == "E":
        x_in, x_out = fx1 + offset, rec["x1"]
        if x_out < x_in:
            return None
        if not (x_in - 1e-9 <= x <= x_out + 1e-9):
            return None
        if y < rec["y0"] - 1e-9 or y > rec["y1"] + 1e-9:
            return None
        return (x - x_in) / prof
    return None


def z_superficie(geo: dict, x: float, y: float) -> float:
    st = geo.get("estadio") or {}
    field = st.get("field") or {}
    rec = st.get("recinto") or {}
    if not field or not rec:
        return _f(geo.get("H_alero") or geo.get("H"))
    H_cancha = _f(st.get("H_cancha"))
    H_frente = _f(st.get("H_frente"), 3.0)
    H_fondo = _f(st.get("H_fondo"), 18.0)
    offset = _f(st.get("offset_m"), 8.0)
    prof = _f(st.get("profundidad_m"), 28.0)
    lados = set(st.get("lados") or [])
    if _en_rect(x, y, field):
        return H_cancha
    t_best = None
    for lado in lados:
        t = _banda(x, y, field, rec, offset, prof, lado)
        if t is None:
            continue
        t = min(max(t, 0.0), 1.0)
        if t_best is None or t > t_best:
            t_best = t
    if t_best is not None:
        return H_frente + t_best * (H_fondo - H_frente)
    # pista / offset around field
    inner = {
        "x0": field["x0"] - (offset if "W" in lados else 0.0),
        "y0": field["y0"] - (offset if "S" in lados else 0.0),
        "x1": field["x1"] + (offset if "E" in lados else 0.0),
        "y1": field["y1"] + (offset if "N" in lados else 0.0),
    }
    if _en_rect(x, y, inner):
        return H_cancha
    if _en_rect(x, y, rec):
        return H_cancha
    return 0.0


def _protegido_por_torres(x: float, y: float, z: float, torres: list[dict], R: float) -> tuple[bool, str | None, float]:
    mejor = 1e18
    tag = None
    ok = False
    for t in torres:
        r = radio_proteccion_plano(t["z_punta"], z, R, bool(t.get("fuste")))
        d = math.hypot(x - t["x"], y - t["y"])
        if d < mejor:
            mejor = d
            tag = t.get("tag")
        if r > 0 and d <= r + 1e-6:
            ok = True
    return ok, tag, mejor


def _malla_rect(x0, y0, x1, y1, w: float, k_edge="alero", k_in="malla") -> list[dict[str, Any]]:
    Lx, Ly = x1 - x0, y1 - y0
    if Lx < 0.3 or Ly < 0.3:
        return []
    w = max(w, 0.5)
    nx = max(2, math.ceil(Lx / w) + 1)
    ny = max(2, math.ceil(Ly / w) + 1)
    segs = []
    for i in range(nx):
        x = x0 + i * Lx / (nx - 1)
        k = k_edge if i in (0, nx - 1) else k_in
        segs.append({"x1": x, "y1": y0, "x2": x, "y2": y1, "k": k})
    for j in range(ny):
        y = y0 + j * Ly / (ny - 1)
        k = k_edge if j in (0, ny - 1) else k_in
        segs.append({"x1": x0, "y1": y, "x2": x1, "y2": y, "k": k})
    return segs


def _sample_grid(x0, y0, x1, y1, n: int) -> list[tuple[float, float]]:
    n = max(int(n), 2)
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    ys = [y0 + (y1 - y0) * j / (n - 1) for j in range(n)]
    return [(x, y) for y in ys for x in xs]


def analizar_cobertura(geom: dict, lpl: str) -> dict[str, Any]:
    info = NIVELES_LPS[lpl]
    R = info["radio_esfera_m"]
    st = geom["estadio"]
    field, rec, torres = st["field"], st["recinto"], geom["torres"]
    H_frente, H_fondo = st["H_frente"], st["H_fondo"]
    H_cancha = st["H_cancha"]

    def stats(pts, z_fn):
        n_ok = 0
        exp = []
        for x, y in pts:
            z = z_fn(x, y)
            ok, tag, d = _protegido_por_torres(x, y, z, torres, R)
            if ok:
                n_ok += 1
            elif len(exp) < 12:
                exp.append({"x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "d_torre_m": round(d, 2), "torre": tag})
        n = len(pts) or 1
        return {"n": n, "protegidos": n_ok, "pct": 100.0 * n_ok / n, "expuestos": exp}

    cancha = stats(_sample_grid(field["x0"], field["y0"], field["x1"], field["y1"], 11), lambda x, y: H_cancha)
    # graderías: sample inside recinto but outside inner track
    gpts = []
    for x, y in _sample_grid(rec["x0"], rec["y0"], rec["x1"], rec["y1"], 13):
        z = z_superficie(geom, x, y)
        if z >= H_frente - 1e-3 and not _en_rect(x, y, field):
            gpts.append((x, y))
    graderias = stats(gpts, lambda x, y: z_superficie(geom, x, y)) if gpts else {
        "n": 0, "protegidos": 0, "pct": 100.0, "expuestos": [],
    }

    # sag between neighbouring towers
    pares = []
    for i, a in enumerate(torres):
        for b in torres[i + 1:]:
            d = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            pares.append((d, a, b))
    pares.sort(key=lambda t: t[0])
    criticos = []
    for d, a, b in pares[:6]:
        h = min(a["z_punta"], b["z_punta"])
        if d >= 2.0 * R:
            z_inf = None
            nota = f"{a['tag']}–{b['tag']}: d = {d:.1f} m > 2R = {2*R:.0f} m → la esfera cae entre las torres."
        else:
            p = R - math.sqrt(max(R * R - (d * 0.5) ** 2, 0.0))
            z_inf = h - p
            nota = (
                f"{a['tag']}–{b['tag']}: d = {d:.1f} m, flecha p = {p:.2f} m, "
                f"cota inferior de la esfera = {z_inf:.2f} m "
                f"(cancha {H_cancha:.1f} m, coronación {H_fondo:.1f} m)."
            )
        criticos.append({"a": a["tag"], "b": b["tag"], "d": d, "z_inf": z_inf, "nota": nota})

    cancha_ok = cancha["pct"] >= 99.5
    grad_ok = graderias["pct"] >= 99.5 or graderias["n"] == 0
    return {
        "R": R,
        "lpl": lpl,
        "cancha": cancha,
        "graderias": graderias,
        "cancha_cubierta": cancha_ok,
        "graderias_cubiertas": grad_ok,
        "pares": criticos,
        "veredicto": (
            "Las torres cubren cancha y graderías según esfera rodante."
            if cancha_ok and grad_ok else
            "Las torres no cubren todo el recinto: se exige captación complementaria en graderías "
            "(malla + puntas en coronación e intradós). La cancha abierta no es una estructura; "
            "durante tormenta se evacúa (IEC 62305 protege estructuras y personas en ellas)."
        ),
    }


def captacion_estadio(geom: dict, lpl: str, metodo_id: str, datos: dict) -> dict[str, Any]:
    info = NIVELES_LPS[lpl]
    w = info["malla_m"]
    R = info["radio_esfera_m"]
    st = geom["estadio"]
    field, rec, torres = st["field"], st["recinto"], geom["torres"]
    metodo_id = metodo_id or "mixto"
    quiere_malla = st.get("malla_graderias", True) or metodo_id in ("malla", "mixto")
    cob = analizar_cobertura(geom, lpl)
    if not cob["graderias_cubiertas"]:
        quiere_malla = True
    if metodo_id == "puntas" and cob["graderias_cubiertas"]:
        quiere_malla = False

    segs: list[dict[str, Any]] = []
    desglose = {
        "cumbrera_m": 0.0,
        "aleros_m": 0.0,
        "hastiales_m": 0.0,
        "limatesas_m": 0.0,
        "malla_interior_m": 0.0,
        "hilos_m": 0.0,
        "coronacion_m": 0.0,
    }

    # Field outline (reference, not LPS)
    segs.append({"x1": field["x0"], "y1": field["y0"], "x2": field["x1"], "y2": field["y0"], "k": "alero"})
    segs.append({"x1": field["x1"], "y1": field["y0"], "x2": field["x1"], "y2": field["y1"], "k": "alero"})
    segs.append({"x1": field["x1"], "y1": field["y1"], "x2": field["x0"], "y2": field["y1"], "k": "alero"})
    segs.append({"x1": field["x0"], "y1": field["y1"], "x2": field["x0"], "y2": field["y0"], "k": "alero"})
    # Recinto
    segs.append({"x1": rec["x0"], "y1": rec["y0"], "x2": rec["x1"], "y2": rec["y0"], "k": "hastial"})
    segs.append({"x1": rec["x1"], "y1": rec["y0"], "x2": rec["x1"], "y2": rec["y1"], "k": "hastial"})
    segs.append({"x1": rec["x1"], "y1": rec["y1"], "x2": rec["x0"], "y2": rec["y1"], "k": "hastial"})
    segs.append({"x1": rec["x0"], "y1": rec["y1"], "x2": rec["x0"], "y2": rec["y0"], "k": "hastial"})

    puntas = [(t["x"], t["y"]) for t in torres]
    hilos_m = 0.0
    if metodo_id == "hilos" and len(torres) >= 2:
        # catenaries around the tower polygon (adjacent along perimeter order)
        orden = sorted(torres, key=lambda t: math.atan2(t["y"] - (rec["y0"] + rec["y1"]) / 2, t["x"] - (rec["x0"] + rec["x1"]) / 2))
        for i, a in enumerate(orden):
            b = orden[(i + 1) % len(orden)]
            segs.append({"x1": a["x"], "y1": a["y"], "x2": b["x"], "y2": b["y"], "k": "hilo"})
            hilos_m += math.hypot(a["x"] - b["x"], a["y"] - b["y"])
        desglose["hilos_m"] = hilos_m

    malla_m = 0.0
    coronacion = 0.0
    if quiere_malla and st["lados"]:
        # mesh on each stand band (plan projection of coronación / seating)
        offset, prof = st["offset_m"], st["profundidad_m"]
        fx0, fy0, fx1, fy1 = field["x0"], field["y0"], field["x1"], field["y1"]
        bandas = []
        if "S" in st["lados"]:
            bandas.append((rec["x0"], rec["y0"], rec["x1"], fy0 - offset))
        if "N" in st["lados"]:
            bandas.append((rec["x0"], fy1 + offset, rec["x1"], rec["y1"]))
        if "W" in st["lados"]:
            bandas.append((rec["x0"], fy0, fx0 - offset, fy1))
        if "E" in st["lados"]:
            bandas.append((fx1 + offset, fy0, rec["x1"], fy1))
        for b in bandas:
            ms = _malla_rect(*b, w, k_edge="cumbrera", k_in="malla")
            segs.extend(ms)
            for s in ms:
                leng = math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"])
                if s["k"] == "cumbrera":
                    coronacion += leng
                else:
                    malla_m += leng
        # puntas on outer and inner edges of stands
        s_p = w
        for x, y in puntos_perimetro_rect(rec["x1"] - rec["x0"], rec["y1"] - rec["y0"], s_p):
            puntas.append((rec["x0"] + x, rec["y0"] + y))
        inner = {
            "x0": fx0 - (offset if "W" in st["lados"] else 0.0),
            "y0": fy0 - (offset if "S" in st["lados"] else 0.0),
            "x1": fx1 + (offset if "E" in st["lados"] else 0.0),
            "y1": fy1 + (offset if "N" in st["lados"] else 0.0),
        }
        Li, Wi = max(inner["x1"] - inner["x0"], 0.5), max(inner["y1"] - inner["y0"], 0.5)
        for x, y in puntos_perimetro_rect(Li, Wi, s_p):
            puntas.append((inner["x0"] + x, inner["y0"] + y))

    desglose["malla_interior_m"] = malla_m
    desglose["coronacion_m"] = coronacion
    desglose["aleros_m"] = coronacion
    desglose["cumbrera_m"] = coronacion
    desglose["total_eje_m"] = malla_m + coronacion + hilos_m

    # unique puntas
    uniq = []
    for p in puntas:
        if any(abs(p[0] - a) < 0.15 and abs(p[1] - b) < 0.15 for a, b in uniq):
            continue
        uniq.append(p)

    s_baj = info["espaciamiento_bajantes_m"]
    baj = [(t["x"], t["y"]) for t in torres]
    if quiere_malla:
        for x, y in puntos_perimetro_rect(rec["x1"] - rec["x0"], rec["y1"] - rec["y0"], s_baj):
            baj.append((rec["x0"] + x, rec["y0"] + y))
    baj_u = []
    for p in baj:
        if any(abs(p[0] - a) < 0.2 and abs(p[1] - b) < 0.2 for a, b in baj_u):
            continue
        baj_u.append(p)

    LC = desglose["total_eje_m"]
    nx = max(2, math.ceil((rec["x1"] - rec["x0"]) / w) + 1)
    ny = max(2, math.ceil((rec["y1"] - rec["y0"]) / w) + 1)
    Dx = (rec["x1"] - rec["x0"]) / (nx - 1)
    Dy = (rec["y1"] - rec["y0"]) / (ny - 1)

    LC_baj = 0.0
    rec_pts = {(round(p[0], 2), round(p[1], 2)) for p in puntos_perimetro_rect(rec["x1"] - rec["x0"], rec["y1"] - rec["y0"], 0.5)}
    torre_xy = {(round(t["x"], 2), round(t["y"], 2)): t for t in torres}
    for x, y in baj_u:
        key = (round(x, 2), round(y, 2))
        t = None
        for tt in torres:
            if abs(tt["x"] - x) < 0.4 and abs(tt["y"] - y) < 0.4:
                t = tt
                break
        LC_baj += t["h"] if t else st["H_fondo"]

    chequeo = {
        "cubre_alero": cob["graderias_cubiertas"],
        "aplica_angulo": False,
        "nota": cob["veredicto"],
        "cobertura": cob,
    }

    return {
        "tipo": "estadio",
        "metodo": metodo_id,
        "n_x": nx,
        "n_y": ny,
        "Dx": Dx,
        "Dy": Dy,
        "w": w,
        "w_malla": w,
        "R": R,
        "LC": LC,
        "LC_bajantes": LC_baj,
        "planta_lineas": segs,
        "desglose": desglose,
        "chequeo": chequeo,
        "natural_ok": False,
        "n_puntas_est": len(uniq),
        "puntas_xy": xy_json(uniq),
        "bajantes_xy": xy_json(baj_u),
        "torres": torres,
        "cobertura": cob,
        "malla_graderias": quiere_malla,
        "desarrollo": (
            f"Captación de estadio, clase {lpl}, R = {R:.0f} m. "
            f"{len(torres)} torres como captores {'naturales (fuste)' if st['torre_natural'] else 'de punta'}. "
            f"Cancha cubierta al {cob['cancha']['pct']:.0f} %. "
            f"Graderías cubiertas al {cob['graderias']['pct']:.0f} %. "
            + ("Malla y puntas en coronación de graderías." if quiere_malla else "Sin malla complementaria: las torres cubren las graderías.")
        ),
    }
