"""Geometría de cubierta y captación sobre tejado — IEC 62305-3 / NTC 4552-3.

Terraza plana: malla en planta (comportamiento histórico).
Cubiertas inclinadas, diente de sierra y bóveda: conductores obligatorios
(cumbrera, aleros, hastiales/limatesas) y malla medida sobre la superficie
desarrollada, no sobre la planta.
"""

from __future__ import annotations

import math
from typing import Any

from .constants import MATERIALES_CUBIERTA, NIVELES_LPS, TIPOS_CUBIERTA
from .estadio import captacion_estadio, es_estadio, geometria_estadio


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


def _malla(a: float, b: float, w: float) -> tuple[int, int, float, float, float]:
    """Retícula sobre un rectángulo a × b con paso máximo w.

    n_a líneas de longitud b (paralelas al lado b), n_b líneas de longitud a.
    Coincide con el criterio histórico de terraza plana.
    """
    w = max(w, 0.5)
    n_a = max(2, math.ceil(a / w) + 1)
    n_b = max(2, math.ceil(b / w) + 1)
    da = a / (n_a - 1) if n_a > 1 else a
    db = b / (n_b - 1) if n_b > 1 else b
    lc = n_a * b + n_b * a
    return n_a, n_b, da, db, lc


def penetracion_esfera(R: float, d: float) -> float:
    """Profundidad p de la esfera entre dos conductores paralelos a distancia d."""
    if R <= 0:
        return 0.0
    if d >= 2.0 * R:
        return float(R)
    return R - math.sqrt(max(R * R - (d * 0.5) ** 2, 0.0))


def _seg(x1, y1, x2, y2, k: str) -> dict[str, Any]:
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "k": k}


def _resolver_pendiente(datos: dict, d_plan: float, H_alero: float) -> tuple[float, float, float]:
    """Devuelve (H_alero, H_cumbrera, β rad) a partir de cota, % o ángulo."""
    d_plan = max(d_plan, 0.05)
    modo = (datos.get("pendiente_modo") or "angulo").strip().lower()
    H_c_in = _f(datos.get("H_cumbrera"))
    if modo not in ("cota", "porcentaje", "angulo"):
        modo = "cota" if H_c_in > H_alero else "angulo"
    if modo == "cota":
        H_c = max(H_c_in, H_alero)
        dH = H_c - H_alero
        beta = math.atan(dH / d_plan)
        return H_alero, H_c, beta
    if modo == "porcentaje":
        pct = _f(datos.get("pendiente_pct"), 30.0)
        beta = math.atan(max(pct, 0.0) / 100.0)
    else:
        deg = _f(datos.get("pendiente_deg"), 20.0)
        beta = math.radians(max(deg, 0.0))
    dH = d_plan * math.tan(beta)
    return H_alero, H_alero + dH, beta


def evaluar_cubierta_natural(datos: dict) -> dict[str, Any]:
    mat_id = datos.get("material_cubierta") or "concreto"
    mat = MATERIALES_CUBIERTA.get(mat_id) or MATERIALES_CUBIERTA["concreto"]
    e_mm = _f(datos.get("espesor_cubierta_mm"))
    admite = _bool(datos.get("admite_perforacion"))
    quiere = _bool(datos.get("cubierta_natural"))
    aislada = bool(mat.get("aislada"))
    if not quiere:
        return {
            "solicitada": False,
            "valida": False,
            "mat_id": mat_id,
            "material": mat,
            "espesor_mm": e_mm,
            "admite_perforacion": admite,
            "nota": "La cubierta no se usa como captador natural.",
        }
    if not mat.get("natural"):
        return {
            "solicitada": True,
            "valida": False,
            "mat_id": mat_id,
            "material": mat,
            "espesor_mm": e_mm,
            "admite_perforacion": admite,
            "nota": mat.get("nota") or "Este material no puede usarse como captador natural (IEC 62305-3 Tabla 3).",
        }
    t_req = mat.get("t_captacion_mm") if admite else mat.get("t_mm")
    if t_req is None:
        return {
            "solicitada": True,
            "valida": False,
            "mat_id": mat_id,
            "material": mat,
            "espesor_mm": e_mm,
            "admite_perforacion": admite,
            "t_requerido_mm": None,
            "nota": (
                f"{mat['nombre']}: IEC 62305-3 Tabla 3 no admite este material "
                "como captador si no se acepta la perforación por impacto."
            ),
        }
    ok = e_mm + 1e-9 >= t_req
    return {
        "solicitada": True,
        "valida": ok,
        "mat_id": mat_id,
        "material": mat,
        "espesor_mm": e_mm,
        "admite_perforacion": admite,
        "t_requerido_mm": t_req,
        "nota": (
            f"{mat['nombre']} e = {e_mm:g} mm. Mínimo Tabla 3: {t_req:g} mm "
            f"({'con' if admite else 'sin'} perforación). "
            + ("Válida como captador natural: malla interior omitida; se unen aleros, cumbrera y bajantes."
               if ok else
               "Espesor insuficiente: se diseña malla/puntas convencional.")
        ),
        "aislada_recomendada": aislada,
    }


