"""One-time assembly of a curated starter catalogue, not model extraction.

Facts were checked against the five images and the linked recipe cards on
2026-11-26. Internet instructions are short Polish paraphrases. sourceText for
web items points to our curated source.txt note, not a claimed verbatim website
quote. Do not run over an edited catalogue: the default refuses to overwrite it.
"""
from copy import deepcopy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/recipes"
DATE = "2026-11-26"


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def exact(name, value, unit, *qualifiers, optional=False):
    return {"name": name, "amount": {"kind": "exact", "value": value, "min": None, "max": None, "unit": unit, "text": None},
            "optional": optional, "qualifiers": list(qualifiers), "sourceText": f"{name}: {value} {unit}."}


def described(name, description, optional=False):
    return {"name": name, "amount": {"kind": "text", "value": None, "min": None, "max": None, "unit": None, "text": description},
            "optional": optional, "qualifiers": [], "sourceText": f"{name}: {description}."}


def unknown(name, *qualifiers, optional=False):
    return {"name": name, "amount": {"kind": "unknown", "value": None, "min": None, "max": None, "unit": None, "text": None},
            "optional": optional, "qualifiers": list(qualifiers), "sourceText": f"{name}: bez podanej ilości."}


def duration(value):
    if value is None:
        return None
    low, high = value if isinstance(value, tuple) else (value, value)
    return {"minMinutes": low, "maxMinutes": high}


def web(title, slug, url, author, servings, times, tags, ingredients, steps, notes=(), yield_note=None):
    return dict(title=title, slug=slug, source=dict(kind="web", url=url, author=author, title=url.rstrip('/').split('/')[-1],
                imagePath=None, accessedOn=DATE, sourceTextBasis="curated-polish-note"),
                servings=servings, times=times, tags=tags, ingredients=ingredients, steps=steps, notes=list(notes), yield_note=yield_note)


