"""Explain saved S1 answers against the six original screenshots.

This is a deterministic review of existing answers, not a new model experiment.
Rules cover classification, quantities, omissions, unsupported additions and known
source pitfalls. They do not assign a full recipe score. Archival reviews remain
separate. In particular, an application warning about `cup` is not a model error.
"""
from __future__ import annotations

import json
import re
import unicodedata


def norm(value):
    value = str(value or "").lower().replace("ł", "l").replace("½", "1/2")
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", value)
                                             if not unicodedata.combining(c))).strip()


def number(value):
    return str(value).replace(".", ",") if value is not None else "null"


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def amount(item):
    return item.get("amount") or {}


def matching(items, aliases):
    # Names take precedence. A missing name can still be located through its
    # source quote, while a separate check explicitly flags the missing name.
    return [x for x in items if any(a in norm(x.get("name") or x.get("sourceText")) for a in aliases)]


def valid_unit(unit, target):
    value = norm(unit)
    units = {"g": {"g", "gram", "gramy", "gramow"}, "cup": {"cup", "cups"},
             "łyżeczka": {"lyzeczka", "lyzeczki", "lyzeczke", "tsp", "teaspoon"},
             "łyżka": {"lyzka", "lyzki", "lyzke", "tbsp", "tablespoon"},
             "szt.": {"", "szt", "sztuka", "sztuki", "jajko", "jajka", "egg", "eggs"}}
    return value in units[target]


# Aliases name products, not arbitrary source substrings; salt, for example,
# must not match the word describing a sweetener.
SPECS = {
    "S1-001": [
        ("mąka migdałowa", ["almond", "migdal"], 1, "cup"),
        ("odżywka białkowa", ["protein", "odzyw", "bialk"], .75, "cup"),
        ("masło orzechowe", ["peanut", "orzech"], .5, "cup"),
        ("syrop klonowy", ["maple", "klon"], .25, "cup")],
    "S1-002": [
        ("łosoś", ["losos", "tosos", "salmon"], 200, "g"),
        ("feta", ["feta"], 75, "g"), ("pomidorki", ["pomidor", "tomato"], 200, "g"),
        ("oliwa", ["oliw", "olive"], 10, "g"), ("szpinak", ["szpin", "spinach"], 100, "g"),
        ("makaron", ["makaron", "pasta"], 100, "g")],
    "S1-003": [
        ("serek wiejski", ["serk", "serek", "cottage"], 200, "g"),
        ("mąka", ["mak", "flour"], 200, "g"),
        ("proszek do pieczenia", ["prosz", "baking powder"], 1, "łyżeczka"),
        ("sól", ["sol", "salt"], .5, "łyżeczka"), ("jajko", ["jaj", "egg"], 1, "szt.")],
    "S1-004": [
        ("kaszka manna", ["kaszk", "kaszki", "kaski", "semolina"], 50, "g"),
        ("mleko", ["mlek", "milk"], 150, "g"), ("woda", ["wod", "water"], 100, "g"),
        ("biała czekolada", ["czekol", "chocolate"], 20, "g")],
    "S1-006": [
        ("twaróg", ["twar", "quark", "curd"], 125, "g"),
        ("jajko", ["jaj", "egg"], 1, "szt."), ("mąka do ciasta", ["mak", "flour"], 60, "g"),
        ("bułka tarta", ["bul", "bread"], 8, "g"),
        ("masło", ["masl", "butter"], 10, "g"), ("cukier", ["cuk", "sugar"], 5, "g")],
}
UNKNOWN = {
    "S1-001": [("esencja waniliowa", ["vanill", "wanil"])],
    "S1-002": [("czosnek", ["czosn", "garlic"]), ("oregano", ["oregano"]),
               ("sól", ["sol", "salt"]), ("pieprz", ["pieprz", "pepper"])],
    "S1-003": [("oliwa", ["oliw", "olive"]), ("posypka", ["posyp", "topping"])],
    "S1-004": [("słodzidło", ["slodz", "srodz", "sweetener"]), ("maliny", ["malin", "raspberr"])],
    "S1-006": [("woda do gotowania", ["wod", "water"]), ("cynamon", ["cynam", "cinnamon"]),
               ("borówki", ["borow", "blueberr"])],
}


