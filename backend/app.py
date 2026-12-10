from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from . import config
from . import ml as ml_engine
from .ai import LLM, offline_chat, offline_report
from .db import Store
from .domain import TOPIC

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

store = Store()
llm = LLM()
ENTITIES = {e["name"]: e for e in TOPIC["entities"]}
ACTIONS = {a["key"]: a for a in TOPIC.get("ai_actions", [])}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


app = FastAPI(title=TOPIC["title"], version="1.0.0")


# -- helpers -------------------------------------------------------------

def _entity_or_404(name: str) -> dict[str, Any]:
    entity = ENTITIES.get(name)
    if not entity:
        raise HTTPException(status_code=404, detail=f"Unknown entity '{name}'")
    return entity


def _clean(entity: dict[str, Any], payload: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    errors: list[str] = []
    for field in entity["fields"]:
        name = field["name"]
        raw = payload.get(name)
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            if field.get("required") and not partial:
                errors.append(f"'{field['label']}' is required")
            continue
        ftype = field["type"]
        try:
            if ftype == "money":
                value: Any = float(raw)
            elif ftype == "number":
                value = float(raw)
                value = int(value) if value.is_integer() else value
            elif ftype == "bool":
                value = raw if isinstance(raw, bool) else str(raw).lower() in {"true", "1", "yes", "on"}
            elif ftype == "enum":
                value = str(raw).strip()
                if field.get("options") and value not in field["options"]:
                    errors.append(f"'{field['label']}' must be one of {field['options']}")
                    continue
            else:
                value = str(raw).strip()
        except (TypeError, ValueError):
            errors.append(f"'{field['label']}' has an invalid value")
            continue
        cleaned[name] = value
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))
    if partial and not cleaned:
        raise HTTPException(status_code=422, detail="No valid fields to update")
    return cleaned


def _metric_value(metric: dict[str, Any]) -> Any:
    docs = store.find(metric["entity"], limit=10000)
    op = metric["op"]
    if op == "count":
        return len(docs)
    kind, field = op.split(":", 1)
    values = [d.get(field) for d in docs if isinstance(d.get(field), (int, float))]
    if not values:
        return 0
    if kind == "sum":
        return round(sum(values), 2)
    if kind == "avg":
        return round(sum(values) / len(values), 2)
    if kind == "max":
        return round(max(values), 2)
    if kind == "min":
        return round(min(values), 2)
    return 0


def _snapshot() -> str:
    parts = [f"{e['label']}: {store.count(e['name'])} records" for e in TOPIC["entities"]]
    for metric in TOPIC.get("metrics", []):
        parts.append(f"{metric['label']}: {_metric_value(metric)}")
    return "Platform snapshot: " + "; ".join(parts) + "."


# -- meta & health -------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "store": store.mode, "ai": llm.enabled, "note": store.note}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    entities = []
    for entity in TOPIC["entities"]:
        fields = [
            {
                "name": f["name"],
                "label": f["label"],
                "type": f["type"],
                "required": bool(f.get("required")),
                "options": f.get("options"),
                "min": f.get("min"),
                "max": f.get("max"),
            }
            for f in entity["fields"]
        ]
        entities.append({"name": entity["name"], "label": entity["label"], "fields": fields})
    return {
        "topic": {
            "number": TOPIC["number"],
            "title": TOPIC["title"],
            "summary": TOPIC["summary"],
            "theme": TOPIC.get("theme", "#2563eb"),
        },
        "entities": entities,
        "metrics": TOPIC.get("metrics", []),
        "charts": TOPIC.get("charts", []),
        "ai_actions": [
            {
                "key": a["key"],
                "label": a["label"],
                "prompt": a["prompt"],
                "entity": a.get("entity"),
                "input_label": a.get("input_label", "Paste text or notes"),
            }
            for a in TOPIC.get("ai_actions", [])
        ],
        "ai_enabled": llm.enabled,
        "store_mode": store.mode,
        "store_note": store.note,
        "ml": (
            {
                "target": TOPIC["ml"]["target"],
                "features": [
                    {"name": f["name"], "label": f["label"], "min": f["min"], "max": f["max"]}
                    for f in TOPIC["ml"]["features"]
                ],
            }
            if TOPIC.get("ml")
            else None
        ),
    }


# -- dashboard (registered before dynamic /api/{entity} routes) ----------

