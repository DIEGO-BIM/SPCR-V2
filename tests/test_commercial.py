"""Commercial-grade feature tests: SPD IEC 62305-4, APU Excel, Branding, and 3D API."""

from __future__ import annotations

from io import BytesIO

import pytest
from openpyxl import load_workbook

import app as app_module
from app import app
from engine.branding import cargar_perfil, guardar_perfil
from engine.design import analizar
from engine.spd_apu import generar_excel_apu


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPCR_SQLITE_PATH", str(tmp_path / "test_comm.db"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("NODE_ENV", raising=False)
    app_module._db_initialized_for = None
    app.config["TESTING"] = True
    with app.test_client() as c:
        resp = c.post(
            "/register",
            data={
                "name": "Ing. Comercial",
                "email": "comercial@bimgeniero.com",
                "password": "password123",
            },
            follow_redirects=False,
        )
        assert resp.status_code == 302
        yield c


def test_spd_and_apu_in_analizar(hospital_base: dict):
    d = dict(hospital_base)
    d["Uw_kV"] = 1.5
    res = analizar(d)
    spd = res["spd"]
    assert spd["Up_max_kV"] == 1.2
    assert any("Tipo 1" in it["tipo"] and it["Iimp_kA"] == 25.0 for it in spd["items"])

    pres = res["presupuesto"]
    assert pres["moneda"] == "COP"
    assert pres["subtotal_materiales"] > 0
    assert pres["total"] > pres["subtotal_materiales"]


def test_excel_apu_generation(nave_dos_aguas: dict):
    res = analizar(nave_dos_aguas)
    xlsx_bytes = generar_excel_apu(res)
    assert xlsx_bytes[:2] == b"PK"

    wb = load_workbook(BytesIO(xlsx_bytes))
    assert "Presupuesto APU" in wb.sheetnames
    assert "Cuadro DPS IEC 62305-4" in wb.sheetnames


def test_branding_save_and_load(tmp_path):
    empty = cargar_perfil(tmp_path)
    assert empty["empresa_diseno"] == ""

    saved = guardar_perfil(
        tmp_path,
        {
            "empresa_diseno": "Rayos & Energía S.A.S.",
            "ingeniero": "Ing. Carlos Pérez",
            "matricula_profesional": "CN205-99999",
            "moneda": "USD",
        },
    )
    assert saved["empresa_diseno"] == "Rayos & Energía S.A.S."
    loaded = cargar_perfil(tmp_path)
    assert loaded["matricula_profesional"] == "CN205-99999"
    assert loaded["moneda"] == "USD"


def test_commercial_endpoints_and_ui(client, nave_dos_aguas: dict):
    page = client.get("/")
    assert page.status_code == 200
    for marker in (b"btn-perfil", b"btn-excel", b"viewer3d", b"tbl-spd", b"tbl-apu"):
        assert marker in page.data

    r_xls = client.post("/api/excel", json=nave_dos_aguas)
    assert r_xls.status_code == 200
    assert r_xls.data[:2] == b"PK"

    r_3d = client.post("/api/modelo3d", json=nave_dos_aguas)
    assert r_3d.status_code == 200
    body = r_3d.get_json()
    assert body["ok"] is True
    assert "protegidas" in body["modelo"]
    assert "esferas" in body["modelo"]
