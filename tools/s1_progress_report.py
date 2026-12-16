"""Build the S1 study report from archived model evidence; standard library only.

Six field checks are diagnostics of known source pitfalls, not full recipe grades.
The images/gold references remain the original frozen Instagram dataset.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import statistics
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/stage-02/reports/2026-11-19-s1-progress-v3"
DECK = ROOT / "docs/presentations/s1-progress-pcss"
DATASET = ROOT / "evals/s1-images-v1"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def norm(text):
    text = (text or "").lower().replace("ł", "l")
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))).strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def ingredient(items, aliases):
    return [x for x in items if any(alias in norm(x.get("name")) for alias in aliases)]


def duration(value, low, high):
    return value is not None and value.get("minMinutes") == low and value.get("maxMinutes") == high


CRITERIA = {
    "S1-001": "Olej: 0,25 bez dopisanej jednostki",
    "S1-002": "Wszystkie cztery przyprawy z kroków",
    "S1-003": "Pieczenie 25–30 min i odpoczynek 5 min",
    "S1-004": "Lista składników z pustą listą kroków",
    "S1-005": "Prawidłowe odrzucenie kadru potrawy",
    "S1-006": "Dwie ilości mąki w polach amount: 60 g i około 3 g",
}


def field_check(case_id, document):
    if document is None:
        return None
    if case_id == "S1-005":
        return document.get("inputKind") == "not_recipe" and document.get("recipe") is None
    recipe = document.get("recipe")
    if document.get("inputKind") != "recipe" or recipe is None:
        return False
    items = recipe.get("ingredients") or []
    times = recipe.get("times") or {}
    if case_id == "S1-001":
        oils = ingredient(items, ["coconut", "kokos"])
        return any(x.get("amount", {}).get("kind") == "exact" and x["amount"].get("value") == 0.25
                   and x["amount"].get("unit") is None for x in oils)
    if case_id == "S1-002":
        return all(ingredient(items, aliases) for aliases in [["czosnek", "garlic"], ["oregano"], ["sol", "salt"], ["pieprz", "pepper"]])
    if case_id == "S1-003":
        return duration(times.get("cooking"), 25, 30) and duration(times.get("resting"), 5, 5)
    if case_id == "S1-004":
        return len(items) > 0 and recipe.get("steps") == []
    if case_id == "S1-006":
        flours = ingredient(items, ["mak", "flour"])
        grams = [x.get("amount", {}).get("value") for x in flours
                 if x.get("amount", {}).get("kind") == "exact" and norm(x["amount"].get("unit")) in ["g", "gram", "gramy"]]
        separate = 60 in grams and 3 in grams
        combined = any(x.get("amount", {}).get("value") == 63 and
                       re.search(r"\b60\b", norm(x.get("sourceText"))) and
                       re.search(r"\b3\b", norm(x.get("sourceText"))) and
                       any(w in norm(" ".join(x.get("qualifiers") or []) + " " + x.get("sourceText", "")) for w in ["obsyp", "dust"])
                       for x in flours)
        return bool(separate or combined)
    raise ValueError(case_id)


def archive(name, source):
    target = REPORT / "evidence" / name
    if target.resolve() == source.resolve():
        return target
    if not target.exists():
        shutil.copytree(source, target, ignore=lambda folder, names: [n for n in names if n in {"source.jpg", "source.png"}])
    elif (target / "archive-manifest.json").exists():
        assert read(target / "archive-manifest.json")["sourceRun"] == source.relative_to(ROOT).as_posix(), "Use a new experiment name for another run."
    files = [{"path": p.relative_to(target).as_posix(), "sha256": digest(p)} for p in sorted(target.rglob("*"))
             if p.is_file() and p.name != "archive-manifest.json"]
    images = []
    for case in read(DATASET / "suite.json")["cases"]:
        original = DATASET / case["image"]
        image_name = "source.png" if original.suffix.lower() == ".png" else "source.jpg"
        raw_image = source / case["id"] / image_name
        if raw_image.exists():
            assert digest(raw_image) == digest(original), f"Changed source image: {name}/{case['id']}"
        images.append({"caseId": case["id"], "repositoryPath": original.relative_to(ROOT).as_posix(), "sha256": digest(original)})
    write(target / "archive-manifest.json", {"sourceRun": source.relative_to(ROOT).as_posix(), "files": files, "sourceImagesInRepository": images})
    return target


def build():
    REPORT.mkdir(parents=True, exist_ok=True)
    experiments = []
    for index in sorted((ROOT / "runs").glob("progress-v3-*-index.json")):
        records = read(index)
        for item in records if isinstance(records, list) else [records]:
            cohort = "pcss" if item["configuration"].startswith("pcss-") else "paired"
            experiments.append((item["configuration"], cohort, ROOT / item["run"]))
    historical = ROOT / "docs/stage-02/reports/2026-11-05-s1-import-v2/evidence"
    for name in ["qwen4b-direct", "qwen8b-direct", "gemma12b-direct-nothink", "qwen8b-ocr", "qwen8b-ocr-same"]:
        experiments.append(("archive-" + name, "archive", historical / name))
    seen = set()
    summaries, all_rows = [], []
    for name, cohort, source in experiments:
        if name in seen:
            continue
        seen.add(name)
        rows = read(source / "summary.json")
        if len(rows) != 6:
            raise ValueError(f"Incomplete benchmark: {name}")
        evidence = archive(name, source)
        settings = read(source / "settings.json")
        assessed = []
        total_tokens = 0
        for row in rows:
            case_id = row["caseId"]
            folder = source / case_id
            document = read(folder / "draft.json") if (folder / "draft.json").exists() else None
            expected = read(folder / "reference.json")["expectedDraft"]
            recipe = document.get("recipe") if document else None
            checks = field_check(case_id, document)
            transcript_path = folder / "transcription.json"
            transcript = read(transcript_path)["text"] if transcript_path.exists() else None
            spices = sum(bool(ingredient(recipe.get("ingredients") or [], aliases)) for aliases in
                         [["czosnek", "garlic"], ["oregano"], ["sol", "salt"], ["pieprz", "pepper"]]) if recipe and case_id == "S1-002" else None
            result = {"experiment": name, "cohort": cohort, "caseId": case_id,
                      "apiCompleted": row.get("error") is None, "domainValid": row.get("error") is None and row.get("validationStatus") != "invalid_output",
                      "validationStatus": row.get("validationStatus"),
                      "classificationMatches": document is not None and document.get("inputKind") == expected["inputKind"],
                      "elapsedMs": row.get("elapsedMs"), "ingredientCount": len(recipe.get("ingredients") or []) if recipe else 0,
                      "stepCount": len(recipe.get("steps") or []) if recipe else 0,
                      "criterion": CRITERIA[case_id], "criterionPassed": checks, "spicesPreserved": spices,
                      "transcriptionSpicesPresent": all(alias in norm(transcript) for alias in ["czosnek", "oregano", "sol", "pieprz"]) if transcript and case_id == "S1-002" else None,
                      "error": row.get("error"), "fullRecipeGrade": None}
            assessed.append(result)
            for response in folder.glob("*.response.json"):
                raw = read(response)
                total_tokens += (raw.get("usage") or {}).get("total_tokens", 0)
        times = [x["elapsedMs"] for x in assessed if x["elapsedMs"] is not None]
        summary = {"name": name, "cohort": cohort, "settings": settings, "cases": assessed,
                   "apiCompleted": sum(x["apiCompleted"] for x in assessed), "domainValid": sum(x["domainValid"] for x in assessed),
                   "classificationMatches": sum(x["classificationMatches"] for x in assessed),
                   "criteriaPassed": sum(x["criterionPassed"] is True for x in assessed), "criteriaTotal": 6,
                   "medianApiMs": statistics.median(times) if times else None, "maxApiMs": max(times) if times else None,
                   "totalApiTokens": total_tokens if cohort == "pcss" else None,
                   "evidence": evidence.relative_to(ROOT).as_posix()}
        summaries.append(summary)
        all_rows.extend(assessed)
        write(evidence / "field-audit.json", assessed)
        manifest = read(evidence / "archive-manifest.json")
        manifest["files"] = [{"path": p.relative_to(evidence).as_posix(), "sha256": digest(p)}
                             for p in sorted(evidence.rglob("*")) if p.is_file() and p.name != "archive-manifest.json"]
        write(evidence / "archive-manifest.json", manifest)
    data = {"studyDate": "2026-11-19", "dataset": "s1-instagram-v1", "uniqueImages": 6, "repetitions": 1,
            "auditScope": "One selected source pitfall per image; field diagnostics, not full recipe grades.",
            "criteria": CRITERIA, "experiments": summaries}
    write(REPORT / "summary.json", data)
    with (REPORT / "cases.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    (REPORT / "kryteria.txt").write_text("Sprawdzenie wybranych pułapek źródła, osobno od walidacji C#.\n"
        "To 6 wybranych kryteriów, a nie pełna ocena importu. Synonimy nazw uwzględnia jawny słownik w skrypcie.\n"
        "S1-006: wymagamy osobnych amount=60 g i 3 g albo 63 g z opisem podziału. Samo 3 g w sourceText lub qualifiers zachowuje tekst, ale nie daje drugiej ilości liczbowej do sumowania.\n"
        + "\n".join(k + ": " + v for k, v in CRITERIA.items()) + "\n", encoding="utf-8")
    shutil.copy2(ROOT / "runs/pcss-format-probes.json", REPORT / "pcss-format-probes.json")
    shutil.copy2(ROOT / "runs/pcss-format-probe.ps1", REPORT / "pcss-format-probe.ps1")
    lines = ["S1 — wyniki postępów i PCSS", "6 tych samych screenów, jeden przebieg na konfigurację.",
             "Walidator C# i wybrane pułapki źródła są osobnymi miarami. Pełna ocena przepisu pozostaje pusta.", ""]
    for s in summaries:
        lines.append(f"{s['name']}: API {s['apiCompleted']}/6; C# {s['domainValid']}/6; klasyfikacja {s['classificationMatches']}/6; "
                     f"pułapki {s['criteriaPassed']}/6; mediana {s['medianApiMs']/1000:.2f} s; maksimum {s['maxApiMs']/1000:.2f} s.")
    lines += ["", "PCSS: exclusiveMinimum=0 powodowało wynik 0 zamiast 0.75 w obu prostych próbach modeli.",
              "Wariant pcss pomija tylko trzy ograniczenia exclusiveMinimum w schemacie dekodowania. Dodatniość nadal sprawdza C#.",
              "Seria paired porównuje oba schematy na tym samym modelu w aktualnym uruchomieniu. Seria archive pochodzi z 5–6 listopada.",
              "Czas API obejmuje kolejkę i sieć PCSS lub ładowanie modeli Ollamy. Nie jest czystym czasem obliczeń."]
    (REPORT / "wyniki.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for s in summaries:
        print(f"{s['name']}: C# {s['domainValid']}/6, class {s['classificationMatches']}/6, pitfalls {s['criteriaPassed']}/6, median {s['medianApiMs']/1000:.2f}s")
    return data


if __name__ == "__main__":
    build()
