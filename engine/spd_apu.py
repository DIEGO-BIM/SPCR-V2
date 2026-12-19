"""Dimensionamiento de DPS/SPD (IEC 62305-4), Presupuesto APU y exportación Excel."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PRECIOS_DEFAULT_COP: dict[str, dict[str, Any]] = {
    "captacion": {"descripcion": "Conductor de captación (cobre/Al según diseño)", "unidad": "m", "precio": 48000.0},
    "bajante": {"descripcion": "Conductor bajante y accesorios de fijación", "unidad": "m", "precio": 45000.0},
    "anillo": {"descripcion": "Conductor anillo de puesta a tierra", "unidad": "m", "precio": 52000.0},
    "varilla": {"descripcion": "Varilla de puesta a tierra 5/8\" × 2,40 m cobre-acero", "unidad": "und", "precio": 135000.0},
    "punta": {"descripcion": "Punta captadora Franklin / mástil en cobre o acero inox.", "unidad": "und", "precio": 260000.0},
    "soldadura": {"descripcion": "Unión exotérmica / conector certificado", "unidad": "und", "precio": 55000.0},
    "caja": {"descripcion": "Caja de inspección de puesta a tierra con tapa", "unidad": "und", "precio": 165000.0},
    "spd_t1": {"descripcion": "DPS Tipo 1+2 coordinador de onda 10/350 µs (tablero principal)", "unidad": "und", "precio": 1450000.0},
    "spd_t2": {"descripcion": "DPS Tipo 2 protección secundaria 8/20 µs (subtablero)", "unidad": "und", "precio": 520000.0},
    "spd_tel": {"descripcion": "DPS línea de telecomunicaciones / datos / PoE", "unidad": "und", "precio": 380000.0},
}

_IIMP_POR_LPL = {"I": 25.0, "II": 18.75, "III": 12.5, "IV": 12.5}


def dimensionar_spd(datos: dict[str, Any], lpl: str, riesgo: dict[str, Any]) -> dict[str, Any]:
    """Calcula la coordinación de DPS/SPD según IEC 62305-4 y LPL."""
    uw = float(datos.get("Uw_kV") or 1.5)
    up_max = min(1.5, 0.8 * uw)
    items: list[dict[str, Any]] = []

    en_lc = float((datos.get("linea_energia") or {}).get("Lc") or 0.0)
    tel_lc = float((datos.get("linea_telecom") or {}).get("Lc") or 0.0)
    requiere_lps = lpl in _IIMP_POR_LPL

    if requiere_lps or en_lc > 0:
        if requiere_lps:
            iimp = _IIMP_POR_LPL[lpl]
            items.append({
                "ubicacion": "Tablero general / acometida principal (LPZ 0 → 1)",
                "tipo": "Tipo 1 + 2 (Clase I+II)",
                "onda": "10/350 µs + 8/20 µs",
                "Iimp_kA": iimp,
                "In_kA": 40.0,
                "Up_kV": round(up_max, 2),
                "cantidad": 1,
                "codigo_apu": "spd_t1",
                "norma": f"IEC 62305-4 / LPL {lpl}",
            })
        else:
            items.append({
                "ubicacion": "Tablero general / acometida principal (LPZ 0B → 1)",
                "tipo": "Tipo 2 (Clase II)",
                "onda": "8/20 µs",
                "Iimp_kA": 0.0,
                "In_kA": 20.0,
                "Up_kV": round(up_max, 2),
                "cantidad": 1,
                "codigo_apu": "spd_t2",
                "norma": "IEC 62305-4 (protección básica)",
            })

    tipo_c = datos.get("tipo_construccion") or "vivienda"
    if requiere_lps or tipo_c in ("hospital", "datos", "industrial", "comercial"):
        items.append({
            "ubicacion": "Subtableros críticos / cargas sensibles (LPZ 1 → 2)",
            "tipo": "Tipo 2 (Clase II)",
            "onda": "8/20 µs",
            "Iimp_kA": 0.0,
            "In_kA": 20.0,
            "Up_kV": min(1.2, round(up_max, 2)),
            "cantidad": 1,
            "codigo_apu": "spd_t2",
            "norma": "IEC 62305-4 §5.3",
        })

    if tel_lc > 0 or tipo_c in ("hospital", "datos", "oficinas"):
        items.append({
            "ubicacion": "Rack de comunicaciones / acometida telecom (LPZ 0 → 1)",
            "tipo": "SPD Datos / Señal (Cat. D1/C2)",
            "onda": "10/350 µs + 8/20 µs",
            "Iimp_kA": 2.5 if requiere_lps else 0.0,
            "In_kA": 10.0,
            "Up_kV": 0.6,
            "cantidad": 1,
            "codigo_apu": "spd_tel",
            "norma": "IEC 61643-21 / 62305-4",
        })

    return {
        "Uw_kV": uw,
        "Up_max_kV": round(up_max, 2),
        "items": items,
        "nota": f"Coordinación energética con Up ≤ 0,8·Uw = {up_max:.2f} kV (Uw = {uw:.2f} kV).",
    }


def calcular_presupuesto(
    lps: dict[str, Any],
    spd: dict[str, Any],
    precios_usuario: dict[str, float] | None = None,
    moneda: str = "COP",
    mano_obra_pct: float = 0.30,
) -> dict[str, Any]:
    """Calcula el presupuesto APU a partir de la cuantificación del LPS y DPS."""
    precios = {k: float(v["precio"]) for k, v in PRECIOS_DEFAULT_COP.items()}
    if isinstance(precios_usuario, dict):
        for k, v in precios_usuario.items():
            try:
                if float(v) >= 0:
                    precios[k] = float(v)
            except (TypeError, ValueError):
                pass

    items: list[dict[str, Any]] = []

    def _add(codigo: str, cantidad: float, desc_override: str | None = None):
        if cantidad <= 0:
            return
        meta = PRECIOS_DEFAULT_COP[codigo]
        pu = precios[codigo]
        cant = round(float(cantidad), 2)
        items.append({
            "codigo": codigo,
            "descripcion": desc_override or meta["descripcion"],
            "unidad": meta["unidad"],
            "cantidad": cant,
            "precio_unitario": pu,
            "subtotal": round(cant * pu, 2),
        })

    if lps.get("requerido"):
        q = lps["cuantificacion"]
        _add("captacion", q["conductor_cubierta_merma_m"], f"Conductor de captación ({q['calibre_captacion']})")
        _add("bajante", q["bajantes_m"], f"Bajantes ({q['calibre_bajante']})")
        _add("anillo", q["anillo_m"], f"Anillo de puesta a tierra ({q['calibre_tierra']})")
        _add("varilla", q["varillas_und"], f"Varillas de puesta a tierra ({q['varilla_m']:.2f} m)")
        _add("punta", q["puntas_und"], f"Puntas captoras ({q['punta_m']:.2f} m)")
        _add("soldadura", q["soldaduras"])
        _add("caja", q["cajas_inspeccion"])

    for s in spd.get("items") or []:
        _add(s["codigo_apu"], s.get("cantidad", 1), f"{s['tipo']} — {s['ubicacion']}")

    sub_mat = round(sum(it["subtotal"] for it in items), 2)
    mano_obra = round(sub_mat * max(0.0, mano_obra_pct), 2)
    total = round(sub_mat + mano_obra, 2)
    return {
        "moneda": moneda or "COP",
        "items": items,
        "subtotal_materiales": sub_mat,
        "mano_obra_pct": mano_obra_pct,
        "mano_obra": mano_obra,
        "total": total,
    }


def generar_excel_apu(res: dict[str, Any]) -> bytes:
    """Genera un libro Excel (.xlsx) con Resumen, Presupuesto APU y Cuadro DPS."""
    wb = Workbook()
    navy = PatternFill("solid", fgColor="0F2940")
    sub_fill = PatternFill("solid", fgColor="EFE6D5")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True)
    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Hoja 1: Presupuesto APU
    ws = wb.active
    ws.title = "Presupuesto APU"
    idn = res["identificacion"]
    pres = res["presupuesto"]
    ws["A1"] = f"PRESUPUESTO SPCR — {idn.get('nombre_proyecto') or 'Proyecto'}"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="0F2940")
    ws["A2"] = f"Cliente: {idn.get('nombre_cliente') or '—'} | Ciudad: {idn.get('ciudad') or '—'} | LPL: {res['resumen']['lpl']}"

    headers = ["Código", "Descripción", "Unidad", "Cantidad", f"Precio Unit. ({pres['moneda']})", f"Subtotal ({pres['moneda']})"]
    ws.append([])
    ws.append(headers)
    for col in range(1, 7):
        c = ws.cell(row=4, column=col)
        c.fill = navy
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")

    start_row = 5
    for idx, it in enumerate(pres["items"], start=start_row):
        ws.append([it["codigo"], it["descripcion"], it["unidad"], it["cantidad"], it["precio_unitario"], f"=D{idx}*E{idx}"])
        for col in range(1, 7):
            cell = ws.cell(row=idx, column=col)
            cell.border = border
            if col in (4, 5, 6):
                cell.number_format = "#,##0.00"

    end_row = start_row + len(pres["items"]) - 1
    r_sub = end_row + 1
    ws.cell(row=r_sub, column=5, value="Subtotal Materiales").font = bold_font
    ws.cell(row=r_sub, column=6, value=f"=SUM(F{start_row}:F{end_row})" if end_row >= start_row else 0).font = bold_font
    ws.cell(row=r_sub, column=6).number_format = "#,##0.00"

    r_mo = r_sub + 1
    ws.cell(row=r_mo, column=5, value=f"Mano de obra ({int(pres['mano_obra_pct']*100)}%)").font = bold_font
    ws.cell(row=r_mo, column=6, value=f"=F{r_sub}*{pres['mano_obra_pct']}").font = bold_font
    ws.cell(row=r_mo, column=6).number_format = "#,##0.00"

    r_tot = r_mo + 1
    ws.cell(row=r_tot, column=5, value="TOTAL ESTIMADO").font = bold_font
    ws.cell(row=r_tot, column=5).fill = sub_fill
    ws.cell(row=r_tot, column=6, value=f"=F{r_sub}+F{r_mo}").font = bold_font
    ws.cell(row=r_tot, column=6).fill = sub_fill
    ws.cell(row=r_tot, column=6).number_format = "#,##0.00"

    widths = [12, 48, 10, 12, 18, 18]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Hoja 2: Cuadro DPS (IEC 62305-4)
    ws_spd = wb.create_sheet("Cuadro DPS IEC 62305-4")
    spd = res["spd"]
    ws_spd["A1"] = "COORDINACIÓN DE DPS / SPD (IEC 62305-4)"
    ws_spd["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F2940")
    ws_spd["A2"] = spd["nota"]
    ws_spd.append([])
    ws_spd.append(["Ubicación", "Tipo", "Forma de onda", "Iimp (kA)", "In (kA)", "Up máx (kV)", "Cant.", "Norma"])
    for col in range(1, 9):
        c = ws_spd.cell(row=4, column=col)
        c.fill = navy
        c.font = hdr_font
    for s in spd["items"]:
        ws_spd.append([s["ubicacion"], s["tipo"], s["onda"], s["Iimp_kA"], s["In_kA"], s["Up_kV"], s["cantidad"], s["norma"]])
    for i, w in enumerate([42, 24, 20, 12, 12, 14, 8, 22], start=1):
        ws_spd.column_dimensions[get_column_letter(i)].width = w

    bio = BytesIO()
    wb.save(bio)
    return bio.getvalue()
