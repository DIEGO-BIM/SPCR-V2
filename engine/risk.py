"""Gestión del riesgo — IEC 62305-2:2010 / NTC 4552-2."""

from __future__ import annotations

import copy
from typing import Any

from .constants import (
    CD_EMPLAZAMIENTO,
    CE_AMBIENTE,
    CI_LINEA,
    CT_LINEA,
    HZ_PELIGRO,
    NIVELES_LPS,
    PI,
    PTA_MEDIDAS,
    RA_PISO,
    RF_INCENDIO,
    RP_INCENDIO,
    RT,
    SIN_LPS,
    TIPOS_CONSTRUCCION,
)
from .cubierta import altura_para_riesgo, geometria_cubierta
from .estadio import es_estadio

ORDEN_LPL = {None: 0, "ninguno": 0, "IV": 1, "III": 2, "II": 3, "I": 4}


def _f(x, default=0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _nivel_info(lpl: str | None) -> dict[str, Any]:
    if not lpl or str(lpl).lower() in ("ninguno", "none", "0"):
        return dict(SIN_LPS)
    return NIVELES_LPS.get(str(lpl).upper(), SIN_LPS)


def areas_captacion(L: float, W: float, H: float) -> dict[str, Any]:
    """IEC 62305-2 Anexo A: Ad, Am."""
    if min(L, W, H) <= 0:
        raise ValueError("Las dimensiones L, W y H de la construcción deben ser mayores que cero.")
    Ad = L * W + 2.0 * H * (L + W) + PI * H * H
    Am = 2.0 * 500.0 * (L + W) + PI * 500.0 ** 2 - Ad
    Am = max(Am, 0.0)
    return {
        "Ad": Ad,
        "Am": Am,
        "formula_Ad": "Ad = L·W + 2H(L+W) + πH²",
        "formula_Am": "Am = 2·500·(L+W) + π·500² − Ad",
        "norma": "IEC 62305-2:2010 Anexo A",
        "desarrollo": (
            f"L = {L:.2f} m, W = {W:.2f} m, H = {H:.2f} m "
            f"(H = cota del punto más alto: cumbrera o terraza). "
            f"Ad = {Ad:.1f} m². Am = {Am:.0f} m² (captación 500 m para rayos cercanos)."
        ),
    }


def area_linea(Lc_m: float, Ha: float = 0.0, Hb: float = 0.0) -> dict[str, float]:
    """IEC 62305-2:2010 Anexo A.4 — áreas de captación de línea Al y Ai."""
    Lc = min(max(Lc_m, 0.0), 1000.0)
    if Lc <= 0:
        return {"Lc": 0.0, "Al": 0.0, "Ai": 0.0}
    return {"Lc": Lc, "Al": 40.0 * Lc, "Ai": 4000.0 * Lc}


def eventos(Ng: float, areas: dict, Cd: float, Ce: float, lineas: list[dict]) -> dict[str, Any]:
    if Ng <= 0:
        raise ValueError("La densidad de descargas Ng debe ser > 0 (1/km²·año).")
    Nd = Ng * areas["Ad"] * Cd * 1e-6
    Nm = Ng * areas["Am"] * 1e-6
    Nl = 0.0
    Ni = 0.0
    detalle = []
    for lin in lineas:
        if lin["Lc"] <= 0:
            continue
        n_l = Ng * lin["Al"] * lin["Ci"] * Ce * lin["Ct"] * 1e-6
        n_i = Ng * lin["Ai"] * lin["Ci"] * Ce * lin["Ct"] * 1e-6
        Nl += n_l
        Ni += n_i
        detalle.append({**lin, "Nl": n_l, "Ni": n_i})
    return {
        "Ng": Ng,
        "Cd": Cd,
        "Ce": Ce,
        "Nd": Nd,
        "Nm": Nm,
        "Nl": Nl,
        "Ni": Ni,
        "lineas": detalle,
        "norma": "IEC 62305-2:2010 Anexo A",
        "formula": "Nd = Ng·Ad·Cd·10⁻⁶ ;  Nm = Ng·Am·10⁻⁶ ;  Nl = Ng·Al·Ci·Ce·Ct·10⁻⁶",
        "desarrollo": (
            f"Ng = {Ng:g} 1/km²·año, Cd = {Cd:g}, Ce = {Ce:g}. "
            f"Nd = {Nd:.4g}/año, Nm = {Nm:.4g}/año, Nl = {Nl:.4g}/año, Ni = {Ni:.4g}/año."
        ),
    }


def _PA(lpl: str | None, PTA: float) -> float:
    info = _nivel_info(lpl)
    if info.get("PB", 1) >= 1.0:
        return min(1.0, PTA)
    return min(1.0, 0.01 * PTA)


def _PB(lpl: str | None) -> float:
    return float(_nivel_info(lpl).get("PB", 1.0))


def _PC(lpl: str | None, tiene_spd: bool) -> float:
    if not tiene_spd:
        return 1.0
    return float(_nivel_info(lpl).get("PSPD", 1.0))


def _PM(
    lpl: str | None,
    malla_m: float | None,
    KS3: float,
    PC: float,
    KS2: float = 1.0,
    Uw_kV: float | None = None,
) -> float:
    """IEC 62305-2:2010 Tabla B.5 — PMS = (KS1 · KS2 · KS3 · KS4)² ; PM = PMS · PSPD."""
    info = _nivel_info(lpl)
    if info.get("PB", 1) >= 1.0:
        KS1 = 1.0
    else:
        w = malla_m if malla_m else info.get("malla_m") or 20.0
        KS1 = min(1.0, 0.12 * float(w))
    KS2 = min(1.0, max(0.01, float(KS2)))
    KS3 = min(1.0, max(0.01, float(KS3)))
    if Uw_kV and float(Uw_kV) > 0:
        KS4 = min(1.0, 1.0 / float(Uw_kV))
    else:
        KS4 = 1.0
    PMS = min(1.0, (KS1 * KS2 * KS3 * KS4) ** 2)
    return min(1.0, PMS * PC)


def perdidas(datos: dict, tipo: dict) -> dict[str, Any]:
    ra = RA_PISO[datos.get("piso") or "tierra"]["ra"]
    rf = RF_INCENDIO[datos.get("rf") or tipo["rf"]]["rf"]
    rp = RP_INCENDIO[datos.get("rp") or "manual"]["rp"]
    hz = HZ_PELIGRO[datos.get("hz") or tipo["hz"]]["hz"]
    lt = float(tipo["lt"])
    lf = float(tipo["lf"])
    lo = float(tipo["lo"])
    lo_vidas = float(tipo.get("lo_vidas") or 0.0)
    if tipo.get("explosion") or datos.get("rf") == "explosion":
        lo_vidas = max(lo_vidas, 0.1)
    nz = max(_f(datos.get("personas"), 1.0), 1.0)
    nt = max(_f(datos.get("personas_total") or datos.get("personas"), nz), nz)
    tz = min(max(_f(datos.get("horas_ocupacion"), 8760.0), 1.0), 8760.0)
    factor_tiempo = (nz / nt) * (tz / 8760.0)
    LA = ra * lt * factor_tiempo
    LB = rp * rf * hz * lf * factor_tiempo
    LC = lo_vidas * factor_tiempo
    LC_svc = lo * factor_tiempo

    # Pérdidas económicas (R4 — IEC 62305-2 Anexo C.6 / Tabla C.12)
    tipo_c = datos.get("tipo_construccion") or "vivienda"
    lt4 = _f(datos.get("lt4"), 1e-4 if datos.get("animales") else 0.0)
    if tipo.get("explosion") or datos.get("rf") == "explosion":
        lf4_def, lo4_def = 0.5, 1e-1
    elif tipo_c in ("hospital", "industrial", "datos", "comercial"):
        lf4_def, lo4_def = 0.2, 1e-2
    else:
        lf4_def, lo4_def = 0.1, 1e-3
    lf4 = _f(datos.get("lf4"), lf4_def)
    lo4 = _f(datos.get("lo4"), lo4_def)
    LA4 = ra * lt4
    LB4 = rp * rf * lf4
    LC4 = lo4

    return {
        "ra": ra, "rf": rf, "rp": rp, "hz": hz,
        "lt": lt, "lf": lf, "lo": lo, "lo_vidas": lo_vidas,
        "factor_tiempo": factor_tiempo,
        "LA": LA, "LB": LB, "LC": LC, "LC_svc": LC_svc,
        "LM": LC, "LU": LA, "LV": LB, "LW": LC, "LZ": LC,
        "LA4": LA4, "LB4": LB4, "LC4": LC4,
        "norma": "IEC 62305-2:2010 Anexos B y C",
        "desarrollo": (
            f"ra={ra:g}, rf={rf:g}, rp={rp:g}, hz={hz:g}. "
            f"Ocupación = {factor_tiempo:.3g}. LA={LA:.3g}, LB={LB:.3g}, LC={LC:.3g}."
        ),
    }


def componentes(
    ev,
    lpl,
    perd,
    PTA,
    tiene_spd,
    KS3,
    malla_m,
    linea_apantallada,
    KS2: float = 1.0,
    Uw_kV: float | None = None,
) -> dict[str, Any]:
    PA = _PA(lpl, PTA)
    PB = _PB(lpl)
    PC = _PC(lpl, tiene_spd)
    PM = _PM(lpl, malla_m, KS3, PC, KS2=KS2, Uw_kV=Uw_kV)
    PU = PA * (0.4 if linea_apantallada else 1.0)
    Nd, Nm, Nl, Ni = ev["Nd"], ev["Nm"], ev["Nl"], ev["Ni"]
    RA = Nd * PA * perd["LA"]
    RB = Nd * PB * perd["LB"]
    RC = Nd * PC * perd["LC"]
    RM = Nm * PM * perd["LM"]
    RU = Nl * PU * perd["LU"]
    RV = Nl * PB * perd["LV"]
    RW = Nl * PC * perd["LW"]
    RZ = Ni * PC * perd["LZ"]
    R1 = RA + RB + RC + RM + RU + RV + RW + RZ
    LCs = perd.get("LC_svc", perd["LC"])
    R2 = RB + Nd * PC * LCs + Nm * PM * LCs + RV + Nl * PC * LCs + Ni * PC * LCs
    R3 = RB + RV
    LA4 = perd.get("LA4", 0.0)
    LB4 = perd.get("LB4", perd["LB"])
    LC4 = perd.get("LC4", perd["LC"])
    R4 = (
        Nd * (PA * LA4 + PB * LB4 + PC * LC4)
        + Nm * PM * LC4
        + Nl * (PU * LA4 + PB * LB4 + PC * LC4)
        + Ni * PC * LC4
    )
    return {
        "PA": PA, "PB": PB, "PC": PC, "PM": PM, "PU": PU, "PV": PB, "PW": PC, "PZ": PC,
        "RA": RA, "RB": RB, "RC": RC, "RM": RM, "RU": RU, "RV": RV, "RW": RW, "RZ": RZ,
        "R1": R1, "R2": R2, "R3": R3, "R4": R4,
        "lpl": lpl or "ninguno",
        "norma": "IEC 62305-2:2010 §6",
        "formula": "Rx = Nx · Px · Lx  ;  R1 = Σ componentes",
    }


def _lineas_desde(datos: dict, H: float) -> list[dict]:
    lineas = []
    for key, etiqueta, ct_def in (
        ("linea_energia", "Energía", "bt"),
        ("linea_telecom", "Telecom", "telecom"),
    ):
        bloque = datos.get(key) or {}
        if not isinstance(bloque, dict):
            continue
        Lc = _f(bloque.get("Lc"))
        if Lc <= 0:
            continue
        ci_id = bloque.get("Ci") or "aerea"
        ct_id = bloque.get("Ct") or ct_def
        ar = area_linea(Lc, H, _f(bloque.get("Hb"), 0.0))
        lineas.append(
            {
                "nombre": etiqueta,
                "Lc": ar["Lc"],
                "Al": ar["Al"],
                "Ai": ar["Ai"],
                "Ci": CI_LINEA.get(ci_id, CI_LINEA["aerea"])["Ci"],
                "Ct": CT_LINEA.get(ct_id, CT_LINEA["bt"])["Ct"],
                "ci_id": ci_id,
                "ct_id": ct_id,
                "apantallada": bool(bloque.get("apantallada")),
            }
        )
    return lineas


def evaluar_caso(datos: dict, lpl: str | None) -> dict[str, Any]:
    datos = copy.deepcopy(datos)
    tipo_id = datos.get("tipo_construccion") or "vivienda"
    tipo = TIPOS_CONSTRUCCION.get(tipo_id) or TIPOS_CONSTRUCCION["vivienda"]
    L, W = _f(datos.get("L")), _f(datos.get("W"))
    H = altura_para_riesgo(datos)
    if es_estadio(datos) or L <= 0 or W <= 0 or H <= 0:
        g = geometria_cubierta(datos)
        L, W, H = g["L"], g["W"], g["H_max"]
        datos["L"], datos["W"], datos["H"] = L, W, H
    areas = areas_captacion(L, W, H)
    Cd = CD_EMPLAZAMIENTO[datos.get("emplazamiento") or "aislada"]["Cd"]
    Ce = CE_AMBIENTE[datos.get("ambiente") or "suburbano"]["Ce"]
    Ng = _f(datos.get("Ng"))
    if Ng <= 0:
        raise ValueError("Indique Ng (descargas/km²·año) o una ciudad con valor típico.")
    lineas = _lineas_desde(datos, H)
    ev = eventos(Ng, areas, Cd, Ce, lineas)
    perd = perdidas(datos, tipo)
    PTA = PTA_MEDIDAS[datos.get("pta") or "ninguna"]["PTA"]
    tiene_spd = bool(datos.get("tiene_spd"))
    if lpl and str(lpl).lower() not in ("ninguno", "none", "0"):
        tiene_spd = True if datos.get("tiene_spd", True) else tiene_spd
    KS2 = _f(datos.get("KS2"), 1.0) or 1.0
    KS3 = _f(datos.get("KS3"), 1.0) or 1.0
    Uw_kV = _f(datos.get("Uw_kV"), 0.0) or None
    info = _nivel_info(lpl)
    linea_ap = any(x.get("apantallada") for x in lineas)
    comp = componentes(ev, lpl, perd, PTA, tiene_spd, KS3, info.get("malla_m"), linea_ap, KS2=KS2, Uw_kV=Uw_kV)

    servicio = bool(tipo.get("servicio_publico") or datos.get("servicio_publico"))
    cultural = bool(tipo.get("cultural") or datos.get("cultural"))
    checks = [
        {"id": "R1", "titulo": "Pérdida de vidas humanas", "valor": comp["R1"], "limite": RT["R1"],
         "cumple": comp["R1"] <= RT["R1"], "aplica": True, "obligatorio": True},
        {"id": "R2", "titulo": "Pérdida de servicio público", "valor": comp["R2"], "limite": RT["R2"],
         "cumple": comp["R2"] <= RT["R2"], "aplica": servicio, "obligatorio": servicio},
        {"id": "R3", "titulo": "Pérdida de patrimonio cultural", "valor": comp["R3"], "limite": RT["R3"],
         "cumple": comp["R3"] <= RT["R3"], "aplica": cultural, "obligatorio": cultural},
        {"id": "R4", "titulo": "Pérdidas económicas", "valor": comp["R4"], "limite": RT["R4"],
         "cumple": comp["R4"] <= RT["R4"], "aplica": bool(datos.get("evaluar_R4", True)), "obligatorio": False},
    ]
    ok = all(c["cumple"] for c in checks if c["aplica"] and c["obligatorio"])
    return {
        "tipo_id": tipo_id, "tipo": tipo, "areas": areas, "eventos": ev,
        "perdidas": perd, "componentes": comp, "checks": checks,
        "riesgo_ok": ok, "lpl": lpl or "ninguno", "RT": RT,
    }


def seleccionar_lpl(datos: dict) -> dict[str, Any]:
    datos = copy.deepcopy(datos)
    tipo = TIPOS_CONSTRUCCION.get(datos.get("tipo_construccion") or "vivienda") or TIPOS_CONSTRUCCION["vivienda"]
    forzado = (datos.get("lpl_forzado") or "").upper()
    if forzado in NIVELES_LPS:
        caso = evaluar_caso(datos, forzado)
        caso["lpl_seleccionado"] = forzado
        caso["lpl_motivo"] = "Nivel de protección fijado por el diseñador."
        caso["historial_lpl"] = [{
            "lpl": forzado,
            "R1": caso["componentes"]["R1"],
            "R2": caso["componentes"]["R2"],
            "R3": caso["componentes"]["R3"],
            "R4": caso["componentes"]["R4"],
            "riesgo_ok": caso["riesgo_ok"],
        }]
        return caso

    min_tipo = tipo.get("lpl_minimo")
    historial = []
    ultimo = None
    for lpl in (None, "IV", "III", "II", "I"):
        caso = evaluar_caso(datos, lpl)
        historial.append({
            "lpl": lpl or "ninguno",
            "R1": caso["componentes"]["R1"],
            "R2": caso["componentes"]["R2"],
            "R3": caso["componentes"]["R3"],
            "R4": caso["componentes"]["R4"],
            "riesgo_ok": caso["riesgo_ok"],
        })
        ultimo = caso
        if not caso["riesgo_ok"]:
            continue
        if min_tipo and ORDEN_LPL.get(lpl, 0) < ORDEN_LPL.get(min_tipo, 0):
            continue
        caso["lpl_seleccionado"] = lpl or "ninguno"
        caso["lpl_motivo"] = (
            "No se requiere LPS formal: los riesgos aplicables cumplen RT."
            if lpl is None
            else f"El nivel {lpl} reduce los riesgos aplicables por debajo de RT."
        )
        if min_tipo and lpl and ORDEN_LPL.get(lpl, 0) >= ORDEN_LPL.get(min_tipo, 0):
            caso["lpl_motivo"] += f" El tipo de construcción exige como mínimo {min_tipo}."
        caso["historial_lpl"] = historial
        return caso

    caso = ultimo or evaluar_caso(datos, "I")
    caso["lpl_seleccionado"] = "I"
    caso["lpl_motivo"] = (
        "Aun con LPL I el riesgo residual supera RT. Se adopta el máximo nivel y se "
        "deben añadir SPD, apantallamiento espacial, restricciones o extinción automática."
    )
    caso["advertencia_riesgo"] = caso["lpl_motivo"]
    caso["historial_lpl"] = historial
    return caso
