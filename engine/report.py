"""Memoria de cálculo Word — riesgo IEC 62305-2 y LPS IEC 62305-3."""

from __future__ import annotations

import io
import math
import textwrap
from datetime import datetime
from typing import Any

from .cortes import (
    beta_en,
    esfera_suelo,
    esfera_techo,
    par_puntas_critico,
    perfiles_cortes,
    puntas_en_corte,
    z_perfil,
)
from .dxf import posiciones_bajantes, posiciones_puntas
from .layout import as_xy

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Cm, Mm, Pt, RGBColor, Twips

NAVY = RGBColor(0x0F, 0x2A, 0x44)
COPPER = RGBColor(0xB8, 0x73, 0x33)
BLACK = RGBColor(0x1A, 0x1A, 0x1A)
GRAY = RGBColor(0x4A, 0x55, 0x60)
GREEN = RGBColor(0x1B, 0x6B, 0x3A)
RED = RGBColor(0xA3, 0x1E, 0x1E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FILL_HEAD = "0F2A44"
FILL_ALT = "F4EFE6"
FILL_OK = "D9F2E3"
FILL_NO = "F8D7D7"
IMG_W = 16.8
TWIPS_CM = 567
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False


def _set_run_font(run, name="Arial", size=11, bold=False, italic=False, color=None):
    run.font.name = name
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(k), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _p(doc, text, *, size=11, bold=False, italic=False, color=None, align="left", space_after=8, space_before=0):
    p = doc.add_paragraph()
    p.alignment = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }.get(align)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    _set_run_font(run, size=size, bold=bold, italic=italic, color=color or BLACK)
    return p


def _h(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        _set_run_font(run, size=16 if level == 1 else 13, bold=True, color=NAVY)
    return p


def _fmt(x, nd=3, unidad=""):
    if x is None:
        return "—"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(v) or math.isinf(v):
        return "—"
    if abs(v) > 0 and abs(v) < 1e-4:
        s = f"{v:.2e}"
    elif abs(v) < 0.1 and abs(v) > 0:
        s = f"{v:.3g}"
    elif abs(v) >= 10000:
        s = f"{v:,.0f}".replace(",", " ")
    elif abs(v) >= 100:
        s = f"{v:.1f}"
    else:
        s = f"{v:.{nd}f}"
        if nd > 0 and "." in s:
            s = s.rstrip("0").rstrip(".")
    return f"{s} {unidad}".strip()


def _hex(c, default="1A1A1A"):
    if isinstance(c, RGBColor):
        return f"#{int(c[0]):02X}{int(c[1]):02X}{int(c[2]):02X}"
    if c is None:
        return "#" + default
    s = str(c).lstrip("#")
    return "#" + s if len(s) == 6 else "#" + default


def fig_tabla(headers, rows, col_w, header_fill=FILL_HEAD) -> bytes:
    n = len(headers)
    rel = list(col_w) + [1] * n
    rel = rel[:n]
    s = sum(rel) or 1
    fr = [w / s for w in rel]
    chars = [max(8, int(f * 86)) for f in fr]

    def wrap(t, j):
        t = " ".join(str(t).split())
        return textwrap.wrap(t, width=chars[j]) or [""]

    cab = [wrap(h, j) for j, h in enumerate(headers)]
    datos = []
    for row in rows:
        fila = []
        for j in range(n):
            val = row[j] if j < len(row) else ""
            fill, col = None, "#1A1A1A"
            if isinstance(val, tuple):
                txt, fill, colr = val[0], val[1] if len(val) > 1 else None, val[2] if len(val) > 2 else BLACK
                fill = _hex(fill, "FFFFFF") if fill else None
                col = _hex(colr)
            else:
                txt = val
            fila.append((wrap(txt, j), fill, col))
        datos.append(fila)
    alto_c = max(len(x) for x in cab)
    altos = [max(len(c[0]) for c in f) for f in datos]
    units = (alto_c + 0.5) + sum(a + 0.35 for a in altos)
    h_in = max(0.7, min(0.28 * units, 10))
    fig, ax = plt.subplots(figsize=(6.65, h_in), dpi=160)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.invert_yaxis()
    u = 1.0 / units

    def fila(y, hu, texts, bg, fg, bold=False, center=False):
        x = 0.0
        h = hu * u
        for j, lines in enumerate(texts):
            w = fr[j]
            ax.add_patch(Rectangle((x, y), w, h, facecolor=bg[j] if isinstance(bg, list) else bg, edgecolor="#C4B8A5", lw=0.6))
            ha = "center" if (center or j > 0) else "left"
            tx = x + w / 2 if ha == "center" else x + 0.01
            ax.text(tx, y + h / 2, "\n".join(lines), ha=ha, va="center", fontsize=8.2, color=fg[j] if isinstance(fg, list) else fg,
                    fontweight="bold" if bold else "normal", linespacing=1.25)
            x += w
        return y + h

    y = fila(0, alto_c + 0.5, cab, "#" + header_fill, "#FFFFFF", bold=True, center=True)
    for i, f in enumerate(datos):
        bg, fg, tx = [], [], []
        for c in f:
            tx.append(c[0])
            bg.append(c[1] or ("#F4EFE6" if i % 2 else "#FFFFFF"))
            fg.append(c[2])
        y = fila(y, altos[i] + 0.35, tx, bg, fg)
    fig.subplots_adjust(left=0.004, right=0.996, top=0.996, bottom=0.004)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _pic(doc, png, w=IMG_W):
    if not png:
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    p.add_run().add_picture(io.BytesIO(png), width=Cm(w))


def _table(doc, headers, rows, col_w):
    if not rows:
        return
    _pic(doc, fig_tabla(headers, rows, col_w))


def _kv(doc, pares):
    _table(doc, ["Parámetro", "Valor"], [[k, v] for k, v in pares], [6.4, 10.4])


def fig_resumen(r) -> bytes:
    ok = bool(r.get("riesgo_ok"))
    titulo = "RIESGO TOLERABLE  ·  R ≤ RT" if ok else "RIESGO SUPERA RT  ·  se requiere protección"
    col = "#1B6B3A" if ok else "#A31E1E"
    fondo = "#D9F2E3" if ok else "#F8D7D7"
    kpis = [
        ("Nivel LPS", str(r.get("lpl_nombre") or r.get("lpl") or "—")),
        ("R1 vidas", f"{r.get('R1'):.2e}" if r.get("R1") is not None else "—"),
        ("RT1", f"{r.get('RT1'):.0e}"),
        ("Ng", _fmt(r.get("Ng"), 2, "1/km²·año")),
        ("Esfera R", _fmt(r.get("radio_esfera"), 0, "m") if r.get("radio_esfera") else "—"),
        ("Malla", _fmt(r.get("malla"), 0, "m") if r.get("malla") else "—"),
        ("Bajantes", str(r.get("bajantes") or "—")),
        ("s (aire)", _fmt(r.get("s_aire"), 2, "m") if r.get("s_aire") else "—"),
    ]
    fig, ax = plt.subplots(figsize=(6.65, 2.55), dpi=160)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(Rectangle((0, 0.78), 1, 0.22, facecolor=fondo, edgecolor=col, lw=1.2))
    ax.text(0.02, 0.93, "VEREDICTO IEC 62305-2 / 62305-3", fontsize=7.5, color="#4A5560", va="center")
    ax.text(0.02, 0.84, titulo, fontsize=11, fontweight="bold", color=col, va="center")
    for i, (k, v) in enumerate(kpis):
        colu, fil = i % 4, i // 4
        x, y = 0.01 + colu * 0.2475, 0.42 if fil == 0 else 0.06
        ax.add_patch(Rectangle((x, y), 0.237, 0.32, facecolor="#FBF7F0", edgecolor="#C4B8A5", lw=0.7))
        ax.text(x + 0.012, y + 0.23, k, fontsize=7, color="#4A5560")
        ax.text(x + 0.012, y + 0.10, str(v)[:28], fontsize=9.5, fontweight="bold", color="#0F2A44")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.04)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


