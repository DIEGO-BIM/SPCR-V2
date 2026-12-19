"""Diseño del LPS / apantallamiento — IEC 62305-3:2010 / NTC 4552-3."""

from __future__ import annotations

import math
from typing import Any

from .constants import MATERIALES, METODOS_CAPTACION, NIVELES_LPS, PI, TIERRA_TIPO
from .cubierta import captacion_lps, geometria_cubierta, recomendaciones_cubierta
from .layout import (
    espaciamiento_bajantes_m,
    espaciamiento_puntas_m,
    nota_bajantes,
    posiciones_puntas,
    puntos_perimetro_rect,
    xy_json,
)


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def angulo_proteccion(lpl: str, h_m: float) -> dict[str, Any]:
    """IEC 62305-3 Tabla 2 — interpolación lineal del ángulo α vs h."""
    info = NIVELES_LPS[lpl]
    h = max(h_m, 0.5)
    if h > info["h_max_angulo_m"]:
        return {
            "aplica": False,
            "alpha_deg": None,
            "h": h,
            "nota": (
                f"Para clase {lpl} el método del ángulo no aplica con h > {info['h_max_angulo_m']:.0f} m. "
                "Usar esfera rodante o malla."
            ),
        }
    pts = info["angulos"]
    if h <= pts[0][0]:
        a = pts[0][1]
    elif h >= pts[-1][0]:
        a = pts[-1][1]
    else:
        a = pts[-1][1]
        for i in range(len(pts) - 1):
            h1, a1 = pts[i]
            h2, a2 = pts[i + 1]
            if h1 <= h <= h2:
                t = (h - h1) / (h2 - h1) if h2 != h1 else 0
                a = a1 + t * (a2 - a1)
                break
    radio = h * math.tan(math.radians(a))
    return {
        "aplica": True,
        "alpha_deg": a,
        "h": h,
        "radio_cubierta_m": radio,
        "nota": f"α = {a:.1f}° a h = {h:.2f} m (IEC 62305-3 Tabla 2, clase {lpl}). Radio en cubierta ≈ {radio:.2f} m.",
    }


def ell1_tipo_a(lpl: str, rho: float) -> float:
    """Longitud mínima ℓ1 de electrodo — IEC 62305-3 Fig. 3."""
    rho = max(rho, 10.0)
    if lpl in ("III", "IV"):
        return 5.0
    if rho <= 500.0:
        return 5.0
    # Clases I y II: crecimiento lineal desde 5 m en 500 Ω·m hasta 80 m (I) o 60 m (II) a ~3000 Ω·m
    tope = 80.0 if lpl == "I" else 60.0
    extra = (rho - 500.0) * 0.03
    return min(tope, 5.0 + extra)


def factor_kc(n_bajantes: int, c_m: float, h_m: float) -> float:
    """Coeficiente de reparto kc — IEC 62305-3 §6.3 y Anexo C (Eq. C.3)."""
    if n_bajantes <= 1:
        return 1.0
    if n_bajantes == 2:
        return 0.66
    h_ref = max(h_m, 1.0)
    c_ref = max(c_m, 0.5)
    kc_anexo = 1.0 / (2.0 * n_bajantes) + 0.1 + 0.2 * (c_ref / h_ref) ** (1.0 / 3.0)
    return min(0.44, max(0.15, kc_anexo))


