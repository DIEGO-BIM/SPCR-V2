"""Cortes de envolvente y esfera rodante — IEC 62305-3 Anexo A.

Tres apoyos de la esfera de radio R (clase LPS):
  · suelo: tangente a z = 0 y a la fachada / alero
  · techo: tangente al faldón o terraza por encima
  · puntas: apoyada en dos captores consecutivos (p = R − sqrt(R² − (d/2)²))
"""

from __future__ import annotations

import math
from typing import Any


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _pares(perfil: list) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for p in perfil or []:
        if isinstance(p, dict):
            out.append((_f(p.get("x")), _f(p.get("z", p.get("y")))))
        elif isinstance(p, (list, tuple)) and len(p) >= 2:
            out.append((_f(p[0]), _f(p[1])))
    return out


def z_cubierta(geo: dict, x: float, y: float) -> float:
    if (geo.get("tipo") == "estadio") or geo.get("estadio"):
        from .estadio import z_superficie
        return z_superficie(geo, x, y)
    Ha = _f(geo.get("H_alero") or geo.get("H"), 8.0)
    pts = _pares(geo.get("perfil") or [])
    if len(pts) < 2:
        return Ha
    eje = geo.get("pendiente_eje") or "L"
    s = y if eje == "L" else x
    if s <= pts[0][0]:
        return pts[0][1]
    if s >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        s1, z1 = pts[i]
        s2, z2 = pts[i + 1]
        if s1 <= s <= s2 + 1e-12:
            t = 0.0 if abs(s2 - s1) < 1e-12 else (s - s1) / (s2 - s1)
            return z1 + t * (z2 - z1)
    return Ha


def z_perfil(perfil: list[tuple[float, float]], s: float) -> float:
    if not perfil:
        return 0.0
    if s <= perfil[0][0]:
        return perfil[0][1]
    if s >= perfil[-1][0]:
        return perfil[-1][1]
    for i in range(len(perfil) - 1):
        s1, z1 = perfil[i]
        s2, z2 = perfil[i + 1]
        if s1 <= s <= s2 + 1e-12:
            t = 0.0 if abs(s2 - s1) < 1e-12 else (s - s1) / (s2 - s1)
            return z1 + t * (z2 - z1)
    return perfil[-1][1]


def perfiles_cortes(geo: dict, L: float, W: float) -> dict[str, Any]:
    """Perfil frontal (eje de pendiente) y lateral (paralelo a cumbrera)."""
    eje = geo.get("pendiente_eje") or "L"
    Ha = _f(geo.get("H_alero") or geo.get("H"), 8.0)
    Hc = _f(geo.get("H_cumbrera") or geo.get("H_max") or Ha)
    crudo = _pares(geo.get("perfil") or [])
    if eje == "L":
        span_f, span_l = W, L
        frontal = crudo if len(crudo) >= 2 else [(0.0, Ha), (W, Ha)]
        lateral = [(0.0, Hc), (L, Hc)]
    else:
        span_f, span_l = L, W
        frontal = crudo if len(crudo) >= 2 else [(0.0, Ha), (L, Ha)]
        lateral = [(0.0, Hc), (W, Hc)]
    # normalizar abscisa 0..span
    frontal = _estirar(frontal, span_f, Ha)
    lateral = _estirar(lateral, span_l, Hc)
    return {
        "eje": eje,
        "frontal": {"span": span_f, "perfil": frontal, "nombre": "CORTE FRONTAL A-A", "eje_s": "y" if eje == "L" else "x"},
        "lateral": {"span": span_l, "perfil": lateral, "nombre": "CORTE LATERAL B-B", "eje_s": "x" if eje == "L" else "y"},
        "H_alero": Ha,
        "H_cumbrera": Hc,
    }


def _estirar(perfil: list[tuple[float, float]], span: float, z_fb: float) -> list[tuple[float, float]]:
    if not perfil:
        return [(0.0, z_fb), (span, z_fb)]
    x0, x1 = perfil[0][0], perfil[-1][0]
    ancho = x1 - x0
    if abs(ancho) < 1e-9:
        return [(0.0, perfil[0][1]), (span, perfil[-1][1])]
    if abs(ancho - span) < 0.05:
        return [(p[0] - x0, p[1]) for p in perfil]
    return [((p[0] - x0) / ancho * span, p[1]) for p in perfil]