_COL_SEG = {
    "malla": "#B87333",
    "alero": "#C4843A",
    "cumbrera": "#8A5A24",
    "hastial": "#B87333",
    "limatesa": "#6B3F16",
    "hilo": "#3D6A8A",
}


def fig_planta(geo: dict) -> bytes:
    L, W = geo["L"], geo["W"]
    fig, ax = plt.subplots(figsize=(6.65, 4.6), dpi=150)
    ax.set_aspect("equal")
    ax.add_patch(Rectangle((0, 0), L, W, fill=False, ec="#0F2A44", lw=1.4, ls=":"))
    st = geo.get("estadio") or {}
    if st.get("field"):
        f = st["field"]
        ax.add_patch(Rectangle((f["x0"], f["y0"]), f["x1"] - f["x0"], f["y1"] - f["y0"],
                               facecolor="#cfe8d4", edgecolor="#1B6B3A", lw=1.3, zorder=0))
        rec = st.get("recinto") or {}
        ax.add_patch(Rectangle((rec.get("x0", 0), rec.get("y0", 0)),
                               rec.get("x1", L) - rec.get("x0", 0), rec.get("y1", W) - rec.get("y0", 0),
                               fill=False, ec="#4A5560", lw=1.6, zorder=1))
    lineas = geo.get("planta_lineas") or []
    if lineas:
        for ln in lineas:
            k = ln.get("k") or "malla"
            ax.plot(
                [ln["x1"], ln["x2"]], [ln["y1"], ln["y2"]],
                color=_COL_SEG.get(k, "#B87333"),
                lw=2.0 if k in ("cumbrera", "limatesa") else 1.3,
                solid_capstyle="round",
            )
    else:
        nx, ny = geo["n_x"], geo["n_y"]
        for i in range(nx):
            x = 0 if nx == 1 else i * L / (nx - 1)
            ax.plot([x, x], [0, W], color="#B87333", lw=1.4)
        for j in range(ny):
            y = 0 if ny == 1 else j * W / (ny - 1)
            ax.plot([0, L], [y, y], color="#B87333", lw=1.4)
    for px, py in posiciones_bajantes(
        L, W,
        n=int(geo.get("n_bajantes") or 0),
        spacing=float(geo.get("espaciamiento_bajantes_m") or 0) or None,
        xy=geo.get("bajantes_xy"),
    ):
        ax.plot(px, py, "s", color="#1B6B3A", ms=7, zorder=5)
    for px, py in posiciones_puntas(geo, L, W):
        ax.plot(px, py, "^", color="#C9A227", ms=8, zorder=6)
    for t in geo.get("torres") or []:
        ax.plot(t["x"], t["y"], "o", color="#0F2A44", ms=11, zorder=7)
        ax.plot(t["x"], t["y"], "o", color="#E0A45C", ms=6, zorder=8)
        ax.annotate(f"{t.get('tag', 'T')} {t.get('h', 0):.0f} m", (t["x"], t["y"]),
                    textcoords="offset points", xytext=(6, 6), fontsize=7, color="#0F2A44")
    ax.plot([], [], color="#B87333", lw=2, label="Malla / captación")
    ax.plot([], [], "s", color="#1B6B3A", label="Bajante")
    ax.plot([], [], "^", color="#C9A227", label="Punta")
    if geo.get("torres"):
        ax.plot([], [], "o", color="#E0A45C", label="Torre de iluminación")
    ax.set_xlim(-0.08 * L, 1.12 * L)
    ax.set_ylim(-0.08 * W, 1.14 * W)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    cub = geo.get("tipo_cubierta_nombre") or "Terraza plana"
    ax.set_title(f"Planta de captación  {L:.1f} m × {W:.1f} m  ·  {cub}  ·  malla {geo['w_malla']:.0f} m", color="#0F2A44")
    ax.legend(fontsize=8, loc="upper right")
    ax.set_facecolor("#FBF7F0")
    ax.grid(True, ls="--", alpha=0.4)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def fig_alzado(geo: dict) -> bytes:
    R = geo["radio_esfera"]
    hp = geo.get("h_punta") or 1.0
    perfil = geo.get("perfil") or []
    if len(perfil) < 2:
        L, H = geo["L"], geo["H"]
        perfil = [(0.0, H), (L, H)]
    xs = [p[0] for p in perfil]
    zs = [p[1] for p in perfil]
    span = max(xs[-1], geo.get("W") or 1.0, 1.0)
    Ha = geo.get("H_alero") or zs[0]
    Hmax = max(zs + [geo.get("H_max") or geo.get("H") or 0])
    fig, ax = plt.subplots(figsize=(6.65, 4.2), dpi=150)
    poly_x = [0.0] + xs + [span, 0.0]
    poly_z = [0.0] + zs + [0.0, 0.0]
    ax.fill(poly_x, poly_z, facecolor="#d9e4ee", edgecolor="#0F2A44", lw=1.3)
    ax.plot(xs, zs, color="#B87333", lw=2.0)
    picos = []
    for i, (x, z) in enumerate(perfil):
        prev = perfil[i - 1][1] if i else z
        nxt = perfil[i + 1][1] if i < len(perfil) - 1 else z
        if z >= prev and z >= nxt:
            picos.append((x, z))
    if not picos:
        picos = [(xs[0], zs[0]), (xs[-1], zs[-1])]
    for x, z in picos:
        ax.plot([x, x], [z, z + hp], color="#B87333", lw=2)
        ax.plot(x, z + hp, "o", color="#0F2A44", ms=6)
    # Torres en el alzado (proyección sobre el eje del perfil = y)
    for t in geo.get("torres") or []:
        s = t["y"] if (geo.get("pendiente_eje") or "L") == "L" else t["x"]
        ax.plot([s, s], [0, t.get("z_punta") or t.get("h") or 0], color="#0F2A44", lw=2.4)
        ax.plot(s, t.get("z_punta") or t.get("h") or 0, "o", color="#E0A45C", ms=7)
    if R:
        cx = sum(xs) / len(xs)
        ax.add_patch(Circle((cx, Hmax + R), R, fill=False, ec="#7eb0d4", lw=1.5, ls="--"))
        ax.text(cx, Hmax + R, f"R = {R:.0f} m", ha="center", va="center", fontsize=8, color="#0F2A44")
    ax.set_aspect("equal")
    ax.set_xlim(-max(4, 0.15 * span), span + max(4, 0.15 * span))
    ax.set_ylim(-2, Hmax + (R or 10) * 1.15)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("z (m)")
    cub = geo.get("tipo_cubierta_nombre") or "estructura"
    ax.set_title(f"Alzado — {cub}  ·  H alero {Ha:.1f} m  ·  H máx {Hmax:.1f} m", color="#0F2A44")
    ax.set_facecolor("#FBF7F0")
    ax.grid(True, ls="--", alpha=0.4)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def fig_corte(geo: dict, cual: str = "frontal") -> bytes:
    L, W = geo["L"], geo["W"]
    R = float(geo.get("radio_esfera") or 30)
    hp = float(geo.get("h_punta") or 1.0)
    Ha = float(geo.get("H_alero") or geo.get("H") or 8)
    Hmax = float(geo.get("H_max") or geo.get("H") or Ha)
    cortes = perfiles_cortes(geo, L, W)
    c = cortes[cual] if cual in cortes else cortes["frontal"]
    span, perfil = c["span"], c["perfil"]
    puntas = as_xy(geo.get("puntas_xy")) or posiciones_puntas(geo, L, W)
    tips = puntas_en_corte(puntas, geo, c["eje_s"], span, hp)
    fig, ax = plt.subplots(figsize=(6.65, 4.4), dpi=150)
    xs = [p[0] for p in perfil]
    zs = [p[1] for p in perfil]
    ax.fill([0] + xs + [span, 0], [0] + zs + [0, 0], facecolor="#d9e4ee", edgecolor="#0F2A44", lw=1.2)
    ax.plot(xs, zs, color="#B87333", lw=2.0)
    ax.axhline(0, color="#5B6B73", lw=1.0)
    if not tips:
        tips = [(xs[0], zs[0] + hp), (xs[-1], zs[-1] + hp)]
    for s, zt in tips:
        zr = z_perfil(perfil, s)
        ax.plot([s, s], [zr, zt], color="#C9A227", lw=1.8)
        ax.plot(s, zt, "^", color="#C9A227", ms=7)
    z0, z1 = perfil[0][1], perfil[-1][1]
    z_tip_l = next((z for s, z in tips if abs(s) < 0.45), z0)
    z_tip_r = next((z for s, z in tips if abs(s - span) < 0.45), z1)
    cxl, czl = esfera_suelo(0.0, z_tip_l, R, -1.0)
    cxr, czr = esfera_suelo(span, z_tip_r, R, 1.0)
    ax.add_patch(Circle((cxl, czl), R, fill=False, ec="#3d8ab8", lw=1.2, ls="--"))
    ax.add_patch(Circle((cxr, czr), R, fill=False, ec="#3d8ab8", lw=1.2, ls="--"))
    ax.text(cxl, czl, f"suelo R={R:.0f}", ha="center", va="center", fontsize=7, color="#3d8ab8")
    s_mid = span / 2.0
    z_mid = z_perfil(perfil, s_mid)
    ctx, ctz = esfera_techo(s_mid, z_mid, R, beta_en(perfil, s_mid))
    ax.add_patch(Circle((ctx, ctz), R, fill=False, ec="#2a6f4e", lw=1.2, ls=":"))
    ax.text(ctx, ctz, f"techo R={R:.0f}", ha="center", va="center", fontsize=7, color="#2a6f4e")
    par = par_puntas_critico(tips, R)
    if par and par.get("ok"):
        ax.add_patch(Circle((par["cx"], par["cz"]), R, fill=False, ec="#C9A227", lw=1.3, ls="--"))
        sm = 0.5 * (par["s1"] + par["s2"])
        ax.plot([sm, sm], [0.5 * (par["z1"] + par["z2"]), par["z_sag"]], color="#A31E1E", lw=1.0)
        ax.text(sm, par["cz"], f"puntas p={par['p']:.2f} m", ha="center", va="bottom", fontsize=7, color="#8A5A24")
    ax.set_aspect("equal")
    ax.set_xlabel("s (m)")
    ax.set_ylabel("z (m)")
    ax.set_title(f"{c['nombre']}  ·  envolvente y esferas rodantes", color="#0F2A44")
    ax.set_facecolor("#FBF7F0")
    ax.grid(True, ls="--", alpha=0.35)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _page_num(paragraph, instr=" PAGE "):
    run = paragraph.add_run()
    a = OxmlElement("w:fldChar")
    a.set(qn("w:fldCharType"), "begin")
    t = OxmlElement("w:instrText")
    t.set(qn("xml:space"), "preserve")
    t.text = instr
    b = OxmlElement("w:fldChar")
    b.set(qn("w:fldCharType"), "end")
    run._r.append(a)
    run._r.append(t)
    run._r.append(b)


