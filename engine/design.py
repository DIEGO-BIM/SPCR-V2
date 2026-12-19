"""Orquestación: riesgo IEC 62305-2 + diseño LPS IEC 62305-3."""

from __future__ import annotations

import copy
from typing import Any

from .constants import CIUDADES_NG, TIPOS_CONSTRUCCION
from .cubierta import geometria_cubierta
from .lps import diseno_lps
from .risk import _f, seleccionar_lpl
from .spd_apu import calcular_presupuesto, dimensionar_spd


def _resolver_ng(datos: dict) -> float:
    ciudad = datos.get("ciudad_ng") or "personalizado"
    if ciudad != "personalizado" and ciudad in CIUDADES_NG and CIUDADES_NG[ciudad]["Ng"]:
        if not _f(datos.get("Ng")):
            datos["Ng"] = CIUDADES_NG[ciudad]["Ng"]
            datos["Td"] = CIUDADES_NG[ciudad]["Td"]
    ng = _f(datos.get("Ng"))
    if ng <= 0 and _f(datos.get("Td")) > 0:
        ng = 0.1 * _f(datos.get("Td"))
        datos["Ng"] = ng
    return ng


def analizar(datos: dict[str, Any]) -> dict[str, Any]:
    datos = copy.deepcopy(datos)
    _resolver_ng(datos)
    riesgo = seleccionar_lpl(datos)
    lpl = riesgo["lpl_seleccionado"]
    lps = diseno_lps(datos, lpl if lpl != "ninguno" else "")
    spd = dimensionar_spd(datos, lpl, riesgo)
    presupuesto = calcular_presupuesto(
        lps,
        spd,
        precios_usuario=datos.get("precios_apu"),
        moneda=str(datos.get("moneda") or "COP"),
    )
    pasos = _pasos(riesgo, lps)
    idn = {
        "nombre_proyecto": str(datos.get("nombre_proyecto") or "").strip(),
        "nombre_cliente": str(datos.get("nombre_cliente") or "").strip(),
        "direccion": str(datos.get("direccion") or "").strip(),
        "ciudad": str(datos.get("ciudad") or "").strip(),
        "departamento": str(datos.get("departamento") or "").strip(),
        "ingeniero": str(datos.get("ingeniero") or "").strip(),
        "matricula_profesional": str(datos.get("matricula_profesional") or "").strip(),
        "empresa_diseno": str(datos.get("empresa_diseno") or "").strip(),
        "logo_b64": str(datos.get("logo_b64") or "").strip(),
        "fecha": str(datos.get("fecha") or "").strip(),
        "tipo_construccion": riesgo["tipo_id"],
        "tipo_nombre": riesgo["tipo"]["nombre"],
    }
    c = riesgo["componentes"]
    cub = geometria_cubierta(datos)
    geo_in = {
        "L": _f(datos.get("L")),
        "W": _f(datos.get("W")),
        "H": _f(datos.get("H")),
        "H_alero": cub["H_alero"],
        "H_cumbrera": cub["H_cumbrera"],
        "H_max": cub["H_max"],
        "tipo_cubierta": cub["tipo"],
        "tipo_cubierta_nombre": cub["tipo_nombre"],
        "beta_deg": cub["beta_deg"],
        "Ng": _f(datos.get("Ng")),
    }
    resumen = {
        "lpl": lpl,
        "lpl_nombre": (lps.get("nivel") or {}).get("nombre") if lps.get("requerido") else "Sin LPS formal",
        "R1": c["R1"],
        "R2": c["R2"],
        "R3": c["R3"],
        "R4": c["R4"],
        "RT1": riesgo["RT"]["R1"],
        "riesgo_ok": riesgo["riesgo_ok"],
        "Nd": riesgo["eventos"]["Nd"],
        "Ng": riesgo["eventos"]["Ng"],
        "Ad": riesgo["areas"]["Ad"],
        "radio_esfera": (lps.get("nivel") or {}).get("radio_esfera_m"),
        "malla": (lps.get("nivel") or {}).get("malla_m"),
        "bajantes": (lps.get("geo") or {}).get("n_bajantes"),
        "puntas": (lps.get("geo") or {}).get("n_puntas"),
        "tipo_cubierta": cub["tipo"],
        "tipo_cubierta_nombre": cub["tipo_nombre"],
        "beta_deg": cub["beta_deg"],
        "H_max": cub["H_max"],
        "n_torres": len(cub.get("torres") or []),
        "cancha_pct": ((lps.get("geo") or {}).get("cobertura") or {}).get("cancha", {}).get("pct") if lps.get("geo") else None,
        "graderias_pct": ((lps.get("geo") or {}).get("cobertura") or {}).get("graderias", {}).get("pct") if lps.get("geo") else None,
        "s_aire": (lps.get("separacion") or {}).get("s_aire"),
        "Rg": (lps.get("tierra_calc") or {}).get("Rg_orientativa"),
        "seguridad_ok": riesgo["riesgo_ok"] or (lpl == "I"),
    }
    return {
        "identificacion": idn,
        "entrada": {
            "L": geo_in["L"], "W": geo_in["W"], "H": geo_in["H"],
            "H_alero": geo_in["H_alero"],
            "H_cumbrera": geo_in["H_cumbrera"],
            "H_max": geo_in["H_max"],
            "tipo_cubierta": geo_in["tipo_cubierta"],
            "tipo_cubierta_nombre": geo_in["tipo_cubierta_nombre"],
            "beta_deg": geo_in["beta_deg"],
            "Ng": geo_in["Ng"],
            "tipo": riesgo["tipo_id"],
            "metodo": datos.get("metodo_captacion") or "mixto",
            "material": datos.get("material") or "cobre",
        },
        "riesgo": riesgo,
        "lps": lps,
        "spd": spd,
        "presupuesto": presupuesto,
        "pasos": pasos,
        "resumen": resumen,
        "advertencia_riesgo": riesgo.get("advertencia_riesgo"),
    }