@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    cards = [{"label": m["label"], "value": _metric_value(m)} for m in TOPIC.get("metrics", [])]
    charts = []
    for chart in TOPIC.get("charts", []):
        docs = store.find(chart["entity"], limit=10000)
        bucket: dict[str, int] = {}
        for doc in docs:
            key = doc.get(chart["field"])
            key = "Not set" if key in (None, "") else str(key)
            bucket[key] = bucket.get(key, 0) + 1
        items = [{"label": k, "value": v} for k, v in bucket.items()]
        items.sort(key=lambda x: x["value"], reverse=True)
        charts.append({"title": chart["title"], "items": items[:8]})
    return {
        "cards": cards,
        "charts": charts,
        "entities": [
            {"name": e["name"], "label": e["label"], "count": store.count(e["name"])}
            for e in TOPIC["entities"]
        ],
    }


# -- trained ML model ----------------------------------------------------

@app.get("/api/ml/info")
def ml_info() -> dict[str, Any]:
    if not TOPIC.get("ml"):
        raise HTTPException(status_code=404, detail="No ML model is configured for this topic")
    return ml_engine.info()


@app.post("/api/ml/predict")
def ml_predict(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    if not TOPIC.get("ml"):
        raise HTTPException(status_code=404, detail="No ML model is configured for this topic")
    features = payload.get("features")
    if not isinstance(features, dict):
        features = payload
    try:
        result = ml_engine.predict(features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    result["target"] = TOPIC["ml"]["target"]
    return result


# -- AI ------------------------------------------------------------------

@app.post("/api/ai/chat")
def ai_chat(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    message = str(payload.get("message", "")).strip()
    if not message:
        raise HTTPException(status_code=422, detail="Message is required")
    snapshot = _snapshot()
    system = f"You are a helpful AI assistant inside the {TOPIC['title']} platform."
    answer = llm.complete(system, f"{message}\n\nCurrent data: {snapshot}")
    if answer is None:
        answer = offline_chat(message, snapshot)
    return {"result": answer, "ai": llm.enabled}


@app.post("/api/ai/{action_key}")
def ai_action(action_key: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    action = ACTIONS.get(action_key)
    if not action:
        raise HTTPException(status_code=404, detail="Unknown AI action")
    text = str(payload.get("input", "")).strip()
    record = None
    record_id = payload.get("record_id")
    if record_id and action.get("entity"):
        record = store.get(action["entity"], str(record_id))
    if not text and not record:
        raise HTTPException(status_code=422, detail="Provide input text or select a record")

    reference: dict[str, Any] = {}
    if record:
        reference["record"] = record
    if text:
        reference["input"] = text
    reference["platform"] = _snapshot()

    system = (
        f"You are the {action['label']} module of the {TOPIC['title']} platform. "
        "Answer with clear sections and short bullet points."
    )
    user = f"{action['prompt']}\n\nREFERENCE DATA:\n{json.dumps(reference, ensure_ascii=False, indent=2)}"
    answer = llm.complete(system, user)
    if answer is None:
        fallback_text = text or json.dumps(record or {}, ensure_ascii=False)
        answer = offline_report(action, fallback_text, _snapshot())
    return {"result": answer, "ai": llm.enabled, "record": record}


# -- CRUD (dynamic paths last) -------------------------------------------

@app.get("/api/{entity}")
def list_records(entity: str, q: str = "") -> dict[str, Any]:
    spec = _entity_or_404(entity)
    docs = store.find(entity)
    if q:
        needle = q.lower()
        docs = [
            d for d in docs
            if any(needle in str(d.get(f["name"], "")).lower() for f in spec["fields"])
        ]
    docs.sort(key=lambda d: str(d.get("created_at", "")), reverse=True)
    return {"items": docs, "count": len(docs)}


@app.get("/api/{entity}/{doc_id}")
def get_record(entity: str, doc_id: str) -> dict[str, Any]:
    _entity_or_404(entity)
    doc = store.get(entity, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Record not found")
    return doc


@app.post("/api/{entity}", status_code=201)
def create_record(entity: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    spec = _entity_or_404(entity)
    doc = _clean(spec, payload)
    doc["created_at"] = now_iso()
    new_id = store.insert(entity, doc)
    doc["_id"] = new_id
    return doc


@app.put("/api/{entity}/{doc_id}")
def update_record(entity: str, doc_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    spec = _entity_or_404(entity)
    if not store.get(entity, doc_id):
        raise HTTPException(status_code=404, detail="Record not found")
    changes = _clean(spec, payload, partial=True)
    store.update(entity, doc_id, changes)
    return store.get(entity, doc_id) or {}


@app.delete("/api/{entity}/{doc_id}")
def delete_record(entity: str, doc_id: str) -> dict[str, bool]:
    _entity_or_404(entity)
    if not store.delete(entity, doc_id):
        raise HTTPException(status_code=404, detail="Record not found")
    return {"ok": True}


# -- frontend ------------------------------------------------------------

app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.app:app", host=config.HOST, port=config.PORT, reload=False)