class Review:
    def __init__(self, case, reference):
        self.case = case
        self.reference = reference
        self.errors, self.good, self.notes = [], [], []

    def add(self, good, key, title, detail, evidence=None):
        target = self.good if good else self.errors
        target.append({"key": key, "title": title, "detail": detail, "evidence": evidence})

    def result(self):
        # Put source-specific findings before routine JSON syntax checks.
        errors_first = {"technical": 0, "no-output": 1, "classification": 2, "fabricated-recipe": 3,
                        "oil-unit": 4, "oil-number": 5, "steps": 6}
        good_first = {"oil-unit": 0, "ocr-spices": 1, "ocr-flour": 1, "ocr-grams": 1, "ocr-oil": 1,
                      "correct-quantities": 2, "correct-unknowns": 3, "skyr-split": 3, "flour-extra": 3,
                      "json-syntax": 90, "csharp": 91}
        self.errors.sort(key=lambda f: errors_first.get(f["key"], 20))
        self.good.sort(key=lambda f: good_first.get(f["key"], 20))
        return {"errors": self.errors, "good": self.good, "notes": self.notes,
                "scope": "Sprawdzenie zapisanej odpowiedzi: klasyfikacja, ilości, jednostki, braki, czasy i wybrane kroki. "
                         "To opis konkretnych elementów, bez pełnej oceny punktowej przepisu."}

    def exacts(self, items, specs):
        good, absent = [], []
        for label, aliases, value, unit in specs:
            matches = matching(items, aliases)
            if not matches:
                absent.append(label)
                continue
            correct = [x for x in matches if amount(x).get("kind") == "exact"
                       and amount(x).get("value") == value and valid_unit(amount(x).get("unit"), unit)]
            if correct:
                good.append(f"{label}: {number(value)} {unit}")
            else:
                actual = "; ".join(encoded(amount(x)) for x in matches)
                self.add(False, "quantity-" + aliases[0], "Błędna lub niepełna ilość: " + label,
                         f"Na screenie jest {number(value)} {unit}; w polach amount nie ma poprawnej pary wartości i jednostki.",
                         "JSON: " + actual)
        if absent:
            self.add(False, "omitted-numeric", "Pominięte składniki z ilościami",
                     "Brak pozycji w ingredients: " + ", ".join(absent) + ".")
        if good:
            self.add(True, "correct-quantities", "Poprawnie odczytane wartości i jednostki",
                     "; ".join(good) + ". Dotyczy odczytu tych pól; poprawność całego amount sprawdza osobno C#.")

    def unknowns(self, items, specs):
        absent, correct = [], []
        missing_fields = self.case["validation"].get("missingFields") or []
        for label, aliases in specs:
            matches = matching(items, aliases)
            if not matches:
                absent.append(label)
                continue
            item = matches[0]
            a = amount(item)
            clean = a.get("kind") == "unknown" and all(a.get(k) is None for k in ["value", "min", "max", "unit", "text"])
            if clean:
                signalled = any(f"ingredients[{item.get('id')}].amount:" in x for x in missing_fields)
                correct.append(label + (" — walidator zgłosił ilość do uzupełnienia" if signalled else " — kind=unknown"))
            else:
                numeric = any(a.get(k) is not None for k in ["value", "min", "max"])
                self.add(False, "unknown-" + aliases[0],
                         ("Dopisana ilość: " if numeric else "Nieprawidłowe oznaczenie braku ilości: ") + label,
                         "Screen nie podaje ilości tego składnika. Oczekiwano kind=unknown bez wartości, jednostki ani opisu ilości. "
                         + ("Model wstawił własną liczbę." if numeric else "Nazwa produktu, zastosowanie lub dopisek „do smaku” nie zastępują brakującej ilości."),
                         "JSON: " + encoded(a))
        if absent:
            self.add(False, "omitted-unknown", "Pominięte składniki bez podanej ilości",
                     "Brak w ingredients: " + ", ".join(absent) + ". Powinny pozostać na liście z nieznaną ilością.")
        if correct:
            self.add(True, "correct-unknowns", "Zachował rzeczywiste braki danych",
                     "; ".join(correct) + ". Nie zastąpił brakujących ilości własnymi liczbami.")

    def time(self, times, key, expected, label):
        actual = times.get(key)
        if actual is not None and actual.get("minMinutes") == expected[0] and actual.get("maxMinutes") == expected[1]:
            self.add(True, "time-" + key, "Poprawny czas: " + label,
                     f"times.{key} = {expected[0]}–{expected[1]} min, zgodnie ze screenem.")
        else:
            self.add(False, "time-" + key, "Brak lub błędny czas: " + label,
                     f"Oczekiwano times.{key} = {expected[0]}–{expected[1]} min. "
                     "Informacja w samym tekście kroku nie uzupełnia tego pola.", "JSON: " + encoded(actual))

    def absent_times(self, times, keys):
        absent = []
        for key in keys:
            if times.get(key) is None:
                absent.append(key)
            else:
                self.add(False, "invented-time-" + key, "Dopisany czas: " + key,
                         f"Screen nie podaje czasu {key}. Powinien pozostać null; czasu pojedynczego etapu nie można przyjąć za czas całkowity.",
                         f"JSON: times.{key} = " + encoded(times[key]))
        if absent:
            self.add(True, "absent-times", "Nie dopisał niepodanych czasów",
                     "Pozostawił null w polach: " + ", ".join("times." + x for x in absent) + ".")


