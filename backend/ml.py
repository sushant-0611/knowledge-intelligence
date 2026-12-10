"""Trained scikit-learn model loader and predictor."""
from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

ML_DIR = Path(__file__).resolve().parent.parent / "ml"

_bundle: dict[str, Any] | None = None
_bundle_error = ""


def metrics() -> dict[str, Any] | None:
    path = ML_DIR / "metrics.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _load() -> dict[str, Any] | None:
    global _bundle, _bundle_error
    if _bundle is not None or _bundle_error:
        return _bundle
    path = ML_DIR / "model.pkl"
    if not path.exists():
        _bundle_error = "model.pkl not found - run 'python ml/train.py'"
        return None
    try:
        with path.open("rb") as handle:
            _bundle = pickle.load(handle)
    except Exception as exc:  # sklearn missing or corrupted file
        _bundle_error = f"could not load model ({type(exc).__name__}) - install requirements and retrain"
    return _bundle


def info() -> dict[str, Any]:
    data = metrics() or {}
    bundle = _load()
    data["available"] = bundle is not None
    data["error"] = _bundle_error
    return data


def predict(features: dict[str, Any]) -> dict[str, Any]:
    bundle = _load()
    if bundle is None:
        raise RuntimeError(_bundle_error or "model not available")
    names = bundle["features"]
    values = []
    for name in names:
        raw = features.get(name)
        if raw is None or raw == "":
            raise ValueError(f"missing feature '{name}'")
        try:
            values.append(float(raw))
        except (TypeError, ValueError):
            raise ValueError(f"feature '{name}' must be a number") from None
    prediction = float(bundle["model"].predict([values])[0])
    return {
        "prediction": round(prediction, 2),
        "model": bundle.get("model_name", "RandomForestRegressor"),
        "features": dict(zip(names, values)),
    }