def geometria_cubierta(datos: dict) -> dict[str, Any]:
    if es_estadio(datos):
        return geometria_estadio(datos)
    tipo = datos.get("tipo_cubierta") or "plana"
    if tipo not in TIPOS_CUBIERTA or tipo == "estadio":
        tipo = "plana"
    info = TIPOS_CUBIERTA[tipo]
    L = max(_f(datos.get("L")), 0.5)
    W = max(_f(datos.get("W")), 0.5)
    H = max(_f(datos.get("H")), 0.5)
    vol = max(_f(datos.get("voladizo_m")), 0.0)
    eje = datos.get("pendiente_eje") or "L"
    if eje not in ("L", "W"):
        eje = "L"
    # Longitud paralela a la cumbrera (a) y luz en planta del faldón (b)
    if eje == "L":
        a, b = L, W  # cumbrera // L, pendiente a lo ancho
    else:
        a, b = W, L

    H_alero = H
    H_cumb = H
    beta = 0.0
    n_faldones = 1
    ell = [b]
    d_plan = [b]
    L_cumb = 0.0
    n_dientes = 1
    flecha = 0.0
    radio = 0.0
    arco = b
    limatesas = []
    asimetrico = _bool(datos.get("asimetrico"))
    W1 = _f(datos.get("W1"))
    W2 = _f(datos.get("W2"))
    perfil = []  # (s, z) s a lo ancho de la planta (eje de pendiente)

    if tipo == "plana":
        H_alero = H_cumb = H
        perfil = [(0.0, H), (b, H)]
        area_dev = L * W
        L_cumb = 0.0
        aleros = 2.0 * (L + W)
        hastiales = 0.0
        limatesas_m = 0.0
    elif tipo == "un_agua":
        H_alero, H_cumb, beta = _resolver_pendiente(datos, b, H)
        ell_f = b / max(math.cos(beta), 1e-6)
        ell = [ell_f]
        d_plan = [b]
        L_cumb = a + 2.0 * vol  # alero alto
        aleros = (a + 2.0 * vol) + (a + 2.0 * vol)  # alto + bajo
        hastiales = 2.0 * ell_f
        limatesas_m = 0.0
        area_dev = a * ell_f
        perfil = [(0.0, H_alero), (b, H_cumb)]
        n_faldones = 1
    elif tipo == "dos_aguas":
        if asimetrico and W1 > 0 and W2 > 0:
            d1, d2 = W1, W2
            # no forzar d1+d2 = b; si no coinciden, se documenta
        else:
            d1 = d2 = b / 2.0
        H_alero, H_cumb, beta = _resolver_pendiente(datos, min(d1, d2), H)
        beta1 = math.atan((H_cumb - H_alero) / max(d1, 0.05))
        beta2 = math.atan((H_cumb - H_alero) / max(d2, 0.05))
        ell1 = d1 / max(math.cos(beta1), 1e-6)
        ell2 = d2 / max(math.cos(beta2), 1e-6)
        beta = max(beta1, beta2)
        ell = [ell1, ell2]
        d_plan = [d1, d2]
        L_cumb = a + 2.0 * vol
        aleros = 2.0 * (a + 2.0 * vol)
        hastiales = 2.0 * (ell1 + ell2)
        limatesas_m = 0.0
        area_dev = a * (ell1 + ell2)
        n_faldones = 2
        perfil = [(0.0, H_alero), (d1, H_cumb), (d1 + d2, H_alero)]
    elif tipo == "cuatro_aguas":
        H_alero, H_cumb, beta = _resolver_pendiente(datos, b / 2.0, H)
        dH = H_cumb - H_alero
        Lr_in = _f(datos.get("L_cumbrera"))
        largo, ancho = (L, W) if L >= W else (W, L)
        if Lr_in > 0:
            L_cumb = min(Lr_in, largo)
        else:
            L_cumb = max(largo - ancho, 0.0)
        setback_l = (largo - L_cumb) / 2.0 if L >= W else (W - L_cumb) / 2.0
        setback_w = (ancho / 2.0)
        if L < W:
            setback_l = (L / 2.0)
            setback_w = (W - L_cumb) / 2.0
        # Limatesa 3D
        L_hip = math.sqrt(setback_l ** 2 + setback_w ** 2 + dH ** 2)
        limatesas = [L_hip] * 4
        limatesas_m = 4.0 * L_hip
        ell_long = setback_w / max(math.cos(math.atan(dH / max(setback_w, 0.05))), 1e-6)
        ell_end = setback_l / max(math.cos(math.atan(dH / max(setback_l, 0.05))), 1e-6)
        ell = [ell_long, ell_long, ell_end, ell_end]
        d_plan = [setback_w, setback_w, setback_l, setback_l]
        aleros = 2.0 * (L + W + 4.0 * vol)
        hastiales = 0.0
        area_dev = (L + L_cumb) * ell_long + W * ell_end
        n_faldones = 4
        # Perfil a través del ancho (dos aguas equivalentes)
        perfil = [(0.0, H_alero), (W / 2.0, H_cumb), (W, H_alero)]
        a, b = L, W
    elif tipo == "diente_sierra":
        n_dientes = max(1, _i(datos.get("n_dientes"), 4))
        ancho_d = b / n_dientes
        H_bajo = H
        H_alto_in = _f(datos.get("H_diente_alto"))
        if H_alto_in > H_bajo:
            datos = dict(datos)
            datos["H_cumbrera"] = H_alto_in
            datos["pendiente_modo"] = "cota"
        H_alero, H_cumb, beta = _resolver_pendiente(datos, ancho_d, H_bajo)
        ell_d = ancho_d / max(math.cos(beta), 1e-6)
        ell = [ell_d] * n_dientes
        d_plan = [ancho_d] * n_dientes
        L_cumb = n_dientes * (a + 2.0 * vol)  # cada cumbrera
        aleros = n_dientes * (a + 2.0 * vol)  # cada canalón
        hastiales = 2.0 * n_dientes * ell_d
        limatesas_m = 0.0
        area_dev = n_dientes * a * ell_d
        n_faldones = n_dientes
        perfil = []
        s = 0.0
        for _i_d in range(n_dientes):
            perfil.append((s, H_alero))
            perfil.append((s + ancho_d, H_cumb))
            s += ancho_d
        if perfil and perfil[-1][0] < b - 1e-9:
            perfil.append((b, H_alero))
    else:  # boveda
        flecha = _f(datos.get("flecha_m"))
        radio_in = _f(datos.get("radio_boveda"))
        span = b
        if flecha <= 0 and radio_in > span / 2.0:
            radio = radio_in
            flecha = radio - math.sqrt(max(radio * radio - (span / 2.0) ** 2, 0.0))
        elif flecha <= 0:
            flecha = max(span * 0.15, 0.5)
        if flecha >= span / 2.0:
            flecha = span / 2.0 * 0.98
        radio = (flecha * flecha + (span / 2.0) ** 2) / (2.0 * flecha)
        cos_a = max(-1.0, min(1.0, (radio - flecha) / radio))
        alpha = math.acos(cos_a)
        arco = 2.0 * radio * alpha
        H_alero = H
        H_cumb = H + flecha
        beta = math.atan(flecha / max(span / 2.0, 0.05))
        ell = [arco]
        d_plan = [span]
        L_cumb = a + 2.0 * vol  # generatriz de clave
        aleros = 2.0 * (a + 2.0 * vol)
        hastiales = 2.0 * arco
        limatesas_m = 0.0
        area_dev = a * arco
        n_faldones = 1
        n_gen = 24
        perfil = []
        zc = H_alero + flecha - radio
        for i in range(n_gen + 1):
            phi = -alpha + 2.0 * alpha * i / n_gen
            ys = span / 2.0 + radio * math.sin(phi)
            zs = zc + radio * math.cos(phi)
            perfil.append((ys, zs))

    H_max = max(H_alero, H_cumb)
    beta_deg = math.degrees(beta)
    beta_pct = 100.0 * math.tan(beta) if beta < math.radians(89) else 999.0
    natural = evaluar_cubierta_natural(datos)
    n_sal = max(0, _i(datos.get("n_salientes"), 0))
    h_sal = _f(datos.get("h_saliente_m"))

    return {
        "tipo": tipo,
        "tipo_nombre": info["nombre"],
        "tipo_nota": info["nota"],
        "L": L,
        "W": W,
        "H": H_max,
        "H_alero": H_alero,
        "H_cumbrera": H_cumb,
        "H_max": H_max,
        "beta_rad": beta,
        "beta_deg": beta_deg,
        "beta_pct": beta_pct,
        "pendiente_eje": eje,
        "voladizo_m": vol,
        "n_faldones": n_faldones,
        "n_dientes": n_dientes,
        "ell_faldon": ell,
        "d_plan": d_plan,
        "L_cumbrera": L_cumb,
        "aleros_m": aleros,
        "hastiales_m": hastiales,
        "limatesas_m": limatesas_m,
        "limatesas": limatesas,
        "area_planta": L * W,
        "area_desarrollada": area_dev,
        "flecha_m": flecha,
        "radio_arco_m": radio,
        "arco_m": arco,
        "asimetrico": asimetrico,
        "perfil": perfil,
        "natural": natural,
        "n_salientes": n_sal,
        "h_saliente_m": h_sal,
        "a": a,
        "b": b,
        "desarrollo": _desarrollo_geo(
            tipo, L, W, H_alero, H_cumb, beta_deg, beta_pct, ell, area_dev, info["nombre"]
        ),
    }