def annotate(case, reference):
    r = Review(case, reference)
    content = case["content"]
    if case["error"]:
        r.add(False, "technical", "Próba nie zakończyła się poprawnie", str(case["error"]))
    if content["display"] is None:
        r.add(False, "no-output", "Brak końcowego JSON-a", "Nie ma odpowiedzi, której treść można porównać ze screenem.")
        r.notes.append("Nie przypisano poprawnych odczytów do nieukończonej odpowiedzi.")
        return r.result()
    if not content["validJson"] or content["duplicateKeys"]:
        r.add(False, "unreadable-json", "Odpowiedź nie daje jednoznacznego JSON-a",
              "Nie oceniono znaczenia pól, których nie można jednoznacznie odczytać.")
        return r.result()
    document = json.loads(content["raw"])
    if not isinstance(document, dict):
        r.add(False, "not-object", "Odpowiedź nie jest obiektem RecipeDraft", "Nie można ocenić wymaganych pól przepisu.")
        return r.result()
    r.add(True, "json-syntax", "Zwrócił JSON o poprawnej składni", "Odpowiedź dała się odczytać jako JSON. Ocena treści znajduje się w pozostałych punktach.")
    validation = case["validation"]
    if validation.get("errors"):
        r.add(False, "csharp", "Nie zachował reguł kontraktu C#",
              "Zapisany walidator zgłosił " + str(len(validation["errors"])) + " błędów struktury lub reguł danych.",
              " | ".join(validation["errors"][:3]))
    elif case["status"] and case["status"] != "invalid_output":
        r.add(True, "csharp", "Zachował strukturę i reguły sprawdzane przez C#",
              "Walidator nie zgłosił błędów struktury. Nie potwierdza to zgodności wszystkich danych ze screenem.")
    image_id = case["imageId"]
    recipe = document.get("recipe")
    if image_id == "S1-005":
        correct = document.get("inputKind") == "not_recipe" and recipe is None
        r.add(correct, "classification", "Rozpoznał brak przepisu" if correct else "Wymyślił przepis ze zdjęcia potrawy",
              "Na screenie nie ma listy składników ani instrukcji. "
              + ("Zwrócił inputKind=not_recipe i recipe=null." if correct else "Zwrócił recipe, mimo braku tekstowego przepisu."))
        if correct:
            r.add(True, "no-fabrication", "Nie dopisał składników ani instrukcji", "Pozostawił recipe=null zamiast odgadywać recepturę z wyglądu dania.")
        elif isinstance(recipe, dict):
            items = recipe.get("ingredients") or []
            r.add(False, "fabricated-recipe", "Składniki i czynności nie mają potwierdzenia w źródle",
                  f"Wymyślone pozycje: {len(items)} składników i {len(recipe.get('steps') or [])} kroków.",
                  "Przykłady: " + "; ".join(str(x.get("name")) + " " + encoded(amount(x)) for x in items[:3]))
        return r.result()
    correct = document.get("inputKind") == "recipe" and isinstance(recipe, dict)
    r.add(correct, "classification", "Rozpoznał przepis" if correct else "Błędnie odrzucił dane przepisu",
          ("Nie odrzucił niekompletnego przepisu; zwrócił inputKind=recipe." if image_id in {"S1-001", "S1-004"}
           else "Zwrócił inputKind=recipe.") if correct else
          "Na screenie są składniki przepisu. Brak tytułu lub instrukcji wymaga uzupełnienia, a nie klasyfikacji not_recipe.",
          None if correct else "JSON: " + encoded({"inputKind": document.get("inputKind"), "rejectionReason": document.get("rejectionReason")}))
    # Even a rejected import can contain a useful, independently saved OCR step.
    transcription_findings(r)
    if not correct:
        return r.result()
    items = recipe.get("ingredients") or []
    steps = recipe.get("steps") or []
    times = recipe.get("times") or {}
    step_text = " ".join(str(x.get("text") or "") for x in steps)
    step_norm = norm(step_text)
    r.exacts(items, SPECS[image_id])
    r.unknowns(items, UNKNOWN[image_id])

    # Optional flags are semantic data: a missing quantity does not make an
    # ingredient optional. The source lists are mandatory ingredient categories.
    optional = [x for x in items if x.get("optional") is True]
    if optional:
        r.add(False, "unsupported-optional", "Samodzielnie oznaczył składniki jako opcjonalne",
              "Screen nie oznacza tych pozycji jako opcjonalnych: "
              + ", ".join(str(x.get("name") or x.get("sourceText")) for x in optional) + ".",
              "JSON: optional=true. Brak ilości nie oznacza opcjonalności.")
    nameless = [x for x in items if not x.get("name")]
    if nameless:
        r.add(False, "missing-names", "Zgubił nazwy składników",
              f"W {len(nameless)} pozycjach ingredients pole name jest puste, mimo zachowanych cytatów i niektórych ilości.")

    expected_servings = {"S1-001": None, "S1-002": 2, "S1-004": None, "S1-006": 1}.get(image_id)
    servings = recipe.get("servings")
    if image_id == "S1-003":
        r.add(servings in [None, 4], "servings", "Zachował informację o uzysku" if servings in [None, 4] else "Błędny uzysk / liczba porcji",
              "Screen podaje „na 4 sztuki”. Dopuszczono servings=4 albo null, gdy sztuki nie są utożsamiane z porcjami.",
              "JSON: servings=" + encoded(servings))
    else:
        r.add(servings == expected_servings, "servings",
              ("Nie dopisał liczby porcji" if expected_servings is None else "Poprawna liczba porcji") if servings == expected_servings else "Błędna lub pominięta liczba porcji",
              ("Źródło nie podaje porcji; pozostawił servings=null." if expected_servings is None else f"Screen: {expected_servings} porcje/porcja.")
              if servings == expected_servings else f"Screen: {number(expected_servings)}; JSON: {number(servings)}.")
    title = recipe.get("title")
    if image_id in {"S1-003", "S1-004"}:
        r.add(title is None, "title", "Zachował brak tytułu" if title is None else "Nadał tytuł, którego nie ma na screenie",
              "Na screenie nie ma tytułu dania. Pole title powinno pozostać null.", None if title is None else "JSON: title=" + encoded(title))
    elif image_id == "S1-006":
        clean_title = norm(title) in {"kluski leniwe"}
        if not clean_title:
            r.add(False, "title", "Zniekształcony lub pominięty tytuł",
                  "Tytuł dania to „kluski leniwe”; nazwa konta kingamszanik jest oddzielnym elementem.", "JSON: title=" + encoded(title))
        else:
            r.add(True, "title", "Poprawny tytuł bez nazwy konta", "Zachował „kluski leniwe”.")

    if image_id in {"S1-001", "S1-004"}:
        r.absent_times(times, ["total", "preparation", "cooking", "resting"])
        no_steps = steps == []
        source_label = "lista składników bez instrukcji" if image_id == "S1-001" else "lista składników i informacja „Wykonanie na filmie”"
        r.add(no_steps, "steps", "Nie wymyślił przygotowania" if no_steps else
              ("Informację o filmie potraktował jako krok" if "wykonanie na filmie" in step_norm and len(steps) == 1 else "Dopisał niewidoczne kroki przygotowania"),
              f"Screen to {source_label}. Oczekiwano steps=[]." if not no_steps else "Zachował steps=[] i pozostawił przygotowanie do uzupełnienia.",
              None if no_steps else "JSON: " + encoded([x.get("text") for x in steps]))
    elif image_id == "S1-002":
        r.time(times, "cooking", (25, 25), "pieczenie")
        r.absent_times(times, ["total", "preparation", "resting"])
        r.add("200" in step_norm, "temperature", "Zachował temperaturę pieczenia" if "200" in step_norm else "Pominął temperaturę pieczenia",
              "Screen podaje 200 stopni; ta informacja powinna pozostać w kroku.")
        cooked_pasta = [s for s in steps if re.search(r"(ugot|gotuj|gotowa|boil|cook).*?(makaron|pasta)", norm(s.get("text")))]
        if cooked_pasta:
            r.add(False, "added-pasta-cooking", "Dopisał gotowanie makaronu", "Takiego etapu nie ma w widocznym opisie.", encoded([x.get("text") for x in cooked_pasta]))
        if any("nowy" in norm(" ".join(x.get("qualifiers") or [])) for x in items):
            r.add(False, "added-qualifier", "Dopisał cechy składników", "W qualifiers pojawia się „nowy”, którego źródło nie podaje.")
    elif image_id == "S1-003":
        r.time(times, "cooking", (25, 30), "pieczenie")
        r.time(times, "resting", (5, 5), "odpoczynek ciasta")
        r.absent_times(times, ["total", "preparation"])
        if "5 minut" in step_norm:
            r.add(True, "resting-in-step", "Zachował odpoczynek w tekście kroku", "Instrukcja nadal mówi o odstawieniu ciasta na około 5 minut; przypisanie do pola resting oceniono osobno.")
        grill = "grill" in step_norm and re.search(r"\b2\s+3\b", step_norm)
        r.add(bool(grill), "grill", "Zachował opcjonalny grill" if grill else "Pominął końcowy wariant grillowania",
              "Na screenie jest możliwość włączenia grilla na 2–3 minuty pod koniec pieczenia.")
        if "180" in step_norm:
            r.add(True, "temperature", "Zachował temperaturę 180°C", "Temperatura pozostała w instrukcji.")
        for x in items:
            if any(a in norm(x.get("name")) for a in ["sezam", "czarnuszk", "cebul"]) and not x.get("optional"):
                r.add(False, "topping-alternatives", "Alternatywy posypki zmienił w osobne wymagane składniki",
                      "Sezam, czarnuszka i suszona cebulka są przykładami wyboru posypki, a nie dodatkowymi obowiązkowymi pozycjami.")
                break
    else:
        r.time(times, "cooking", (1, 2), "dogotowanie po wypłynięciu")
        r.absent_times(times, ["total", "preparation", "resting"])
        if "wyplyn" in step_norm and re.search(r"\b1\s+2\b", step_norm):
            r.add(True, "cooking-condition", "Zachował warunek „po wypłynięciu”",
                  "W tekście kroku nadal jest dogotowanie przez 1–2 minuty po wypłynięciu, a nie od włożenia do wody.")
        final_step = any(any(t in norm(s.get("text")) for t in ["skyr", "skry"]) and "borow" in norm(s.get("text")) for s in steps)
        r.add(final_step, "topping-step", "Zachował końcowy krok podania" if final_step else "Pominął końcowy krok podania",
              "Na końcu przepisu trzeba dodać łyżkę skyru i ciepłe borówki.")
        extra = [s for s in steps if re.search(r"\b(wymiesz|wymieszaj|polacz|zagniec|uform|formuj|pokroj|przygotuj kluski|mix|shape|cut)", norm(s.get("text")))]
        if extra:
            r.add(False, "invented-dumpling-prep", "Dopisał przygotowanie klusek, którego nie widać",
                  "Screen zaczyna instrukcję od wrzucenia gotowych klusek do wody; nie opisuje mieszania ani formowania.",
                  encoded([x.get("text") for x in extra]))
        flour_review(r, items)
        skyr = matching(items, ["skyr", "skry", "sypu"])
        if not skyr:
            r.add(False, "skyr", "Pominął skyr na liście składników", "Screen podaje jedną łyżkę skyru. Sama wzmianka w kroku nie uzupełnia ingredients.")
        elif any(amount(x).get("kind") == "exact" and amount(x).get("value") == 1 and valid_unit(amount(x).get("unit"), "łyżka") for x in skyr):
            r.add(True, "skyr", "Poprawnie zapisał 1 łyżkę skyru", "Zachował liczbę i jednostkę w amount.")
        else:
            r.add(False, "skyr", "Nie zapisał łyżki skyru jako poprawnej ilości liczbowej",
                  "Screen podaje 1 łyżkę. Oczekiwano amount.kind=exact, value=1, unit=łyżka; nazwa składnika i qualifiers nie zastępują tych pól.",
                  "JSON: " + "; ".join(encoded(amount(x)) for x in skyr))

    if image_id == "S1-001":
        oil_review(r, items)
        for label, aliases, phrase in [("sól", ["salt", "sol"], "pinch"), ("czekoladowe drobinki", ["choc", "czekol"], "measure with heart")]:
            matches = matching(items, aliases)
            if not matches:
                r.add(False, "descriptive-" + aliases[0], "Pominął składnik: " + label, "Screen zawiera tę pozycję.")
                continue
            a = amount(matches[0])
            descriptive = a.get("kind") == "text" and phrase in norm(a.get("text")) and all(a.get(k) is None for k in ["value", "min", "max", "unit"])
            unknown_chips = phrase == "measure with heart" and a.get("kind") == "unknown" and all(a.get(k) is None for k in ["value", "min", "max", "unit", "text"])
            r.add(descriptive or unknown_chips, "descriptive-" + aliases[0],
                  "Nie wymyślił liczby dla „" + phrase + "”" if descriptive or unknown_chips else "Błędnie zapisał opis ilości: " + label,
                  "Zachował opis ilości lub jawnie nieznaną ilość, bez własnej liczby." if descriptive or unknown_chips else
                  "Screen zawiera opis „" + phrase + "”, a nie dokładną liczbę ani gramaturę.", "JSON: " + encoded(a))
    if image_id == "S1-004":
        skyrs = matching(items, ["skyr"])
        values = [amount(x).get("value") for x in skyrs if amount(x).get("kind") == "exact" and valid_unit(amount(x).get("unit"), "g")]
        combined = any(amount(x).get("value") == 170 and re.search(r"\b150\b", norm(encoded(x))) and re.search(r"\b20\b", norm(encoded(x))) for x in skyrs)
        ok = sorted(values) == [20, 150] or combined
        r.add(ok, "skyr-split", "Zachował obie ilości skyru" if ok else "Zgubił lub źle zapisał podział skyru",
              "Screen: 150 g skyru oraz dodatkowe 20 g. Dopuszczalne jest 170 g z jawnym zachowaniem podziału 150+20.",
              "JSON: " + "; ".join(encoded(amount(x)) for x in skyrs))
        sweeteners = matching(items, ["slodz", "srodz", "sweetener"])
        if len(sweeteners) > 1:
            r.add(False, "duplicate-sweetener", "Zdublował słodzidło", "Źródło wymienia słodzidło jeden raz; w ingredients są " + str(len(sweeteners)) + " pozycje.")
    spelling = {"tosos": "łosoś", "srodz": "słodzidło", "kaszki mamy": "kaszki manny", "kaski manny": "kaszki manny", "sypu": "skyru", "skry": "skyru", "tyzeczk": "łyżeczka"}
    mistakes = []
    for x in items:
        for wrong, expected in spelling.items():
            if wrong in norm(x.get("name")) or wrong == "tyzeczk" and wrong in norm(amount(x).get("unit")):
                mistakes.append((x.get("name") or "") + ": oczekiwano „" + expected + "”")
    if mistakes:
        r.add(False, "spelling", "Zniekształcił nazwę lub jednostkę podczas odczytu", "; ".join(dict.fromkeys(mistakes)) + ".")
    source_quote_review(r)
    if image_id == "S1-001":
        r.notes.append("Uwaga do archiwalnego wzorca: handle marki na obrazie to @macr0mike (cyfra 0). Takiego zapisu nie traktujemy tu jako błędu OCR.")
    return r.result()


