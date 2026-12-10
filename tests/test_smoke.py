import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import app  # noqa: E402
from backend.domain import TOPIC  # noqa: E402


def _update_value(field: dict):
    if field["type"] == "enum":
        return field["options"][0]
    if field["type"] in ("number", "money"):
        return 2
    if field["type"] == "bool":
        return True
    if field["type"] == "date":
        return "2026-01-16"
    return "updated value"


def main() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["status"] == "ok"

        meta = client.get("/api/meta")
        assert meta.status_code == 200, meta.text
        meta_data = meta.json()
        assert meta_data["entities"], "no entities defined"
        assert meta_data["ai_actions"], "no AI actions defined"

        dashboard = client.get("/api/dashboard")
        assert dashboard.status_code == 200, dashboard.text
        assert dashboard.json()["cards"], "dashboard has no metric cards"

        if TOPIC.get("ml"):
            ml_info = client.get("/api/ml/info")
            assert ml_info.status_code == 200, ml_info.text
            assert ml_info.json()["available"], ml_info.json().get("error")
            midpoints = {
                f["name"]: (f["min"] + f["max"]) / 2 for f in ml_info.json()["features"]
            }
            prediction = client.post("/api/ml/predict", json={"features": midpoints})
            assert prediction.status_code == 200, prediction.text
            assert "prediction" in prediction.json(), prediction.text

        for entity in meta_data["entities"]:
            name = entity["name"]
            listing = client.get(f"/api/{name}")
            assert listing.status_code == 200, listing.text
            assert "items" in listing.json(), listing.text

            required = [f["name"] for f in entity["fields"] if f["required"]]
            if required:
                bad = client.post(f"/api/{name}", json={})
                assert bad.status_code == 422, f"required field validation missing for {name}"

            payload = {}
            for field in entity["fields"]:
                if field["type"] == "enum" and field.get("options"):
                    payload[field["name"]] = field["options"][0]
                elif field["type"] in ("number", "money"):
                    payload[field["name"]] = 1
                elif field["type"] == "bool":
                    payload[field["name"]] = True
                elif field["type"] == "date":
                    payload[field["name"]] = "2026-01-15"
                else:
                    payload[field["name"]] = "smoke test"
            created = client.post(f"/api/{name}", json=payload)
            assert created.status_code == 201, created.text
            doc_id = created.json()["_id"]

            updated = client.put(
                f"/api/{name}/{doc_id}",
                json={entity["fields"][0]["name"]: _update_value(entity["fields"][0])},
            )
            assert updated.status_code == 200, updated.text

            fetched = client.get(f"/api/{name}/{doc_id}")
            assert fetched.status_code == 200, fetched.text

            deleted = client.delete(f"/api/{name}/{doc_id}")
            assert deleted.status_code == 200, deleted.text

        first_action = meta_data["ai_actions"][0]["key"]
        ai = client.post(f"/api/ai/{first_action}", json={"input": "sample input for offline analysis"})
        assert ai.status_code == 200, ai.text
        assert ai.json()["result"], "AI action returned empty result"

        chat = client.post("/api/ai/chat", json={"message": "Give me a quick summary"})
        assert chat.status_code == 200, chat.text

        seed_gone = client.post("/api/seed", json={})
        assert seed_gone.status_code == 404, "sample-data endpoint should be removed"

        logo = client.get("/logo.svg")
        assert logo.status_code == 200, logo.text
        assert "<svg" in logo.text, "logo.svg is not an SVG image"

        page = client.get("/")
        assert page.status_code == 200
        assert "text/html" in page.headers.get("content-type", "")

    print(f"OK - {TOPIC['number']}. {TOPIC['title']}")


if __name__ == "__main__":
    main()