def diseno_lps(datos: dict, lpl: str) -> dict[str, Any]:
    if lpl not in NIVELES_LPS:
        return {
            "requerido": False,
            "lpl": "ninguno",
            "mensaje": "El análisis de riesgo no exige un LPS formal. Se recomiendan SPD en acometidas y equipotencialización.",
        }
    info = NIVELES_LPS[lpl]
    geom_cub = geometria_cubierta(datos)
    L = geom_cub["L"]
    W = geom_cub["W"]
    H_alero = geom_cub["H_alero"]
    H_max = geom_cub["H_max"]
    H = H_max
    h_punta = _f(datos.get("h_punta"), 1.0) or 1.0
    rho = _f(datos.get("rho"), 100.0) or 100.0
    metodo_id = datos.get("metodo_captacion") or "mixto"
    metodo = METODOS_CAPTACION.get(metodo_id) or METODOS_CAPTACION["mixto"]
    mat_id = datos.get("material") or "cobre"
    mat = MATERIALES.get(mat_id) or MATERIALES["cobre"]
    tierra_id = datos.get("tierra") or "mixto"
    tierra = TIERRA_TIPO.get(tierra_id) or TIERRA_TIPO["mixto"]

    cap = captacion_lps(geom_cub, lpl, metodo_id, datos)
    w_malla = info["malla_m"]
    n_x, n_y = cap["n_x"], cap["n_y"]
    Dx, Dy = cap["Dx"], cap["Dy"]
    LC_cubierta = cap["LC"]
    vol = geom_cub["voladizo_m"]
    s_baj = espaciamiento_bajantes_m(lpl)
    s_punta = espaciamiento_puntas_m(lpl)
    if cap.get("bajantes_xy"):
        baj_xy = [(p["x"], p["y"]) if isinstance(p, dict) else (p[0], p[1]) for p in cap["bajantes_xy"]]
    else:
        baj_xy = puntos_perimetro_rect(L, W, s_baj)
    n_bajantes = max(2, len(baj_xy))
    if cap.get("puntas_xy"):
        puntas_xy = [(p["x"], p["y"]) if isinstance(p, dict) else (p[0], p[1]) for p in cap["puntas_xy"]]
    else:
        puntas_xy = posiciones_puntas(
            {**cap, "metodo": metodo_id, "n_salientes": geom_cub["n_salientes"], "h_saliente_m": geom_cub["h_saliente_m"],
             "w_malla": w_malla, "espaciamiento_puntas_m": s_punta, "planta_lineas": cap.get("planta_lineas") or []},
            L, W, metodo_id, s_punta,
        )
    n_puntas = len(puntas_xy)
    if cap.get("LC_bajantes"):
        LC_bajantes = cap["LC_bajantes"]
    elif geom_cub["tipo"] in ("dos_aguas", "cuatro_aguas", "diente_sierra", "boveda", "un_agua") and n_bajantes >= 4:
        LC_bajantes = (n_bajantes - 2) * H_alero + 2.0 * H_max
    else:
        LC_bajantes = n_bajantes * H_alero
    anillo = 2.0 * (L + 2.0 + W + 2.0)  # 1 m de separación a la cimentación
    n_varillas = n_bajantes
    Lr = 2.40
    ell1 = ell1_tipo_a(lpl, rho)
    if tierra_id == "A":
        Lr = max(2.40, ell1)

    ang = cap.get("chequeo", {}).get("angulo") or angulo_proteccion(lpl, h_punta)
    # Distancia de separación s = ki · kc / km · ℓ  (IEC 62305-3 Eq. 4 y Anexo C)
    ki = info["ki"]
    kc = factor_kc(n_bajantes, s_baj, H_max)
    km_aire = 1.0
    km_hormigon = 0.5
    ell = H_max + min(L, W) / 2.0
    s_aire = ki * kc / km_aire * ell
    s_hormigon = ki * kc / km_hormigon * ell

    # Resistencia orientativa del anillo (Laurent) y verificación IEC 62305-3 §5.4.2.2 + RETIE
    re = math.sqrt((L * W) / PI) if L * W > 0 else 1.0
    Rg_anillo = rho / (4.0 * re) + rho / anillo if anillo > 0 else float("inf")
    cumple_ell1 = (tierra_id == "A") or (re >= ell1)
    delta_ell1 = max(0.0, ell1 - re) if tierra_id != "A" else 0.0
    cumple_retie = Rg_anillo <= 10.0

    merma = 1.10
    qty = {
        "conductor_cubierta_m": LC_cubierta,
        "conductor_cubierta_merma_m": LC_cubierta * merma,
        "bajantes_und": n_bajantes,
        "bajantes_m": LC_bajantes * merma,
        "anillo_m": anillo * merma,
        "varillas_und": n_varillas,
        "varilla_m": Lr,
        "puntas_und": n_puntas,
        "punta_m": h_punta,
        "soldaduras": n_x * n_y + n_bajantes + n_puntas,
        "desglose_cubierta": cap.get("desglose") or {},
        "cajas_inspeccion": min(n_bajantes, max(4, n_bajantes)),
        "calibre_captacion": f"{mat['captacion_mm2']:g} mm² {mat['nombre']}",
        "calibre_bajante": f"{mat['bajante_mm2']:g} mm² {mat['nombre']}",
        "calibre_tierra": (
            f"{mat['tierra_mm2']:g} mm² {mat['nombre']}"
            if mat["tierra_mm2"]
            else "Cobre 50 mm² (Al no se entierra)"
        ),
        "merma": 0.10,
    }

    geo = {
        "L": L, "W": W, "H": H,
        "H_alero": H_alero,
        "H_cumbrera": geom_cub["H_cumbrera"],
        "H_max": H_max,
        "n_x": n_x, "n_y": n_y,
        "Dx": Dx, "Dy": Dy,
        "w_malla": w_malla,
        "n_bajantes": n_bajantes,
        "n_puntas": n_puntas,
        "bajantes_xy": xy_json(baj_xy),
        "puntas_xy": xy_json(puntas_xy),
        "espaciamiento_bajantes_m": s_baj,
        "espaciamiento_puntas_m": s_punta,
        "nota_bajantes": nota_bajantes(lpl, n_bajantes, s_baj, L, W),
        "h_punta": h_punta,
        "radio_esfera": info["radio_esfera_m"],
        "metodo": metodo_id,
        "tipo_cubierta": geom_cub["tipo"],
        "tipo_cubierta_nombre": geom_cub["tipo_nombre"],
        "beta_deg": geom_cub["beta_deg"],
        "beta_pct": geom_cub["beta_pct"],
        "pendiente_eje": geom_cub["pendiente_eje"],
        "ell_faldon": geom_cub["ell_faldon"],
        "L_cumbrera": geom_cub["L_cumbrera"],
        "n_dientes": geom_cub["n_dientes"],
        "flecha_m": geom_cub["flecha_m"],
        "arco_m": geom_cub["arco_m"],
        "area_desarrollada": geom_cub["area_desarrollada"],
        "perfil": geom_cub["perfil"],
        "planta_lineas": cap.get("planta_lineas") or [],
        "desglose": cap.get("desglose") or {},
        "chequeo_alero": cap.get("chequeo") or {},
        "natural": geom_cub["natural"],
        "n_salientes": geom_cub["n_salientes"],
        "h_saliente_m": geom_cub["h_saliente_m"],
        "voladizo_m": vol,
        "estadio": geom_cub.get("estadio"),
        "torres": cap.get("torres") or geom_cub.get("torres") or [],
        "cobertura": cap.get("cobertura"),
        "H_estructura": geom_cub.get("H_estructura") or H_alero,
    }

    return {
        "requerido": True,
        "lpl": lpl,
        "nivel": info,
        "metodo": metodo,
        "metodo_id": metodo_id,
        "material": mat,
        "material_id": mat_id,
        "tierra": tierra,
        "tierra_id": tierra_id,
        "geo": geo,
        "angulo": ang,
        "separacion": {
            "ki": ki, "kc": kc, "ell": ell,
            "s_aire": s_aire, "s_hormigon": s_hormigon,
            "norma": "IEC 62305-3:2010 Eq. 4",
            "formula": "s = ki · kc / km · ℓ",
            "desarrollo": (
                f"ki = {ki:g} (clase {lpl}), kc = {kc:g} ({n_bajantes} bajantes), "
                f"ℓ = H_max + min(L,W)/2 = {ell:.2f} m (H_max = {H_max:.2f} m). "
                f"s(aire) = {s_aire:.2f} m ; s(hormigón/ladrillo, km=0,5) = {s_hormigon:.2f} m."
            ),
        },
        "tierra_calc": {
            "anillo_m": anillo,
            "re_m": re,
            "Rg_orientativa": Rg_anillo,
            "ell1": ell1,
            "Lr": Lr,
            "n_varillas": n_varillas,
            "rho": rho,
            "cumple_ell1": cumple_ell1,
            "delta_ell1": delta_ell1,
            "cumple_retie": cumple_retie,
            "nota_retie": "RETIE Tabla 15.4: Rg de referencia 10 Ω para SPCR. El anillo tipo B se complementa con varillas 5/8\" × 2,40 m.",
        },
        "cuantificacion": qty,
        "cubierta": geom_cub,
        "captacion": cap,
        "lpz": [
            "LPZ 0A: zona de impacto directo (cubierta y fachadas no protegidas).",
            "LPZ 0B: protegida contra impacto directo (bajo la esfera / malla) pero con campo electromagnético no atenuado.",
            "LPZ 1: interior, tras la frontera de SPD en acometidas y equipotencialización.",
            "LPZ 2: recintos sensibles (cuarto de datos, UCI) con SPD adicional y apantallamiento espacial.",
        ],
        "recomendaciones": _recomendaciones(
            lpl,
            datos,
            info,
            cumple_ell1=cumple_ell1,
            delta_ell1=delta_ell1,
            cumple_retie=cumple_retie,
            Rg_anillo=Rg_anillo,
        ) + recomendaciones_cubierta(geom_cub, cap),
    }


