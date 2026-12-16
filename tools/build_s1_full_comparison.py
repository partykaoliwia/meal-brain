"""Assemble a complete offline HTML report from existing S1 evidence.

No inference, external requests, or changes to source evidence are performed.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from s1_result_annotations import annotate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/reports/s1-pelne-porownanie"
DATASET = ROOT / "evals/s1-images-v1"
PROGRESS = ROOT / "docs/stage-02/reports/2026-11-19-s1-progress-v3"
KNOWN_MODELS = {"gemma3:4b", "qwen3-vl:4b-instruct", "qwen3-vl:8b-instruct", "qwen3:4b", "gemma4:12b",
                "Qwen3-VL-235B-A22B-Instruct-FP8", "gemma-4-26B-A4B-it", "Nanonets-OCR-s"}
NAMES = {"S1-001": "Batony proteinowe (EN)", "S1-002": "Makaron z łososiem", "S1-003": "Bajgle",
         "S1-004": "Kaszka", "S1-005": "Kadr potrawy bez przepisu", "S1-006": "Kluski leniwe"}


def read(path, default=None):
    return json.loads(Path(path).read_text(encoding="utf-8-sig")) if Path(path).exists() else default


def text(path):
    return Path(path).read_text(encoding="utf-8-sig") if Path(path).exists() else None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def content_info(content):
    if content is None or not content.strip():
        return {"raw": content, "display": None, "validJson": False, "duplicateKeys": []}
    duplicates = []

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                duplicates.append(key)
            result[key] = value
        return result

    try:
        value = json.loads(content, object_pairs_hook=pairs)
        return {"raw": content, "display": content if duplicates else pretty(value), "validJson": True,
                "duplicateKeys": sorted(set(duplicates))}
    except (json.JSONDecodeError, ValueError):
        return {"raw": content, "display": content, "validJson": False, "duplicateKeys": []}


def model_content(response):
    if not isinstance(response, dict):
        return None
    if isinstance(response.get("message"), dict):
        return response["message"].get("content")
    if response.get("choices"):
        return response["choices"][0].get("message", {}).get("content")
    return None


def completion_reason(response):
    if not isinstance(response, dict):
        return None
    return response.get("done_reason") or (response.get("choices") or [{}])[0].get("finish_reason")


def source_run(path):
    manifest = read(path / "archive-manifest.json", {})
    candidate = manifest.get("sourceRun")
    if candidate:
        target = ROOT / candidate
        if not target.exists() and (ROOT / "runs" / candidate).exists():
            target = ROOT / "runs" / candidate
        if target.resolve() != path.resolve() and target.exists():
            return source_run(target)
    assessment = read(path.parent / "assessment.json", {})
    if assessment.get("sourceRun"):
        return Path(assessment["sourceRun"]).name
    return path.name


def quote_fields(document):
    result = []

    def visit(value, where=""):
        if isinstance(value, dict):
            for key, child in value.items():
                path = where + "." + key if where else key
                if key == "sourceText":
                    result.append({"path": path, "text": child})
                else:
                    visit(child, path)
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, f"{where}[{i}]")
    visit(document)
    return result


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    images, by_hash, references = {}, {}, {}
    for case in read(DATASET / "suite.json")["cases"]:
        image = DATASET / case["image"]
        digest = sha(image)
        mime = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
        images[case["id"]] = {"id": case["id"], "title": NAMES[case["id"]], "filename": image.name,
            "sha256": digest, "src": f"data:{mime};base64," + base64.b64encode(image.read_bytes()).decode("ascii")}
        by_hash[digest] = case["id"]
        references[case["id"]] = read(DATASET / case["reference"])

    candidates = []
    for experiment in read(PROGRESS / "summary.json")["experiments"]:
        candidates.append((ROOT / experiment["evidence"], experiment["name"], experiment["cohort"]))
    initial = ROOT / "docs/stage-02/reports/2026-11-05-s1-instagram-v1"
    for model in ["gemma3-4b", "qwen3-vl-4b-instruct"]:
        candidates.append((initial / model / "evidence", "pierwsza-seria-" + model, "initial"))
    older = ROOT / "docs/stage-02/reports/2026-11-05-s1-import-v2/evidence"
    for name in ["gemma12b-thinking", "gemma12b-nothink-pilot"]:
        candidates.append((older / name, name, "diagnostic"))
    for folder in sorted((ROOT / "runs").glob("*s1*")):
        if folder.is_dir() and (folder / "metadata.json").exists():
            candidates.append((folder, "dodatkowa-proba-" + folder.name, "additional"))

    runs, seen, manifest_files = [], set(), {}

    def track(path):
        if path.exists() and path.is_file():
            manifest_files[path.relative_to(ROOT).as_posix()] = sha(path)

    for folder, name, cohort in candidates:
        run_id = source_run(folder)
        if run_id in seen:
            continue
        metadata = read(folder / "metadata.json", {})
        settings = read(folder / "settings.json") or metadata.get("settings") or {
            "provider": "ollama", "visionModel": metadata.get("model"), "pipeline": "direct", "options": metadata.get("options"),
            "responseFormat": "json_schema", "schemaVariant": "legacy", "keep_alive": metadata.get("keep_alive"),
            "think_parameter": metadata.get("think_parameter")}
        model = settings.get("visionModel")
        if model not in KNOWN_MODELS:
            continue
        summary = read(folder / "summary.json") or read(folder / "review.json") or []
        if isinstance(summary, dict):
            summary = [summary]
        rows = {x["caseId"]: x for x in summary}
        manual = read(folder.parent / "review.filled.json", []) if cohort == "initial" else []
        manual = {x["caseId"]: x for x in manual}
        audit = {x["caseId"]: x for x in read(folder / "field-audit.json", [])}
        turns = {}
        if (folder / "turns.jsonl").exists():
            track(folder / "turns.jsonl")
            for line in text(folder / "turns.jsonl").splitlines():
                entry = json.loads(line)
                turns[entry["case_id"]] = entry["entry"]
        cases = []
        for case_folder in sorted(x for x in folder.iterdir() if x.is_dir()):
            if not (case_folder / "source.json").exists():
                continue
            source = read(case_folder / "source.json")
            digest = source.get("image_sha256") or source.get("sha256")
            case_id = by_hash.get(digest)
            if not case_id:
                raise ValueError(f"Unknown image in actual model run {case_folder}")
            record_id = case_folder.name
            row = rows.get(record_id, {})
            entry = turns.get(record_id, {})
            extraction = read(case_folder / "extraction.response.json") or entry.get("response")
            if extraction is None and entry.get("raw_response"):
                try:
                    extraction = json.loads(entry["raw_response"])
                except json.JSONDecodeError:
                    extraction = {"raw_response": entry["raw_response"]}
            ocr_response = read(case_folder / "transcription.response.json")
            transcription = read(case_folder / "transcription.json")
            transcription_text = transcription.get("text") if transcription else model_content(ocr_response)
            draft = read(case_folder / "draft.json")
            validation = read(case_folder / "validation.json") or entry.get("validation") or {}
            raw_content = model_content(extraction)
            content = content_info(raw_content)
            if draft is None and content["validJson"] and not content["duplicateKeys"]:
                # Source quotations remain model output. This is not an OCR reconstruction.
                parsed_for_quotes = json.loads(content["raw"])
            else:
                parsed_for_quotes = draft
            error = row.get("error") or text(case_folder / "error.txt") or entry.get("error")
            elapsed = row.get("elapsedMs")
            if elapsed is None:
                elapsed = entry.get("elapsed_ms")
            stages = []
            for label, response in [("Transkrypcja", ocr_response), ("JSON / ekstrakcja", extraction)]:
                if response:
                    stages.append({"label": label, "finishReason": completion_reason(response),
                        "serverMs": response.get("total_duration") / 1_000_000 if response.get("total_duration") is not None else None,
                        "usage": response.get("usage"), "rawResponse": pretty(response)})
            reference = read(case_folder / "reference.json") or references[case_id]
            case_result = {"id": record_id, "imageId": case_id, "title": NAMES[case_id], "folder": case_folder.relative_to(ROOT).as_posix(),
                "elapsedMs": elapsed, "error": error.strip() if isinstance(error, str) else error,
                "validation": validation, "status": validation.get("status") or row.get("validationStatus"),
                "transcription": transcription_text,
                "transcriptionPartial": bool(transcription_text) and transcription is None and completion_reason(ocr_response) != "stop",
                "content": content, "draft": pretty(draft) if draft is not None else None,
                "sourceQuotes": quote_fields(parsed_for_quotes), "manual": manual.get(record_id), "audit": audit.get(record_id),
                "metrics": read(case_folder / "metrics.json"), "stages": stages,
                "referenceTranscription": reference.get("transcription"), "expectedDraft": pretty(reference.get("expectedDraft")),
                "requiredChecks": reference.get("requiredChecks") or []}
            case_result["assessment"] = annotate(case_result, reference)
            cases.append(case_result)
            for p in case_folder.iterdir():
                if p.is_file() and p.suffix.lower() in {".json", ".txt"}:
                    track(p)
        if not cases:
            continue
        used_models = [model]
        if settings.get("pipeline") == "ocr" and settings.get("textModel") not in used_models:
            used_models.append(settings["textModel"])
        assert all(x in KNOWN_MODELS for x in used_models)
        date = metadata.get("started_at_utc") or metadata.get("startedAtUtc") or run_id[:8]
        runs.append({"id": run_id, "name": name, "cohort": cohort, "date": date, "provider": settings.get("provider", "ollama"),
            "visionModel": model, "textModel": settings.get("textModel") if settings.get("pipeline") == "ocr" else None,
            "models": used_models, "settings": settings, "pipeline": settings.get("pipeline", "direct"), "cases": cases,
            "source": folder.relative_to(ROOT).as_posix(),
            "directPrompt": text(folder / "direct-prompt.txt") or text(folder / "prompt.txt"),
            "transcriptionPrompt": text(folder / "transcription-prompt.txt"), "extractionPrompt": text(folder / "extraction-prompt.txt"),
            "schema": text(folder / "schema.json")})
        seen.add(run_id)
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in {".json", ".jsonl", ".txt"}:
                track(p)

    runs.sort(key=lambda x: (x["visionModel"].lower(), x["date"], x["id"]))
    probes_path = ROOT / "runs/pcss-format-probes.json"
    probes = read(probes_path, [])
    track(probes_path)
    for probe in probes:
        probe["content"] = content_info(model_content(probe["response"]))
    models = sorted({m for run in runs for m in run["models"]}, key=str.lower)
    assessment_info = {"reviewedOn": "2026-11-20", "method": "Comparison of saved answers with six original screenshots; no new inference.",
                       "scope": "Classification, amounts, units, omissions, unsupported additions, times and selected instructions. No overall recipe grade."}
    data = {"createdOn": "2026-11-20", "assessmentInfo": assessment_info, "models": models, "images": images, "runs": runs, "probes": probes,
        "stats": {"models": len(models), "runs": len(runs), "imageAttempts": sum(len(x["cases"]) for x in runs),
                  "transcriptions": sum(c["transcription"] is not None for r in runs for c in r["cases"]), "textProbes": len(probes)}}
    assert data["stats"]["runs"] == 23, data["stats"]
    assert data["stats"]["imageAttempts"] == 113, data["stats"]
    assert data["stats"]["models"] == 8, data["stats"]
    for run in runs:
        for case in run["cases"]:
            assert case["error"] or case["content"]["raw"] is not None, (run["id"], case["id"])
            assert run["pipeline"] != "ocr" or case["transcription"] is not None or case["error"], (run["id"], case["id"])
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    template = (ROOT / "tools/s1_full_report_template.html").read_text(encoding="utf-8")
    assert template.count("__REPORT_DATA__") == 1
    target = OUT / "pelne-porownanie-modeli.html"
    target.write_text(template.replace("__REPORT_DATA__", payload), encoding="utf-8", newline="\n")
    annotations = {"info": assessment_info, "runs": [{"id": r["id"], "name": r["name"], "model": r["visionModel"],
                   "cases": [{"id": c["id"], "imageId": c["imageId"], **c["assessment"]} for c in r["cases"]]} for r in runs]}
    (OUT / "annotations.json").write_text(pretty(annotations) + "\n", encoding="utf-8", newline="\n")
    manifest = {"report": target.relative_to(ROOT).as_posix(), "stats": data["stats"], "sources": manifest_files,
                "reviewTools": {p.relative_to(ROOT).as_posix(): sha(p) for p in [Path(__file__), ROOT / "tools/s1_result_annotations.py", ROOT / "tools/s1_full_report_template.html"]},
                "note": "Existing outputs only. No model calls. New red/green annotations explain saved outputs against source screenshots; no overall grade."}
    (OUT / "manifest.json").write_text(pretty(manifest) + "\n", encoding="utf-8")
    print(pretty({"output": str(target), "stats": data["stats"], "bytes": target.stat().st_size, "sourceFiles": len(manifest_files)}))


if __name__ == "__main__":
    build()
