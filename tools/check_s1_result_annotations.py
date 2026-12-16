"""Verify concrete saved S1 failure/success cases without calling any models."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "docs/reports/s1-pelne-porownanie/pelne-porownanie-modeli.html").read_text(encoding="utf-8")
data = json.loads(re.search(r'<script id="reportData" type="application/json">(.*?)</script>', html, re.S)[1])


def case(name, image_id):
    run = next(r for r in data["runs"] if r["name"] == name)
    return next(c for c in run["cases"] if c["imageId"] == image_id)


def keys(name, image_id, bucket):
    return {x["key"] for x in case(name, image_id)["assessment"][bucket]}


assert data["stats"] == {"models": 8, "runs": 23, "imageAttempts": 113, "transcriptions": 30, "textProbes": 6}
all_cases = [c for r in data["runs"] for c in r["cases"]]
assert len(all_cases) == 113
assert all(c["assessment"]["errors"] or c["assessment"]["good"] for c in all_cases)
# A visible source unit is missing: report the model addition, not the app's
# separate inability to understand the English unit `cup` elsewhere.
assert "oil-unit" in keys("pcss-gemma26-direct", "S1-001", "errors")
assert "oil-unit" not in keys("pcss-gemma26-direct", "S1-001", "good")
assert "oil-unit" in keys("pcss-qwen235-direct", "S1-001", "good")
assert "oil-unit" not in keys("pcss-qwen235-direct", "S1-001", "errors")
assert any("Walidator aplikacji zgłosił" in f["detail"] for f in case("pcss-qwen235-direct", "S1-001")["assessment"]["good"])
# Retain both good readings and semantic errors for the same response.
assert {"steps", "quantity-protein", "oil-unit"} <= keys("pierwsza-seria-gemma3-4b", "S1-001", "errors")
assert "correct-quantities" in keys("pierwsza-seria-gemma3-4b", "S1-001", "good")
assert "oil-number" in keys("pierwsza-seria-gemma3-4b", "S1-001", "good")
# Good OCR does not erase losses introduced while generating the JSON.
assert "ocr-spices" in keys("pcss-nanonets-qwen235", "S1-002", "good")
assert {"omitted-unknown", "invented-time-total"} <= keys("pcss-nanonets-qwen235", "S1-002", "errors")
assert "ocr-grams" in keys("pcss-nanonets-qwen235", "S1-004", "good")
assert "omitted-numeric" in keys("pcss-nanonets-qwen235", "S1-004", "errors")
assert "classification" in keys("pcss-gemma26-direct", "S1-004", "errors")
# A quote retains information but does not supply a second numeric amount.
assert "flour-extra" in keys("archive-gemma12b-direct-nothink", "S1-006", "errors")
assert "flour-extra-text" in keys("archive-gemma12b-direct-nothink", "S1-006", "good")
assert "flour-extra-number" in keys("pcss-gemma26-direct", "S1-006", "good")
assert "flour-extra" in keys("pcss-gemma26-direct", "S1-006", "errors")
assert {"invented-time-preparation", "time-resting"} <= keys("pcss-qwen235-direct", "S1-003", "errors")
# Do not manufacture successes for an interrupted response or errors for a
# correctly rejected food-only photo.
assert not case("gemma12b-thinking", "S1-001")["assessment"]["good"]
assert not case("pcss-qwen235-direct", "S1-005")["assessment"]["errors"]
assert "fabricated-recipe" in keys("gemma3-4b-strict", "S1-005", "errors")
# The screenshot shows macr0mike with a zero. Correct the interpretation without
# changing the earlier frozen reference file or the original response.
assert "source-quotes" not in keys("pcss-gemma26-direct", "S1-001", "errors")
assert "@macromike" in (ROOT / "evals/s1-images-v1/references/S1-001.json").read_text(encoding="utf-8")
for name in ["pcss-gemma26-direct", "pcss-qwen235-direct", "pcss-nanonets-qwen235"]:
    for image_id in ["S1-001", "S1-002", "S1-003", "S1-004", "S1-005", "S1-006"]:
        c = case(name, image_id)
        response = json.loads((ROOT / c["folder"] / "extraction.response.json").read_text(encoding="utf-8-sig"))
        assert c["content"]["raw"] == response["choices"][0]["message"]["content"]
print("OK: all 113 attempts annotated; source-specific successes/errors, OCR vs JSON, missing units, failed attempts and original responses verified offline.")
