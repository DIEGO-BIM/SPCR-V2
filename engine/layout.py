"""Trazado en planta de bajantes y puntas — IEC 62305-3 / NTC 4552-3.

IEC 62305-3:2010 §5.3 y Tabla 4 (NTC 4552-3):
  · Al menos dos bajantes; en un prisma rectangular, una en cada esquina expuesta.
  · Distancia típica máxima entre bajantes según clase LPS:
      I  10 m    II  10 m    III  15 m    IV  20 m
  · 20 m aplica solo a clase IV. Las cajas de inspección van en cada bajante.

Las puntas (método mixto / puntas) se reparten en todo el perímetro con el
paso de malla de la clase, no solo en las cuatro esquinas.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

from .constants import NIVELES_LPS


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def espaciamiento_bajantes_m(lpl: str) -> float:
    info = NIVELES_LPS.get(lpl) or {}
    s = info.get("espaciamiento_bajantes_m")
    return float(s) if s else 20.0


def espaciamiento_puntas_m(lpl: str) -> float:
    info = NIVELES_LPS.get(lpl) or {}
    w = info.get("malla_m")
    return float(w) if w else 20.0


def puntos_lado(length: float, spacing: float) -> list[float]:
    """Abscisas de 0 a `length` con tramos ≤ `spacing`, incluyendo extremos."""
    length = max(_f(length), 0.0)
    spacing = max(_f(spacing, 0.5), 0.5)
    if length <= 1e-9:
        return [0.0]
    n_seg = max(1, math.ceil(length / spacing - 1e-12))
    return [i * length / n_seg for i in range(n_seg + 1)]


def puntos_perimetro_rect(L: float, W: float, spacing: float) -> list[tuple[float, float]]:
    """Puntos en el perímetro, siempre las 4 esquinas, recorriendo CCW desde (0, 0)."""
    L = max(_f(L), 0.5)
    W = max(_f(W), 0.5)
    xs = puntos_lado(L, spacing)
    ys = puntos_lado(W, spacing)
    pts: list[tuple[float, float]] = []
    for x in xs:
        pts.append((x, 0.0))
    for y in ys[1:]:
        pts.append((L, y))
    for x in reversed(xs[:-1]):
        pts.append((x, W))
    for y in reversed(ys[1:-1]):
        pts.append((0.0, y))
    return pts


def unir_xy(*grupos: Iterable) -> list[tuple[float, float]]:
    uniq: list[tuple[float, float]] = []
    for grupo in grupos:
        for p in grupo or []:
            x, y = as_xy_one(p)
            if any(abs(x - a) < 0.05 and abs(y - b) < 0.05 for a, b in uniq):
                continue
            uniq.append((x, y))
    return uniq


def as_xy_one(p: Any) -> tuple[float, float]:
    if isinstance(p, dict):
        return (_f(p.get("x")), _f(p.get("y")))
    if isinstance(p, (list, tuple)) and len(p) >= 2:
        return (_f(p[0]), _f(p[1]))
    return (0.0, 0.0)


def as_xy(raw: Iterable | None) -> list[tuple[float, float]]:
    return [as_xy_one(p) for p in (raw or [])]


def xy_json(pts: Iterable[tuple[float, float]]) -> list[dict[str, float]]:
    return [{"x": round(x, 4), "y": round(y, 4)} for x, y in pts]


def nota_bajantes(lpl: str, n: int, spacing: float, L: float, W: float) -> str:
    tabla = {"I": 10, "II": 10, "III": 15, "IV": 20}
    s_max = tabla.get(lpl, 20)
    return (
        f"{n} bajantes en fachada, una en cada esquina y el resto con tramos de hasta {spacing:.0f} m "
        f"(IEC 62305-3:2010 Tabla 4 / NTC 4552-3: clase {lpl} = {s_max} m max.). "
        f"Perímetro de fachada {2.0 * (L + W):.1f} m. "
        "Las cajas de inspección van en cada bajante. 20 m entre bajantes solo aplica a clase IV."
    )


def posiciones_puntas(
    geo: dict,
    L: float,
    W: float,
    metodo_id: str | None = None,
    spacing: float | None = None,
) -> list[tuple[float, float]]:
    """Puntas: perímetro completo (mixto/puntas) o esquinas (malla); + cumbrera y salientes."""
    metodo_id = metodo_id or geo.get("metodo") or "mixto"
    s = spacing if spacing else _f(geo.get("espaciamiento_puntas_m") or geo.get("w_malla"), 15.0)
    if metodo_id == "hilos":
        pts: list[tuple[float, float]] = []
        for ln in geo.get("planta_lineas") or []:
            if (ln.get("k") or "") == "hilo":
                pts.append((_f(ln.get("x1")), _f(ln.get("y1"))))
                pts.append((_f(ln.get("x2")), _f(ln.get("y2"))))
        if not pts:
            pts = puntos_perimetro_rect(L, W, s)
    elif metodo_id == "malla":
        pts = [(0.0, 0.0), (L, 0.0), (L, W), (0.0, W)]
    else:
        pts = list(puntos_perimetro_rect(L, W, s))
        for ln in geo.get("planta_lineas") or []:
            if (ln.get("k") or "") in ("cumbrera", "limatesa"):
                pts.append((_f(ln.get("x1")), _f(ln.get("y1"))))
                pts.append((_f(ln.get("x2")), _f(ln.get("y2"))))
    n_sal = int(geo.get("n_salientes") or 0)
    h_sal = _f(geo.get("h_saliente_m"))
    extra = []
    if n_sal and h_sal > 0.3:
        for i in range(n_sal):
            t = (i + 1) / (n_sal + 1)
            extra.append((L * t, W * 0.5))
    return unir_xy(pts, extra)