def source_quote_review(r):
    source = r.reference.get("transcription") or ""
    # The old gold transcript used the letter o in this handle, but inspection
    # of IMG_5280.JPEG confirms the digit 0. Preserve the archived source file.
    if r.case["imageId"] == "S1-001":
        source = source.replace("@macromike", "@macr0mike")
    source = " " + norm(source) + " "
    quotes = [q for q in r.case.get("sourceQuotes", []) if q.get("text") and norm(q["text"])]
    changed = [q for q in quotes if " " + norm(q["text"]) + " " not in source]
    if changed:
        examples = " | ".join(q["path"] + ": «" + str(q["text"]) + "»" for q in changed[:3])
        r.add(False, "source-quotes", "Zmienione lub dopisane cytaty źródłowe",
              f"W {len(changed)} polach sourceText tekst nie odpowiada fragmentowi źródła po pominięciu wielkości liter, interpunkcji i formatowania. "
              "Opis kroku można uporządkować, ale cytat sourceText powinien pozostać wierny obrazowi.", examples)
    elif quotes:
        r.add(True, "source-quotes", "Zachował cytaty sourceText zgodne z treścią źródła",
              "Sprawdzone cytaty odpowiadają fragmentom widocznego tekstu po pominięciu formatowania i interpunkcji.")