def generar_memoria(res: dict[str, Any]) -> bytes:
    idn = res["identificacion"]
    r = res["resumen"]
    riesgo = res["riesgo"]
    lps = res["lps"]
    fecha = idn.get("fecha") or datetime.now().strftime("%d/%m/%Y")
    ciudad = idn.get("ciudad") or "Colombia"
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(20)
    sec.top_margin, sec.bottom_margin = Mm(22), Mm(20)
    styles = doc.styles["Normal"]
    styles.font.name = "Arial"
    styles.font.size = Pt(11)

    hp = sec.header.paragraphs[0]
    empresa_hdr = idn.get("empresa_diseno") or "MEMORIA"
    run = hp.add_run(f"{empresa_hdr}  ·  RIESGO ELÉCTRICO Y APANTALLAMIENTO  ·  IEC 62305 / NTC 4552")
    _set_run_font(run, size=8, bold=True, color=NAVY)
    fp = sec.footer.paragraphs[0]
    r1 = fp.add_run(f"{ciudad}  ·  {fecha}  ·  ")
    _set_run_font(r1, size=8, color=GRAY)
    r2 = fp.add_run("Página ")
    _set_run_font(r2, size=8, color=GRAY)
    _page_num(fp)
    r3 = fp.add_run(" de ")
    _set_run_font(r3, size=8, color=GRAY)
    _page_num(fp, " NUMPAGES ")

    if idn.get("logo_b64"):
        try:
            import base64
            raw_b64 = idn["logo_b64"].split(",", 1)[-1]
            _pic(doc, base64.b64decode(raw_b64), w=4.2)
        except Exception:
            pass
    if idn.get("empresa_diseno"):
        _p(doc, idn["empresa_diseno"], size=11, bold=True, color=NAVY, align="center")
    _p(doc, "IEC 62305-2 / IEC 62305-3  ·  NTC 4552  ·  RETIE (SPCR)", size=9, color=COPPER, align="center")
    _p(doc, "MEMORIA DE CÁLCULO", size=24, bold=True, color=NAVY, align="center", space_before=12)
    _p(doc, "ANÁLISIS DE RIESGO ELÉCTRICO\nY DISEÑO DE APANTALLAMIENTO (SPCR)", size=14, bold=True, color=COPPER, align="center")
    _kv(doc, [
        ("Proyecto", idn.get("nombre_proyecto") or "—"),
        ("Cliente", idn.get("nombre_cliente") or "—"),
        ("Dirección", idn.get("direccion") or "—"),
        ("Ciudad", ciudad + (f" ({idn['departamento']})" if idn.get("departamento") else "")),
        ("Tipo de construcción", idn.get("tipo_nombre") or "—"),
        ("Ingeniero", idn.get("ingeniero") or "—"),
        ("M.P.", idn.get("matricula_profesional") or "—"),
        ("Fecha", fecha),
        ("Nivel LPS", r.get("lpl_nombre") or r.get("lpl") or "—"),
        ("Veredicto R1", "R1 ≤ RT (aceptable)" if r.get("riesgo_ok") else "R1 > RT (proteger)"),
    ])
    _pic(doc, fig_resumen(r))
    _p(doc, "Figura. Ficha de veredicto y parámetros de diseño.", size=9, italic=True, color=GRAY, align="center")
    _p(doc, "Esta memoria aplica IEC 62305-2 (gestión del riesgo) e IEC 62305-3 (LPS). "
       "No sustituye la firma de un ingeniero electricista con matrícula profesional ni la inspección RETIE.",
       size=9, italic=True, color=GRAY, align="justify")
    doc.add_page_break()

    _h(doc, "1. Objeto")
    _p(doc, f"Memoria del análisis de riesgo por rayo y del diseño del sistema de protección contra rayos "
       f"(apantallamiento) del proyecto «{idn.get('nombre_proyecto') or '—'}», {idn.get('direccion') or '—'}, {ciudad}. "
       f"El tipo de construcción es «{idn.get('tipo_nombre')}».", align="justify")
    _h(doc, "2. Normas")
    _table(doc, ["Documento", "Uso"], [
        ["IEC 62305-1", "Principios generales, LPL"],
        ["IEC 62305-2", "Gestión del riesgo R1–R4"],
        ["IEC 62305-3", "LPS: esfera, malla, ángulo, bajantes, tierra, separación"],
        ["IEC 62305-4", "SPD y sistemas internos (LPZ)"],
        ["NTC 4552 (serie)", "Adopción colombiana"],
        ["RETIE Art. 16 / Tabla 15.4", "SPCR obligatorio cuando el riesgo lo exige; Rg ref. 10 Ω"],
    ], [5.5, 11.5])

    ent = res["entrada"]
    _h(doc, "3. Datos de la construcción")
    cub_lps = lps.get("cubierta") or {}
    filas_geo = [
        ("Largo L", _fmt(ent["L"], 2, "m")),
        ("Ancho W", _fmt(ent["W"], 2, "m")),
        ("Alto H / alero", _fmt(ent.get("H_alero") or ent["H"], 2, "m")),
        ("Configuración de cubierta", ent.get("tipo_cubierta_nombre") or "Terraza plana"),
    ]
    if cub_lps.get("tipo") and cub_lps.get("tipo") != "plana":
        filas_geo += [
            ("Cota de cumbrera / H máx", _fmt(ent.get("H_max") or cub_lps.get("H_max"), 2, "m")),
            ("Pendiente β", f"{cub_lps.get('beta_deg', 0):.1f}°  ({cub_lps.get('beta_pct', 0):.1f} %)"),
            ("Área desarrollada", _fmt(cub_lps.get("area_desarrollada"), 1, "m²")),
            ("Longitud de faldón", " + ".join(f"{x:.2f} m" for x in (cub_lps.get("ell_faldon") or []))),
        ]
    filas_geo += [
        ("Ng", _fmt(ent["Ng"], 2, "1/km²·año")),
        ("Tipo de construcción", idn.get("tipo_nombre")),
        ("Método de captación", ent.get("metodo")),
        ("Material del LPS", ent.get("material")),
    ]
    st_geo = cub_lps.get("estadio") or (lps.get("geo") or {}).get("estadio") or {}
    if st_geo.get("field") or cub_lps.get("tipo") == "estadio":
        fld = st_geo.get("field") or {}
        filas_geo += [
            ("Cancha", f"{st_geo.get('cancha_L') or fld.get('L') or '—'} × {st_geo.get('cancha_W') or fld.get('W') or '—'} m"),
            ("Graderías", f"H frente {st_geo.get('H_frente', 0):.1f} m → coronación {st_geo.get('H_fondo', 0):.1f} m, profundidad {st_geo.get('profundidad_m', 0):.1f} m"),
            ("Torres de iluminación", f"{st_geo.get('n_torres') or len((lps.get('geo') or {}).get('torres') or [])} ud.  H máx {st_geo.get('H_torre_max', 0):.1f} m"),
        ]
    _kv(doc, filas_geo)
    if cub_lps.get("desarrollo"):
        _p(doc, cub_lps["desarrollo"], size=10, italic=True, color=GRAY, align="justify")
    nat = cub_lps.get("natural") or {}
    if nat.get("nota"):
        _p(doc, nat["nota"], size=10, italic=True, color=GRAY, align="justify")
    _p(doc, riesgo["tipo"].get("nota") or "", size=10, italic=True, color=GRAY, align="justify")

    _h(doc, "4. Análisis de riesgo (IEC 62305-2)")
    _p(doc, riesgo["areas"]["desarrollo"], align="justify", size=10)
    _p(doc, riesgo["eventos"]["desarrollo"], align="justify", size=10)
    _p(doc, riesgo["perdidas"]["desarrollo"], align="justify", size=10)
    c = riesgo["componentes"]
    _table(doc, ["Componente", "Significado", "Valor"], [
        ["RA", "Lesiones, rayo a la estructura", f"{c['RA']:.3g}"],
        ["RB", "Daño físico / incendio, rayo a la estructura", f"{c['RB']:.3g}"],
        ["RC", "Falla de sistemas internos, rayo a la estructura", f"{c['RC']:.3g}"],
        ["RM", "Falla por rayo cercano (campo magnético)", f"{c['RM']:.3g}"],
        ["RU", "Lesiones, rayo a líneas", f"{c['RU']:.3g}"],
        ["RV", "Daño físico, rayo a líneas", f"{c['RV']:.3g}"],
        ["RW", "Falla de sistemas, rayo a líneas", f"{c['RW']:.3g}"],
        ["RZ", "Falla por rayo cercano a líneas", f"{c['RZ']:.3g}"],
    ], [2.2, 9.5, 5.3])
    filas = []
    for ch in riesgo["checks"]:
        if not ch["aplica"]:
            continue
        ok = ch["cumple"]
        ver = ("CUMPLE", FILL_OK, GREEN) if ok else ("NO CUMPLE", FILL_NO, RED)
        filas.append([ch["id"] + "  " + ch["titulo"], f"{ch['valor']:.3g}", f"{ch['limite']:.0e}", ver])
    _table(doc, ["Riesgo", "Calculado", "RT", "Veredicto"], filas, [7.5, 3.2, 2.6, 3.5])
    if riesgo.get("historial_lpl"):
        _h(doc, "4.1 Selección del LPL", 2)
        _p(doc, riesgo.get("lpl_motivo") or "", align="justify")
        _table(doc, ["LPL", "R1", "R2", "R3", "R4", "¿R ≤ RT?"],
               [[
                   h.get("lpl") or "—",
                   f"{h['R1']:.3g}" if h.get("R1") is not None else "—",
                   f"{h['R2']:.3g}" if h.get("R2") is not None else "—",
                   f"{h['R3']:.3g}" if h.get("R3") is not None else "—",
                   f"{h['R4']:.3g}" if h.get("R4") is not None else "—",
                   "Sí" if h.get("riesgo_ok") else "No",
               ] for h in riesgo["historial_lpl"]],
               [2.2, 3.0, 3.0, 3.0, 3.0, 2.8])

    _h(doc, "5. Diseño del apantallamiento (IEC 62305-3)")
    if not lps.get("requerido"):
        _p(doc, lps.get("mensaje") or "No se exige LPS formal.", align="justify")
    else:
        geo = lps["geo"]
        _p(doc, lps["nivel"]["nombre"] + ". " + lps["metodo"]["nota"], align="justify")
        _kv(doc, [
            ("Clase LPS / LPL", lps["lpl"]),
            ("Radio de la esfera rodante R", _fmt(geo["radio_esfera"], 0, "m")),
            ("Tamaño de malla w", _fmt(geo["w_malla"], 0, "m")),
            ("Cubierta", geo.get("tipo_cubierta_nombre") or "Terraza plana"),
            ("Malla en cubierta", f"{geo['n_x']} × {geo['n_y']}  (Dx={geo['Dx']:.2f} m, Dy={geo['Dy']:.2f} m)"),
            ("Puntas / captores", str(geo["n_puntas"])),
            ("Altura de punta", _fmt(geo["h_punta"], 2, "m")),
            ("Bajantes", str(geo["n_bajantes"])),
            ("Espaciamiento bajantes", geo.get("nota_bajantes") or "IEC 62305-3 Tabla 4"),
            ("Ángulo α", (lps.get("angulo") or {}).get("nota") or "—"),
        ])
        dsg = geo.get("desglose") or {}
        cob = geo.get("cobertura") or {}
        if cob:
            _h(doc, "5.0 Estadio — esfera rodante de las torres", 2)
            _p(doc, cob.get("veredicto") or "", align="justify")
            _kv(doc, [
                ("Radio de esfera R", _fmt(cob.get("R"), 0, "m")),
                ("Cobertura de la cancha", f"{(cob.get('cancha') or {}).get('pct', 0):.0f} %"),
                ("Cobertura de graderías", f"{(cob.get('graderias') or {}).get('pct', 0):.0f} %"),
            ])
            for par in cob.get("pares") or []:
                _p(doc, par.get("nota") or "", size=10, italic=True, color=GRAY, align="justify")
        if geo.get("tipo_cubierta") and geo.get("tipo_cubierta") not in ("plana", "estadio"):
            _h(doc, "5.0 Captación sobre el tejado", 2)
            _p(doc, cub_lps.get("tipo_nota") or "", align="justify", size=10)
            ch = geo.get("chequeo_alero") or {}
            if ch.get("nota"):
                _p(doc, ch["nota"], align="justify", size=10)
            _kv(doc, [
                ("Conductor de cumbrera", _fmt(dsg.get("cumbrera_m"), 1, "m")),
                ("Conductor de aleros / canalones", _fmt(dsg.get("aleros_m"), 1, "m")),
                ("Hastiales", _fmt(dsg.get("hastiales_m"), 1, "m")),
                ("Limatesas", _fmt(dsg.get("limatesas_m"), 1, "m")),
                ("Malla interior (superficie)", _fmt(dsg.get("malla_interior_m"), 1, "m")),
                ("Total eje de captación", _fmt(dsg.get("total_eje_m"), 1, "m")),
            ])
        _pic(doc, fig_planta(geo), 16.2)
        _p(doc, "Figura. Planta de la malla de captación y bajantes.", size=9, italic=True, color=GRAY, align="center")
        _pic(doc, fig_alzado(geo), 16.2)
        _p(doc, "Figura. Alzado de cubierta.", size=9, italic=True, color=GRAY, align="center")
        _pic(doc, fig_corte(geo, "frontal"), 16.2)
        _p(
            doc,
            "Figura. Corte frontal A-A de la envolvente. Esferas rodantes: suelo, techo y entre puntas (IEC 62305-3 Anexo A).",
            size=9, italic=True, color=GRAY, align="center",
        )
        _pic(doc, fig_corte(geo, "lateral"), 16.2)
        _p(
            doc,
            "Figura. Corte lateral B-B de la envolvente. Esferas rodantes: suelo, techo y entre puntas.",
            size=9, italic=True, color=GRAY, align="center",
        )
        _h(doc, "5.1 Distancia de separación", 2)
        _p(doc, lps["separacion"]["desarrollo"], align="justify", size=10)
        _h(doc, "5.2 Puesta a tierra del SPCR", 2)
        t = lps["tierra_calc"]
        ell1_txt = (
            "CUMPLE (re ≥ ℓ1)"
            if t.get("cumple_ell1", True)
            else f"NO CUMPLE (faltan {t.get('delta_ell1', 0.0):.1f} m)"
        )
        retie_txt = "CUMPLE (≤ 10 Ω)" if t.get("cumple_retie", True) else "REQUIERE REFUERZO (> 10 Ω)"
        _kv(doc, [
            ("Disposición", lps["tierra"]["nombre"]),
            ("Anillo tipo B", _fmt(t["anillo_m"], 1, "m")),
            ("Radio equivalente re", _fmt(t["re_m"], 2, "m")),
            ("Varillas", f"{t['n_varillas']} × {t['Lr']:.2f} m"),
            ("ℓ1 mínima tipo A (Fig. 3)", _fmt(t["ell1"], 1, "m")),
            ("Chequeo re ≥ ℓ1 (IEC 62305-3)", ell1_txt),
            ("ρ del terreno", _fmt(t["rho"], 0, "Ω·m")),
            ("Rg orientativa", _fmt(t["Rg_orientativa"], 2, "Ω")),
            ("Verificación RETIE (10 Ω)", retie_txt),
        ])
        _p(doc, t["nota_retie"] + " " + lps["tierra"]["nota"], size=10, italic=True, color=GRAY, align="justify")
        _h(doc, "5.3 Zonas LPZ", 2)
        for z in lps["lpz"]:
            _p(doc, "• " + z, size=10, space_after=3)

    _h(doc, "6. Cuantificación de materiales")
    if lps.get("requerido"):
        q = lps["cuantificacion"]
        _table(doc, ["Ítem", "Cantidad", "Observación"], [
            ["Conductor de captación (eje)", _fmt(q["conductor_cubierta_m"], 1, "m"), q["calibre_captacion"]],
            ["Captación con merma 10 %", _fmt(q["conductor_cubierta_merma_m"], 1, "m"), "Cortes y uniones"],
            ["Bajantes", f"{q['bajantes_und']} und. / {_fmt(q['bajantes_m'], 1, 'm')}", q["calibre_bajante"]],
            ["Anillo de tierra", _fmt(q["anillo_m"], 1, "m"), q["calibre_tierra"]],
            ["Varillas", f"{q['varillas_und']} × {q['varilla_m']:.2f} m", "Mín. 5/8\" RETIE"],
            ["Puntas / captores", f"{q['puntas_und']} × {q['punta_m']:.2f} m", "Esquinas y salientes"],
            ["Uniones", str(q["soldaduras"]), "Exotérmica o compresión"],
            ["Cajas de inspección", str(q["cajas_inspeccion"]), "En bajantes"],
        ], [5.8, 5.2, 6.0])

    spd = res.get("spd") or {}
    if spd.get("items"):
        _h(doc, "6.1 Coordinación de DPS / SPD (IEC 62305-4)", 2)
        _p(doc, spd.get("nota") or "", size=10, align="justify")
        _table(
            doc,
            ["Ubicación", "Tipo", "Iimp / In", "Up máx"],
            [
                [
                    s["ubicacion"],
                    s["tipo"],
                    f"{s['Iimp_kA']:g} / {s['In_kA']:g} kA",
                    f"{s['Up_kV']:.2f} kV",
                ]
                for s in spd["items"]
            ],
            [6.4, 4.4, 3.4, 2.8],
        )

    pres = res.get("presupuesto") or {}
    if pres.get("items"):
        _h(doc, f"6.2 Presupuesto referencial ({pres.get('moneda', 'COP')})", 2)
        _kv(doc, [
            ("Subtotal materiales", f"{pres['subtotal_materiales']:,.0f} {pres['moneda']}"),
            (f"Mano de obra ({int(pres.get('mano_obra_pct', 0.3)*100)} %)", f"{pres['mano_obra']:,.0f} {pres['moneda']}"),
            ("Total estimado", f"{pres['total']:,.0f} {pres['moneda']}"),
        ])

    _h(doc, "7. Conclusiones y recomendaciones")
    _p(doc, riesgo.get("lpl_motivo") or "", align="justify")
    if res.get("advertencia_riesgo"):
        _p(doc, res["advertencia_riesgo"], color=RED, italic=True, align="justify")
    recs = (lps.get("recomendaciones") or [
        "Instalar SPD en acometidas y mantener la equipotencialización, aun si no hay LPS formal.",
    ])
    for i, t in enumerate(recs, 1):
        _p(doc, f"{i}. {t}", size=10, align="justify", space_after=4)

    _h(doc, "8. Referencias")
    for i, t in enumerate([
        "IEC 62305-1:2010. Protection against lightning — Part 1: General principles.",
        "IEC 62305-2:2010. Part 2: Risk management.",
        "IEC 62305-3:2010. Part 3: Physical damage to structures and life hazard.",
        "IEC 62305-4:2010. Part 4: Electrical and electronic systems within structures.",
        "ICONTEC. NTC 4552 (serie). Protección contra descargas eléctricas atmosféricas.",
        "Ministerio de Minas y Energía. RETIE. Artículo 16 y Tabla 15.4 (SPCR, Rg de referencia 10 Ω).",
    ], 1):
        _p(doc, f"[{i}]  {t}", size=10, space_after=3)

    _h(doc, "9. Responsabilidad")
    _p(doc, "Los resultados dependen de Ng, de la geometría, de las acometidas y de los supuestos de incendio y ocupación. "
       "Debe firmarla un ingeniero electricista con matrícula profesional vigente.", align="justify")
    # tabla nativa de firmas
    tbl = doc.add_table(rows=4, cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    heads = ["Rol", "Nombre", "M.P.", "Firma / fecha"]
    body = [
        ["Diseño", idn.get("ingeniero") or " ", idn.get("matricula_profesional") or " ", " "],
        ["Revisión", " ", " ", " "],
        ["Aprobación", idn.get("nombre_cliente") or " ", " ", " "],
    ]
    anchos = [1984, 2835, 1984, 2835]
    tbl.autofit = False
    grid = OxmlElement("w:tblGrid")
    for a in anchos:
        g = OxmlElement("w:gridCol")
        g.set(qn("w:w"), str(a))
        grid.append(g)
    tbl._tbl.insert(1, grid)
    for j, h in enumerate(heads):
        cell = tbl.rows[0].cells[j]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            _set_run_font(run, size=9, bold=True, color=WHITE)
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="0F2A44" w:val="clear"/>')
        cell._tc.get_or_add_tcPr().append(shd)
    for i, row in enumerate(body):
        for j, val in enumerate(row):
            tbl.rows[i + 1].cells[j].text = val

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
