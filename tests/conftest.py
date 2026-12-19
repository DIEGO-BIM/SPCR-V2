"""Shared pytest fixtures for Appi eléctrico v2."""

from __future__ import annotations

import pytest


@pytest.fixture
def casa_base() -> dict:
    return {
        "nombre_proyecto": "Autoprueba vivienda",
        "nombre_cliente": "Cliente Prueba",
        "direccion": "Calle 1 # 2-3",
        "ciudad": "Bogotá",
        "tipo_construccion": "vivienda",
        "L": 20.0,
        "W": 12.0,
        "H": 8.0,
        "Ng": 4.0,
        "ciudad_ng": "bogota",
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
        "rho": 100.0,
        "h_punta": 1.0,
        "tiene_spd": False,
    }


@pytest.fixture
def hospital_base(casa_base: dict) -> dict:
    d = dict(casa_base)
    d.update(
        {
            "nombre_proyecto": "Hospital Regional",
            "tipo_construccion": "hospital",
            "L": 60.0,
            "W": 40.0,
            "H": 18.0,
            "Ng": 15.0,
            "personas": 200,
            "servicio_publico": True,
        }
    )
    return d


@pytest.fixture
def nave_dos_aguas(casa_base: dict) -> dict:
    d = dict(casa_base)
    d.update(
        {
            "nombre_proyecto": "Nave Industrial Dos Aguas",
            "tipo_construccion": "industrial",
            "tipo_cubierta": "dos_aguas",
            "L": 40.0,
            "W": 24.0,
            "H": 10.0,
            "Ng": 12.0,
            "pendiente_modo": "angulo",
            "pendiente_deg": 20.0,
            "pendiente_eje": "L",
            "metodo_captacion": "malla",
        }
    )
    return d
