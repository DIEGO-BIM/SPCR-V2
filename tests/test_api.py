"""Flask API endpoint tests for Appi eléctrico v2."""

from __future__ import annotations

import pytest

import app as app_module
import db
from app import TRUSTED_ORIGINS, app


@pytest.fixture
def anon_client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPCR_SQLITE_PATH", str(tmp_path / "test_spcr.db"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("NODE_ENV", raising=False)
    app_module._db_initialized_for = None
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture
def client(anon_client):
    resp = anon_client.post(
        "/register",
        data={
            "name": "Ing. Prueba",
            "email": "prueba@bimgeniero.com",
            "password": "password123",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    yield anon_client


def test_health_is_public(anon_client):
    resp = anon_client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True


def test_unauthenticated_redirects_and_blocks_api(anon_client):
    r_home = anon_client.get("/", follow_redirects=False)
    assert r_home.status_code == 302
    assert "/login" in r_home.headers["Location"]

    r_api = anon_client.post("/api/analizar", json={})
    assert r_api.status_code == 401


def test_auth_login_logout_flow(anon_client):
    anon_client.post(
        "/register",
        data={
            "name": "Admin SPCR",
            "email": "admin@bimgeniero.com",
            "password": "clave-segura-123",
        },
    )
    anon_client.get("/logout")
    s1 = anon_client.get("/api/auth/session").get_json()
    assert s1["authenticated"] is False

    r_bad = anon_client.post(
        "/login",
        data={"email": "admin@bimgeniero.com", "password": "incorrecta"},
    )
    assert r_bad.status_code == 200

    r_ok = anon_client.post(
        "/login",
        data={"email": "admin@bimgeniero.com", "password": "clave-segura-123"},
        follow_redirects=False,
    )
    assert r_ok.status_code == 302
    s2 = anon_client.get("/api/auth/session").get_json()
    assert s2["authenticated"] is True
    assert s2["user"]["email"] == "admin@bimgeniero.com"


def test_trusted_origins_and_postgres_production_guard(client, monkeypatch):
    assert "https://spcr.bimgeniero.com" in TRUSTED_ORIGINS

    r_evil = client.post(
        "/api/analizar",
        json={},
        headers={"Origin": "https://evil.example.com"},
    )
    assert r_evil.status_code == 403

    monkeypatch.setenv("NODE_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        db.use_postgres()

    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/spcr")
    assert db.use_postgres() is True
    assert db.get_database_url().startswith("postgresql://")


def test_index_loads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"IEC 62305" in resp.data
    assert b"risk-bars" in resp.data
    assert b"KS2" in resp.data
    assert b"Uw_kV" in resp.data
    assert b"prueba@bimgeniero.com" in resp.data


def test_api_analizar_success(client, casa_base: dict):
    resp = client.post("/api/analizar", json=casa_base)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["ok"] is True
    assert "resultado" in body
    assert body["resultado"]["resumen"]["lpl"] in ("ninguno", "IV", "III", "II", "I")


def test_api_analizar_invalid_ng_returns_400(client, casa_base: dict):
    bad = dict(casa_base)
    bad["ciudad_ng"] = "personalizado"
    bad["Ng"] = 0
    resp = client.post("/api/analizar", json=bad)
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["ok"] is False


def test_api_reporte_requires_project_metadata(client, casa_base: dict):
    bad = dict(casa_base)
    bad["nombre_proyecto"] = ""
    resp = client.post("/api/reporte", json=bad)
    assert resp.status_code == 400


def test_api_export_endpoints(client, nave_dos_aguas: dict):
    r_doc = client.post("/api/reporte", json=nave_dos_aguas)
    assert r_doc.status_code == 200
    assert r_doc.data[:2] == b"PK"

    r_dxf = client.post("/api/dxf", json=nave_dos_aguas)
    assert r_dxf.status_code == 200
    assert b"SECTION" in r_dxf.data

    r_3d = client.post("/api/dxf3d", json=nave_dos_aguas)
    assert r_3d.status_code == 200
    assert b"3DFACE" in r_3d.data

    r_ifc = client.post("/api/ifc", json=nave_dos_aguas)
    assert r_ifc.status_code == 200
    assert b"ISO-10303-21;" in r_ifc.data
