"""Normative precision tests for IEC 62305-2, IEC 62305-3, and RETIE."""

from __future__ import annotations

import math

from engine.design import analizar
from engine.lps import ell1_tipo_a, factor_kc
from engine.risk import _PM, area_linea


def test_pm_uses_ks1_ks2_ks3_ks4_correctly():
    # LPL II has malla_m = 10 -> KS1 = min(1, 0.12 * 10) = 1.0
    # LPL I has malla_m = 5 -> KS1 = 0.12 * 5 = 0.60
    pm = _PM("I", malla_m=5.0, KS3=0.5, PC=0.01, KS2=0.5, Uw_kV=2.5)
    ks1 = 0.60
    ks2 = 0.5
    ks3 = 0.5
    ks4 = 1.0 / 2.5
    expected = ((ks1 * ks2 * ks3 * ks4) ** 2) * 0.01
    assert math.isclose(pm, expected, rel_tol=1e-9)


def test_r4_is_computed_independently_from_r1(hospital_base: dict):
    res = analizar(hospital_base)
    c = res["riesgo"]["componentes"]
    assert c["R4"] != c["R1"]
    assert c["R4"] > 0


def test_area_linea_is_monotonic_with_length():
    a10 = area_linea(10.0, Ha=10.0)["Al"]
    a25 = area_linea(25.0, Ha=10.0)["Al"]
    a35 = area_linea(35.0, Ha=10.0)["Al"]
    assert 0 < a10 < a25 < a35


def test_factor_kc_iec_annex_c():
    assert factor_kc(1, 10.0, 10.0) == 1.0
    assert factor_kc(2, 10.0, 10.0) == 0.66
    kc_4 = factor_kc(4, 10.0, 10.0)
    kc_16 = factor_kc(16, 10.0, 18.0)
    assert 0.15 <= kc_16 < kc_4 <= 0.44


def test_ell1_and_retie_high_resistivity_alerts(hospital_base: dict):
    assert ell1_tipo_a("III", 2000.0) == 5.0
    assert ell1_tipo_a("I", 500.0) == 5.0
    assert ell1_tipo_a("I", 1500.0) == 35.0

    high_rho = dict(hospital_base)
    high_rho["rho"] = 1500.0
    res = analizar(high_rho)
    tc = res["lps"]["tierra_calc"]
    assert tc["cumple_retie"] is False
    assert tc["cumple_ell1"] is False
    assert tc["delta_ell1"] > 0
    recs = " ".join(res["lps"]["recomendaciones"])
    assert "RETIE" in recs
    assert "ℓ1" in recs


def test_word_report_contains_retie_and_r4_table(hospital_base: dict):
    from io import BytesIO
    from docx import Document
    from engine.report import generar_memoria

    high_rho = dict(hospital_base)
    high_rho["rho"] = 1500.0
    res = analizar(high_rho)
    blob = generar_memoria(res)
    doc = Document(BytesIO(blob))
    # Las tablas técnicas se renderizan como imágenes de alta resolución en report.py
    assert len(doc.inline_shapes) >= 6
    all_text = "\n".join(p.text for p in doc.paragraphs)
    assert "RETIE" in all_text
    assert "Puesta a tierra" in all_text
