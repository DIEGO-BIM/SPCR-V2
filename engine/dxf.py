"""Plano SPCR en DXF (AutoCAD) — IEC 62305-3.

DXF R12 ASCII, unidades en metros, origen en una esquina de la planta.
Sin dependencias externas: lo abre AutoCAD, BricsCAD, DraftSight, LibreCAD.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable

from .cortes import (
    beta_en,
    esfera_suelo,
    esfera_techo,
    par_puntas_critico,
    perfiles_cortes,
    puntas_en_corte,
    z_perfil,
)
from .layout import as_xy, posiciones_puntas as _puntas_layout, puntos_perimetro_rect

# RGB 0–255. Opacidad 0–1 (1 = opaco). 440 DXF: 0x02000000 | round(opacity*255).
_RGB = {
    "prot": (32, 180, 110),
    "exp": (210, 72, 48),
    "esfera": (48, 148, 214),
    "edificio": (150, 156, 164),
    "suelo": (120, 126, 132),
    "punta": (230, 190, 70),
    "malla": (220, 110, 40),
}


def _true_color(rgb: tuple[int, int, int]) -> int:
    return (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]


def _dxf_alpha(opacidad: float) -> int:
    a = max(0, min(255, int(round(max(0.0, min(1.0, opacidad)) * 255.0))))
    return 0x02000000 | a


LAYERS = [
    # nombre, color ACI, tipo
    ("SPCR-EDIFICIO", 8, "CONTINUOUS"),
    ("SPCR-MALLA", 30, "CONTINUOUS"),
    ("SPCR-CUMBRERA", 1, "CONTINUOUS"),
    ("SPCR-ALERO", 51, "CONTINUOUS"),
    ("SPCR-HASTIAL", 40, "CONTINUOUS"),
    ("SPCR-LIMATESA", 6, "CONTINUOUS"),
    ("SPCR-HILO", 4, "CONTINUOUS"),
    ("SPCR-BAJANTE", 3, "CONTINUOUS"),
    ("SPCR-PUNTA", 2, "CONTINUOUS"),
    ("SPCR-ANILLO", 8, "DASHED"),
    ("SPCR-COTAS", 7, "CONTINUOUS"),
    ("SPCR-TEXTOS", 7, "CONTINUOUS"),
    ("SPCR-ALZADO", 5, "CONTINUOUS"),
    ("SPCR-CORTE", 6, "CONTINUOUS"),
    ("SPCR-ESFERA", 4, "DASHED"),
    ("SPCR-SUELO", 8, "CONTINUOUS"),
    ("SPCR-ROTULO", 7, "CONTINUOUS"),
    ("SPCR-CANCHA", 3, "CONTINUOUS"),
    ("SPCR-GRADERIA", 8, "CONTINUOUS"),
    ("SPCR-TORRE", 2, "CONTINUOUS"),
    ("SPCR-PROT-R", 4, "DASHED"),
]

LAYERS_3D = [
    ("SPCR-EDIFICIO", 8, "CONTINUOUS"),
    ("SPCR-SUELO", 8, "CONTINUOUS"),
    ("SPCR-PROT", 3, "CONTINUOUS"),
    ("SPCR-EXPUESTO", 1, "CONTINUOUS"),
    ("SPCR-ESFERA", 4, "CONTINUOUS"),
    ("SPCR-PISO", 6, "CONTINUOUS"),
    ("SPCR-MALLA", 30, "CONTINUOUS"),
    ("SPCR-PUNTA", 2, "CONTINUOUS"),
    ("SPCR-BAJANTE", 3, "CONTINUOUS"),
    ("SPCR-TEXTOS", 7, "CONTINUOUS"),
    ("SPCR-ORIGEN", 2, "CONTINUOUS"),
]

KIND_LAYER = {
    "malla": "SPCR-MALLA",
    "alero": "SPCR-ALERO",
    "cumbrera": "SPCR-CUMBRERA",
    "hastial": "SPCR-HASTIAL",
    "limatesa": "SPCR-LIMATESA",
    "hilo": "SPCR-HILO",
}


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _txt(s: Any) -> str:
    t = str(s if s is not None else "")
    t = t.replace("\r", " ").replace("\n", " ").replace(";", ",")
    return t[:250]


def posiciones_bajantes(L: float, W: float, n: int | None = None, spacing: float | None = None, xy=None) -> list[tuple[float, float]]:
    stored = as_xy(xy)
    if stored:
        return stored
    if spacing and spacing > 0:
        return puntos_perimetro_rect(L, W, spacing)
    if n and int(n) > 0:
        return puntos_perimetro_rect(L, W, max(2.0 * (L + W) / max(int(n), 1), 0.5))
    return puntos_perimetro_rect(L, W, 20.0)


class _Dxf:
    def __init__(self, layers: list | None = None, ac1015: bool = False) -> None:
        self._e: list[str] = []
        self._layers = layers if layers is not None else LAYERS
        self._ext = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]
        self._ac1015 = ac1015
        self._hid = 0x40

    def _handle(self) -> str:
        self._hid += 1
        return format(self._hid, "X")

    def _ent(self, kind: str) -> list[Any]:
        pairs: list[Any] = [0, kind]
        if self._ac1015:
            pairs += [5, self._handle()]
        return pairs

    def _touch(self, x: float, y: float, z: float = 0.0) -> None:
        e = self._ext
        if x < e[0]:
            e[0] = x
        if y < e[1]:
            e[1] = y
        if z < e[2]:
            e[2] = z
        if x > e[3]:
            e[3] = x
        if y > e[4]:
            e[4] = y
        if z > e[5]:
            e[5] = z

    def _p(self, *pairs: Any) -> None:
        for i in range(0, len(pairs), 2):
            self._e.append(str(pairs[i]))
            self._e.append(str(pairs[i + 1]))

    def line(self, layer: str, x1: float, y1: float, x2: float, y2: float, z1: float = 0.0, z2: float = 0.0) -> None:
        self._touch(x1, y1, z1)
        self._touch(x2, y2, z2)
        self._p(
            *self._ent("LINE"), 8, layer,
            10, f"{x1:.4f}", 20, f"{y1:.4f}", 30, f"{z1:.4f}",
            11, f"{x2:.4f}", 21, f"{y2:.4f}", 31, f"{z2:.4f}",
        )

    def circle(self, layer: str, x: float, y: float, r: float, z: float = 0.0) -> None:
        if r <= 1e-9:
            return
        self._touch(x - r, y - r, z)
        self._touch(x + r, y + r, z)
        self._p(*self._ent("CIRCLE"), 8, layer, 10, f"{x:.4f}", 20, f"{y:.4f}", 30, f"{z:.4f}", 40, f"{r:.4f}")

    def point(self, layer: str, x: float, y: float, z: float = 0.0) -> None:
        self._touch(x, y, z)
        self._p(*self._ent("POINT"), 8, layer, 10, f"{x:.4f}", 20, f"{y:.4f}", 30, f"{z:.4f}")

    def arc(self, layer: str, x: float, y: float, r: float, a0: float, a1: float) -> None:
        if r <= 1e-9:
            return
        self._p(
            *self._ent("ARC"), 8, layer,
            10, f"{x:.4f}", 20, f"{y:.4f}", 30, "0.0",
            40, f"{r:.4f}", 50, f"{a0:.4f}", 51, f"{a1:.4f}",
        )

    def text(self, layer: str, x: float, y: float, h: float, s: str, rot: float = 0.0, z: float = 0.0) -> None:
        self._touch(x, y, z)
        extra: list[Any] = [7, "STANDARD"] if self._ac1015 else []
        self._p(
            *self._ent("TEXT"), 8, layer,
            10, f"{x:.4f}", 20, f"{y:.4f}", 30, f"{z:.4f}",
            40, f"{h:.4f}", 1, _txt(s), 50, f"{rot:.4f}", *extra,
        )

    def rect(self, layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
        self.line(layer, x0, y0, x1, y0)
        self.line(layer, x1, y0, x1, y1)
        self.line(layer, x1, y1, x0, y1)
        self.line(layer, x0, y1, x0, y0)

    def poly(self, layer: str, pts: Iterable[tuple[float, float]], closed: bool = False) -> None:
        seq = list(pts)
        if len(seq) < 2:
            return
        for i in range(len(seq) - 1):
            self.line(layer, seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1])
        if closed and len(seq) > 2:
            self.line(layer, seq[-1][0], seq[-1][1], seq[0][0], seq[0][1])

    def face3d(
        self,
        layer: str,
        pts: Iterable[tuple[float, float, float]],
        *,
        rgb: tuple[int, int, int] | None = None,
        opacidad: float = 1.0,
        aci: int | None = None,
    ) -> None:
        seq = list(pts)
        if len(seq) < 3:
            return
        a, b, c = seq[0], seq[1], seq[2]
        d = seq[3] if len(seq) > 3 else c
        for p in (a, b, c, d):
            self._touch(p[0], p[1], p[2])
        inv = 8 if len(seq) == 3 else 0
        pairs: list[Any] = [
            *self._ent("3DFACE"), 8, layer,
            10, f"{a[0]:.4f}", 20, f"{a[1]:.4f}", 30, f"{a[2]:.4f}",
            11, f"{b[0]:.4f}", 21, f"{b[1]:.4f}", 31, f"{b[2]:.4f}",
            12, f"{c[0]:.4f}", 22, f"{c[1]:.4f}", 32, f"{c[2]:.4f}",
            13, f"{d[0]:.4f}", 23, f"{d[1]:.4f}", 33, f"{d[2]:.4f}",
            70, inv,
        ]
        if aci is not None:
            pairs += [62, aci]
        # 420/440 en cada cara rompen DXF R12/2000 (AutoCAD pide Enter y deja el dibujo vacío).
        _ = rgb, opacidad
        self._p(*pairs)

    def dumps(self, isometric: bool = False) -> bytes:
        """DXF R12 (AC1009), el mismo formato que el plano 2D que AutoCAD 2024 sí abre."""
        e = self._ext
        if e[3] < e[0]:
            e = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        vh = max(e[3] - e[0], e[4] - e[1], e[5] - e[2], 8.0) * 1.5
        head = [
            "0", "SECTION", "2", "HEADER",
            "9", "$ACADVER", "1", "AC1009",
            "9", "$INSUNITS", "70", "6",
            "9", "$MEASUREMENT", "70", "1",
            "9", "$FILLMODE", "70", "1",
            "9", "$EXTMIN",
            "10", f"{e[0]:.4f}", "20", f"{e[1]:.4f}", "30", f"{e[2]:.4f}",
            "9", "$EXTMAX",
            "10", f"{e[3]:.4f}", "20", f"{e[4]:.4f}", "30", f"{e[5]:.4f}",
        ]
        if isometric:
            head += [
                "9", "$INSBASE", "10", "0.0", "20", "0.0", "30", "0.0",
                "9", "$UCSORG", "10", "0.0", "20", "0.0", "30", "0.0",
            ]
        head += ["0", "ENDSEC", "0", "SECTION", "2", "TABLES"]
        if isometric:
            head += [
                "0", "TABLE", "2", "VPORT", "70", "1",
                "0", "VPORT", "2", "*ACTIVE", "70", "0",
                "10", "0.0", "20", "0.0",
                "11", "1.0", "21", "1.0",
                "12", "0.0", "22", "0.0",
                "13", "0.0", "23", "0.0",
                "14", "10.0", "24", "10.0",
                "15", "10.0", "25", "10.0",
                "16", "-1.0", "26", "-1.0", "36", "1.0",
                "17", "0.0", "27", "0.0", "37", "0.0",
                "40", f"{vh:.4f}",
                "41", "1.4",
                "42", "50.0",
                "43", "0.0", "44", "0.0",
                "50", "0.0", "51", "0.0",
                "71", "0", "72", "100", "73", "1", "74", "3",
                "75", "0", "76", "0", "77", "0", "78", "0",
                "0", "ENDTAB",
            ]
        head += [
            "0", "TABLE", "2", "LTYPE", "70", "2",
            "0", "LTYPE", "2", "CONTINUOUS", "70", "0",
            "3", "Solid line", "72", "65", "73", "0", "40", "0.0",
            "0", "LTYPE", "2", "DASHED", "70", "0",
            "3", "Dashed", "72", "65", "73", "2", "40", "0.75",
            "49", "0.5", "49", "-0.25",
            "0", "ENDTAB",
            "0", "TABLE", "2", "LAYER", "70", str(len(self._layers)),
        ]
        layers: list[str] = []
        for row in self._layers:
            name, col, lt = row[0], row[1], row[2]
            layers += [
                "0", "LAYER", "2", name, "70", "0",
                "62", str(col), "6", lt,
            ]
        layers += ["0", "ENDTAB", "0", "ENDSEC"]
        body = ["0", "SECTION", "2", "ENTITIES", *self._e, "0", "ENDSEC", "0", "EOF"]
        raw = "\r\n".join(head + layers + body) + "\r\n"
        return raw.encode("cp1252", errors="replace")


def generar_dxf(res: dict[str, Any]) -> bytes:
    """Planta + alzado esquemático + rótulo a partir del resultado de analizar()."""
    d = _Dxf()
    idn = res.get("identificacion") or {}
    rsm = res.get("resumen") or {}
    lps = res.get("lps") or {}
    geo = lps.get("geo") or {}
    ent = res.get("entrada") or {}
    L = _f(geo.get("L") or ent.get("L"))
    W = _f(geo.get("W") or ent.get("W"))
    if L <= 0 or W <= 0:
        raise ValueError("Indique L y W para el plano.")

    # --- Planta: contorno ---
    st = geo.get("estadio") or {}
    if st.get("field"):
        f = st["field"]
        rec = st.get("recinto") or {"x0": 0, "y0": 0, "x1": L, "y1": W}
        d.rect("SPCR-EDIFICIO", rec.get("x0", 0), rec.get("y0", 0), rec.get("x1", L), rec.get("y1", W))
        d.rect("SPCR-CANCHA", f["x0"], f["y0"], f["x1"], f["y1"])
        d.text("SPCR-CANCHA", (f["x0"] + f["x1"]) / 2.0 - 4.0, (f["y0"] + f["y1"]) / 2.0, 1.1, "CANCHA")
        d.rect("SPCR-GRADERIA", rec.get("x0", 0), rec.get("y0", 0), rec.get("x1", L), rec.get("y1", W))
    else:
        d.rect("SPCR-EDIFICIO", 0, 0, L, W)

    lineas = list(geo.get("planta_lineas") or [])
    if lineas:
        for ln in lineas:
            layer = KIND_LAYER.get(ln.get("k") or "malla", "SPCR-MALLA")
            d.line(layer, _f(ln.get("x1")), _f(ln.get("y1")), _f(ln.get("x2")), _f(ln.get("y2")))
    elif lps.get("requerido"):
        nx = max(int(geo.get("n_x") or 2), 2)
        ny = max(int(geo.get("n_y") or 2), 2)
        for i in range(nx):
            x = 0 if nx == 1 else i * L / (nx - 1)
            d.line("SPCR-MALLA", x, 0, x, W)
        for j in range(ny):
            y = 0 if ny == 1 else j * W / (ny - 1)
            d.line("SPCR-MALLA", 0, y, L, y)

    # Anillo tipo B, 1 m fuera de la cimentación
    if lps.get("requerido"):
        d.rect("SPCR-ANILLO", -1.0, -1.0, L + 1.0, W + 1.0)

    baj = posiciones_bajantes(
        L, W,
        n=int(geo.get("n_bajantes") or 0),
        spacing=_f(geo.get("espaciamiento_bajantes_m"), 0.0) or None,
        xy=geo.get("bajantes_xy"),
    )
    for i, (x, y) in enumerate(baj, 1):
        d.circle("SPCR-BAJANTE", x, y, 0.28)
        dx = -0.9 if x < L / 2 else 0.35
        dy = -0.7 if y < W / 2 else 0.35
        d.text("SPCR-BAJANTE", x + dx, y + dy, 0.35, f"B{i}")

    puntas = posiciones_puntas(geo, L, W)
    hp = _f(geo.get("h_punta"), 1.0) or 1.0
    torres = geo.get("torres") or []
    torre_xy = {(round(_f(t.get("x")), 2), round(_f(t.get("y")), 2)) for t in torres}
    for i, (x, y) in enumerate(puntas, 1):
        if (round(x, 2), round(y, 2)) in torre_xy:
            continue
        d.circle("SPCR-PUNTA", x, y, 0.18)
        d.text("SPCR-PUNTA", x + 0.25, y + 0.25, 0.30, f"P{i}")

    R_esf = _f(geo.get("radio_esfera"), 30.0) or 30.0
    from .estadio import radio_proteccion_plano
    for t in torres:
        tx, ty = _f(t.get("x")), _f(t.get("y"))
        d.circle("SPCR-TORRE", tx, ty, 1.2)
        d.text("SPCR-TORRE", tx + 1.4, ty + 1.4, 0.55, f"{t.get('tag', 'T')} H={_f(t.get('h')):.0f} m")
        r0 = radio_proteccion_plano(_f(t.get("z_punta") or t.get("h")), 0.0, R_esf, bool(t.get("fuste", True)))
        if r0 > 1.0:
            d.circle("SPCR-PROT-R", tx, ty, r0)

    # Cotas de planta
    off = max(1.6, min(L, W) * 0.06)
    d.line("SPCR-COTAS", 0, -off, L, -off)
    d.line("SPCR-COTAS", 0, 0, 0, -off * 0.4)
    d.line("SPCR-COTAS", L, 0, L, -off * 0.4)
    d.text("SPCR-COTAS", L / 2 - 1.2, -off - 0.55, 0.45, f"L = {L:.2f} m")
    d.line("SPCR-COTAS", -off, 0, -off, W)
    d.line("SPCR-COTAS", 0, 0, -off * 0.4, 0)
    d.line("SPCR-COTAS", 0, W, -off * 0.4, W)
    d.text("SPCR-COTAS", -off - 0.55, W / 2 - 0.2, 0.45, f"W = {W:.2f} m", rot=90)

    d.text("SPCR-TEXTOS", 0, W + max(1.2, off), 0.55, "PLANTA SPCR — captacion IEC 62305-3")
    cub = geo.get("tipo_cubierta_nombre") or "Terraza plana"
    d.text("SPCR-TEXTOS", 0, W + max(1.2, off) + 0.7, 0.40, cub)

    R = _f(geo.get("radio_esfera"), 30.0) or 30.0
    Ha = _f(geo.get("H_alero") or geo.get("H") or ent.get("H"), 8.0)
    Hmax = _f(geo.get("H_max") or geo.get("H") or Ha)
    cortes = perfiles_cortes(geo, L, W)

    # Marcas de corte en planta
    d.line("SPCR-CORTE", L / 2.0, -1.1, L / 2.0, W + 1.1)
    d.text("SPCR-CORTE", L / 2.0 + 0.3, W + 1.3, 0.40, "A")
    d.text("SPCR-CORTE", L / 2.0 + 0.3, -1.6, 0.40, "A")
    d.line("SPCR-CORTE", -1.1, W / 2.0, L + 1.1, W / 2.0)
    d.text("SPCR-CORTE", L + 1.3, W / 2.0 + 0.3, 0.40, "B")
    d.text("SPCR-CORTE", -2.2, W / 2.0 + 0.3, 0.40, "B")

    # --- Corte frontal a la derecha (eje de pendiente) ---
    cf = cortes["frontal"]
    gap = max(12.0, 0.22 * L)
    ox_f = L + gap + R
    oy_f = 0.0
    _dibujar_corte(
        d, ox_f, oy_f, cf["span"], cf["perfil"], Ha, Hmax, hp, R,
        puntas_en_corte(puntas, geo, cf["eje_s"], cf["span"], hp),
        cf["nombre"],
    )

    # --- Corte lateral debajo de la planta ---
    cl = cortes["lateral"]
    alto_l = Hmax + hp + R + 4.0
    oy_l = -off - 4.0 - alto_l
    ox_l = R + 3.0
    _dibujar_corte(
        d, ox_l, oy_l, cl["span"], cl["perfil"], Ha, Hmax, hp, R,
        puntas_en_corte(puntas, geo, cl["eje_s"], cl["span"], hp),
        cl["nombre"],
    )

    x_max = max(L, ox_f + cf["span"] + R + 8.0, ox_l + cl["span"] + R + 8.0)
    y_min = oy_l - 1.5

    # --- Rótulo ---
    rx, ry = 0.0, y_min - 2.2
    rw, rh = max(x_max, 42.0), 10.2
    d.rect("SPCR-ROTULO", rx, ry - rh, rx + rw, ry)
    filas = [
        "PLANO DE APANTALLAMIENTO / SPCR  —  IEC 62305-3 / NTC 4552 / RETIE",
        f"Proyecto: {_txt(idn.get('nombre_proyecto') or '—')}    Cliente: {_txt(idn.get('nombre_cliente') or '—')}",
        f"Direccion: {_txt(idn.get('direccion') or '—')}    {_txt(idn.get('ciudad') or '')}",
        (
            f"LPL {rsm.get('lpl') or '—'}    malla {geo.get('w_malla') or '—'} m    "
            f"esfera R={R:.0f} m    "
            f"{geo.get('n_bajantes') or 0} bajantes    {len(puntas)} puntas"
        ),
        (
            f"Cubierta: {cub}    "
            + (f"pendiente {_f(geo.get('beta_deg')):.1f} deg    " if _f(geo.get("beta_deg")) else "")
            + f"H punta {hp:.2f} m    unidades: metros"
        ),
        f"Ingeniero: {_txt(idn.get('ingeniero') or '—')}    M.P. {_txt(idn.get('matricula_profesional') or '—')}    {datetime.now().strftime('%d/%m/%Y')}",
        "Cortes A-A frontal y B-B lateral de la envolvente. Esferas rodantes: suelo, techo y entre puntas (IEC 62305-3 Anexo A).",
        "Capas: SPCR-MALLA / CUMBRERA / CORTE / ESFERA / BAJANTE / PUNTA / ANILLO. Superponer al plano de cubierta.",
        "Esquema de diseno (no sustituye el plano de taller ni la firma profesional).",
    ]
    for i, linea in enumerate(filas):
        h = 0.42 if i == 0 else 0.32
        d.text("SPCR-ROTULO", rx + 0.4, ry - 0.7 - i * 0.85, h, linea)

    return d.dumps()


def _dibujar_corte(
    d: _Dxf,
    ox: float,
    oy: float,
    span: float,
    perfil: list[tuple[float, float]],
    Ha: float,
    Hmax: float,
    hp: float,
    R: float,
    tips: list[tuple[float, float]],
    titulo: str,
) -> None:
    """Envolvente en (ox, oy)=suelo izquierdo + tres esferas rodantes a escala 1:1."""
    if span <= 0:
        span = 1.0
    if not perfil or len(perfil) < 2:
        perfil = [(0.0, Ha), (span, Ha)]
    z0 = perfil[0][1]
    z1 = perfil[-1][1]
    # suelo
    suelo_x0 = ox - R - 2.0
    suelo_x1 = ox + span + R + 2.0
    d.line("SPCR-SUELO", suelo_x0, oy, suelo_x1, oy)
    d.text("SPCR-COTAS", suelo_x0, oy - 0.85, 0.32, "Nivel de suelo")
    # muros
    d.line("SPCR-CORTE", ox, oy, ox, oy + z0)
    d.line("SPCR-CORTE", ox + span, oy, ox + span, oy + z1)
    d.line("SPCR-EDIFICIO", ox, oy, ox + span, oy)
    roof = [(ox + s, oy + z) for s, z in perfil]
    d.poly("SPCR-CUMBRERA", roof, closed=False)
    # captores
    if not tips:
        picos = _picos(perfil)
        tips = [(s, z + hp) for s, z in picos]
    for s, zt in tips:
        zr = z_perfil(perfil, s)
        d.line("SPCR-PUNTA", ox + s, oy + zr, ox + s, oy + zt)
        d.circle("SPCR-PUNTA", ox + s, oy + zt, 0.18)

    # 1) Esfera con el suelo (izquierda y derecha)
    z_tip_l = next((z for s, z in tips if abs(s) < 0.45), z0)
    z_tip_r = next((z for s, z in tips if abs(s - span) < 0.45), z1)
    cxl, czl = esfera_suelo(0.0, z_tip_l, R, -1.0)
    d.circle("SPCR-ESFERA", ox + cxl, oy + czl, R)
    d.text("SPCR-ESFERA", ox + cxl - min(7.0, R * 0.3), oy + czl + 0.5, 0.35, f"Esfera suelo R={R:.0f} m")
    cxr, czr = esfera_suelo(span, z_tip_r, R, 1.0)
    d.circle("SPCR-ESFERA", ox + cxr, oy + czr, R)

    # 2) Esfera con el techo (tangente al faldon / terraza)
    s_mid = span / 2.0
    z_mid = z_perfil(perfil, s_mid)
    beta = beta_en(perfil, s_mid)
    ctx, ctz = esfera_techo(s_mid, z_mid, R, beta)
    d.circle("SPCR-ESFERA", ox + ctx, oy + ctz, R)
    d.text("SPCR-ESFERA", ox + ctx - 4.5, oy + ctz + 0.6, 0.35, f"Esfera techo R={R:.0f} m")
    d.line("SPCR-COTAS", ox + s_mid, oy + z_mid, ox + ctx, oy + ctz)

    # 3) Esfera entre puntas captoras
    par = par_puntas_critico(tips, R)
    if par and par.get("ok"):
        cx, cz = ox + par["cx"], oy + par["cz"]
        d.circle("SPCR-ESFERA", cx, cz, R)
        # flecha de penetracion p
        sm = ox + 0.5 * (par["s1"] + par["s2"])
        zt = oy + 0.5 * (par["z1"] + par["z2"])
        zs = oy + par["z_sag"]
        d.line("SPCR-COTAS", sm, zt, sm, zs)
        d.text("SPCR-ESFERA", sm + 0.4, (zt + zs) / 2.0, 0.32, f"p={par['p']:.2f} m  d={par['d']:.2f} m")
        d.text("SPCR-ESFERA", cx - 5.0, cz + 0.8, 0.35, "Esfera entre puntas")
        zr_mid = z_perfil(perfil, 0.5 * (par["s1"] + par["s2"]))
        cubre = par["z_sag"] + 1e-6 >= zr_mid
        d.text(
            "SPCR-TEXTOS",
            ox,
            oy + Hmax + hp + 2.6,
            0.32,
            "La esfera entre puntas no baja del techo." if cubre else "Revisar: la esfera baja del techo entre puntas.",
        )
    elif par and not par.get("ok"):
        d.text(
            "SPCR-ESFERA",
            ox,
            oy + Hmax + hp + 2.2,
            0.32,
            f"Entre puntas d={par['d']:.1f} m > 2R={2 * R:.0f} m: la esfera no apoya en ambas.",
        )

    d.text("SPCR-TEXTOS", ox, oy + Hmax + hp + R * 0.12 + 3.4, 0.50, titulo)
    d.text("SPCR-COTAS", ox + span + 0.5, oy + Ha / 2.0, 0.32, f"H alero {Ha:.2f} m")
    d.text("SPCR-COTAS", ox + span + 0.5, oy + Hmax + 0.3, 0.32, f"H max {Hmax:.2f} m")
    d.line("SPCR-COTAS", ox, oy - 1.4, ox + span, oy - 1.4)
    d.text("SPCR-COTAS", ox + span / 2.0 - 1.4, oy - 2.0, 0.35, f"{span:.2f} m")


def _pares(perfil: list) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for p in perfil:
        if isinstance(p, dict):
            out.append((_f(p.get("x")), _f(p.get("z", p.get("y")))))
        elif isinstance(p, (list, tuple)) and len(p) >= 2:
            out.append((_f(p[0]), _f(p[1])))
    return out


def _picos(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if not pts:
        return []
    picos = []
    for i, (x, z) in enumerate(pts):
        prev = pts[i - 1][1] if i else z
        nxt = pts[i + 1][1] if i < len(pts) - 1 else z
        if z >= prev and z >= nxt:
            picos.append((x, z))
    return picos or [pts[0], pts[-1]]


def posiciones_puntas(geo: dict, L: float, W: float) -> list[tuple[float, float]]:
    stored = as_xy(geo.get("puntas_xy"))
    if stored:
        return stored
    return _puntas_layout(geo, L, W)


def generar_dxf_3d(res: dict[str, Any]) -> bytes:
    """Modelo 3D: edificio, superficie protegida (20 % opacidad) y esferas recortadas."""
    from .esfera3d import modelo_esferas_3d

    m = modelo_esferas_3d(res)
    d = _Dxf(LAYERS_3D)
    idn = res.get("identificacion") or {}
    rsm = res.get("resumen") or {}
    L, W, R = m["L"], m["W"], m["R"]
    Ha, Hmax = m["H_alero"], m["H_max"]

    x0, y0, x1, y1 = m["suelo"]
    d.face3d(
        "SPCR-SUELO",
        ((x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)),
        aci=8,
    )

    for face in m["protegidas"]:
        d.face3d("SPCR-PROT", face, aci=3)
    for face in m["expuestas"]:
        d.face3d("SPCR-EXPUESTO", face, aci=1)
    for face in m["esferas"]:
        d.face3d("SPCR-ESFERA", face, aci=4)
    for anillo in m.get("piso_contornos") or []:
        for i, p in enumerate(anillo):
            q = anillo[(i + 1) % len(anillo)]
            d.line("SPCR-PISO", p[0], p[1], q[0], q[1], p[2], q[2])
    for a, b in m["aristas"]:
        d.line("SPCR-EDIFICIO", a[0], a[1], b[0], b[1], a[2], b[2])
    for a, b, _k in m["malla"]:
        d.line("SPCR-MALLA", a[0], a[1], b[0], b[1], a[2], b[2])
    for a, b in m["puntas"]:
        d.line("SPCR-PUNTA", a[0], a[1], b[0], b[1], a[2], b[2])

    # Vértice origen (0,0,0): esquina del edificio, centro de la vista AutoCAD.
    eje = min(2.5, max(L, W, Ha) * 0.08)
    d.point("SPCR-ORIGEN", 0.0, 0.0, 0.0)
    d.circle("SPCR-ORIGEN", 0.0, 0.0, 0.35, z=0.0)
    d.line("SPCR-ORIGEN", 0.0, 0.0, eje, 0.0, 0.0, 0.0)
    d.line("SPCR-ORIGEN", 0.0, 0.0, 0.0, eje, 0.0, 0.0)
    d.line("SPCR-ORIGEN", 0.0, 0.0, 0.0, 0.0, 0.0, eje)
    d.text("SPCR-ORIGEN", eje + 0.15, 0.15, 0.28, "X", z=0.15)
    d.text("SPCR-ORIGEN", 0.15, eje + 0.15, 0.28, "Y", z=0.15)
    d.text("SPCR-ORIGEN", 0.15, 0.15, 0.28, "Z", z=eje + 0.15)
    d.text("SPCR-ORIGEN", 0.4, -0.7, 0.32, "Vertice origen (0,0,0)", z=0.2)

    ztxt = Hmax + 2.2
    d.text("SPCR-TEXTOS", 0.0, W + 1.4, 0.55, "SPCR 3D esfera rodante IEC 62305-3", z=ztxt)
    d.text(
        "SPCR-TEXTOS",
        0.0,
        W + 0.6,
        0.38,
        (
            f"LPL {rsm.get('lpl') or '—'}  R={R:.0f} m  "
            f"protegida {m['n_prot']} caras (opacidad 20 %)  "
            f"expuesta {m['n_exp']}  esferas recortadas {m['n_esfera']}"
        ),
        z=ztxt - 0.8,
    )
    d.text(
        "SPCR-TEXTOS",
        0.0,
        -1.6,
        0.32,
        (
            f"{_txt(idn.get('nombre_proyecto') or 'SPCR')}  "
            f"H alero {Ha:.2f} m  H max {Hmax:.2f} m  "
            "Capa SPCR-PROT = superficie protegida. "
            "SPCR-ESFERA baja hasta el piso. SPCR-PISO = area en el suelo. "
            "Origen = vertice del edificio."
        ),
        z=0.3,
    )
    d.text(
        "SPCR-TEXTOS",
        0.4,
        0.4,
        0.28,
        "Vista isometrica al vertice. SHADE o estilo Conceptual. Capa SPCR-PROT verde = protegida.",
        z=0.3,
    )
    return d.dumps(isometric=True)