def build():
    if (OUT / "index.json").exists():
        raise SystemExit("Katalog już istnieje. Edytuj JSON-y bezpośrednio; generator nie nadpisuje Twoich zmian.")
    OUT.mkdir(parents=True, exist_ok=True)
    entries = []

    def save(identifier, slug, title, document, source, source_text, tags, notes, yield_note=None):
        folder_name = identifier + "-" + slug
        folder = OUT / folder_name
        folder.mkdir(exist_ok=False)
        write(folder / "recipe.json", document)
        write(folder / "metadata.json", {"id": identifier, "displayTitle": title, "tags": tags, "source": source,
              "review": {"status": "pending-user-review", "notes": notes}, "yieldNote": yield_note})
        (folder / "source.txt").write_text(source_text.strip() + "\n", encoding="utf-8", newline="\n")
        entries.append({"id": identifier, "directory": folder_name})

    # The gold drafts are independently checked source readings, not any model's
    # responses. Keep incompleteness; an absent recipe (S1-005) is not a seed dish.
    screenshots = [
        ("S1-001", "batony-proteinowe", "Batony proteinowe — lista składników", ["przekąska", "deser"], None),
        ("S1-002", "makaron-losos-feta", "Makaron z łososiem i fetą", ["obiad", "makaron", "ryba"], None),
        ("S1-003", "bajgle", "Bajgle z serka wiejskiego", ["pieczywo", "śniadanie"], "Źródło podaje 4 sztuki, a nie liczbę osób. servings pozostaje null."),
        ("S1-004", "kaszka-skyr", "Kaszka manna ze skyrem — lista składników", ["śniadanie", "kaszka"], None),
        ("S1-006", "kluski-leniwe", "Kluski leniwe", ["obiad", "kluski"], None),
    ]
    suite = json.loads((ROOT / "evals/s1-images-v1/suite.json").read_text(encoding="utf-8"))
    for index, (case_id, slug, title, tags, yield_note) in enumerate(screenshots, 1):
        case = next(c for c in suite["cases"] if c["id"] == case_id)
        reference = json.loads((ROOT / "evals/s1-images-v1" / case["reference"]).read_text(encoding="utf-8"))
        doc = deepcopy(reference["expectedDraft"])
        text = reference["transcription"]
        if case_id == "S1-001":
            # The image says macr0mike (zero); the frozen historical gold used o.
            text = text.replace("@macromike", "@macr0mike")
            doc = json.loads(json.dumps(doc, ensure_ascii=False).replace("@macromike", "@macr0mike"))
        if case_id == "S1-004":
            text = "\n".join(line for line in text.splitlines() if not line.startswith("[kadr filmu"))
        source = {"kind": "screenshot", "url": None, "author": "Screen udostępniony przez Patrycję",
                  "title": case_id, "imagePath": "evals/s1-images-v1/" + case["image"],
                  "accessedOn": DATE, "sourceTextBasis": "screenshot-transcription"}
        notes = ["Odczyt sprawdzony na obrazie; nie jest odpowiedzią żadnego testowanego ekstraktora.",
                 "Braki pozostawiono jawne. Czasu całkowitego nie wyliczono z czasu pojedynczego etapu."]
        if case_id == "S1-001": notes.append("Olej ma 0,25 bez jednostki. Na screenie nie ma przygotowania; nie dopisano kroków.")
        if case_id == "S1-004": notes.append("Mleko i woda są w gramach; zachowano osobne 150 g oraz 20 g skyru. Na screenie nie ma instrukcji.")
        save(f"R{index:03}", slug, title, doc, source, text, tags, notes, yield_note)

    bb = "https://www.budgetbytes.com/"
    gf = "https://www.bbcgoodfood.com/recipes/"
    records = [
        web("Kurczak w kremowym sosie czosnkowym", "kurczak-czosnkowy", bb+"creamy-garlic-chicken/", "Marsha McDougal / Budget Bytes", 4, (40,10,30,None), ["obiad","kurczak"], [
            exact("pierś kurczaka",600,"g","2 filety; łączna masa około 600 g podana na stronie"), exact("zioła włoskie",.5,"łyżeczka"),
            exact("sól",.5,"łyżeczka"), exact("pieprz",.25,"łyżeczka"), exact("mąka pszenna",30,"g"), exact("oliwa",2,"łyżka"),
            exact("masło",30,"g","podzielić na dwie części"), exact("czosnek",1,"główka","około 8–9 ząbków"),
            exact("bulion drobiowy",250,"ml"), exact("śmietanka",180,"ml"), exact("czosnek granulowany",.5,"łyżeczka"),
            described("sól do sosu","do smaku"), described("pieprz do sosu","do smaku"), unknown("natka pietruszki",optional=True)
        ], [
            ("Przekrój filety na cieńsze kotlety, przypraw i oprósz mąką.",[1,2,3,4,5]),
            ("Usmaż na oliwie i połowie masła do pełnego ugotowania, około 4 min z każdej strony; odłóż.",[1,6,7]),
            ("Na pozostałym maśle podsmaż czosnek 3 min. Dodaj bulion, śmietankę i czosnek granulowany; redukuj 8–10 min.",[7,8,9,10,11]),
            ("Dopraw sos, włóż kurczaka i podgrzej; natka jest opcjonalna.",[1,12,13,14])]),
        web("Quesadille z czarną fasolą", "quesadille-fasola", bb+"hearty-black-bean-quesadillas/", "Beth Moncel / Budget Bytes", 10, (15,5,10,None), ["obiad","tortilla","fasola"], [
            exact("czarna fasola",1,"puszka","puszka 15 oz; odcedzić"), exact("kukurydza mrożona",1,"cup"), exact("czerwona cebula",.5,"cup"),
            exact("czosnek",1,"ząbek"), exact("świeża kolendra",.25,"pęczek"), exact("cheddar tarty",2,"cup"),
            exact("przyprawa taco",1,"porcja","porcja według receptury przyprawy lub opakowanie; masa niepodana"), exact("tortille pszenne",10,"szt.")
        ], [("Połącz odcedzoną fasolę, kukurydzę, posiekaną cebulę, czosnek, kolendrę, cheddar i przyprawę.",[1,2,3,4,5,6,7]),
            ("Rozdziel nadzienie między tortille i złóż je na pół.",[1,2,3,4,5,6,7,8]),
            ("Opiekaj na patelni z obu stron, aż tortilla się zrumieni, a ser stopi.",[8,6])], yield_note="Uzysk: 10 quesadilli; porcja źródłowa oznacza jedną sztukę."),
        web("Smażony ryż z kurczakiem", "ryz-kurczak", bb+"chicken-fried-rice/", "Jess Rice / Budget Bytes", 4, (35,15,20,None), ["obiad","kurczak","ryż"], [
            exact("czosnek",2,"ząbek"), exact("imbir tarty",1,"łyżeczka"), exact("dymka",3,"szt."), exact("marchew",1,"szt."),
            exact("czerwona papryka",1,"szt."), exact("groszek mrożony",1,"cup"), exact("pierś kurczaka",1,"szt.","duża"),
            exact("jajka",2,"szt."), exact("olej",3,"łyżka","2 łyżki do jajek, 1 do kurczaka"), exact("olej sezamowy",2,"łyżka"),
            exact("sos sojowy",3,"łyżka"), exact("ryż ugotowany i ostudzony",3,"cup")
        ], [("Pokrój warzywa i kurczaka. Jajka usmaż na 2 łyżkach oleju i odłóż.",[1,2,3,4,5,7,8,9]),
            ("Podsmaż marchew 2 min, następnie paprykę i białą część dymki 1 min; dodaj groszek, podgrzej i odłóż.",[3,4,5,6]),
            ("Dodaj pozostały olej; usmaż kurczaka, w połowie dodając czosnek i imbir.",[1,2,7,9]),
            ("Wmieszaj ryż, podgrzej 2 min, dodaj sos sojowy, olej sezamowy, jajka, warzywa i ziele dymki.",[3,4,5,6,8,10,11,12])],
            notes=["Czas 35 min zakłada wcześniej ugotowany i ostudzony ryż; nie obejmuje jego gotowania od zera."]),
        web("Makaron z pomidorami i szpinakiem", "makaron-pomidory-szpinak", bb+"creamy-tomato-spinach-pasta/", "Beth Moncel / Budget Bytes",4,(25,5,20,None),["obiad","makaron"],[
            exact("penne",230,"g"), exact("cebula",1,"szt."), exact("czosnek",2,"ząbek"), exact("oliwa",1,"łyżka"),
            exact("pomidory krojone z sokiem",400,"g"), exact("oregano",.5,"łyżeczka"), exact("bazylia suszona",.5,"łyżeczka"),
            exact("płatki chilli",.125,"łyżeczka"), exact("sól",.5,"łyżeczka"), exact("pieprz",.5,"łyżeczka"),
            exact("koncentrat pomidorowy",2,"łyżka"), exact("woda do sosu",.5,"cup"), exact("serek kremowy",60,"g"),
            exact("parmezan tarty",.25,"cup"), exact("szpinak świeży",120,"g"), unknown("woda do gotowania makaronu")
        ], [("Ugotuj penne w wodzie 7–10 min i odcedź; równolegle podsmaż cebulę i czosnek na oliwie 3–5 min.",[1,2,3,4,16]),
            ("Dodaj pomidory, przyprawy, koncentrat i wodę do sosu. Na małym ogniu rozpuść oba sery.",[5,6,7,8,9,10,11,12,13,14]),
            ("Dodaj szpinak na 2–3 min, a następnie wymieszaj sos z makaronem.",[1,15])],
            notes=["Dla parmezanu zachowano 1/4 cup: strona podaje niespójne przeliczenia 25 i 30 g. Nie wybierano arbitralnie gramatury."]),
        web("Hummus klasyczny", "hummus", bb+"homemade-hummus/", "Beth Moncel / Budget Bytes",6,(5,5,None,None),["pasta do pieczywa","ciecierzyca"],[
            exact("ciecierzyca",1,"puszka","puszka 15 oz; odcedzić"), exact("oliwa",2,"łyżka"), exact("sok z cytryny",.25,"cup"),
            exact("tahini",.25,"cup"), exact("czosnek",1,"ząbek"), exact("sól",.5,"łyżeczka"), exact("kumin",.25,"łyżeczka"),
            unknown("woda", "w razie potrzeby do rozrzedzenia", optional=True)
        ], [("Zblenduj odcedzoną ciecierzycę, oliwę, sok, tahini, czosnek, sól i kumin.",[1,2,3,4,5,6,7]),
            ("Jeśli pasta jest zbyt sucha, dodawaj wodę do uzyskania odpowiedniej konsystencji.",[8])],yield_note="Porcja źródłowa: około 1/4 cup hummusu."),
        web("Zupa z soczewicy, warzyw i mleka kokosowego", "zupa-soczewica", bb+"creamy-lentil-vegetable-soup/", "Beth Moncel / Budget Bytes",4,(55,15,40,None),["zupa","soczewica"],[
            exact("pieczarki",16,"oz"), exact("olej",2,"łyżka"), exact("marchew",3,"szt."), exact("seler naciowy",3,"łodyga"),
            exact("cebula",1,"szt."), exact("czosnek",2,"ząbek"), exact("tymianek",.5,"łyżeczka"), exact("szałwia",.5,"łyżeczka"),
            exact("rozmaryn",.5,"łyżeczka"), exact("soczewica brązowa",1,"cup"), exact("bulion warzywny",3,"cup"),
            exact("mleko kokosowe",1,"puszka","13,5 oz; pełnotłuste"), exact("sól",.5,"łyżeczka"), exact("pieprz",.25,"łyżeczka")
        ], [("Podsmaż pokrojone pieczarki na oleju, aż odparuje płyn.",[1,2]),
            ("Dodaj pokrojone warzywa, czosnek i zioła; smaż do zmięknięcia cebuli.",[3,4,5,6,7,8,9]),
            ("Dodaj soczewicę i bulion; gotuj pod przykryciem około 20 min do miękkości. Wlej mleko kokosowe, gotuj 5 min i dopraw.",[10,11,12,13,14])]),
        web("Puszyste placuszki", "placuszki", bb+"homemade-pancakes/", "Beth Moncel / Budget Bytes",4,(45,10,20,15),["śniadanie","placuszki"],[
            exact("mąka pszenna",150,"g"), exact("proszek do pieczenia",1.5,"łyżeczka"), exact("sól",.5,"łyżeczka"), exact("mleko",.75,"cup"),
            exact("masło roztopione",2,"łyżka"), exact("jajko",1,"szt."), exact("cukier",25,"g"), exact("ekstrakt waniliowy",.5,"łyżeczka"),
            exact("olej",4,"łyżeczka")
        ], [("Osobno połącz składniki suche oraz mleko z jajkiem, masłem, cukrem i wanilią; krótko wymieszaj obie części.",[1,2,3,4,5,6,7,8]),
            ("Odstaw ciasto na 15 min.",[]),
            ("Na oleju smaż porcje po 1/4 cup: pierwszą stronę 1–2 min, drugą około 30 sekund.",[9])],yield_note="Uzysk: około 8 placuszków, 4 porcje po 2 sztuki."),
        web("Owsianka nocna z chia", "owsianka-nocna", bb+"overnight-oats-base-recipe-plus-variations/", "Jess Rice / Budget Bytes",1,(485,5,None,480),["śniadanie","owsianka"],[
            exact("płatki owsiane",50,"g"), exact("mleko",118,"ml"), exact("cukier brązowy",.5,"łyżka"), exact("cynamon",.125,"łyżeczka"),
            exact("nasiona chia",.5,"łyżka"), described("sól","szczypta")
        ],[("Wymieszaj wszystkie składniki w pojemniku i zamknij.",[1,2,3,4,5,6]),("Wstaw do lodówki na noc, około 8 godzin.",[])],
            notes=["5 min to praca aktywna; czas całkowity obejmuje 8 godzin chłodzenia."]),
        web("Białe chili z kurczakiem z wolnowaru", "chili-kurczak", bb+"slow-cooker-white-chicken-chili/", "Beth Moncel / Budget Bytes",6,(255,15,240,None),["obiad","kurczak","wolnowar"],[
            exact("cebula",1,"szt."), exact("czosnek",2,"ząbek"), exact("jalapeño",1,"szt.",optional=True), exact("pierś kurczaka",1,"szt.","bez kości i skóry; około 3/4 lb"),
            exact("fasola cannellini",2,"puszka","po 15 oz; odcedzić i opłukać"), exact("fasola pinto",1,"puszka","15 oz; odcedzić i opłukać"),
            exact("kumin",1,"łyżka"), exact("oregano",1,"łyżeczka"), exact("pieprz cayenne",.25,"łyżeczka"), exact("pieprz czarny",.25,"łyżeczka"),
            exact("salsa verde",1,"słoik","16 oz"), exact("bulion drobiowy",2,"cup")
        ],[("Umieść pokrojoną cebulę, czosnek, opcjonalne jalapeño, kurczaka i odcedzoną fasolę w wolnowarze.",[1,2,3,4,5,6]),
           ("Dodaj przyprawy, salsę i bulion; przykryj i gotuj 4 godziny na wysokiej mocy.",[7,8,9,10,11,12]),
           ("Rozdziel ugotowanego kurczaka na włókna, wymieszaj i rozgnieć część fasoli.",[4,5,6])],
           notes=["Zapisano wariant HIGH: 4 godziny. Alternatywa LOW trwa 8 godzin i nie jest zakresem czasu tego wariantu."]),
        web("Sałatka grecka", "salatka-grecka", gf+"greek-salad", "Barney Desmazery / Good Food",4,(None,15,None,None),["sałatka","dodatek"],[
            exact("pomidory",4,"szt.","duże"), exact("ogórek",1,"szt."), exact("czerwona cebula",.5,"szt."), exact("oliwki Kalamata",16,"szt."),
            exact("oregano",1,"łyżeczka"), exact("feta",85,"g"), exact("oliwa",4,"łyżka"), unknown("przyprawy do doprawienia")
        ],[("Pokrój pomidory, ogórek i cebulę; połącz z oliwkami, oregano, fetą i oliwą.",[1,2,3,4,5,6,7]),("Dopraw sałatkę według uznania.",[8])],
           notes=["Źródło podaje 15 min przygotowania; brak osobno określonego czasu całkowitego."], yield_note="4 porcje jako dodatek; źródło zaleca podwojenie na danie główne."),
        web("Szakszuka", "szakszuka", gf+"shakshuka", "Lulu Grimes / Good Food",2,(None,5,20,None),["śniadanie","jajka"],[
            exact("oliwa",1,"łyżka"), exact("czerwona cebula",2,"szt."), exact("czerwone chilli",1,"szt."), exact("czosnek",1,"ząbek"),
            described("kolendra świeża","mały pęczek"), exact("pomidorki koktajlowe w puszce",2,"puszka","masa puszki niepodana"),
            exact("cukier",1,"łyżeczka"), exact("jajka",4,"szt.")
        ],[("Smaż cebulę, chilli, czosnek i łodyżki kolendry na oliwie 5 min.",[1,2,3,4,5]),
           ("Dodaj pomidory i cukier; redukuj sos 8–10 min.",[6,7]),
           ("Zrób cztery wgłębienia, wbij jajka i gotuj pod przykryciem 6–8 min; dodaj listki kolendry.",[5,8])]),
        web("Zupa pomidorowa ze świeżych pomidorów", "zupa-pomidorowa", gf+"tomato-soup", "Jeni Wright / Good Food",4,(105,None,None,None),["zupa","pomidory"],[
            exact("pomidory",1,"kg"), exact("cebula",1,"szt."), exact("marchew",1,"szt."), exact("seler naciowy",1,"łodyga"), exact("oliwa",2,"łyżka"),
            exact("koncentrat pomidorowy",2,"łyżeczka","około"), described("cukier","duża szczypta"), exact("liść laurowy",2,"szt."),
            exact("bulion warzywny",1.2,"l"), unknown("pieprz"), unknown("sól")
        ],[("Pokrój warzywa; cebulę, marchew i seler duś na oliwie około 10 min.",[1,2,3,4,5]),
           ("Dodaj koncentrat, pomidory, cukier, pieprz i liście; duś 10 min. Wlej bulion i gotuj 25 min.",[1,6,7,8,9,10]),
           ("Usuń liście. Bezpiecznie zblenduj przestudzoną zupę, podgrzej i dopraw.",[8,10,11])], yield_note="4 porcje obiadowe albo 6 małych porcji przystawkowych."),
        web("Curry z ciecierzycy i szpinaku", "curry-ciecierzyca", gf+"kadala-curry", "Good Food team; Jon Gregg / Good Food",4,(None,15,25,None),["obiad","curry","ciecierzyca"],[
            exact("olej",2,"łyżka"), exact("cebula",1,"szt."), exact("chilli",1,"łyżeczka"), exact("czosnek",9,"ząbek"),
            described("imbir","kawałek wielkości kciuka"), exact("kolendra mielona",1,"łyżka"), exact("kumin",2,"łyżka"), exact("garam masala",1,"łyżka"),
            exact("koncentrat pomidorowy",2,"łyżka"), exact("ciecierzyca",2,"puszka","po 400 g; odcedzić, nie jest to masa po odsączeniu"),
            exact("pomidory krojone",400,"g"), exact("krem kokosowy creamed coconut",100,"g","nie mleko kokosowe"),
            described("kolendra świeża","pół małego opakowania"), exact("szpinak",100,"g"), exact("sól",.5,"łyżeczka","wymieniona w kroku"),
            unknown("woda","do pasty i rozrzedzenia"), unknown("ryż ugotowany","do podania; alternatywa dla dhalu",optional=True)
        ],[("Smaż cebulę i chilli na części oleju około 8 min. Zblenduj z czosnkiem, imbirem, resztą oleju, przyprawami, koncentratem i solą.",[1,2,3,4,5,6,7,8,9,15,16]),
           ("Podsmaż pastę 2 min, dodaj odcedzoną ciecierzycę i pomidory; gotuj 5 min.",[10,11]),
           ("Dodaj krem kokosowy i trochę wody na 5 min, potem świeżą kolendrę i szpinak do zwiędnięcia. Ryż jest opcją podania.",[12,13,14,16,17])],notes=["Wybrano opcjonalny ryż zamiast wariantu z dhalem; jego ilości nie podano."]),
        web("Omlet podstawowy", "omlet", gf+"basic-omelette", "Miriam Nice / Good Food",1,(None,5,5,None),["śniadanie","jajka"],[
            exact("jajka",3,"szt."), exact("olej słonecznikowy",1,"łyżeczka"), exact("masło",1,"łyżeczka"), unknown("sól"), unknown("pieprz")
        ],[("Roztrzep jajka z solą i pieprzem. Rozgrzej olej i masło na patelni.",[1,2,3,4,5]),
           ("Wlej jajka; przechylaj patelnię i przesuwaj ściętą część, aby płynna masa dotarła do dna.",[1]),("Gdy omlet się zetnie, złóż go i podaj.",[1])],
           notes=["Wariant podstawowy, bez opcjonalnych nadzień wymienionych jako propozycje na stronie."]),
        web("Łosoś pieczony", "losos-pieczony", gf+"baked-salmon", "Lulu Grimes / Good Food",4,(None,5,15,None),["obiad","ryba"],[
            exact("filet łososia bez skóry",4,"szt."), exact("oliwa",1,"łyżka","wybrany wariant zamiast masła"),
            unknown("przyprawy do doprawienia"), unknown("zioła siekane",optional=True), unknown("cytryna", "plasterki", optional=True), unknown("brokuł ugotowany na parze",optional=True)
        ],[("Nagrzej piekarnik do 180°C lub 160°C z termoobiegiem. Posmaruj łososia oliwą i dopraw.",[1,2,3]),
           ("Piecz 10–15 min, aż mięso będzie nieprzezroczyste i da się rozdzielać widelcem.",[1]),
           ("Opcjonalnie podaj z ziołami, cytryną i brokułem.",[4,5,6])], notes=["Nagłówek podaje 15 min obróbki; krok mówi o 10–15 min zależnie od grubości. Zachowano oba zapisy w ich kontekście."])
    ]
    # Source explicitly supplies a range. Do not silently reduce it to 1 kg.
    tomatoes = records[11]["ingredients"][0]
    tomatoes["amount"].update(kind="range", value=None, min=1, max=1.25)
    tomatoes["sourceText"] = "Pomidory: 1–1,25 kg."
    for number, record in enumerate(records, 6):
        ingredients = record["ingredients"]
        for i, ingredient in enumerate(ingredients, 1):
            ingredient["id"] = f"i{i}"
        steps = [{"id": f"s{i}", "text": step, "ingredientIds": [f"i{x}" for x in ids],
                  "sourceText": " ".join(step.split()[:3])} for i, (step, ids) in enumerate(record["steps"], 1)]
        total, prep, cook, rest = record["times"]
        document = {"schemaVersion":1, "inputKind":"recipe", "rejectionReason":None, "recipe": {
            "title":record["title"], "servings":record["servings"], "times": {
                "total":duration(total), "preparation":duration(prep), "cooking":duration(cook), "resting":duration(rest)},
            "ingredients":ingredients, "steps":steps, "conflicts":[]}}
        source_note = "Notatka katalogowa na podstawie wskazanej strony; polska parafraza, nie cytat oryginału.\n" + \
            "\n".join(x["sourceText"] for x in ingredients + steps)
        notes = record["notes"]
        save(f"R{number:03}",record["slug"],record["title"],document,record["source"],source_note,record["tags"],notes,record["yield_note"])
    assert len(entries) == 20
    write(OUT / "index.json", {"formatVersion":1,"createdOn":DATE,"entries":entries})
    print("Zapisano 20 przepisów: 5 sprawdzonych screenów i 15 opracowań źródeł internetowych. Bez wywołań modeli.")


if __name__ == "__main__":
    build()