def _desarrollo_geo(tipo, L, W, Ha, Hc, deg, pct, ell, area, nombre) -> str:
    ell_txt = " + ".join(f"{x:.2f}" for x in ell)
    extra = ""
    if tipo != "plana":
        extra = (
            f" Pendiente β = {deg:.1f}° ({pct:.1f} %). "
            f"H alero = {Ha:.2f} m, H cumbrera = {Hc:.2f} m. "
            f"Longitud de faldón (superficie) ℓ = {ell_txt} m. "
            f"Área desarrollada = {area:.1f} m² (la malla se mide sobre el faldón, IEC 62305-3)."
        )
    return (
        f"Cubierta: {nombre}. Planta L = {L:.2f} m × W = {W:.2f} m."
        + extra
        + f" Para el riesgo (Ad) se toma H = {Hc:.2f} m (punto más alto)."
    )


def altura_para_riesgo(datos: dict) -> float:
    """H de IEC 62305-2 Anexo A: cota del punto más alto de la estructura."""
    g = geometria_cubierta(datos)
    return max(g["H_max"], 0.5)


def _angulo_cubre_alero(lpl: str, d_plan: float, dH: float, h_punta: float) -> dict[str, Any]:
    from .lps import angulo_proteccion

    h_ref = max(dH, 0.5)
    ang = angulo_proteccion(lpl, h_ref + max(h_punta, 0.0))
    alpha_eave = math.degrees(math.atan(max(d_plan, 0.01) / max(dH, 0.05)))
    cubre = bool(ang.get("aplica") and ang.get("alpha_deg") is not None and alpha_eave <= ang["alpha_deg"] + 1e-9)
    return {
        "alpha_eave_deg": alpha_eave,
        "alpha_tabla_deg": ang.get("alpha_deg"),
        "aplica_angulo": ang.get("aplica"),
        "cubre_alero": cubre,
        "h_ref_m": h_ref,
        "nota": (
            f"Desde la cumbrera, el alero está a α_alero = {alpha_eave:.1f}° respecto a la vertical "
            f"(ΔH = {dH:.2f} m, d = {d_plan:.2f} m). "
            + (
                f"α de Tabla 2 = {ang['alpha_deg']:.1f}° → el alero "
                + ("sí queda cubierto por el método del ángulo." if cubre else
                   "NO queda cubierto: conductor de alero y/o malla obligatorios.")
                if ang.get("aplica") and ang.get("alpha_deg") is not None
                else (ang.get("nota") or "El método del ángulo no aplica; usar malla o esfera.")
            )
        ),
        "angulo": ang,
    }


