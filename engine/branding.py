"""Gestión del perfil profesional / marca blanca (firma, M.P., empresa, logo)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "empresa_diseno": "",
    "ingeniero": "",
    "matricula_profesional": "",
    "ciudad": "",
    "departamento": "",
    "moneda": "COP",
    "logo_b64": "",
    "logo_mime": "",
}


def cargar_perfil(base_dir: Path) -> dict[str, Any]:
    path = base_dir / "config_perfil.json"
    if not path.exists():
        return dict(DEFAULTS)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return dict(DEFAULTS)
        out = dict(DEFAULTS)
        for k in DEFAULTS:
            if k in raw and raw[k] is not None:
                out[k] = str(raw[k])
        return out
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return dict(DEFAULTS)


def guardar_perfil(base_dir: Path, data: dict[str, Any]) -> dict[str, Any]:
    actual = cargar_perfil(base_dir)
    for k in DEFAULTS:
        if k in data and data[k] is not None:
            actual[k] = str(data[k]).strip()
    # Limite razonable de logo (~1.5 MB base64)
    if len(actual.get("logo_b64", "")) > 2_000_000:
        raise ValueError("El logo es demasiado pesado (máx. 1 MB).")
    path = base_dir / "config_perfil.json"
    path.write_text(json.dumps(actual, ensure_ascii=False, indent=2), encoding="utf-8")
    return actual
