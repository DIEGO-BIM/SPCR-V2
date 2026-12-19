"""Core electrical engineering and geometry tests for IEC 62305 / NTC 4552."""

from __future__ import annotations

import copy
import math

import pytest

from engine.constants import PI
from engine.cubierta import captacion_lps, geometria_cubierta
from engine.design import analizar
from engine.dxf import generar_dxf, generar_dxf_3d
from engine.esfera3d import OPACIDAD_PROTEGIDA, modelo_esferas_3d
from engine.ifc import generar_ifc
from engine.lps import angulo_proteccion
from engine.report import generar_memoria
from engine.risk import areas_captacion, evaluar_caso, seleccionar_lpl
from engine.selftest import run as run_legacy_selftest


def test_legacy_selftest_passes():
    run_legacy_selftest()


def test_analizar_does_not_mutate_input(casa_base: dict):
    datos = copy.deepcopy(casa_base)
    datos.pop("Ng")  # forces _resolver_ng to resolve from ciudad_ng
    snapshot = copy.deepcopy(datos)

    res = analizar(datos)
    assert res["resumen"]["Ng"] > 0
    assert datos == snapshot


def test_evaluar_y_seleccionar_do_not_mutate_input(casa_base: dict):
    datos = copy.deepcopy(casa_base)
    datos["L"] = 0  # forces geometria_cubierta fallback
    snapshot = copy.deepcopy(datos)

    # With L=0, geometria_cubierta uses defaults and should not mutate caller's dict
    seleccionar_lpl(datos)
    assert datos == snapshot

    evaluar_caso(datos, "III")
    assert datos == snapshot


def test_areas_captacion_iec62305_formula():
    L, W, H = 20.0, 12.0, 8.0
    expected_ad = L * W + 2.0 * H * (L + W) + PI * H * H
    expected_am = 2.0 * 500.0 * (L + W) + PI * 500.0 ** 2 - expected_ad
    res = areas_captacion(L, W, H)
    assert math.isclose(res["Ad"], expected_ad, rel_tol=1e-9)
    assert math.isclose(res["Am"], expected_am, rel_tol=1e-9)


@pytest.mark.parametrize("dims", [(0, 10, 5), (10, -1, 5), (10, 10, 0)])
def test_areas_captacion_invalid_dimensions(dims):
    with pytest.raises(ValueError):
        areas_captacion(*dims)


def test_ng_zero_raises_value_error(casa_base: dict):
    datos = dict(casa_base)
    datos["ciudad_ng"] = "personalizado"
    datos["Ng"] = 0
    with pytest.raises(ValueError, match="Ng"):
        analizar(datos)


def test_angulo_proteccion_table_bounds():
    ok = angulo_proteccion("I", 10.0)
    assert ok["aplica"] is True
    assert math.isclose(ok["alpha_deg"], 45.0, rel_tol=1e-6)

    too_high = angulo_proteccion("I", 25.0)
    assert too_high["aplica"] is False
    assert too_high["alpha_deg"] is None


def test_hospital_requires_lpl_i(hospital_base: dict):
    res = analizar(hospital_base)
    assert res["lps"]["requerido"] is True
    assert res["resumen"]["lpl"] == "I"
    assert res["lps"]["geo"]["radio_esfera"] == 20.0


@pytest.mark.parametrize(
    "tipo,extra",
    [
        ("plana", {}),
        ("un_agua", {"pendiente_deg": 15}),
        ("dos_aguas", {"pendiente_deg": 20}),
        ("cuatro_aguas", {"pendiente_modo": "cota", "H_cumbrera": 14}),
        ("diente_sierra", {"n_dientes": 4, "pendiente_deg": 25}),
        ("boveda", {"flecha_m": 4}),
    ],
)
def test_all_roof_geometries_analyze_cleanly(nave_dos_aguas: dict, tipo: str, extra: dict):
    d = dict(nave_dos_aguas)
    d["tipo_cubierta"] = tipo
    d.update(extra)
    out = analizar(d)
    assert out["resumen"]["lpl"] in ("IV", "III", "II", "I")
    assert out["lps"]["requerido"] is True
    assert out["lps"]["geo"]["planta_lineas"]


def test_natural_metal_roof_omits_interior_mesh(nave_dos_aguas: dict):
    d = dict(nave_dos_aguas)
    d.update(
        {
            "cubierta_natural": True,
            "material_cubierta": "acero",
            "espesor_cubierta_mm": 0.6,
            "admite_perforacion": True,
        }
    )
    cap = captacion_lps(geometria_cubierta(d), "III", "malla", d)
    assert cap["natural_ok"] is True
    assert cap["desglose"]["malla_interior_m"] == 0


def test_exports_docx_dxf_3d_and_ifc(nave_dos_aguas: dict):
    res = analizar(nave_dos_aguas)
    docx = generar_memoria(res)
    assert docx[:2] == b"PK"

    dxf2d = generar_dxf(res)
    assert b"SECTION" in dxf2d and b"EOF" in dxf2d

    m3 = modelo_esferas_3d(res)
    assert m3["opacidad_protegida"] == OPACIDAD_PROTEGIDA == 0.20

    dxf3d = generar_dxf_3d(res)
    assert b"3DFACE" in dxf3d

    ifc = generar_ifc(res)
    assert b"ISO-10303-21;" in ifc