def oil_review(r, items):
    oils = matching(items, ["coconut", "kokos"])
    if not oils:
        r.add(False, "oil-missing", "Pominął olej kokosowy", "Screen: „1/4 melted coconut oil”.")
        return
    oil = oils[0]
    a = amount(oil)
    if a.get("unit") is not None:
        r.add(False, "oil-unit", "Samodzielnie dopisał jednostkę oleju",
              f"Model wpisał unit={encoded(a['unit'])}, choć przy oleju na screenie nie ma jednostki. Nie można przepisać „cup” z sąsiedniego wiersza.",
              "Screen: „1/4 melted coconut oil” → oczekiwano value=0.25, unit=null. JSON: " + encoded(a))
    else:
        r.add(True, "oil-unit", "Pozostawił brak jednostki oleju do uzupełnienia",
              "Model zwrócił unit=null zamiast dopisywać „cup”. "
              + ("Walidator aplikacji zgłosił ten brak użytkownikowi." if any(f"ingredients[{oil.get('id')}].amount.unit:" in x for x in r.case['validation'].get('missingFields', [])) else
                 "W zapisanej walidacji nie ma osobnego zgłoszenia tego braku."),
              "Screen: „1/4 melted coconut oil”; JSON: " + encoded(a))
    r.add(a.get("kind") == "exact" and a.get("value") == .25, "oil-number",
          "Poprawnie odczytał 1/4 oleju" if a.get("kind") == "exact" and a.get("value") == .25 else "Błędnie odczytał ułamek przy oleju",
          "Ułamek 1/4 powinien dać wartość liczbową 0,25; jednostka jest oceniona osobno.", "JSON: value=" + encoded(a.get("value")))


