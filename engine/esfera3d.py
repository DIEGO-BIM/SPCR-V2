"""Esferas rodantes 3D e incidencia sobre el edificio — IEC 62305-3 Anexo A.

La esfera de radio R se apoya en captores (y el suelo). Solo se conserva la
porción que cuelga entre apoyos o que roza el edificio; el resto se descarta.
Cada cara de cubierta y fachada se clasifica como protegida o expuesta.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Iterable

from .cortes import esfera_entre_puntas, esfera_suelo, z_cubierta
from .layout import as_xy, posiciones_puntas as _puntas_layout

Vec = tuple[float, float, float]
Face = tuple[Vec, ...]
OPACIDAD_PROTEGIDA = 0.20


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a: Vec) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _dist(a: Vec, b: Vec) -> float:
    return _len(_sub(a, b))


def _norm(a: Vec) -> Vec:
    L = _len(a)
    if L < 1e-15:
        return (0.0, 0.0, 1.0)
    return (a[0] / L, a[1] / L, a[2] / L)


def _centroid(face: Face) -> Vec:
    n = len(face) or 1
    return (sum(p[0] for p in face) / n, sum(p[1] for p in face) / n, sum(p[2] for p in face) / n)


def _puntas_xy(geo: dict, L: float, W: float) -> list[tuple[float, float]]:
    stored = as_xy(geo.get("puntas_xy"))
    if stored:
        return stored
    return _puntas_layout(geo, L, W)


def _zfun(geo: dict) -> Callable[[float, float], float]:
    def z(x: float, y: float) -> float:
        return z_cubierta(geo, x, y)

    return z


def _dentro(x: float, y: float, z: float, L: float, W: float, zfun, eps: float = 0.04) -> bool:
    if x < eps or y < eps or x > L - eps or y > W - eps:
        return False
    if z < eps:
        return False
    return z < zfun(x, y) - eps


def _dist_piel(p: Vec, L: float, W: float, zfun) -> float:
    """Distancia al contorno del prisma (fachadas, cubierta, suelo)."""
    x, y, z = p
    dx = 0.0 if 0.0 <= x <= L else min(abs(x), abs(x - L))
    dy = 0.0 if 0.0 <= y <= W else min(abs(y), abs(y - W))
    dxy = math.hypot(dx, dy)
    xr = min(max(x, 0.0), L)
    yr = min(max(y, 0.0), W)
    zr = zfun(xr, yr)
    if 0.0 <= x <= L and 0.0 <= y <= W:
        if z > zr:
            return z - zr
        if z < 0.0:
            return -z
        return min(x, L - x, y, W - y, z, max(zr - z, 0.0))
    if z < 0.0:
        return math.hypot(dxy, z)
    if z > zr:
        return math.hypot(dxy, z - zr)
    return dxy


def _basis(n: Vec) -> tuple[Vec, Vec, Vec]:
    n = _norm(n)
    ref = (1.0, 0.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    t = _norm(_cross(n, ref))
    b = _cross(n, t)
    return n, t, b


def _dirs_salida(n_out: Vec) -> list[Vec]:
    n, t, b = _basis(n_out)
    dirs = [n]
    for ang, k in ((22.0, 6), (48.0, 8)):
        ca = math.cos(math.radians(ang))
        sa = math.sin(math.radians(ang))
        for i in range(k):
            th = 2.0 * math.pi * i / k
            ct, st = math.cos(th), math.sin(th)
            dirs.append(
                _norm(
                    (
                        ca * n[0] + sa * (ct * t[0] + st * b[0]),
                        ca * n[1] + sa * (ct * t[1] + st * b[1]),
                        ca * n[2] + sa * (ct * t[2] + st * b[2]),
                    )
                )
            )
    return dirs


def _normal_cubierta(geo: dict, x: float, y: float, L: float, W: float, zfun) -> Vec:
    e = min(0.25, max(L, W) * 0.02, L * 0.4, W * 0.4)
    zx = zfun(min(L, x + e), y) - zfun(max(0.0, x - e), y)
    zy = zfun(x, min(W, y + e)) - zfun(x, max(0.0, y - e))
    dx = (min(L, x + e) - max(0.0, x - e)) or 1.0
    dy = (min(W, y + e) - max(0.0, y - e)) or 1.0
    return _norm((-zx / dx, -zy / dy, 1.0))


def punto_protegido(
    P: Vec,
    terminals: list[Vec],
    R: float,
    L: float,
    W: float,
    zfun,
    n_out: Vec,
) -> bool:
    """True si ninguna esfera de radio R toca P sin chocar un captor o el suelo."""
    R = max(R, 0.5)
    for n in _dirs_salida(n_out):
        C = _add(P, _mul(n, R))
        if C[2] < R - 1e-4:
            continue
        if _dentro(C[0], C[1], C[2], L, W, zfun, eps=0.08):
            continue
        if any(_dist(C, T) < R - 1e-3 for T in terminals):
            continue
        return False
    return True


def _circuncirculo(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]):
    ax, ay = a
    bx, by = b
    cx, cy = c
    d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-16:
        return None
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
    uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
    r2 = (ax - ux) ** 2 + (ay - uy) ** 2
    return ux, uy, r2


def delaunay_xy(pts: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    n = len(pts)
    if n < 3:
        return []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)
    dmax = max(maxx - minx, maxy - miny, 1.0) * 4.0
    midx, midy = (minx + maxx) * 0.5, (miny + maxy) * 0.5
    verts = list(pts) + [
        (midx - 2 * dmax, midy - dmax),
        (midx, midy + 2 * dmax),
        (midx + 2 * dmax, midy - dmax),
    ]
    tris: list[tuple[int, int, int]] = [(n, n + 1, n + 2)]
    for i in range(n):
        px, py = verts[i]
        malos: list[tuple[int, int, int]] = []
        for t in tris:
            cc = _circuncirculo(verts[t[0]], verts[t[1]], verts[t[2]])
            if cc and (px - cc[0]) ** 2 + (py - cc[1]) ** 2 <= cc[2] + 1e-10:
                malos.append(t)
        borde: dict[tuple[int, int], int] = {}
        for a, b, c in malos:
            for e in ((a, b), (b, c), (c, a)):
                key = (e[0], e[1]) if e[0] < e[1] else (e[1], e[0])
                borde[key] = borde.get(key, 0) + 1
        malos_set = set(malos)
        tris = [t for t in tris if t not in malos_set]
        for (a, b), cnt in borde.items():
            if cnt == 1:
                tris.append((a, b, i))
    return [t for t in tris if t[0] < n and t[1] < n and t[2] < n]


def _centro_esfera_3pts(a: Vec, b: Vec, c: Vec, R: float) -> Vec | None:
    ab, ac = _sub(b, a), _sub(c, a)
    n = _cross(ab, ac)
    n2 = _dot(n, n)
    if n2 < 1e-14:
        return None
    to = _add(_mul(_cross(n, ab), _dot(ac, ac)), _mul(_cross(ac, n), _dot(ab, ab)))
    o = _add(a, _mul(to, 1.0 / (2.0 * n2)))
    r = _dist(o, a)
    if r > R + 1e-6:
        return None
    nn = _norm(n)
    if nn[2] < 0:
        nn = _mul(nn, -1.0)
    h = math.sqrt(max(R * R - r * r, 0.0))
    up, dn = _add(o, _mul(nn, h)), _sub(o, _mul(nn, h))
    return up if up[2] >= dn[2] else dn


def _tess_esferico(C: Vec, R: float, a: Vec, b: Vec, c: Vec, n: int = 6) -> list[Face]:
    ua, ub, uc = _norm(_sub(a, C)), _norm(_sub(b, C)), _norm(_sub(c, C))
    pts: list[Vec] = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            k = n - i - j
            pts.append(_add(C, _mul(_norm(_add(_add(_mul(ua, k), _mul(ub, j)), _mul(uc, i))), R)))

    def idx(i: int, j: int) -> int:
        return i * (2 * n + 3 - i) // 2 + j

    faces: list[Face] = []
    for i in range(n):
        for j in range(n - i):
            p = pts[idx(i, j)]
            q = pts[idx(i, j + 1)]
            r = pts[idx(i + 1, j)]
            faces.append((p, q, r))
            if j < n - i - 1:
                faces.append((q, pts[idx(i + 1, j + 1)], r))
    return faces


def _filtra_caras(
    faces: Iterable[Face],
    L: float,
    W: float,
    zfun,
    *,
    piel: float | None = None,
    extra=None,
) -> list[Face]:
    out: list[Face] = []
    for f in faces:
        g = _centroid(f)
        if g[2] < -0.02:
            continue
        if _dentro(g[0], g[1], g[2], L, W, zfun, eps=0.03):
            continue
        if piel is not None and _dist_piel(g, L, W, zfun) > piel:
            continue
        if extra and not extra(g, f):
            continue
        out.append(f)
    return out


def _soportes(geo: dict, L: float, W: float, zfun) -> list[Vec]:
    hp = max(_f(geo.get("h_punta"), 1.0), 0.0)
    pts: list[Vec] = []

    def add(x: float, y: float, z: float) -> None:
        if any(_dist((x, y, z), q) < 0.35 for q in pts):
            return
        pts.append((x, y, z))

    for t in geo.get("torres") or []:
        add(_f(t.get("x")), _f(t.get("y")), _f(t.get("z_punta") or t.get("h"), 20.0))
    for x, y in _puntas_xy(geo, L, W):
        zt = None
        for t in geo.get("torres") or []:
            if abs(_f(t.get("x")) - x) < 0.4 and abs(_f(t.get("y")) - y) < 0.4:
                zt = _f(t.get("z_punta") or t.get("h"))
                break
        add(x, y, zt if zt is not None else zfun(x, y) + hp)
    for ln in geo.get("planta_lineas") or []:
        for x, y in ((_f(ln.get("x1")), _f(ln.get("y1"))), (_f(ln.get("x2")), _f(ln.get("y2")))):
            add(x, y, zfun(x, y))
    if len(pts) < 3:
        Ha = _f(geo.get("H_alero") or geo.get("H"), 8.0)
        for x, y in ((0.0, 0.0), (L, 0.0), (L, W), (0.0, W)):
            add(x, y, zfun(x, y) if zfun(x, y) > 0.2 else Ha)
    return pts


def _unicos_xy(soportes: list[Vec]) -> list[Vec]:
    by: dict[tuple[float, float], Vec] = {}
    for p in soportes:
        key = (round(p[0], 2), round(p[1], 2))
        if key not in by or p[2] > by[key][2]:
            by[key] = p
    return list(by.values())


def _centro_par_vertical(p1: Vec, p2: Vec, R: float) -> Vec | None:
    d = _dist(p1, p2)
    if d < 1e-4 or d > 2.0 * R - 1e-8:
        return None
    mid = ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5, (p1[2] + p2[2]) * 0.5)
    chord = _norm(_sub(p2, p1))
    lateral = _cross(chord, (0.0, 0.0, 1.0))
    if _len(lateral) < 1e-9:
        lateral = (1.0, 0.0, 0.0)
    up = _norm(_cross(lateral, chord))
    if up[2] < 0:
        up = _mul(up, -1.0)
    h = math.sqrt(max(R * R - (d * 0.5) ** 2, 0.0))
    return _add(mid, _mul(up, h))


def _porcion_par(p1: Vec, p2: Vec, R: float) -> list[Face]:
    C = _centro_par_vertical(p1, p2, R)
    if C is None:
        return []
    mid = ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5, (p1[2] + p2[2]) * 0.5)
    toward = _norm(_sub(mid, C))
    sag = _add(C, _mul(toward, R))
    return _tess_esferico(C, R, p1, p2, sag, n=5)


def _porciones_entre_captors(soportes: list[Vec], R: float, L: float, W: float, zfun) -> list[Face]:
    soportes = _unicos_xy(soportes)
    faces: list[Face] = []
    xy = [(p[0], p[1]) for p in soportes]
    tris = delaunay_xy(xy)
    cubiertos: set[tuple[int, int]] = set()
    aristas: set[tuple[int, int]] = set()
    for i, j, k in tris:
        for e in ((i, j), (j, k), (k, i)):
            aristas.add((e[0], e[1]) if e[0] < e[1] else (e[1], e[0]))
        a, b, c = soportes[i], soportes[j], soportes[k]
        C = _centro_esfera_3pts(a, b, c, R)
        if C is None:
            continue
        faces.extend(_tess_esferico(C, R, a, b, c, n=6))
        for e in ((i, j), (j, k), (k, i)):
            cubiertos.add((e[0], e[1]) if e[0] < e[1] else (e[1], e[0]))
    for i, j in aristas - cubiertos:
        faces.extend(_porcion_par(soportes[i], soportes[j], R))
    if not tris and len(soportes) == 2:
        faces.extend(_porcion_par(soportes[0], soportes[1], R))
    return _filtra_caras(faces, L, W, zfun)


def _pt_esfera(C: Vec, R: float, phi: float, th: float) -> Vec:
    s, c = math.sin(phi), math.cos(phi)
    return (C[0] + R * s * math.cos(th), C[1] + R * s * math.sin(th), C[2] + R * c)


def _r_proteccion_piso(h: float, R: float) -> float:
    """Radio de la esfera en z=0 (IEC 62305-3 Anexo B): sqrt(h·(2R−h))."""
    if h <= 1e-6 or h >= 2.0 * R - 1e-6:
        return 0.0
    return math.sqrt(h * (2.0 * R - h))


def _sector_hasta_piso(T: Vec, C: Vec, R: float, th0: float, th1: float) -> list[Face]:
    """Casquete desde el captor hasta el piso (tangente z=0), solo el sector angular dado."""
    v = _sub(T, C)
    n = _len(v)
    if n < 1e-6 or R < 0.5:
        return []
    phi_t = math.acos(max(-1.0, min(1.0, v[2] / n)))
    phi_g = math.pi
    if phi_g - phi_t < 0.04:
        return []
    dth = (th1 - th0) % (2.0 * math.pi)
    if dth < 0.05:
        dth = math.pi / 2.0
    n_ph = 10
    n_th = max(6, int(round(10.0 * dth / (math.pi / 2.0))))
    faces: list[Face] = []
    for i in range(n_ph):
        p0 = phi_t + (phi_g - phi_t) * i / n_ph
        p1 = phi_t + (phi_g - phi_t) * (i + 1) / n_ph
        for j in range(n_th):
            a0 = th0 + dth * j / n_th
            a1 = th0 + dth * (j + 1) / n_th
            faces.append(
                (
                    _pt_esfera(C, R, p0, a0),
                    _pt_esfera(C, R, p0, a1),
                    _pt_esfera(C, R, p1, a1),
                    _pt_esfera(C, R, p1, a0),
                )
            )
    return faces


def _thetas_esquina(lx: float, ly: float) -> tuple[float, float]:
    """Sector de 90° hacia el edificio, desde el centro exterior de la esquina."""
    tx = 0.0 if lx < 0 else math.pi
    ty = math.pi / 2.0 if ly < 0 else -math.pi / 2.0
    d = (ty - tx) % (2.0 * math.pi)
    if d > math.pi:
        tx, ty = ty, tx
        d = (ty - tx) % (2.0 * math.pi)
    return tx, tx + d


def _centro_suelo(x: float, y: float, z_tip: float, R: float, ox: float, oy: float) -> Vec:
    _, cz = esfera_suelo(0.0, z_tip, R, -1.0)
    off = math.sqrt(max(2.0 * R * z_tip - z_tip * z_tip, 0.0)) if z_tip < 2.0 * R else R
    n = math.hypot(ox, oy) or 1.0
    return (x + ox * off / n, y + oy * off / n, cz)


def _disco_piso(cx: float, cy: float, radio: float, L: float, W: float, n: int = 28, zfun=None) -> tuple[list[Face], list[Vec]]:
    """Área en el piso (z=0) de la esfera: disco recortado fuera del prisma + contorno."""
    if radio < 0.15:
        return [], []
    anillo = [(cx + radio * math.cos(2 * math.pi * i / n), cy + radio * math.sin(2 * math.pi * i / n), 0.0) for i in range(n)]
    faces: list[Face] = []
    for i in range(n):
        a = anillo[i]
        b = anillo[(i + 1) % n]
        g = ((a[0] + b[0] + cx) / 3.0, (a[1] + b[1] + cy) / 3.0, 0.0)
        # Interior de un prisma macizo: no dibujar. En estadio la cancha es hueca (zfun ≈ 0).
        if 0.05 < g[0] < L - 0.05 and 0.05 < g[1] < W - 0.05:
            z_sup = zfun(g[0], g[1]) if zfun is not None else 1.0
            if z_sup > 0.35:
                continue
        faces.append(((cx, cy, 0.0), a, b))
    return faces, anillo


def _porciones_hasta_piso(
    soportes: list[Vec],
    R: float,
    L: float,
    W: float,
    zfun,
) -> tuple[list[Face], list[list[Vec]]]:
    """Esferas tangentes al piso en esquinas y fachadas + área de contacto en z=0."""
    faces: list[Face] = []
    contornos: list[list[Vec]] = []
    usados: set[tuple[float, float]] = set()

    def marcar(x: float, y: float) -> None:
        usados.add((round(x, 1), round(y, 1)))

    esquinas = ((0.0, 0.0, -1.0, -1.0), (L, 0.0, 1.0, -1.0), (L, W, 1.0, 1.0), (0.0, W, -1.0, 1.0))
    for x, y, lx, ly in esquinas:
        z_tip = max((p[2] for p in soportes if abs(p[0] - x) < 0.6 and abs(p[1] - y) < 0.6), default=zfun(x, y))
        T = (x, y, z_tip)
        C = _centro_suelo(x, y, z_tip, R, lx, ly)
        th0, th1 = _thetas_esquina(lx, ly)
        faces.extend(_sector_hasta_piso(T, C, R, th0, th1))
        r_p = _r_proteccion_piso(z_tip, R)
        disc, anillo = _disco_piso(x, y, r_p, L, W, zfun=zfun)
        faces.extend(disc)
        if anillo:
            contornos.append(anillo)
        marcar(x, y)

    for T in soportes:
        x, y, z_tip = T
        key = (round(x, 1), round(y, 1))
        if key in usados:
            continue
        ox = -1.0 if x < 0.45 else (1.0 if x > L - 0.45 else 0.0)
        oy = -1.0 if y < 0.45 else (1.0 if y > W - 0.45 else 0.0)
        if ox == 0.0 and oy == 0.0:
            continue
        C = _centro_suelo(x, y, z_tip, R, ox, oy)
        th_in = math.atan2(-oy, -ox) if (ox or oy) else 0.0
        # Si el outward es axial, el sector mira al edificio (±35°).
        if ox != 0.0 and oy != 0.0:
            continue
        faces.extend(_sector_hasta_piso(T, C, R, th_in - 0.60, th_in + 0.60))
        r_p = _r_proteccion_piso(z_tip, R)
        disc, anillo = _disco_piso(x, y, r_p, L, W, zfun=zfun)
        faces.extend(disc)
        if anillo:
            contornos.append(anillo)
        marcar(x, y)

    return _filtra_caras(faces, L, W, zfun), contornos


def _paso(L: float, W: float) -> float:
    area = max(L * W, 1.0)
    if area > 6000:
        return max(5.0, min(L, W) / 18.0)
    return max(1.1, min(L, W, 12.0) / 10.0)


def _malla_cubierta(L: float, W: float, zfun, paso: float) -> list[Face]:
    nx = max(2, int(math.ceil(L / paso)))
    ny = max(2, int(math.ceil(W / paso)))
    dx, dy = L / nx, W / ny
    faces: list[Face] = []
    for i in range(nx):
        for j in range(ny):
            x0, y0 = i * dx, j * dy
            x1, y1 = x0 + dx, y0 + dy
            faces.append(
                (
                    (x0, y0, zfun(x0, y0)),
                    (x1, y0, zfun(x1, y0)),
                    (x1, y1, zfun(x1, y1)),
                    (x0, y1, zfun(x0, y1)),
                )
            )
    return faces


def _malla_fachadas(L: float, W: float, zfun, paso: float) -> list[tuple[Face, Vec]]:
    """Caras de muro + normal hacia el aire."""
    out: list[tuple[Face, Vec]] = []

    def franja(u0, u1, npts, mk, n_out: Vec):
        for i in range(npts):
            t0 = i / npts
            t1 = (i + 1) / npts
            a, b = mk(u0 + (u1 - u0) * t0), mk(u0 + (u1 - u0) * t1)
            (x0, y0), (x1, y1) = a, b
            z0a, z0b = 0.0, 0.0
            z1a, z1b = zfun(x0, y0), zfun(x1, y1)
            nz = max(4, int(math.ceil(max(z1a, z1b, 1.0) / paso)))
            for k in range(nz):
                s0, s1 = k / nz, (k + 1) / nz
                p00 = (x0, y0, z0a + (z1a - z0a) * s0)
                p10 = (x1, y1, z0b + (z1b - z0b) * s0)
                p11 = (x1, y1, z0b + (z1b - z0b) * s1)
                p01 = (x0, y0, z0a + (z1a - z0a) * s1)
                out.append(((p00, p10, p11, p01), n_out))

    n = max(4, int(math.ceil(L / paso)))
    m = max(4, int(math.ceil(W / paso)))
    franja(0.0, L, n, lambda x: (x, 0.0), (0.0, -1.0, 0.0))
    franja(0.0, L, n, lambda x: (x, W), (0.0, 1.0, 0.0))
    franja(0.0, W, m, lambda y: (0.0, y), (-1.0, 0.0, 0.0))
    franja(0.0, W, m, lambda y: (L, y), (1.0, 0.0, 0.0))
    return out


def _aristas_edificio(L: float, W: float, zfun) -> list[tuple[Vec, Vec]]:
    segs = [
        ((0.0, 0.0, 0.0), (L, 0.0, 0.0)),
        ((L, 0.0, 0.0), (L, W, 0.0)),
        ((L, W, 0.0), (0.0, W, 0.0)),
        ((0.0, W, 0.0), (0.0, 0.0, 0.0)),
    ]
    for x, y in ((0.0, 0.0), (L, 0.0), (L, W), (0.0, W)):
        segs.append(((x, y, 0.0), (x, y, zfun(x, y))))
    segs += [
        ((0.0, 0.0, zfun(0.0, 0.0)), (L, 0.0, zfun(L, 0.0))),
        ((L, 0.0, zfun(L, 0.0)), (L, W, zfun(L, W))),
        ((L, W, zfun(L, W)), (0.0, W, zfun(0.0, W))),
        ((0.0, W, zfun(0.0, W)), (0.0, 0.0, zfun(0.0, 0.0))),
    ]
    return segs


def modelo_esferas_3d(res: dict[str, Any]) -> dict[str, Any]:
    """Inventario de caras 3D: edificio, protegido/expuesto y porciones de esfera."""
    lps = res.get("lps") or {}
    geo = lps.get("geo") or {}
    ent = res.get("entrada") or {}
    L = _f(geo.get("L") or ent.get("L"))
    W = _f(geo.get("W") or ent.get("W"))
    if L <= 0 or W <= 0:
        raise ValueError("Indique L y W para el modelo 3D.")
    zfun = _zfun(geo)
    R = _f(geo.get("radio_esfera"), 30.0) or 30.0
    Ha = _f(geo.get("H_alero") or geo.get("H") or ent.get("H"), 8.0)
    Hmax = _f(geo.get("H_max") or geo.get("H") or Ha)
    hp = max(_f(geo.get("h_punta"), 1.0), 0.0)
    soportes = _soportes(geo, L, W, zfun)
    paso = _paso(L, W)

    prot: list[Face] = []
    exp: list[Face] = []
    for face in _malla_cubierta(L, W, zfun, paso):
        g = _centroid(face)
        n = _normal_cubierta(geo, g[0], g[1], L, W, zfun)
        if punto_protegido(g, soportes, R, L, W, zfun, n):
            prot.append(face)
        else:
            exp.append(face)
    for face, n_out in _malla_fachadas(L, W, zfun, paso):
        g = _centroid(face)
        if punto_protegido(g, soportes, R, L, W, zfun, n_out):
            prot.append(face)
        else:
            exp.append(face)

    esferas = _porciones_entre_captors(soportes, R, L, W, zfun)
    hasta_piso, contornos_piso = _porciones_hasta_piso(soportes, R, L, W, zfun)
    esferas += hasta_piso

    malla_lin = []
    for ln in geo.get("planta_lineas") or []:
        x1, y1 = _f(ln.get("x1")), _f(ln.get("y1"))
        x2, y2 = _f(ln.get("x2")), _f(ln.get("y2"))
        malla_lin.append(((x1, y1, zfun(x1, y1)), (x2, y2, zfun(x2, y2)), ln.get("k") or "malla"))

    puntas = []
    vistos = set()
    for t in geo.get("torres") or []:
        tx, ty = _f(t.get("x")), _f(t.get("y"))
        zt = _f(t.get("z_punta") or t.get("h"), 20.0)
        puntas.append(((tx, ty, 0.0), (tx, ty, zt)))
        vistos.add((round(tx, 2), round(ty, 2)))
    for x, y in _puntas_xy(geo, L, W):
        if (round(x, 2), round(y, 2)) in vistos:
            continue
        z0 = zfun(x, y)
        puntas.append(((x, y, z0), (x, y, z0 + hp)))

    mar = 3.0
    return {
        "L": L,
        "W": W,
        "H_alero": Ha,
        "H_max": Hmax,
        "R": R,
        "opacidad_protegida": OPACIDAD_PROTEGIDA,
        "protegidas": prot,
        "expuestas": exp,
        "esferas": esferas,
        "aristas": _aristas_edificio(L, W, zfun),
        "malla": malla_lin,
        "puntas": puntas,
        "suelo": (-mar, -mar, L + mar, W + mar),
        "piso_contornos": contornos_piso,
        "n_prot": len(prot),
        "n_exp": len(exp),
        "n_esfera": len(esferas),
        "n_soportes": len(soportes),
        "n_piso": len(contornos_piso),
    }