def puntas_en_corte(
    puntas_xy: list[tuple[float, float]],
    geo: dict,
    eje_s: str,
    span: float,
    hp: float,
) -> list[tuple[float, float]]:
    """Proyecta captores al eje del corte: (s, z_punta). Un punto por s (el más alto)."""
    agrup: dict[float, float] = {}
    for x, y in puntas_xy:
        s = y if eje_s == "y" else x
        if s < -0.3 or s > span + 0.3:
            continue
        z = z_cubierta(geo, x, y) + max(hp, 0.0)
        key = round(s, 1)
        if key not in agrup or z > agrup[key]:
            agrup[key] = z
    pts = sorted(((float(s), z) for s, z in agrup.items()), key=lambda p: p[0])
    return pts


def penetracion_esfera(R: float, d: float) -> float:
    if R <= 0:
        return 0.0
    if d >= 2.0 * R:
        return float(R)
    return R - math.sqrt(max(R * R - (d * 0.5) ** 2, 0.0))


def esfera_suelo(x_fachada: float, z_contacto: float, R: float, lado: float = -1.0) -> tuple[float, float]:
    """Centro de círculo tangente a z=0 que pasa por (x_fachada, z_contacto) si z < 2R."""
    R = max(R, 0.5)
    z = max(z_contacto, 0.0)
    disc = 2.0 * R * z - z * z
    if disc > 1e-9 and z < 2.0 * R - 1e-9:
        return x_fachada + lado * math.sqrt(disc), R
    return x_fachada + lado * R, R


def esfera_techo(s: float, z_techo: float, R: float, beta_rad: float = 0.0) -> tuple[float, float]:
    """Centro de círculo tangente al faldón en (s, z) por el lado del aire."""
    R = max(R, 0.5)
    nx, nz = -math.sin(beta_rad), math.cos(beta_rad)
    if nz < 0:
        nx, nz = -nx, -nz
    nlen = math.hypot(nx, nz) or 1.0
    nx, nz = nx / nlen, nz / nlen
    return s + nx * R, z_techo + nz * R


def esfera_entre_puntas(
    s1: float, z1: float, s2: float, z2: float, R: float
) -> dict[str, Any] | None:
    """Círculo de radio R por dos captores; se toma el centro más alto."""
    R = max(R, 0.5)
    d = math.hypot(s2 - s1, z2 - z1)
    if d < 1e-6:
        return None
    if d > 2.0 * R + 1e-6:
        return {
            "ok": False,
            "d": d,
            "p": R,
            "cx": (s1 + s2) / 2.0,
            "cz": (z1 + z2) / 2.0,
            "z_sag": min(z1, z2) - R,
        }
    h = math.sqrt(max(R * R - (d * 0.5) ** 2, 0.0))
    mx, mz = (s1 + s2) / 2.0, (z1 + z2) / 2.0
    ux, uz = -(z2 - z1) / d, (s2 - s1) / d
    c1 = (mx + h * ux, mz + h * uz)
    c2 = (mx - h * ux, mz - h * uz)
    cx, cz = c1 if c1[1] >= c2[1] else c2
    p = penetracion_esfera(R, d)
    z_sag = cz - R
    return {"ok": True, "d": d, "p": p, "cx": cx, "cz": cz, "z_sag": z_sag, "s1": s1, "z1": z1, "s2": s2, "z2": z2}


def par_puntas_critico(tips: list[tuple[float, float]], R: float) -> dict[str, Any] | None:
    """Par consecutivo de mayor claro que aún cabe en 2R; si ninguno cabe, el de mayor claro."""
    if len(tips) < 2:
        return None
    orden = sorted(tips, key=lambda t: t[0])
    candidatos = []
    for i in range(len(orden) - 1):
        info = esfera_entre_puntas(orden[i][0], orden[i][1], orden[i + 1][0], orden[i + 1][1], R)
        if info:
            candidatos.append(info)
    if not candidatos:
        return None
    caben = [c for c in candidatos if c.get("ok")]
    pool = caben or candidatos
    return max(pool, key=lambda c: c["d"])


def beta_en(perfil: list[tuple[float, float]], s: float) -> float:
    if len(perfil) < 2:
        return 0.0
    for i in range(len(perfil) - 1):
        s1, z1 = perfil[i]
        s2, z2 = perfil[i + 1]
        if s1 - 1e-9 <= s <= s2 + 1e-9:
            ds = s2 - s1
            if abs(ds) < 1e-12:
                return 0.0
            return math.atan2(z2 - z1, ds)
    return math.atan2(perfil[-1][1] - perfil[0][1], perfil[-1][0] - perfil[0][0])