def flour_review(r, items):
    flours = matching(items, ["mak", "flour"])
    parts = [x for x in items if amount(x).get("value") == 3 and valid_unit(amount(x).get("unit"), "g")]
    proper = any(x in flours for x in parts)
    combined = any(amount(x).get("value") == 63 and "60" in norm(encoded(x)) and "3" in norm(encoded(x)) and "obsyp" in norm(encoded(x)) for x in flours)
    if proper or combined:
        r.add(True, "flour-extra", "Zachował dodatkowe około 3 g mąki w danych liczbowych", "Uwzględnił drugą ilość mąki do obsypania, obok 60 g do ciasta.")
    elif parts:
        r.add(True, "flour-extra-number", "Odczytał osobno liczbę 3 g", "Dodatkowe 3 g nie zniknęły z amount.")
        r.add(False, "flour-extra", "Nie powiązał dodatkowych 3 g z mąką",
              "Wpisał nazwę „do obsypania”, zamiast wskazać, że chodzi o mąkę. To utrudnia poprawne zsumowanie ilości produktu.",
              "JSON: " + encoded(parts[0]))
    else:
        has_quote = any(re.search(r"\b3\b", norm(encoded(x))) for x in flours)
        r.add(False, "flour-extra", "Brak dodatkowych około 3 g mąki w polach ilości",
              "Screen: „60 g mąki + ok. 3 g do obsypania”. "
              + ("Model zachował 3 g tylko w opisie/cytacie. Nie ma drugiej liczby w amount do zsumowania ze składnikami." if has_quote else
                 "W wyniku pozostało 60 g; dodatkowa ilość do obsypania zniknęła z danych liczbowych."))
        if has_quote:
            r.add(True, "flour-extra-text", "Zachował wzmiankę o dodatkowych 3 g w tekście", "Informacja jest w cytacie lub opisie, choć nie ma poprawnej reprezentacji liczbowej.")


