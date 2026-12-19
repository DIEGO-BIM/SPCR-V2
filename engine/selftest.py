"""Comprobaciones de orden de magnitud."""

from __future__ import annotations

from engine.cubierta import captacion_lps, geometria_cubierta
from engine.estadio import es_estadio, geometria_estadio, radio_proteccion_plano
from engine.design import analizar
from engine.report import generar_memoria
from engine.cortes import esfera_entre_puntas, esfera_suelo, perfiles_cortes
from engine.dxf import generar_dxf, generar_dxf_3d, posiciones_bajantes, posiciones_puntas
from engine.esfera3d import modelo_esferas_3d, OPACIDAD_PROTEGIDA
from engine.ifc import generar_ifc, geometria_modelo
from engine.layout import puntos_perimetro_rect
from engine.risk import areas_captacion


def run() -> None:
    a = areas_captacion(20, 12, 8)
    assert 900 < a["Ad"] < 1100, a["Ad"]

    casa = {
        "nombre_proyecto": "Autoprueba vivienda",
        "nombre_cliente": "Prueba",
        "direccion": "Calle 1",
        "ciudad": "Bogotá",
        "tipo_construccion": "vivienda",
        "L": 20, "W": 12, "H": 8,
        "Ng": 4, "ciudad_ng": "bogota",
        "emplazamiento": "aislada",
        "ambiente": "suburbano",
        "piso": "tierra",
        "rf": "ordinario",
        "rp": "manual",
        "hz": "bajo_panico",
        "pta": "ninguna",
        "personas": 5,
        "horas_ocupacion": 6000,
        "linea_energia": {"Lc": 200, "Ci": "aerea", "Ct": "bt"},
        "linea_telecom": {"Lc": 100, "Ci": "aerea", "Ct": "telecom"},
        "metodo_captacion": "mixto",
        "material": "cobre",
        "tierra": "mixto",
        "rho": 100,
        "h_punta": 1.0,
        "tiene_spd": False,
    }
    r = analizar(casa)
    assert r["resumen"]["R1"] > 0
    assert r["resumen"]["lpl"] in ("ninguno", "IV", "III", "II", "I")
    forzado = dict(casa)
    forzado["lpl_forzado"] = "III"
    forzado["nombre_proyecto"] = "Autoprueba LPL forzado"
    forzado["nombre_cliente"] = "Prueba"
    forzado["direccion"] = "Calle 1"
    forzado["ciudad"] = "Bogotá"
    fz = analizar(forzado)
    assert "R2" in (fz["riesgo"].get("historial_lpl") or [{}])[0]
    docx = generar_memoria(fz)
    assert docx[:2] == b"PK"

    hosp = dict(casa)
    hosp["tipo_construccion"] = "hospital"
    hosp["L"], hosp["W"], hosp["H"] = 60, 40, 18
    hosp["Ng"] = 15
    hosp["personas"] = 200
    hosp["servicio_publico"] = True
    h = analizar(hosp)
    assert h["lps"]["requerido"] is True, h["resumen"]
    assert h["lps"]["geo"]["radio_esfera"] in (20, 30, 45, 60)

    # Terraza plana: misma malla en planta que el criterio histórico
    plana = dict(casa)
    plana["tipo_cubierta"] = "plana"
    plana["tipo_construccion"] = "industrial"
    plana["L"], plana["W"], plana["H"] = 40, 24, 10
    plana["Ng"] = 12
    p = analizar(plana)
    assert p["lps"]["geo"]["tipo_cubierta"] == "plana"
    assert p["lps"]["geo"]["H_max"] == 10

    # Dos aguas: conductor de cubiera > malla en planta; Ad usa H_cumbrera
    gable = dict(plana)
    gable["tipo_cubierta"] = "dos_aguas"
    gable["pendiente_modo"] = "angulo"
    gable["pendiente_deg"] = 20
    gable["pendiente_eje"] = "L"
    gable["metodo_captacion"] = "malla"
    g = analizar(gable)
    assert g["lps"]["requerido"] is True
    geo_g = geometria_cubierta(gable)
    assert geo_g["H_max"] > geo_g["H_alero"]
    assert geo_g["area_desarrollada"] > geo_g["area_planta"]
    lc_g = g["lps"]["cuantificacion"]["conductor_cubierta_m"]
    lc_p = p["lps"]["cuantificacion"]["conductor_cubierta_m"]
    assert lc_g > lc_p, (lc_g, lc_p)
    assert g["riesgo"]["areas"]["Ad"] > p["riesgo"]["areas"]["Ad"]  # H mayor
    dsg = g["lps"]["geo"]["desglose"]
    assert dsg["cumbrera_m"] > 0
    assert dsg["hastiales_m"] > 0

    # Cubierta tendida: el ángulo no cubre el alero
    tendida = dict(gable)
    tendida["pendiente_deg"] = 5
    cap_t = captacion_lps(geometria_cubierta(tendida), "III", "mixto", tendida)
    assert cap_t["chequeo"]["cubre_alero"] is False, cap_t["chequeo"]

    # Cubierta muy pendiente: el ángulo sí cubre
    empinada = dict(gable)
    empinada["pendiente_deg"] = 55
    cap_e = captacion_lps(geometria_cubierta(empinada), "III", "mixto", empinada)
    assert cap_e["chequeo"]["cubre_alero"] is True, cap_e["chequeo"]

    # Lámina natural válida omite malla interior
    nat = dict(gable)
    nat["cubierta_natural"] = True
    nat["material_cubierta"] = "acero"
    nat["espesor_cubierta_mm"] = 0.6
    nat["admite_perforacion"] = True
    nat["metodo_captacion"] = "malla"
    cap_n = captacion_lps(geometria_cubierta(nat), "III", "malla", nat)
    assert cap_n["natural_ok"] is True
    assert cap_n["desglose"]["malla_interior_m"] == 0
    assert cap_n["LC"] < lc_g

    # Un agua, cuatro aguas, sierra y bóveda no explotan
    for tipo, extra in (
        ("un_agua", {"pendiente_deg": 15}),
        ("cuatro_aguas", {"pendiente_modo": "cota", "H_cumbrera": 14}),
        ("diente_sierra", {"n_dientes": 4, "pendiente_deg": 25}),
        ("boveda", {"flecha_m": 4}),
    ):
        d = dict(plana)
        d["tipo_cubierta"] = tipo
        d.update(extra)
        out = analizar(d)
        assert out["resumen"]["lpl"] in ("ninguno", "IV", "III", "II", "I")
        if out["lps"].get("requerido"):
            assert out["lps"]["geo"]["planta_lineas"]
            assert out["lps"]["geo"]["perfil"]

    dxf = generar_dxf(g)
    assert dxf.startswith(b"0\r\nSECTION") or dxf.startswith(b"0\nSECTION")
    low = dxf.upper()
    assert b"SPCR-MALLA" in low or b"SPCR-MALLA" in dxf
    assert b"SPCR-CUMBRERA" in dxf
    assert b"SPCR-BAJANTE" in dxf
    assert b"SPCR-ESFERA" in dxf
    assert b"SPCR-CORTE" in dxf
    assert b"CIRCLE" in dxf
    assert b"CORTE FRONTAL" in dxf or b"CORTE FRONTAL A-A" in dxf
    assert b"CORTE LATERAL" in dxf or b"CORTE LATERAL B-B" in dxf
    assert b"Esfera suelo" in dxf
    assert b"Esfera techo" in dxf
    assert b"EOF" in dxf
    assert len(dxf) > 2500

    cx, cz = esfera_suelo(0.0, 8.0, 20.0, -1.0)
    assert abs(cz - 20.0) < 1e-9
    assert cx < 0
    par = esfera_entre_puntas(0.0, 10.0, 10.0, 10.0, 20.0)
    assert par and par["ok"]
    assert par["p"] > 0
    pf = perfiles_cortes(g["lps"]["geo"], 40, 24)
    assert pf["frontal"]["span"] > 0 and pf["lateral"]["span"] > 0

    geo_m = geometria_modelo(g)
    assert geo_m["L"] == 40
    assert geo_m["bajantes"]
    assert geo_m["puntas"]
    assert geo_m["cajas"]
    assert len(geo_m["cajas"]) == len(geo_m["bajantes"])
    assert all(0.5 <= c["z"] <= 1.5 for c in geo_m["cajas"])
    assert all(p["z1"] > p["z0"] for p in geo_m["puntas"])
    m3 = modelo_esferas_3d(g)
    assert m3["L"] == 40 and m3["W"] == 24
    assert m3["R"] in (20, 30, 45, 60)
    assert m3["opacidad_protegida"] == OPACIDAD_PROTEGIDA == 0.20
    assert m3["n_prot"] + m3["n_exp"] > 20
    assert m3["n_esfera"] > 8
    zs = []
    for face in m3["esferas"]:
        g3 = (
            sum(p[0] for p in face) / len(face),
            sum(p[1] for p in face) / len(face),
            sum(p[2] for p in face) / len(face),
        )
        zs.append(g3[2])
        assert g3[2] >= -0.05
        assert -m3["R"] - 1.0 <= g3[0] <= 40 + m3["R"] + 1.0
        assert -m3["R"] - 1.0 <= g3[1] <= 24 + m3["R"] + 1.0
    assert min(zs) < 1.2
    assert m3.get("n_piso", 0) >= 4
    assert m3.get("piso_contornos")
    dxf3 = generar_dxf_3d(g)
    assert dxf3.startswith(b"0\r\nSECTION") or dxf3.startswith(b"0\nSECTION")
    assert b"AC1009" in dxf3
    assert b"AC1015" not in dxf3
    assert b"VPORT" in dxf3
    assert b"$INSBASE" in dxf3
    assert b"3DFACE" in dxf3
    assert b"SPCR-PROT" in dxf3
    assert b"SPCR-EXPUESTO" in dxf3
    assert b"SPCR-ESFERA" in dxf3
    assert b"SPCR-PISO" in dxf3
    assert b"SPCR-ORIGEN" in dxf3
    assert b"2143342" not in dxf3
    assert b"33554483" not in dxf3
    assert b"\r\n440\r\n" not in dxf3
    assert dxf3.count(b"3DFACE") >= 30
    assert b"EOF" in dxf3

    ifc = generar_ifc(g)
    assert ifc.startswith(b"ISO-10303-21")
    assert b"FILE_SCHEMA(('IFC2X3'))" in ifc
    assert b"IFCBUILDINGELEMENTPROXY" in ifc
    assert b"SPCR-PUNTA" in ifc
    assert b"SPCR-BAJANTE" in ifc
    assert b"SPCR-CAJA" in ifc
    assert b"SPCR-ANILLO" in ifc
    assert b"SPCR-ESFERA" in ifc
    assert b"SPCR-PISO" in ifc
    assert b"IFCOPENSHELL" in ifc
    assert b"IFCSHELLBASEDSURFACEMODEL" in ifc
    assert b"END-ISO-10303-21" in ifc
    assert len(ifc) > 4000

    # IEC 62305-3 Tabla 4: esquinas siempre, 20 m solo clase IV
    def _esquinas(pts, L, W):
        for c in ((0.0, 0.0), (L, 0.0), (L, W), (0.0, W)):
            assert any(abs(p[0] - c[0]) < 1e-6 and abs(p[1] - c[1]) < 1e-6 for p in pts), (c, pts)

    p4 = puntos_perimetro_rect(20, 20, 20)
    assert len(p4) == 4
    _esquinas(p4, 20, 20)
    p6 = puntos_perimetro_rect(40, 20, 20)
    assert len(p6) == 6
    _esquinas(p6, 40, 20)
    p12 = puntos_perimetro_rect(48, 28, 15)
    assert len(p12) == 12
    _esquinas(p12, 48, 28)
    # 70 × 35 clase I (10 m): 22 bajantes, pero anclados en esquinas
    p22 = puntos_perimetro_rect(70, 35, 10)
    assert len(p22) == 22
    _esquinas(p22, 70, 35)

    mixto = dict(hosp)
    mixto["metodo_captacion"] = "mixto"
    mixto["tipo_cubierta"] = "plana"
    mixto["L"], mixto["W"], mixto["H"] = 40, 24, 10
    m = analizar(mixto)
    assert m["lps"]["requerido"] is True
    geo_m2 = m["lps"]["geo"]
    assert len(geo_m2["bajantes_xy"]) == geo_m2["n_bajantes"]
    assert len(geo_m2["puntas_xy"]) == geo_m2["n_puntas"]
    assert geo_m2["n_puntas"] > 4, geo_m2["n_puntas"]
    _esquinas([(p["x"], p["y"]) for p in geo_m2["puntas_xy"]], 40, 24)
    _esquinas([(p["x"], p["y"]) for p in geo_m2["bajantes_xy"]], 40, 24)
    # puntas no solo en esquinas
    assert any(abs(p["y"]) < 1e-6 and 0.5 < p["x"] < 39.5 for p in geo_m2["puntas_xy"])
    s_baj = geo_m2["espaciamiento_bajantes_m"]
    assert s_baj in (10.0, 15.0, 20.0)
    assert "Tabla 4" in (geo_m2.get("nota_bajantes") or "")
    baj_dxf = posiciones_bajantes(40, 24, xy=geo_m2["bajantes_xy"])
    pun_dxf = posiciones_puntas(geo_m2, 40, 24)
    assert len(baj_dxf) == geo_m2["n_bajantes"]
    assert len(pun_dxf) == geo_m2["n_puntas"]

    # Estadio FIFA: 4 torres altas, graderías más bajas que las torres
    r_tip = radio_proteccion_plano(46.5, 0.0, 45.0, False)
    assert 40 < r_tip < 47, r_tip
    r_fuste = radio_proteccion_plano(46.5, 0.0, 45.0, True)
    assert r_fuste >= 45.0
    estadio = {
        "nombre_proyecto": "Autoprueba estadio FIFA",
        "nombre_cliente": "Prueba",
        "direccion": "Calle 1",
        "ciudad": "Medellín",
        "tipo_construccion": "estadio",
        "modo_geometria": "estadio",
        "tipo_cubierta": "estadio",
        "cancha_L": 105, "cancha_W": 68, "H_cancha": 0,
        "forma_graderia": "4_lados",
        "profundidad_graderia_m": 28, "offset_cancha_m": 8,
        "H_frente_graderia": 3, "H_fondo_graderia": 18,
        "n_torres": 4, "H_torre": 45, "retiro_torres_m": 8,
        "colocacion_torres": "exteriores",
        "torre_natural": True, "malla_graderias": True,
        "h_punta": 1.5,
        "Ng": 12, "ciudad_ng": "medellin",
        "emplazamiento": "aislada", "ambiente": "suburbano",
        "piso": "tierra", "rf": "ordinario", "rp": "manual",
        "hz": "panico_medio", "pta": "ninguna",
        "personas": 20000, "horas_ocupacion": 800,
        "servicio_publico": True,
        "linea_energia": {"Lc": 400, "Ci": "aerea", "Ct": "bt"},
        "linea_telecom": {"Lc": 150, "Ci": "aerea", "Ct": "telecom"},
        "metodo_captacion": "mixto", "material": "cobre",
        "tierra": "mixto", "rho": 100,
    }
    assert es_estadio(estadio)
    gst = geometria_estadio(estadio)
    assert gst["tipo"] == "estadio"
    assert gst["H_max"] > gst["H_alero"] + 10
    assert gst["H_alero"] == 18
    assert len(gst["torres"]) == 4
    assert all(t["z_punta"] > 40 for t in gst["torres"])
    est = analizar(estadio)
    assert est["lps"]["requerido"] is True
    geo_e = est["lps"]["geo"]
    assert geo_e["tipo_cubierta"] == "estadio"
    assert len(geo_e["torres"]) == 4
    cob = geo_e.get("cobertura") or {}
    assert cob.get("cancha") and "pct" in cob["cancha"]
    assert cob["cancha"]["pct"] < 100  # 4 torres no cubren el centro de una cancha FIFA
    assert geo_e["n_bajantes"] >= 4
    dxf_e = generar_dxf(est)
    assert b"SPCR-CANCHA" in dxf_e or b"CANCHA" in dxf_e
    assert b"SPCR-TORRE" in dxf_e
    ifc_e = generar_ifc(est)
    assert ifc_e.startswith(b"ISO-10303-21")
    m3e = modelo_esferas_3d(est)
    assert m3e["H_max"] > 40
    assert any(p[0][2] == 0.0 and p[1][2] > 40 for p in m3e["puntas"])

    print("selftest OK")
    print(f"  vivienda R1={r['resumen']['R1']:.3g} LPL={r['resumen']['lpl']}")
    print(f"  hospital R1={h['resumen']['R1']:.3g} LPL={h['resumen']['lpl']} bajantes={h['resumen']['bajantes']}")
    print(f"  plana LC={lc_p:.1f} m  dos aguas LC={lc_g:.1f} m  H_cumb={geo_g['H_cumbrera']:.2f} m")
    print(
        f"  estadio LPL={est['resumen']['lpl']} torres={len(geo_e['torres'])} "
        f"cancha={cob['cancha']['pct']:.0f}% graderias={cob['graderias']['pct']:.0f}% "
        f"H_torre={gst['H_max']:.1f} m H_grad={gst['H_alero']:.1f} m"
    )


if __name__ == "__main__":
    run()