def _pasos(riesgo: dict, lps: dict) -> list[dict[str, Any]]:
    ev = riesgo["eventos"]
    ar = riesgo["areas"]
    c = riesgo["componentes"]
    pasos = [
        {"id": "A1", "titulo": "Área de captación de la estructura Ad", "norma": ar["norma"],
         "formula": ar["formula_Ad"], "desarrollo": ar["desarrollo"], "resultado": ar["Ad"], "unidad": "m²"},
        {"id": "A2", "titulo": "Área de captación de rayos cercanos Am", "norma": ar["norma"],
         "formula": ar["formula_Am"], "desarrollo": ar.get("desarrollo", ""), "resultado": ar["Am"], "unidad": "m²"},
        {"id": "N1", "titulo": "Número anual de rayos a la estructura Nd", "norma": ev["norma"],
         "formula": ev["formula"], "desarrollo": ev["desarrollo"], "resultado": ev["Nd"], "unidad": "1/año"},
        {"id": "R1", "titulo": "Riesgo R1 (pérdida de vidas humanas)", "norma": c["norma"],
         "formula": c["formula"],
         "desarrollo": (
             f"RA={c['RA']:.3g}, RB={c['RB']:.3g}, RC={c['RC']:.3g}, RM={c['RM']:.3g}, "
             f"RU={c['RU']:.3g}, RV={c['RV']:.3g}, RW={c['RW']:.3g}, RZ={c['RZ']:.3g}. "
             f"R1 = {c['R1']:.3g}  (RT = {riesgo['RT']['R1']:.0e})."
         ),
         "resultado": c["R1"], "unidad": "1/año"},
        {"id": "L1", "titulo": "Nivel de protección seleccionado", "norma": "IEC 62305-1 Tabla 1 / IEC 62305-2 §7",
         "formula": "Elegir LPL tal que R ≤ RT, respetando el mínimo del tipo de construcción",
         "desarrollo": riesgo.get("lpl_motivo") or "",
         "resultado": ORDEN.get(riesgo.get("lpl_seleccionado"), 0), "unidad": riesgo.get("lpl_seleccionado") or ""},
    ]
    cub_lps = lps.get("cubierta") or {}
    if cub_lps.get("tipo") and cub_lps.get("tipo") not in ("plana", "estadio"):
        ch = (lps.get("geo") or {}).get("chequeo_alero") or {}
        pasos.append({
            "id": "C1", "titulo": "Geometría de la cubierta (no plana)",
            "norma": "IEC 62305-3:2010 §5.2 / Anexo A",
            "formula": "ℓ_faldón = d / cos(β) ; malla medida sobre la superficie",
            "desarrollo": cub_lps.get("desarrollo") or "",
            "resultado": cub_lps.get("beta_deg") or 0,
            "unidad": "° (pendiente)",
        })
        if ch.get("nota") and cub_lps.get("tipo") != "estadio":
            pasos.append({
                "id": "C2", "titulo": "¿El ángulo desde la cumbrera cubre el alero?",
                "norma": "IEC 62305-3 Tabla 2 (método del ángulo)",
                "formula": "α_alero = atan(d / ΔH)  ≟  α(LPL, h)",
                "desarrollo": ch.get("nota") or "",
                "resultado": 1 if ch.get("cubre_alero") else 0,
                "unidad": "sí=1 / no=0",
            })
    cob = (lps.get("geo") or {}).get("cobertura") or (lps.get("captacion") or {}).get("cobertura")
    if cob:
        pasos.append({
            "id": "E1", "titulo": "Esfera rodante sobre cancha (torres de iluminación)",
            "norma": "IEC 62305-3:2010 Anexo A",
            "formula": "r(z) = √[h·(2R − h)]  con h = H_punta − z  (fuste metálico: r ≥ R)",
            "desarrollo": (
                f"R = {cob.get('R')} m. Cancha cubierta al {cob.get('cancha', {}).get('pct', 0):.0f} % "
                f"de los puntos de muestreo. {cob.get('veredicto') or ''}"
            ),
            "resultado": cob.get("cancha", {}).get("pct") or 0,
            "unidad": "% cancha",
        })
        pasos.append({
            "id": "E2", "titulo": "Esfera rodante sobre graderías",
            "norma": "IEC 62305-3:2010 Anexo A",
            "formula": "Mismo criterio a la cota de cada fila / coronación",
            "desarrollo": (
                f"Graderías cubiertas al {cob.get('graderias', {}).get('pct', 0):.0f} %. "
                + ("Las torres bastan." if cob.get("graderias_cubiertas") else
                   "Se añade malla y puntas en coronación e intradós de graderías.")
            ),
            "resultado": cob.get("graderias", {}).get("pct") or 0,
            "unidad": "% graderías",
        })
    if lps.get("requerido"):
        sep = lps["separacion"]
        geo = lps["geo"]
        pasos.append({
            "id": "P1", "titulo": "Parámetros de apantallamiento (clase LPS)",
            "norma": "IEC 62305-3 Tablas 2–4",
            "formula": "R, w, d según LPL",
            "desarrollo": (
                f"Clase {lps['lpl']}: esfera R = {geo['radio_esfera']:.0f} m, "
                f"malla {geo['w_malla']:.0f} m, {geo['n_bajantes']} bajantes, {geo['n_puntas']} puntas."
            ),
            "resultado": geo["radio_esfera"], "unidad": "m (R)",
        })
        pasos.append({
            "id": "S1", "titulo": "Distancia de separación s",
            "norma": sep["norma"], "formula": sep["formula"], "desarrollo": sep["desarrollo"],
            "resultado": sep["s_aire"], "unidad": "m",
        })
        pasos.append({
            "id": "T1", "titulo": "Puesta a tierra del SPCR",
            "norma": "IEC 62305-3 §5.4 / RETIE Tabla 15.4",
            "formula": "Tipo B: anillo; Rg ≈ ρ/(4re) + ρ/L_anillo",
            "desarrollo": (
                f"Anillo {lps['tierra_calc']['anillo_m']:.1f} m, re = {lps['tierra_calc']['re_m']:.2f} m, "
                f"ρ = {lps['tierra_calc']['rho']:.0f} Ω·m, Rg orientativa = {lps['tierra_calc']['Rg_orientativa']:.2f} Ω. "
                f"{lps['tierra_calc']['nota_retie']}"
            ),
            "resultado": lps["tierra_calc"]["Rg_orientativa"], "unidad": "Ω",
        })
    return pasos


ORDEN = {"ninguno": 0, "IV": 4, "III": 3, "II": 2, "I": 1}