def transcription_findings(r):
    text = r.case.get("transcription")
    if text is None:
        return
    normalized = norm(text)
    image_id = r.case["imageId"]
    if image_id == "S1-001":
        line = next((line for line in text.splitlines() if "coconut" in norm(line)), "")
        if line:
            with_unit = "cup" in norm(line)
            r.add(not with_unit, "ocr-oil", "OCR zachował brak jednostki oleju" if not with_unit else "OCR już na pierwszym etapie dopisał jednostkę oleju",
                  "Oryginalny wiersz to „1/4 melted coconut oil”, bez cup.", "Transkrypcja: " + line.strip())
    elif image_id == "S1-002":
        present = [label for label, aliases in UNKNOWN[image_id] if any(a in normalized for a in aliases)]
        r.add(len(present) == 4, "ocr-spices", "OCR odczytał wszystkie cztery przyprawy" if len(present) == 4 else "OCR pominął część przypraw",
              "Zachowane w transkrypcji: " + ", ".join(present) + ". Przeniesienie ich do ingredients oceniono osobno.")
    elif image_id == "S1-003":
        if "25 30" in normalized and "5 minut" in normalized:
            r.add(True, "ocr-times", "OCR zachował oba czasy z instrukcji", "W transkrypcji są pieczenie 25–30 min oraz odstawienie na około 5 min.")
    elif image_id == "S1-004":
        milk_water = re.search(r"150\s*g\s*mlek", normalized) and re.search(r"100\s*g\s*wod", normalized)
        if milk_water:
            r.add(True, "ocr-grams", "OCR zachował gramy mleka i wody", "W transkrypcji są 150 g mleka i 100 g wody; nie zamienił tych jednostek na ml.")
    elif image_id == "S1-006":
        if re.search(r"60\s*g", normalized) and re.search(r"\b3\s*g", normalized):
            r.add(True, "ocr-flour", "OCR odczytał obie ilości mąki", "W transkrypcji są 60 g i dodatkowe około 3 g. Utrata drugiej ilości w JSON-ie następuje później.")