def _recomendaciones(
    lpl: str,
    datos: dict,
    info: dict,
    *,
    cumple_ell1: bool = True,
    delta_ell1: float = 0.0,
    cumple_retie: bool = True,
    Rg_anillo: float = 0.0,
) -> list[str]:
    recs = [
        f"Captación clase {lpl}: esfera rodante R = {info['radio_esfera_m']:.0f} m, malla {info['malla_m']:.0f} m × {info['malla_m']:.0f} m. Bajantes: IEC 62305-3 Tabla 4 / NTC 4552-3 → cada {info['espaciamiento_bajantes_m']:.0f} m máx., con una en cada esquina. 20 m solo en clase IV; las cajas de inspección van en cada bajante.",
        "Colocar captadores en esquinas, aristas y todo el perímetro (paso de malla de la clase), más chimeneas, antenas y equipos de cubierta que superen 0,3 m.",
        "Uniones de la captación y bajantes con soldadura exotérmica o conectores certificados (RETIE / IEC 62305-3).",
        "Bajantes lo más rectas posible, lejos de puertas y ventanas; barra de equipotencialización en cada acometida.",
        "SPD tipo 1 (Iimp coordinado con el LPL) en el origen de la instalación y tipo 2 en tableros secundarios (IEC 62305-4).",
        "Anillo de tierra tipo B a ≥ 1 m de la cimentación y ≥ 0,5 m de profundidad; cajas de inspección en bajantes.",
        "Respetar la distancia de separación s a canalizaciones y barandas no unidas al LPS. Si no se puede, unir y aceptar que forman parte del sistema.",
        "Medir Rg del SPCR (caída de potencial) antes de la energización y dejar registro RETIE.",
        "El SPCR no sustituye la malla de puesta a tierra de falla a 60 Hz (IEEE 80) en subestaciones.",
    ]
    if datos.get("tipo_construccion") == "explosivos":
        recs.insert(0, "Anexo D IEC 62305-3: evitar chispas, uniones continuas, LPL I, y SPD en todos los cables que cruzan LPZ.")
    if datos.get("tipo_construccion") == "hospital":
        recs.append("Coordinar con NTC 2050 Art. 517 (locales de salud) y SPD en equipos electromédicos.")
    if datos.get("tipo_construccion") == "estadio" or datos.get("modo_geometria") == "estadio" or datos.get("tipo_cubierta") == "estadio":
        recs.insert(0, (
            "Estadio: las torres de iluminación (mucho más altas que cancha y graderías) son el sistema "
            "captor principal. Verificar esfera rodante sobre graderías; la cancha es zona abierta y se "
            "evacúa en tormenta. Cada torre: punta captor, bajante por el fuste (si es metálico continuo) "
            "y caja de inspección al pie. Anillo tipo B alrededor del recinto."
        ))
    if not cumple_ell1:
        recs.insert(
            0,
            f"IEC 62305-3 §5.4.2.2: el radio equivalente re del anillo es menor que ℓ1 (faltan {delta_ell1:.1f} m). "
            "Añadir electrodos adicionales (horizontales o verticales) en cada bajante.",
        )
    if not cumple_retie:
        recs.insert(
            0,
            f"RETIE: la resistencia orientativa del anillo ({Rg_anillo:.2f} Ω) supera 10 Ω. "
            "Complementar con varillas adicionales, electrodos profundos o mejoramiento del terreno.",
        )
    return recs


def puntos_captacion(geo: dict) -> list[tuple[float, float]]:
    """Coordenadas en planta de nudos de malla / puntas (origen en esquina)."""
    pts = []
    L, W = geo["L"], geo["W"]
    nx, ny = geo["n_x"], geo["n_y"]
    for i in range(nx):
        x = 0 if nx == 1 else i * L / (nx - 1)
        for j in range(ny):
            y = 0 if ny == 1 else j * W / (ny - 1)
            pts.append((x, y))
    return pts
