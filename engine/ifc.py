"""Modelo BIM IFC2x3 del SPCR — puntas, bajantes, cajas de inspección y anillo.

Sin dependencias externas. Lo abren Revit (Insertar → IFC), Navisworks,
BIM Vision, usBIM y BlenderBIM. Unidades: metros. Origen: esquina de planta.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime
from typing import Any

from .dxf import posiciones_bajantes, posiciones_puntas
from .esfera3d import modelo_esferas_3d

_IFC_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"

# RGB 0–1, transparencia 0=opaco 1=invisible
COLORES = {
    "edificio": ((0.62, 0.66, 0.70), 0.55),
    "cubierta": ((0.42, 0.44, 0.48), 0.25),
    "punta": ((0.85, 0.52, 0.18), 0.0),
    "bajante": ((0.18, 0.62, 0.38), 0.0),
    "caja": ((0.12, 0.13, 0.16), 0.0),
    "anillo": ((0.55, 0.38, 0.16), 0.0),
    "malla": ((0.90, 0.42, 0.12), 0.0),
    "varilla": ((0.45, 0.45, 0.48), 0.0),
    "esfera": ((0.19, 0.58, 0.84), 0.65),
    "piso": ((0.75, 0.25, 0.70), 0.45),
}


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _ifc_guid() -> str:
    n = uuid.uuid4().int
    out = [_IFC_CHARS[n >> 126]]
    n &= (1 << 126) - 1
    for i in range(21):
        out.append(_IFC_CHARS[(n >> (120 - i * 6)) & 63])
    return "".join(out)


_LATIN = str.maketrans("áéíóúñüÁÉÍÓÚÑÜ°", "aeiounuAEIOUNU ")


def _esc(s: Any) -> str:
    t = str(s if s is not None else "").translate(_LATIN)
    t = t.replace("\r", " ").replace("\n", " ")
    t = t.replace("\\", "\\\\").replace("'", "''")
    return f"'{t[:220]}'"


def _pares_perfil(perfil: list) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for p in perfil or []:
        if isinstance(p, dict):
            out.append((_f(p.get("x", p.get("s"))), _f(p.get("z", p.get("y")))))
        elif isinstance(p, (list, tuple)) and len(p) >= 2:
            out.append((_f(p[0]), _f(p[1])))
    return out


def z_techo(geo: dict, x: float, y: float) -> float:
    """Cota de cubierta en (x, y) interpolando el perfil de pendiente."""
    if geo.get("tipo") == "estadio" or geo.get("estadio"):
        from .estadio import z_superficie
        return z_superficie(geo, x, y)
    Ha = _f(geo.get("H_alero") or geo.get("H"), 8.0)
    pts = _pares_perfil(geo.get("perfil") or [])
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


def _offset_fachada(x: float, y: float, L: float, W: float, d: float = 0.22) -> tuple[float, float]:
    ox = oy = 0.0
    if abs(y) < 0.2:
        oy = -d
    elif abs(y - W) < 0.2:
        oy = d
    if abs(x) < 0.2:
        ox = -d
    elif abs(x - L) < 0.2:
        ox = d
    if ox == 0.0 and oy == 0.0:
        oy = -d
    return x + ox, y + oy


def geometria_modelo(res: dict[str, Any]) -> dict[str, Any]:
    """Inventario 3D a partir del resultado de analizar()."""
    lps = res.get("lps") or {}
    geo = lps.get("geo") or {}
    ent = res.get("entrada") or {}
    qty = lps.get("cuantificacion") or {}
    tierra = lps.get("tierra_calc") or {}
    L = _f(geo.get("L") or ent.get("L"))
    W = _f(geo.get("W") or ent.get("W"))
    if L <= 0 or W <= 0:
        raise ValueError("Indique L y W para el modelo IFC.")
    Ha = _f(geo.get("H_alero") or geo.get("H") or ent.get("H"), 8.0)
    Hmax = _f(geo.get("H_max") or geo.get("H") or Ha)
    hp = max(_f(geo.get("h_punta"), 1.0), 0.3)
    Lr = max(_f(tierra.get("Lr"), 2.40), 1.5)

    bajantes = []
    for i, (x, y) in enumerate(
        posiciones_bajantes(
            L, W,
            n=int(geo.get("n_bajantes") or 0),
            spacing=float(geo.get("espaciamiento_bajantes_m") or 0) or None,
            xy=geo.get("bajantes_xy"),
        ),
        1,
    ):
        z1 = max(z_techo(geo, x, y), Ha * 0.5, 1.0)
        bajantes.append({"tag": f"B{i}", "x": x, "y": y, "z0": 0.0, "z1": z1})

    puntas = []
    torres_xy = []
    for t in geo.get("torres") or []:
        torres_xy.append((_f(t.get("x")), _f(t.get("y")), _f(t.get("z_punta") or t.get("h"), 20.0)))
    for i, (x, y) in enumerate(posiciones_puntas(geo, L, W), 1):
        zt = None
        for tx, ty, zh in torres_xy:
            if abs(tx - x) < 0.4 and abs(ty - y) < 0.4:
                zt = zh
                break
        if zt is not None:
            puntas.append({"tag": f"P{i}", "x": x, "y": y, "z0": zt - min(hp, 1.5), "z1": zt})
        else:
            z0 = z_techo(geo, x, y)
            puntas.append({"tag": f"P{i}", "x": x, "y": y, "z0": z0, "z1": z0 + hp})

    cajas = []
    n_cajas = int(qty.get("cajas_inspeccion") or len(bajantes) or 0)
    for b in bajantes[: max(n_cajas, 0)]:
        cx, cy = _offset_fachada(b["x"], b["y"], L, W, 0.28)
        cajas.append({"tag": f"C{b['tag'][1:]}", "x": cx, "y": cy, "z": 0.70, "bajante": b["tag"]})

    malla = []
    for ln in geo.get("planta_lineas") or []:
        x1, y1 = _f(ln.get("x1")), _f(ln.get("y1"))
        x2, y2 = _f(ln.get("x2")), _f(ln.get("y2"))
        z1, z2 = z_techo(geo, x1, y1), z_techo(geo, x2, y2)
        malla.append({"k": ln.get("k") or "malla", "x1": x1, "y1": y1, "z1": z1, "x2": x2, "y2": y2, "z2": z2})

    varillas = []
    for i, b in enumerate(bajantes, 1):
        vx, vy = _offset_fachada(b["x"], b["y"], L, W, 1.0)
        varillas.append({"tag": f"V{i}", "x": vx, "y": vy, "z0": -0.50 - Lr, "z1": -0.50})

    return {
        "L": L,
        "W": W,
        "H_alero": Ha,
        "H_max": Hmax,
        "h_punta": hp,
        "Lr": Lr,
        "eje": geo.get("pendiente_eje") or "L",
        "perfil": _pares_perfil(geo.get("perfil") or []),
        "tipo_cubierta": geo.get("tipo_cubierta") or "plana",
        "requerido": bool(lps.get("requerido")),
        "puntas": puntas,
        "bajantes": bajantes,
        "cajas": cajas,
        "malla": malla,
        "varillas": varillas,
        "anillo": {"x0": -1.0, "y0": -1.0, "x1": L + 1.0, "y1": W + 1.0, "z": -0.50},
    }


class _Ifc:
    def __init__(self) -> None:
        self.n = 0
        self.lines: list[str] = []
        self.layer_items: dict[str, list[int]] = {}

    def add(self, stmt: str) -> int:
        self.n += 1
        self.lines.append(f"#{self.n}={stmt};")
        return self.n

    def pt(self, x: float, y: float, z: float = 0.0) -> int:
        return self.add(f"IFCCARTESIANPOINT(({x:.5f},{y:.5f},{z:.5f}))")

    def dir(self, x: float, y: float, z: float) -> int:
        return self.add(f"IFCDIRECTION(({x:.6f},{y:.6f},{z:.6f}))")

    def place3(self, origin: tuple[float, float, float], axis=(0.0, 0.0, 1.0), ref=(1.0, 0.0, 0.0)) -> int:
        o = self.pt(*origin)
        a = self.dir(*axis)
        r = self.dir(*ref)
        ax = self.add(f"IFCAXIS2PLACEMENT3D(#{o},#{a},#{r})")
        return self.add(f"IFCLOCALPLACEMENT($,#{ax})")

    def color(self, rgb: tuple[float, float, float], trans: float) -> int:
        c = self.add(f"IFCCOLOURRGB($,{rgb[0]:.3f},{rgb[1]:.3f},{rgb[2]:.3f})")
        rend = self.add(
            f"IFCSURFACESTYLERENDERING(#{c},{trans:.3f},$,$,$,$,$,$,.NOTDEFINED.)"
        )
        sty = self.add(f"IFCSURFACESTYLE($,.BOTH.,(#{rend}))")
        return self.add(f"IFCPRESENTATIONSTYLEASSIGNMENT((#{sty}))")

    def style_item(self, item: int, assignment: int) -> int:
        return self.add(f"IFCSTYLEDITEM(#{item},(#{assignment}),$)")

    def product(self, ctx: int, solid: int, body: str = "SweptSolid") -> int:
        rep = self.add(f"IFCSHAPEREPRESENTATION(#{ctx},'Body','{body}',(#{solid}))")
        return self.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,(#{rep}))")

    def layer(self, name: str, item: int) -> None:
        self.layer_items.setdefault(name, []).append(item)

    def flush_layers(self) -> None:
        for name, ids in self.layer_items.items():
            refs = ",".join(f"#{i}" for i in ids)
            self.add(f"IFCPRESENTATIONLAYERASSIGNMENT({_esc(name)},$,({refs}),$)")

    def proxy(
        self,
        owner: int,
        name: str,
        desc: str,
        otype: str,
        tag: str,
        placement: int,
        pdef: int,
        layer: str,
        solid: int,
    ) -> int:
        el = self.add(
            "IFCBUILDINGELEMENTPROXY("
            f"{_esc(_ifc_guid())},#{owner},{_esc(name)},{_esc(desc)},{_esc(otype)},"
            f"#{placement},#{pdef},{_esc(tag)},.ELEMENT.)"
        )
        self.layer(layer, solid)
        return el

    def extrude_circle(
        self,
        origin: tuple[float, float, float],
        height: float,
        radius: float,
        axis=(0.0, 0.0, 1.0),
        ref=(1.0, 0.0, 0.0),
    ) -> tuple[int, int]:
        place = self.place3(origin, axis, ref)
        prof_pl = self.add(f"IFCAXIS2PLACEMENT2D(#{self.pt(0, 0)},$)")
        prof = self.add(f"IFCCIRCLEPROFILEDEF(.AREA.,$,#{prof_pl},{radius:.5f})")
        zdir = self.dir(0, 0, 1)
        solid = self.add(f"IFCEXTRUDEDAREASOLID(#{prof},$,#{zdir},{height:.5f})")
        return place, solid

    def extrude_rect(
        self,
        origin: tuple[float, float, float],
        xdim: float,
        ydim: float,
        height: float,
        axis=(0.0, 0.0, 1.0),
        ref=(1.0, 0.0, 0.0),
    ) -> tuple[int, int]:
        place = self.place3(origin, axis, ref)
        prof_pl = self.add(f"IFCAXIS2PLACEMENT2D(#{self.pt(0, 0)},$)")
        prof = self.add(f"IFCRECTANGLEPROFILEDEF(.AREA.,$,#{prof_pl},{xdim:.5f},{ydim:.5f})")
        zdir = self.dir(0, 0, 1)
        solid = self.add(f"IFCEXTRUDEDAREASOLID(#{prof},$,#{zdir},{height:.5f})")
        return place, solid

    def extrude_along(
        self,
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        radius: float,
    ) -> tuple[int, int] | None:
        dx, dy, dz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
        leng = math.sqrt(dx * dx + dy * dy + dz * dz)
        if leng < 1e-4:
            return None
        ax, ay, az = dx / leng, dy / leng, dz / leng
        if abs(ax) < 0.9 and abs(ay) < 0.9:
            rx, ry, rz = 1.0, 0.0, 0.0
        else:
            # perpendicular en planta
            n = math.sqrt(ay * ay + ax * ax) or 1.0
            rx, ry, rz = ay / n, -ax / n, 0.0
        return self.extrude_circle(p1, leng, radius, (ax, ay, az), (rx, ry, rz))

    def faceted_hex(self, verts: list[tuple[float, float, float]], faces: list[tuple[int, ...]]) -> int:
        ids = [self.pt(*v) for v in verts]
        face_ids = []
        for f in faces:
            loop = self.add("IFCPOLYLOOP((" + ",".join(f"#{ids[i]}" for i in f) + "))")
            bound = self.add(f"IFCFACEOUTERBOUND(#{loop},.T.)")
            face_ids.append(self.add(f"IFCFACE((#{bound}))"))
        shell = self.add("IFCCLOSEDSHELL((" + ",".join(f"#{i}" for i in face_ids) + "))")
        return self.add(f"IFCFACETEDBREP(#{shell})")

    def open_mesh(self, faces: list) -> int:
        """Superficie abierta (esferas recortadas) como IFCSHELLBASEDSURFACEMODEL."""
        face_ids: list[int] = []
        for face in faces:
            pts = list(face)
            if len(pts) < 3:
                continue
            tris = [pts[:3]] if len(pts) == 3 else [pts[:3], (pts[0], pts[2], pts[3])]
            for tri in tris:
                ids = [self.pt(*v) for v in tri]
                loop = self.add("IFCPOLYLOOP((" + ",".join(f"#{i}" for i in ids) + "))")
                bound = self.add(f"IFCFACEOUTERBOUND(#{loop},.T.)")
                face_ids.append(self.add(f"IFCFACE((#{bound}))"))
        if not face_ids:
            return 0
        shell = self.add("IFCOPENSHELL((" + ",".join(f"#{i}" for i in face_ids) + "))")
        return self.add(f"IFCSHELLBASEDSURFACEMODEL((#{shell}))")

    def curve_set(self, rings: list) -> int:
        pids: list[int] = []
        for pts in rings:
            seq = list(pts)
            if len(seq) < 2:
                continue
            ids = [self.pt(*p) for p in seq]
            ids.append(ids[0])
            pids.append(self.add("IFCPOLYLINE((" + ",".join(f"#{i}" for i in ids) + "))"))
        if not pids:
            return 0
        return self.add("IFCGEOMETRICCURVESET((" + ",".join(f"#{i}" for i in pids) + "))")


def generar_ifc(res: dict[str, Any]) -> bytes:
    """IFC2x3 Coordination View, metros, origen en esquina de planta."""
    m = geometria_modelo(res)
    idn = res.get("identificacion") or {}
    rsm = res.get("resumen") or {}
    w = _Ifc()
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    proyecto = str(idn.get("nombre_proyecto") or "SPCR")

    org = w.add("IFCORGANIZATION($,'Appi electrico',$,$,$)")
    person = w.add(
        "IFCPERSON($,"
        f"{_esc(idn.get('ingeniero') or 'Ingeniero')},$,$,$,$,$,$)"
    )
    po = w.add(f"IFCPERSONANDORGANIZATION(#{person},#{org},$)")
    app = w.add(f"IFCAPPLICATION(#{org},'1.0','Appi electrico SPCR','AppiElectrico')")
    owner = w.add(
        f"IFCOWNERHISTORY(#{po},#{app},$,.ADDED.,$,$,$,{int(datetime.now().timestamp())})"
    )

    length = w.add("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)")
    units = w.add(f"IFCUNITASSIGNMENT((#{length}))")
    wcs = w.add(f"IFCAXIS2PLACEMENT3D(#{w.pt(0, 0, 0)},$,$)")
    north = w.dir(0, 1, 0)
    ctx = w.add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.0E-5,#{wcs},#{north})")
    subctx = w.add(
        f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,#{ctx},$,.MODEL_VIEW.,$)"
    )

    proj = w.add(
        "IFCPROJECT("
        f"{_esc(_ifc_guid())},#{owner},{_esc(proyecto)},"
        f"{_esc('Sistema de proteccion contra rayos IEC 62305-3')},"
        f"{_esc('SPCR')},$,$,(#{ctx}),#{units})"
    )
    site_pl = w.place3((0, 0, 0))
    site = w.add(
        "IFCSITE("
        f"{_esc(_ifc_guid())},#{owner},'Sitio',{_esc(idn.get('direccion') or '')},"
        f"$,#{site_pl},$,$,.ELEMENT.,$,$,$,$,$)"
    )
    bld_pl = w.place3((0, 0, 0))
    bld = w.add(
        "IFCBUILDING("
        f"{_esc(_ifc_guid())},#{owner},{_esc('Edificio')},"
        f"{_esc(idn.get('tipo_nombre') or '')},$,#{bld_pl},$,$,.ELEMENT.,$,$,$)"
    )
    sto_pl = w.place3((0, 0, 0))
    storey = w.add(
        "IFCBUILDINGSTOREY("
        f"{_esc(_ifc_guid())},#{owner},'Nivel 0 — terreno y cubierta',"
        f"{_esc('SPCR en cubiertas, fachadas y piso')},$,#{sto_pl},$,$,.ELEMENT.,0.0)"
    )
    w.add(f"IFCRELAGGREGATES({_esc(_ifc_guid())},#{owner},$,$,#{proj},(#{site}))")
    w.add(f"IFCRELAGGREGATES({_esc(_ifc_guid())},#{owner},$,$,#{site},(#{bld}))")
    w.add(f"IFCRELAGGREGATES({_esc(_ifc_guid())},#{owner},$,$,#{bld},(#{storey}))")

    contained: list[int] = []
    styles = {k: w.color(*v) for k, v in COLORES.items()}

    def put(kind: str, name: str, desc: str, otype: str, tag: str, place: int, solid: int, body="SweptSolid") -> int:
        w.style_item(solid, styles[kind])
        pdef = w.product(subctx, solid, body)
        el = w.proxy(owner, name, desc, otype, tag, place, pdef, otype, solid)
        contained.append(el)
        return el

    # Volumen del edificio
    L, Wd, Ha = m["L"], m["W"], m["H_alero"]
    geo_lps = (res.get("lps") or {}).get("geo") or {}
    st = geo_lps.get("estadio") or {}
    if st.get("field"):
        rec = st.get("recinto") or {}
        fld = st["field"]
        Hf = max(_f(st.get("H_fondo"), Ha), 1.0)
        # Graderías como 4 bandas (hueco = cancha)
        bandas = [
            (rec.get("x0", 0), rec.get("y0", 0), rec.get("x1", L) - rec.get("x0", 0), max(fld["y0"] - rec.get("y0", 0), 0.5)),
            (rec.get("x0", 0), fld["y1"], rec.get("x1", L) - rec.get("x0", 0), max(rec.get("y1", Wd) - fld["y1"], 0.5)),
            (rec.get("x0", 0), fld["y0"], max(fld["x0"] - rec.get("x0", 0), 0.5), max(fld["y1"] - fld["y0"], 0.5)),
            (fld["x1"], fld["y0"], max(rec.get("x1", L) - fld["x1"], 0.5), max(fld["y1"] - fld["y0"], 0.5)),
        ]
        for i, (x0, y0, dx, dy) in enumerate(bandas, 1):
            if dx < 0.4 or dy < 0.4:
                continue
            pl, solid = w.extrude_rect((x0 + dx / 2.0, y0 + dy / 2.0, 0.0), dx, dy, Hf)
            put("edificio", f"Graderia {i}", "Volumen de graderia", "SPCR-EDIFICIO", f"GRD{i}", pl, solid)
        for t in geo_lps.get("torres") or []:
            ht = max(_f(t.get("h"), 20.0), 2.0)
            pl, solid = w.extrude_circle((_f(t.get("x")), _f(t.get("y")), 0.0), ht, 0.55)
            put("punta", t.get("tag") or "Torre", "Torre de iluminacion / captor", "SPCR-PUNTA", t.get("tag") or "T", pl, solid)
    else:
        pl, solid = w.extrude_rect((L / 2.0, Wd / 2.0, 0.0), L, Wd, Ha)
        put("edificio", "Volumen edificio", "Prisma L×W×H alero (coordinación)", "SPCR-EDIFICIO", "EDIF", pl, solid)

    # Cubierta por fajas del perfil (no en estadio: las graderías ya son el volumen)
    eje = m["eje"]
    perfil = m["perfil"] or [(0.0, Ha), ((Wd if eje == "L" else L), Ha)]
    t_roof = 0.12
    if st.get("field"):
        perfil = []
    for i in range(len(perfil) - 1):
        s1, z1 = perfil[i]
        s2, z2 = perfil[i + 1]
        if abs(s2 - s1) < 1e-6:
            continue
        if eje == "L":
            verts = [
                (0.0, s1, z1 - t_roof), (L, s1, z1 - t_roof), (L, s2, z2 - t_roof), (0.0, s2, z2 - t_roof),
                (0.0, s1, z1), (L, s1, z1), (L, s2, z2), (0.0, s2, z2),
            ]
        else:
            verts = [
                (s1, 0.0, z1 - t_roof), (s1, Wd, z1 - t_roof), (s2, Wd, z2 - t_roof), (s2, 0.0, z2 - t_roof),
                (s1, 0.0, z1), (s1, Wd, z1), (s2, Wd, z2), (s2, 0.0, z2),
            ]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)]
        brep = w.faceted_hex(verts, faces)
        pl0 = w.place3((0, 0, 0))
        put("cubierta", f"Faldón {i + 1}", m["tipo_cubierta"], "SPCR-CUBIERTA", f"CUB{i + 1}", pl0, brep, "Brep")

    # Esferas rodantes: mismas porciones que el DXF 3D (captor → piso, recortadas).
    vis = modelo_esferas_3d(res)
    esfera_faces = list(vis.get("esferas") or [])
    chunk = 220
    n_esf = 0
    for i in range(0, len(esfera_faces), chunk):
        mesh = w.open_mesh(esfera_faces[i : i + chunk])
        if not mesh:
            continue
        n_esf += 1
        pl0 = w.place3((0, 0, 0))
        put(
            "esfera",
            f"Esfera rodante {n_esf}",
            f"IEC 62305-3 R={vis.get('R', 0):.0f} m · porcion hasta el piso",
            "SPCR-ESFERA",
            f"ESF{n_esf}",
            pl0,
            mesh,
            "SurfaceModel",
        )
    rings = list(vis.get("piso_contornos") or [])
    if rings:
        gcs = w.curve_set(rings)
        if gcs:
            pl0 = w.place3((0, 0, 0))
            put(
                "piso",
                "Area esfera en piso",
                "Radio de proteccion en z=0 (IEC 62305-3 Anexo B)",
                "SPCR-PISO",
                "PISO",
                pl0,
                gcs,
                "GeometricCurveSet",
            )

    if m["requerido"]:
        for p in m["puntas"]:
            h = max(p["z1"] - p["z0"], 0.3)
            pl, solid = w.extrude_circle((p["x"], p["y"], p["z0"]), h, 0.028)
            put("punta", f"Punta captora {p['tag']}", f"Altura activa {h:.2f} m", "SPCR-PUNTA", p["tag"], pl, solid)
            # caperuza
            pl2, s2 = w.extrude_circle((p["x"], p["y"], p["z1"]), 0.08, 0.045)
            put("punta", f"Caperuza {p['tag']}", "Extremo de captación", "SPCR-PUNTA", p["tag"] + "C", pl2, s2)

        for b in m["bajantes"]:
            h = max(b["z1"] - b["z0"], 0.5)
            pl, solid = w.extrude_circle((b["x"], b["y"], b["z0"]), h, 0.018)
            put("bajante", f"Bajante {b['tag']}", "Conductor de bajada IEC 62305-3", "SPCR-BAJANTE", b["tag"], pl, solid)

        for c in m["cajas"]:
            pl, solid = w.extrude_rect((c["x"], c["y"], c["z"]), 0.32, 0.24, 0.20)
            put(
                "caja",
                f"Caja de conexión {c['tag']}",
                f"Junta de prueba en {c['bajante']} · 0,70–0,90 m sobre piso (IEC 62305-3)",
                "SPCR-CAJA",
                c["tag"],
                pl,
                solid,
            )

        an = m["anillo"]
        z_an = an["z"]
        segs = [
            ((an["x0"], an["y0"], z_an), (an["x1"], an["y0"], z_an)),
            ((an["x1"], an["y0"], z_an), (an["x1"], an["y1"], z_an)),
            ((an["x1"], an["y1"], z_an), (an["x0"], an["y1"], z_an)),
            ((an["x0"], an["y1"], z_an), (an["x0"], an["y0"], z_an)),
        ]
        for i, (a, bpt) in enumerate(segs, 1):
            pair = w.extrude_along(a, bpt, 0.02)
            if not pair:
                continue
            pl, solid = pair
            put("anillo", f"Anillo tipo B tramo {i}", "Electrodo perimetral ≥ 0,5 m", "SPCR-ANILLO", f"AN{i}", pl, solid)

        for v in m["varillas"]:
            h = max(v["z1"] - v["z0"], 1.0)
            pl, solid = w.extrude_circle((v["x"], v["y"], v["z0"]), h, 0.016)
            put("varilla", f"Varilla {v['tag']}", f"5/8\" × {h:.2f} m", "SPCR-VARILLA", v["tag"], pl, solid)

        radios = {"malla": 0.012, "alero": 0.014, "cumbrera": 0.016, "hastial": 0.014, "limatesa": 0.014, "hilo": 0.012}
        for i, ln in enumerate(m["malla"], 1):
            pair = w.extrude_along(
                (ln["x1"], ln["y1"], ln["z1"]),
                (ln["x2"], ln["y2"], ln["z2"]),
                radios.get(ln["k"], 0.012),
            )
            if not pair:
                continue
            pl, solid = pair
            put("malla", f"Captación {ln['k']} {i}", ln["k"], "SPCR-MALLA", f"M{i}", pl, solid)

    if contained:
        refs = ",".join(f"#{i}" for i in contained)
        w.add(
            f"IFCRELCONTAINEDINSPATIALSTRUCTURE({_esc(_ifc_guid())},#{owner},"
            f"'SPCR',{_esc('Elementos de apantallamiento')},({refs}),#{storey})"
        )

    w.flush_layers()

    lpl = rsm.get("lpl") or "—"
    header = [
        "ISO-10303-21;",
        "HEADER;",
        "FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');",
        (
            f"FILE_NAME({_esc(f'Modelo_SPCR_{proyecto}.ifc')},{_esc(now)},"
            f"({_esc(idn.get('ingeniero') or 'Appi electrico')}),"
            f"({_esc(idn.get('empresa_diseno') or 'Appi electrico')}),"
            f"'Appi electrico','Appi electrico SPCR IEC 62305-3','');"
        ),
        "FILE_SCHEMA(('IFC2X3'));",
        "ENDSEC;",
        "DATA;",
    ]
    footer = [
        "ENDSEC;",
        "END-ISO-10303-21;",
    ]
    # stamp LPL in a comment-like description already on project
    _ = lpl
    raw = "\n".join(header + w.lines + footer) + "\n"
    return raw.encode("utf-8")