def _mesh_rect_plan(x0, y0, x1, y1, n_x, n_y, k_edge_x="hastial", k_edge_y0="alero", k_edge_y1="cumbrera"):
    """Malla en un rectángulo alineado a los ejes (planta). n_x líneas verticales, n_y horizontales."""
    segs = []
    Lx = x1 - x0
    Ly = y1 - y0
    n_x = max(2, n_x)
    n_y = max(2, n_y)
    for i in range(n_x):
        x = x0 if n_x == 1 else x0 + i * Lx / (n_x - 1)
        k = k_edge_x if i in (0, n_x - 1) else "malla"
        segs.append(_seg(x, y0, x, y1, k))
    for j in range(n_y):
        y = y0 if n_y == 1 else y0 + j * Ly / (n_y - 1)
        if j == 0:
            k = k_edge_y0
        elif j == n_y - 1:
            k = k_edge_y1
        else:
            k = "malla"
        segs.append(_seg(x0, y, x1, y, k))
    return segs


def captacion_lps(geom: dict, lpl: str, metodo_id: str, datos: dict) -> dict[str, Any]:
    if geom.get("tipo") == "estadio" or es_estadio(datos):
        return captacion_estadio(geom if geom.get("tipo") == "estadio" else geometria_estadio(datos), lpl, metodo_id, datos)
    info = NIVELES_LPS[lpl]
    w = info["malla_m"]
    R = info["radio_esfera_m"]
    L, W = geom["L"], geom["W"]
    tipo = geom["tipo"]
    metodo_id = metodo_id or "mixto"
    h_punta = _f(datos.get("h_punta"), 1.0) or 1.0
    natural_ok = bool(geom["natural"].get("valida"))
    solo_esqueleto = natural_ok or metodo_id == "puntas"
    a, b = geom["a"], geom["b"]
    eje = geom["pendiente_eje"]
    segs: list[dict] = []
    desglose = {
        "cumbrera_m": 0.0,
        "aleros_m": 0.0,
        "hastiales_m": 0.0,
        "limatesas_m": 0.0,
        "malla_interior_m": 0.0,
        "hilos_m": 0.0,
    }

    # --- Terraza plana: fórmulas históricas ---
    if tipo == "plana":
        n_x, n_y, Dx, Dy, LC = _malla(L, W, w)
        if metodo_id == "puntas":
            n_puntas = 4 + max(0, 2 * (n_x - 2) + 2 * (n_y - 2))
            LC = 2.0 * (L + W)
            desglose["aleros_m"] = LC
            segs = [
                _seg(0, 0, L, 0, "alero"),
                _seg(L, 0, L, W, "alero"),
                _seg(L, W, 0, W, "alero"),
                _seg(0, W, 0, 0, "alero"),
            ]
        elif metodo_id == "hilos":
            n_hilos = max(2, math.ceil(W / w) + 1)
            LC = n_hilos * (L + 4.0)
            n_puntas = n_hilos * 2
            desglose["hilos_m"] = LC
            for j in range(n_hilos):
                y = 0 if n_hilos == 1 else j * W / (n_hilos - 1)
                segs.append(_seg(0, y, L, y, "hilo"))
        else:
            n_puntas = 4
            if metodo_id == "mixto":
                n_puntas += max(0, 2 * (n_x - 2) + 2 * (n_y - 2))
            desglose["aleros_m"] = 2.0 * (L + W)
            desglose["malla_interior_m"] = max(0.0, LC - desglose["aleros_m"])
            segs = _mesh_rect_plan(0, 0, L, W, n_x, n_y, "hastial", "alero", "alero")
        n_sal = geom["n_salientes"]
        if n_sal and geom["h_saliente_m"] > 0.3:
            n_puntas += n_sal
        chequeo = {
            "cubre_alero": True,
            "nota": "Terraza plana: el método del ángulo se aplica a las puntas, no a un faldón.",
            "alpha_eave_deg": 90.0,
            "p_esfera_m": penetracion_esfera(R, max(Dx, Dy)),
        }
        return _pack_cap(
            n_x, n_y, Dx, Dy, LC, n_puntas, segs, desglose, chequeo, w, R, h_punta, solo_esqueleto, geom
        )

    dH = max(geom["H_cumbrera"] - geom["H_alero"], 0.0)
    d_ref = min(geom["d_plan"]) if geom["d_plan"] else b / 2.0
    chequeo_ang = _angulo_cubre_alero(lpl, d_ref, dH if dH > 0 else 0.05, h_punta)
    ell_max = max(geom["ell_faldon"]) if geom["ell_faldon"] else b

    if metodo_id == "hilos":
        n_hilos = max(2, math.ceil(b / w) + 1)
        LC = n_hilos * (a + 4.0)
        n_x, n_y = n_hilos, 2
        Dx, Dy = (b / (n_hilos - 1) if n_hilos > 1 else b), ell_max
        desglose["hilos_m"] = LC
        n_puntas = n_hilos * 2 + geom["n_salientes"]
        if eje == "L":
            for j in range(n_hilos):
                y = 0 if n_hilos == 1 else j * W / (n_hilos - 1)
                segs.append(_seg(0, y, L, y, "hilo"))
        else:
            for i in range(n_hilos):
                x = 0 if n_hilos == 1 else i * L / (n_hilos - 1)
                segs.append(_seg(x, 0, x, W, "hilo"))
        chequeo_ang["p_esfera_m"] = penetracion_esfera(R, Dx)
        return _pack_cap(
            n_x, n_y, Dx, Dy, LC, n_puntas, segs, desglose, chequeo_ang, w, R, h_punta, True, geom
        )

    # Esqueleto + malla sobre faldones
    n_x, n_y, Dx, Dy, LC, segs, desglose = _captacion_inclinada(
        geom, w, solo_esqueleto
    )
    n_puntas = 4
    if tipo in ("dos_aguas", "diente_sierra"):
        n_puntas += 2 * max(1, geom["n_dientes"] if tipo == "diente_sierra" else 1)  # picos de cumbrera
    elif tipo == "cuatro_aguas":
        n_puntas += 2 if geom["L_cumbrera"] > 0.2 else 1  # extremos de cumbrera o pico
    elif tipo == "boveda":
        n_puntas += 2
    if metodo_id == "mixto":
        n_puntas += max(0, 2 * (n_x - 2) + 2 * (n_y - 2))
    if geom["n_salientes"] and geom["h_saliente_m"] > 0.3:
        n_puntas += geom["n_salientes"]
    chequeo_ang["p_esfera_m"] = penetracion_esfera(R, min(Dx, Dy) if min(Dx, Dy) > 0 else ell_max)
    chequeo_ang["d_malla_superficie_m"] = min(Dx, Dy)
    if solo_esqueleto and not natural_ok:
        chequeo_ang["nota"] = (
            chequeo_ang["nota"]
            + " Método de puntas: se cuantifica el esqueleto (cumbrera, aleros, hastiales/limatesas) "
            "y captores en puntos altos. Verificar esfera rodante en el faldón."
        )
    return _pack_cap(
        n_x, n_y, Dx, Dy, LC, n_puntas, segs, desglose, chequeo_ang, w, R, h_punta, solo_esqueleto, geom
    )


def _captacion_inclinada(geom: dict, w: float, solo_esqueleto: bool):
    tipo = geom["tipo"]
    L, W = geom["L"], geom["W"]
    a, b = geom["a"], geom["b"]
    eje = geom["pendiente_eje"]
    segs: list[dict] = []
    desglose = {
        "cumbrera_m": 0.0,
        "aleros_m": 0.0,
        "hastiales_m": 0.0,
        "limatesas_m": 0.0,
        "malla_interior_m": 0.0,
        "hilos_m": 0.0,
    }

    def along_L():
        return eje == "L"

    if tipo == "un_agua":
        ell_f = geom["ell_faldon"][0]
        n_x, n_y, Dx, Dy, LC_full = _malla(a, ell_f, w)
        # n_x a lo largo de cumbrera, n_y a lo largo del faldón
        if along_L():
            y_low, y_high = 0.0, W
            if solo_esqueleto:
                segs += [
                    _seg(0, y_low, L, y_low, "alero"),
                    _seg(0, y_high, L, y_high, "cumbrera"),
                    _seg(0, y_low, 0, y_high, "hastial"),
                    _seg(L, y_low, L, y_high, "hastial"),
                ]
                LC = 2.0 * L + 2.0 * ell_f
            else:
                segs += _mesh_rect_plan(0, y_low, L, y_high, n_x, n_y, "hastial", "alero", "cumbrera")
                LC = n_x * ell_f + n_y * L
            desglose["cumbrera_m"] = L
            desglose["aleros_m"] = L
            desglose["hastiales_m"] = 2.0 * ell_f
            desglose["malla_interior_m"] = max(0.0, LC - (2 * L + 2 * ell_f))
        else:
            if solo_esqueleto:
                segs += [
                    _seg(0, 0, 0, W, "alero"),
                    _seg(L, 0, L, W, "cumbrera"),
                    _seg(0, 0, L, 0, "hastial"),
                    _seg(0, W, L, W, "hastial"),
                ]
                LC = 2.0 * W + 2.0 * ell_f
            else:
                segs += _mesh_rect_plan(0, 0, L, W, n_y, n_x, "alero", "hastial", "hastial")
                # remap kinds: left alero, right cumbrera
                segs = []
                segs += _mesh_rect_plan(0, 0, L, W, n_y, n_x, "hastial", "alero", "cumbrera")
                LC = n_x * ell_f + n_y * W
            desglose["cumbrera_m"] = W
            desglose["aleros_m"] = W
            desglose["hastiales_m"] = 2.0 * ell_f
            desglose["malla_interior_m"] = max(0.0, LC - (2 * W + 2 * ell_f))
        Dx, Dy = (L / (n_x - 1) if n_x > 1 else L), (ell_f / (n_y - 1) if n_y > 1 else ell_f)
        return n_x, n_y, Dx, Dy, LC, segs, desglose

    if tipo == "dos_aguas":
        ell1, ell2 = geom["ell_faldon"][0], geom["ell_faldon"][1]
        d1, d2 = geom["d_plan"][0], geom["d_plan"][1]
        n_x, n_y1, Dx, Dy1, LC1 = _malla(a, ell1, w)
        _, n_y2, _, Dy2, LC2 = _malla(a, ell2, w)
        n_y = n_y1 + n_y2 - 1  # cumbrera compartida
        Dy = min(Dy1, Dy2)
        if along_L():
            yr = d1
            desglose["cumbrera_m"] = L
            desglose["aleros_m"] = 2.0 * L
            desglose["hastiales_m"] = 2.0 * (ell1 + ell2)
            if solo_esqueleto:
                segs += [
                    _seg(0, 0, L, 0, "alero"),
                    _seg(0, W, L, W, "alero"),
                    _seg(0, yr, L, yr, "cumbrera"),
                    _seg(0, 0, 0, W, "hastial"),
                    _seg(L, 0, L, W, "hastial"),
                ]
                LC = 3.0 * L + 2.0 * (ell1 + ell2)
            else:
                segs += _mesh_rect_plan(0, 0, L, yr, n_x, n_y1, "hastial", "alero", "cumbrera")
                segs += _mesh_rect_plan(0, yr, L, W, n_x, n_y2, "hastial", "cumbrera", "alero")
                LC = LC1 + LC2 - L  # cumbrera no duplicada
            desglose["malla_interior_m"] = max(0.0, LC - (3 * L + 2 * (ell1 + ell2)))
        else:
            xr = d1
            desglose["cumbrera_m"] = W
            desglose["aleros_m"] = 2.0 * W
            desglose["hastiales_m"] = 2.0 * (ell1 + ell2)
            if solo_esqueleto:
                segs += [
                    _seg(0, 0, 0, W, "alero"),
                    _seg(L, 0, L, W, "alero"),
                    _seg(xr, 0, xr, W, "cumbrera"),
                    _seg(0, 0, L, 0, "hastial"),
                    _seg(0, W, L, W, "hastial"),
                ]
                LC = 3.0 * W + 2.0 * (ell1 + ell2)
            else:
                segs += _mesh_rect_plan(0, 0, xr, W, n_y1, n_x, "alero", "hastial", "hastial")
                segs += _mesh_rect_plan(xr, 0, L, W, n_y2, n_x, "alero", "hastial", "hastial")
                LC = LC1 + LC2 - W
            desglose["malla_interior_m"] = max(0.0, LC - (3 * W + 2 * (ell1 + ell2)))
        return n_x, n_y, Dx, Dy, LC, segs, desglose

    if tipo == "cuatro_aguas":
        Lr = geom["L_cumbrera"]
        x0 = (L - Lr) / 2.0 if L >= W else 0.0
        x1 = (L + Lr) / 2.0 if L >= W else L
        y0 = 0.0
        y1 = W
        yr = W / 2.0
        if W > L:
            x0, x1 = L / 2.0, L / 2.0
            yr0 = (W - Lr) / 2.0
            yr1 = (W + Lr) / 2.0
            segs += [
                _seg(x0, yr0, x0, yr1, "cumbrera"),
                _seg(x0, yr0, 0, 0, "limatesa"),
                _seg(x0, yr0, L, 0, "limatesa"),
                _seg(x0, yr1, 0, W, "limatesa"),
                _seg(x0, yr1, L, W, "limatesa"),
            ]
            L_cumb_draw = Lr
        else:
            segs += [
                _seg(x0, yr, x1, yr, "cumbrera"),
                _seg(x0, yr, 0, 0, "limatesa"),
                _seg(x0, yr, 0, W, "limatesa"),
                _seg(x1, yr, L, 0, "limatesa"),
                _seg(x1, yr, L, W, "limatesa"),
            ]
            L_cumb_draw = Lr
        segs += [
            _seg(0, 0, L, 0, "alero"),
            _seg(L, 0, L, W, "alero"),
            _seg(L, W, 0, W, "alero"),
            _seg(0, W, 0, 0, "alero"),
        ]
        ell_long = geom["ell_faldon"][0]
        n_x, n_y, Dx, Dy, _lc_face = _malla(max(L, Lr), ell_long, w)
        LC_skel = L_cumb_draw + 2.0 * (L + W) + geom["limatesas_m"]
        desglose["cumbrera_m"] = L_cumb_draw
        desglose["aleros_m"] = 2.0 * (L + W)
        desglose["limatesas_m"] = geom["limatesas_m"]
        if solo_esqueleto:
            LC = LC_skel
        else:
            # Malla interior aproximada sobre el área desarrollada, sin recontar el esqueleto
            area = geom["area_desarrollada"]
            # Estimación: retícula equivalente de lado w sobre el área
            n_int = max(0, round(area / (w * w)) - 1)
            LC_int = max(0.0, (n_x - 2) * ell_long * 2 + (n_y - 2) * ((L + Lr) / 2.0) * 2)
            LC = LC_skel + LC_int
            desglose["malla_interior_m"] = LC_int
            if n_y > 2 and Lr >= 0:
                for j in range(1, n_y - 1):
                    t = j / (n_y - 1)
                    y_a = yr + t * (0.0 - yr)
                    y_b = yr + t * (W - yr)
                    xa = x0 * (1 - t)
                    xb = x1 + t * (L - x1)
                    segs.append(_seg(xa, y_a, xb, y_a, "malla"))
                    segs.append(_seg(xa, y_b, xb, y_b, "malla"))
        return n_x, n_y, Dx, Dy, LC, segs, desglose

    if tipo == "diente_sierra":
        n_d = geom["n_dientes"]
        ell_d = geom["ell_faldon"][0]
        ancho = W / n_d if eje == "L" else L / n_d
        n_x, n_y, Dx, Dy, LC_one = _malla(a, ell_d, w)
        desglose["cumbrera_m"] = n_d * a
        desglose["aleros_m"] = n_d * a  # canalones
        desglose["hastiales_m"] = 2.0 * n_d * ell_d
        LC_skel = 2.0 * n_d * a + 2.0 * n_d * ell_d
        if solo_esqueleto:
            LC = LC_skel
        else:
            LC = n_d * LC_one - (n_d - 1) * 0.0
            desglose["malla_interior_m"] = max(0.0, LC - LC_skel)
        if along_L():
            for i in range(n_d + 1):
                y = i * ancho
                k = "alero" if i % 2 == 0 else "cumbrera"
                segs.append(_seg(0, y, L, y, k if i < n_d or True else k))
            # last may be peak or valley depending on n
            segs[-1]["k"] = "cumbrera" if n_d % 2 == 1 else "alero"
            if not solo_esqueleto:
                for i in range(n_d):
                    y0, y1 = i * ancho, (i + 1) * ancho
                    segs += _mesh_rect_plan(0, y0, L, y1, n_x, n_y, "hastial", "alero", "cumbrera")
            else:
                segs += [_seg(0, 0, 0, W, "hastial"), _seg(L, 0, L, W, "hastial")]
        else:
            for i in range(n_d + 1):
                x = i * ancho
                segs.append(_seg(x, 0, x, W, "cumbrera" if i % 2 else "alero"))
            if not solo_esqueleto:
                for i in range(n_d):
                    segs += _mesh_rect_plan(i * ancho, 0, (i + 1) * ancho, W, n_y, n_x, "alero", "hastial", "hastial")
        return n_x, n_y * n_d, Dx, Dy, LC, segs, desglose

    # bóveda
    arco = geom["arco_m"]
    n_x, n_y, Dx, Dy, LC_full = _malla(a, arco, w)
    desglose["cumbrera_m"] = a
    desglose["aleros_m"] = 2.0 * a
    desglose["hastiales_m"] = 2.0 * arco
    if solo_esqueleto:
        LC = 3.0 * a + 2.0 * arco
        desglose["malla_interior_m"] = 0.0
    else:
        LC = LC_full
        desglose["malla_interior_m"] = max(0.0, LC - (2 * a + 2 * arco))
    # proyectar generatrices
    span = b
    Rarc = max(geom["radio_arco_m"], 0.1)
    f = geom["flecha_m"]
    alpha = math.acos(max(-1.0, min(1.0, (Rarc - f) / Rarc))) if Rarc > 0 else 0.0
    n_gen = 2 if solo_esqueleto else n_y
    if along_L():
        for j in range(n_gen):
            phi = -alpha + (2 * alpha * j / (n_gen - 1) if n_gen > 1 else 0)
            y = span / 2.0 + Rarc * math.sin(phi)
            y = min(max(y, 0.0), W)
            k = "alero" if j in (0, n_gen - 1) else ("cumbrera" if j == n_gen // 2 else "malla")
            segs.append(_seg(0, y, L, y, k))
        if not solo_esqueleto:
            for i in range(n_x):
                x = 0 if n_x == 1 else i * L / (n_x - 1)
                segs.append(_seg(x, 0, x, W, "hastial" if i in (0, n_x - 1) else "malla"))
        else:
            segs += [_seg(0, 0, 0, W, "hastial"), _seg(L, 0, L, W, "hastial")]
    else:
        for i in range(n_gen):
            phi = -alpha + (2 * alpha * i / (n_gen - 1) if n_gen > 1 else 0)
            x = span / 2.0 + Rarc * math.sin(phi)
            x = min(max(x, 0.0), L)
            k = "alero" if i in (0, n_gen - 1) else ("cumbrera" if i == n_gen // 2 else "malla")
            segs.append(_seg(x, 0, x, W, k))
    return n_x, n_y, Dx, Dy, LC, segs, desglose


def _pack_cap(n_x, n_y, Dx, Dy, LC, n_puntas, segs, desglose, chequeo, w, R, h_punta, solo_esqueleto, geom):
    desglose["total_eje_m"] = (
        desglose.get("cumbrera_m", 0)
        + desglose.get("aleros_m", 0)
        + desglose.get("hastiales_m", 0)
        + desglose.get("limatesas_m", 0)
        + desglose.get("malla_interior_m", 0)
        + desglose.get("hilos_m", 0)
    )
    return {
        "n_x": n_x,
        "n_y": n_y,
        "Dx": Dx,
        "Dy": Dy,
        "LC": LC,
        "n_puntas": n_puntas,
        "planta_lineas": segs,
        "desglose": desglose,
        "chequeo": chequeo,
        "w_malla": w,
        "radio_esfera": R,
        "h_punta": h_punta,
        "solo_esqueleto": solo_esqueleto,
        "natural_ok": bool(geom["natural"].get("valida")),
    }


def recomendaciones_cubierta(geom: dict, cap: dict) -> list[str]:
    recs = []
    tipo = geom["tipo"]
    if tipo == "plana":
        return recs
    if tipo == "estadio":
        cob = cap.get("cobertura") or {}
        recs.append(cap.get("desarrollo") or cob.get("veredicto") or geom.get("desarrollo") or "")
        recs.append(
            "Cada torre: punta captor en la cima, bajante por el fuste (si es metálico continuo) "
            "y caja de inspección al pie, unida al anillo tipo B."
        )
        if not cob.get("graderias_cubiertas", True):
            recs.append(
                "Las torres no cubren todas las graderías: malla de la clase LPS en coronación "
                "e intradós, puntas en el perímetro interior y exterior, bajantes en fachada exterior."
            )
        if not cob.get("cancha_cubierta", True):
            recs.append(
                "La cancha es zona abierta: la esfera rodante de las torres no la cubre por completo. "
                "No es una estructura a proteger con malla; se evacúa en tormenta."
            )
        return [r for r in recs if r]
    recs.append(
        f"Cubierta «{geom['tipo_nombre']}»: colocar conductor en cumbrera, aleros y "
        f"{'limatesas' if tipo == 'cuatro_aguas' else 'hastiales / bordes'} "
        f"(IEC 62305-3 §5.2). La malla de {cap['w_malla']:.0f} m se mide sobre el faldón "
        f"(ℓ = {', '.join(f'{x:.2f} m' for x in geom['ell_faldon'])})."
    )
    ch = cap.get("chequeo") or {}
    if ch.get("cubre_alero") is False:
        recs.append(
            "El método del ángulo desde la cumbrera NO cubre el alero (cubierta tendida). "
            "Dejar conductor de alero y malla o verificar esfera rodante en el faldón."
        )
    elif ch.get("cubre_alero") and tipo in ("un_agua", "dos_aguas", "cuatro_aguas"):
        recs.append(
            "Con pendiente pronunciada el ángulo desde la cumbrera cubre el alero; "
            "aun así se deja conductor de alero para conectar bajantes (práctica IEC 62305-3)."
        )
    if geom["natural"].get("valida"):
        recs.append(geom["natural"]["nota"])
    elif geom["natural"].get("solicitada"):
        recs.append(geom["natural"]["nota"])
    if geom["natural"].get("material", {}).get("aislada"):
        recs.append(
            "Cubierta combustible: valorar LPS aislado (hilos o puntas con distancia de separación s) "
            "para no incendiar la cubierta."
        )
    if geom["n_salientes"] and geom["h_saliente_m"] > 0.3:
        recs.append(
            f"{geom['n_salientes']} saliente(s) de {geom['h_saliente_m']:.2f} m sobre la cubierta: "
            "cada uno lleva captor o se une al LPS (IEC 62305-3: salientes > 0,3 m)."
        )
    if tipo == "diente_sierra":
        recs.append(
            f"Diente de sierra ({geom['n_dientes']} dientes): conductor en cada cumbrera y cada canalón; "
            "bajantes en los extremos de los canalones."
        )
    if tipo == "boveda":
        recs.append(
            f"Bóveda: flecha {geom['flecha_m']:.2f} m, arco {geom['arco_m']:.2f} m. "
            "Generatrices cada w a lo largo del arco y aros cada w a lo largo de la nave."
        )
    return recs
