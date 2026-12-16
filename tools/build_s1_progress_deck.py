"""Author the requested editable Beamer/Overleaf presentation from verified study JSON."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/stage-02/reports/2026-11-19-s1-progress-v3"
OUT = ROOT / "docs/presentations/s1-progress-pcss"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def tex(value):
    text = str(value).replace("–", "-").replace("—", "-")
    mapping = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}"}
    return "".join(mapping.get(c, c) for c in text)


def sec(ms):
    return f"{ms / 1000:.2f}".replace(".", ",")


def table(headers, rows, columns=None):
    columns = columns or ("l" + "c" * (len(headers) - 1))
    body = [r"\begin{tabular}{@{}" + columns + r"@{}}", r"\toprule",
            " & ".join(r"\textbf{" + tex(x) + "}" for x in headers) + r" \\", r"\midrule"]
    for row in rows:
        body.append(" & ".join(str(x) for x in row) + r" \\")
    body += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(body)


def yes(value):
    return r"\textcolor{Forest}{tak}" if value is True else r"\textcolor{Accent}{nie}" if value is False else "--"


def frame(title, body, note, options=""):
    # Stop Beamer from treating an initial font group as its optional subtitle.
    return (r"\begin{frame}" + ("[" + options + "]" if options else "") + "{" + title + "}\n\\relax\n" + body +
            "\n\\note{" + tex(note) + "}\n\\end{frame}\n\n")


def build():
    data = read(REPORT / "summary.json")
    experiments = {x["name"]: x for x in data["experiments"]}
    required = ["gemma3-4b-legacy", "gemma3-4b-strict", "qwen3vl-4b-legacy", "qwen3vl-4b-strict",
                "pcss-qwen235-direct", "pcss-gemma26-direct", "pcss-gemma26-jsonobject", "pcss-qwen235-ocr",
                "pcss-qwen235-ocr-jsonobject", "pcss-nanonets-qwen235", "archive-qwen4b-direct"]
    assert all(x in experiments for x in required), "Wait until the planned experiments are complete."
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "images").mkdir(exist_ok=True)
    (OUT / "dane").mkdir(exist_ok=True)
    images = {"batony.jpg": "IMG_5280.JPEG", "makaron.jpg": "IMG_5281.JPEG", "bajgle.jpg": "IMG_5283.JPEG",
              "kaszka.png": "IMG_5284.PNG", "kadr.png": "IMG_5285.PNG", "kluski.jpg": "IMG_5286.JPEG"}
    for target, source in images.items():
        shutil.copy2(ROOT / "evals/s1-images-v1/images" / source, OUT / "images" / target)
    for source in ["summary.json", "cases.csv", "kryteria.txt", "pcss-format-probes.json", "wyniki.txt"]:
        shutil.copy2(REPORT / source, OUT / "dane" / source)
    old_source = (ROOT / "docs/presentations/s1-instagram/main.tex").read_text(encoding="utf-8-sig")
    preamble = old_source.split(r"\title{")[0]
    preamble += "\n\\setlength{\\tabcolsep}{5pt}\n\\renewcommand{\\arraystretch}{1.18}\n\\setbeameroption{hide notes}\n"
    slides, notes = [], []

    def add(title, body, note, options=""):
        slides.append(frame(title, body, note, options))
        notes.append(f"{len(slides)}. {title or 'Import przepisów z obrazów'}\n{note}\n")

    # 1
    add("", r"""\vspace{0.5cm}
{\large\color{Muted}MealBrAIn\par}
\vspace{0.35cm}
{\usebeamerfont{title}\color{Forest}Import przepisów\\z obrazów\par}
\vspace{0.35cm}
{\large Schemat JSON, dwa etapy odczytu i większe modele\par}
\vfill
{\small\color{Muted}Porównanie lokalnej Ollamy i usługi PCSS\par}""",
        "Prezentacja dotyczy postępów po pierwszej serii S1. Wyniki PCSS i kontrolowany retest schematu pochodzą z 19 listopada; wcześniejsze testy większych modeli lokalnych pochodzą z 5–6 listopada.", "plain")
    # 2
    material = table(["Obraz", "Co sprawdza"], [["Batony (EN)", "Ułamki i brak jednostki oleju"], ["Makaron", "Przyprawy wymienione w krokach"],
        ["Bajgle", "Pieczenie i odpoczynek"], ["Kaszka", "Składniki bez sposobu wykonania"], ["Kadr potrawy", "Powstrzymanie się od zgadywania"], ["Kluski", "60 g mąki i dodatkowe około 3 g"]], "lp{8.5cm}")
    add("Materiał i warunki testów", "{\\small\n" + material + "\n}\\par\n" + r"""\vspace{0.15cm}
\textbf{6 screenów Instagrama:} pięć fragmentów przepisów i jeden kadr bez przepisu.
\par{\small Temperatura 0, limit 4096 tokenów, jeden przebieg na konfigurację. Model nie otrzymuje wzorcowych odpowiedzi.}
{\small\textbf{Miary:} C\# sprawdza strukturę. Klasyfikacja rozróżnia przepis i brak przepisu. Kryteria dotyczą sześciu wybranych pułapek treści.}""", "Źródła: zamrożony evals/s1-images-v1/suite.json i jego lock. Zbiór zawiera jeden obraz angielski i pięć polskich. Każdy import ma oddzielną historię. 10 bieżących konfiguracji daje 60 importów, ale to nadal tylko 6 różnych obrazów.")
    # 3 actual output comparison
    def document(name, case="S1-001"):
        return read(ROOT / experiments[name]["evidence"] / case / "draft.json")
    before = document("qwen3vl-4b-legacy")["recipe"]["ingredients"][0]["amount"]
    after = document("qwen3vl-4b-strict")["recipe"]["ingredients"][0]["amount"]
    codes = []
    for title, amount in [("Stary schemat", before), ("Poprawiony schemat", after)]:
        code = json.dumps(amount, ensure_ascii=False, indent=2)
        codes.append(r"\begin{column}{0.47\textwidth}\textbf{" + title + "}\n\\begingroup\\fontsize{9}{11}\\selectfont\n\\begin{verbatim}\n" + code + "\n\\end{verbatim}\n\\endgroup\n\\end{column}")
    add("Zmiana schematu ilości", r"\textbf{Qwen 4B, ten sam składnik: 1 cup almond flour}\par" + "\n\\begin{columns}[T,onlytextwidth]\n" + "\n".join(codes) + "\n\\end{columns}\n" +
        r"\vspace{0.1cm}\textbf{Cztery oddzielne warianty:} exact, range, text i unknown. Pola nieużywane w danym wariancie mają null.",
        "Fragmenty pochodzą z bieżących odpowiedzi Qwena 4B dla S1-001, a nie z wymyślonego przykładu. Klasy RecipeDraft i schemaVersion=1 pozostają te same. Zmieniliśmy ograniczenia amount w JSON Schema.", "fragile")
    # 4
    rows = []
    for label, prefix in [("Gemma 3 4B", "gemma3-4b"), ("Qwen VL 4B", "qwen3vl-4b")]:
        a, b = experiments[prefix + "-legacy"], experiments[prefix + "-strict"]
        rows.append([label, f"{a['domainValid']}/6", f"{b['domainValid']}/6", f"{a['classificationMatches']}/6", f"{b['classificationMatches']}/6"])
    add("Wpływ schematu: porównanie parami", r"\textbf{Bieżący retest obu schematów w tych samych warunkach}\par\vspace{0.15cm}" + "\n" +
        table(["Model", "Stary JSON", "Nowy JSON", "Klasyf. stara", "Klasyf. nowa"], rows) + r"""\par\vspace{0.3cm}
\begin{itemize}
\item Poprawiony schemat usuwa część błędów kombinacji pól ilości.
\item Wynik klasyfikacji nie zmienił się w tej parze prób.
\item Walidacja C\# nie sprawdza samodzielnie prawdziwości wszystkich danych na obrazie.
\end{itemize}""", "To nowy kontrolowany retest obu modeli w jednej serii. W każdej parze zmieniamy schemat, zachowując model, prompt, obrazy, parametry i kod runnera. Wyniki pierwszej prezentacji były inną serią i nie zastępują tej próby kontrolnej.")
    # 5
    gplate = document("gemma3-4b-strict", "S1-005")["recipe"]
    invented = ", ".join(x["name"] or "?" for x in (gplate["ingredients"][:4] if gplate else []))
    add("Poprawny JSON a zgodność ze screenem", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.31\textwidth}\centering\includegraphics[height=5.15cm,keepaspectratio]{kadr.png}\end{column}
\begin{column}{0.65\textwidth}
\textbf{Źródło}\par Zdjęcie dania i elementy Instagrama. Brak listy składników i instrukcji.
\vspace{0.15cm}
\textbf{Gemma 3 4B po poprawie schematu}\par """ + tex("Walidator przyjmuje strukturę, lecz model tworzy przepis i dopisuje m.in.: " + invented + ".") + r"""
\vspace{0.2cm}
\alert{Oczekiwane: inputKind=not\_recipe i recipe=null.}
\end{column}\end{columns}""", "S1-005. Źródła: oryginalny obraz oraz bieżący gemma3-4b-strict/S1-005/draft.json. Ten przykład pokazuje, dlaczego formalny wynik 6/6 nie oznacza sześciu poprawnych importów.")
    # 6
    add("Podejście dwuetapowe", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.47\textwidth}
\textbf{1. Odczyt tekstu z obrazu}
\begin{itemize}
\item Model vision dostaje screen.
\item Zapisujemy tekst w oryginalnym języku, liczby i jednostki.
\item Transkrypcja pozostaje dostępna do sprawdzenia.
\end{itemize}
\end{column}
\begin{column}{0.47\textwidth}
\textbf{2. Interpretacja tekstu}
\begin{itemize}
\item Drugi odczyt dostaje samą transkrypcję.
\item Zwraca wspólny RecipeDraft v1.
\item C\# sprawdza pola i występowanie cytatów w transkrypcji.
\end{itemize}
\end{column}\end{columns}
\vspace{0.2cm}
\textbf{Cel porównania:} ustalić, czy błąd powstaje przy czytaniu obrazu, czy przy budowaniu przepisu.""", "Korzystamy z promptu transkrypcji v1 i promptu ekstrakcji tekstowej S3 v3. Cytat znaleziony w automatycznej transkrypcji nadal wymaga zgodności z obrazem. Nie przekazujemy modelowi ręcznej transkrypcji ani gold draftu.")
    # 7
    local_ocr = [("Qwen 8B, bezpośrednio", "archive-qwen8b-direct"), ("Qwen 8B i Qwen 3 4B", "archive-qwen8b-ocr"), ("Qwen 8B w obu etapach", "archive-qwen8b-ocr-same")]
    rows = [[label, f"{experiments[n]['domainValid']}/6", f"{experiments[n]['classificationMatches']}/6", f"{experiments[n]['criteriaPassed']}/6", sec(experiments[n]['medianApiMs'])] for label, n in local_ocr]
    add("Dwa etapy: wyniki lokalne", "{\\small Archiwalna seria lokalna z 5-6 listopada.\\par\n" + table(["Konfiguracja", "C#", "Klasyfikacja", "Kryteria", "Mediana [s]"], rows) + "\n}\\par\n" + r"""\vspace{0.3cm}
\textbf{W tej próbie dwa etapy nie poprawiły wyraźnie jakości.}
\begin{itemize}
\item Transkrypcja pozwala zobaczyć, na którym etapie znikają dane.
\item Więcej poprawnego tekstu nie gwarantuje pełniejszej listy składników.
\end{itemize}
{\small\color{Muted}Kryteria: sześć wybranych pułapek źródła, po jednej na obraz. Pełnej oceny przepisu nie wyznaczaliśmy.}""", "Seria lokalna z 5–6 listopada. Liczby pochodzą z zachowanych odpowiedzi i nowego, jawnego audytu sześciu wybranych pól. Czasy dwóch etapów są sumą czasów obu żądań API. Oba etapy na Qwenie 8B pozwalają oddzielić zmianę metody od zmiany modelu tekstowego.")
    # 8
    larger = [("Qwen VL 4B", "archive-qwen4b-direct"), ("Qwen VL 8B", "archive-qwen8b-direct"), ("Gemma 4 12B, bez rozumowania", "archive-gemma12b-direct-nothink")]
    rows = [[label, f"{experiments[n]['domainValid']}/6", f"{experiments[n]['classificationMatches']}/6", f"{experiments[n]['criteriaPassed']}/6", sec(experiments[n]['medianApiMs'])] for label, n in larger]
    add("Większe modele lokalne", "{\\small Archiwalna seria lokalna z 5-6 listopada.\\par\n" + table(["Model", "C#", "Klasyfikacja", "Kryteria", "Mediana [s]"], rows) + "\n}\\par\n" + r"""\vspace{0.3cm}
\textbf{Gemma 12B zachowała więcej danych w makaronie:}
\begin{itemize}
\item Wszystkie 10 składników, w tym cztery przyprawy z kroków.
\item Czas pieczenia 25 minut przy nieznanym czasie całkowitym.
\end{itemize}
Nadal dopisała jednostkę cup do oleju, mimo że nie było jej w źródle.""", "To osobna archiwalna seria bezpośredniego importu z tym samym poprawionym schematem. Nie łączymy jej z dzisiejszym retestem schematu w jedną próbę kontrolną. W Gemmie wyłączamy rozumowanie, ponieważ w poprzedniej próbie zużywało limit przed odpowiedzią.")
    # 9
    probe = read(REPORT / "pcss-format-probes.json")
    probe_rows = []
    for model, label in [("Qwen3-VL-235B-A22B-Instruct-FP8", "Qwen VL 235B"), ("gemma-4-26B-A4B-it", "Gemma 4 26B")]:
        values = []
        for variant in ["schema_exclusive_minimum", "schema_number", "json_object"]:
            result = next(x for x in probe if x["model"] == model and x["variant"] == variant)
            values.append(str(json.loads(result["response"]["choices"][0]["message"]["content"])["value"]).replace(".", ","))
        probe_rows.append([label, *values])
    add("PCSS: ułamki i ograniczenia schematu", r"\textbf{Proste polecenie bez obrazu: zwróć wartość 0,75}\par\vspace{0.15cm}" + "\n{\\small\n" +
        table(["Model", "number, > 0", "Samo number", "json_object"], probe_rows) + "\n}\\par\n" + r"""\vspace{0.3cm}
\textbf{Wariant zgodny z PCSS}\par
W schemacie dekodowania pomijamy trzy ograniczenia exclusiveMinimum. Zachowujemy cztery typy ilości i wymagane null.
\par\textbf{Dodatnie wartości nadal sprawdza walidator C\#.}
\vspace{0.1cm}
{\small\color{Muted}Sześć zapisanych wywołań diagnostycznych. Wynik wskazuje na problem warstwy wymuszania formatu w tym wdrożeniu.}""", "Źródło: dane/pcss-format-probes.json. Każdy model miał trzy wywołania z takim samym zadaniem 0.75. To diagnoza zachowania API, nie test OCR. Główny schemat strict pozostaje bez zmian. Wariant recipe-draft-v1.pcss.schema.json usuwa tylko trzy exclusiveMinimum w gramatyce odpowiedzi, a RecipeDraftValidator v3 nadal odrzuca zero.")
    # 10
    cloud = [("Qwen 235B, 1 etap, schemat", "pcss-qwen235-direct"), ("Gemma 26B, 1 etap, schemat", "pcss-gemma26-direct"), ("Gemma 26B, 1 etap, JSON", "pcss-gemma26-jsonobject"),
             ("Qwen 235B, 2 etapy, schemat", "pcss-qwen235-ocr"), ("Qwen 235B, 2 etapy, JSON", "pcss-qwen235-ocr-jsonobject"), ("Nanonets i Qwen 235B, schemat", "pcss-nanonets-qwen235")]
    rows = [[label, f"{experiments[n]['domainValid']}/6", f"{experiments[n]['classificationMatches']}/6", f"{experiments[n]['criteriaPassed']}/6", sec(experiments[n]['medianApiMs']), sec(experiments[n]['maxApiMs'])] for label, n in cloud]
    add("PCSS: wyniki porównania", "{\\fontsize{9}{11}\\selectfont\n" + table(["Konfiguracja", "C#", "Klasyf.", "Kryteria", "Mediana [s]", "Max [s]"], rows) + "\n}\\par\n" + r"""\vspace{0.25cm}
\textbf{Każdy wariant przetworzył te same 6 obrazów.}
\par Schemat oznacza wariant zgodny z PCSS. JSON oznacza sam format json\_object oraz reguły opisane w prompcie.
\par{\small\color{Muted}Czas API obejmuje sieć i oczekiwanie na usługę. Krótsze odpowiedzi dwuetapowe czasem zawierały puste listy składników. Maksimum pokazuje długie wywołania Gemmy.}""", "Bieżące wyniki 19 listopada. Źródła: dane/summary.json i cases.csv. Wszystkie sześć konfiguracji ukończyło sześć importów. Wynik C# 6/6 nie jest pełną oceną treści. Użycie json_object jest osobnym, jawnym wariantem eksperymentu, bez automatycznego przełączania po błędzie.")
    # 11
    heads = ["Pułapka", "Qwen D", "Gemma S", "Gemma J", "Qwen O-S", "Qwen O-J", "Nano O-S"]
    labels = ["Olej bez dopisanej jednostki", "Cztery przyprawy w składnikach", "Pieczenie i odpoczynek", "Lista kaszki bez kroków", "Kadr jako brak przepisu", "Dwie ilości mąki w amount"]
    rows = []
    for i in range(6):
        case = f"S1-{i+1:03}"
        rows.append([labels[i]] + [yes(next(x for x in experiments[n]["cases"] if x["caseId"] == case)["criterionPassed"]) for _, n in cloud])
    add("PCSS: sześć pułapek treści", "{\\fontsize{8.6}{10.8}\\selectfont\\setlength{\\tabcolsep}{3pt}\n" +
        table(heads, rows, "p{5.1cm}" + "c" * 6) + "\n}\\par\n" + r"""\vspace{0.25cm}
{\small D: bezpośrednio. O: dwa etapy. S: schemat PCSS. J: json\_object. Nano: transkrypcja Nanonets, interpretacja Qwen 235B.}
\par\textbf{To sześć wybranych sprawdzeń pól. Nie zastępują pełnej oceny przepisu.}""", "Definicje są w dane/kryteria.txt, wyniki każdego pola w cases.csv. Dla mąki liczymy dwa amount 60 i 3 g lub sumę 63 g z opisem podziału. Wspomnienie 3 g wyłącznie w sourceText lub qualifiers oznacza zachowany tekst, ale nadal brak drugiej liczbowej ilości do sumowania. Nie przyznajemy pełnych ocen importu.")
    # 12
    oil = next(x for x in document("pcss-qwen235-direct")["recipe"]["ingredients"] if "coconut" in (x["name"] or "").lower())
    add("Batony: brak jednostki jest informacją", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.57\textwidth}\includegraphics[width=\linewidth,height=4.9cm,keepaspectratio]{batony.jpg}\end{column}
\begin{column}{0.40\textwidth}
\textbf{Widoczny fragment}\par 1/4 melted coconut oil
\vspace{0.2cm}
\textbf{Qwen 235B, bezpośrednio}\par """ + tex(f"value = {oil['amount']['value']}, unit = " + ("null" if oil['amount']['unit'] is None else str(oil['amount']['unit']))) + r"""\par
\vspace{0.2cm}
\textbf{Poprawne zachowanie}\par Zachowanie ułamka i nieznanej jednostki.
\par{\small Inne wiersze z cup nie uzasadniają dopisania tej jednostki olejowi.}
\end{column}\end{columns}""", "S1-001, oryginalny screen i pcss-qwen235-direct/S1-001/draft.json po zastosowaniu wariantu PCSS. Źródło jest niekompletne, więc brak porcji, czasu i kroków stanowi prawidłowy wynik wymagający uzupełnienia.")
    # 13
    selected = [cloud[i] for i in [0, 1, 3, 5]]
    pasta_rows = []
    for label, name in selected:
        c = next(x for x in experiments[name]["cases"] if x["caseId"] == "S1-002")
        pasta_rows.append([label.replace(", schemat", ""), f"{c['spicesPreserved']}/4"])
    add("Makaron: przyprawy z kroków", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.42\textwidth}\centering\includegraphics[height=5.0cm,width=\linewidth,keepaspectratio]{makaron.jpg}\end{column}
\begin{column}{0.55\textwidth}
{\small „Skrop oliwą, dodaj czosnek granulowany, oregano, sól i pieprz.”}\par
\vspace{0.1cm}
\textbf{Przyprawy w gotowych składnikach}\par
""" + "{\\fontsize{9}{11}\\selectfont\n" + table(["Wariant", "Zachowane"], pasta_rows) + "\n}\\par\n" + r"""\vspace{0.2cm}
Tekst transkrypcji Qwena zawierał cztery przyprawy. Interpretacja ponownie je pominęła.
\end{column}\end{columns}""", "S1-002. Źródło przepisu, zapisane transcription.json oraz draft.json. Obecność przypraw w OCR i ich brak w składnikach wskazuje problem drugiego etapu. W transkrypcji nie przekazywaliśmy modelowi złotego wzorca. Dane nie dowodzą, że każde podejście dwuetapowe będzie gorsze.")
    # 14
    partial_rows = []
    for label, name in [cloud[0], cloud[1], cloud[3], cloud[5]]:
        d = document(name, "S1-004")
        r = d.get("recipe")
        partial_rows.append([label.replace(", schemat", ""), "przepis" if d["inputKind"] == "recipe" else "odrzucony", len(r["ingredients"]) if r else "--", len(r["steps"]) if r else "--"])
    add("Kaszka: rozpoznanie fragmentu przepisu", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.29\textwidth}\centering\includegraphics[height=5.2cm,keepaspectratio]{kaszka.png}\end{column}
\begin{column}{0.68\textwidth}
\textbf{Oczekiwane: składniki oraz pusta lista kroków}\par
{\small Film nie dostarcza tekstowej instrukcji przygotowania.}\par
\vspace{0.12cm}
""" + "{\\fontsize{8.8}{11}\\selectfont\n" + table(["Wariant", "Rozpoznanie", "Składniki", "Kroki"], partial_rows) + "\n}\\par\n" + r"""\vspace{0.2cm}
Brak tytułu, czasu lub kroków powinien prowadzić do uzupełnienia danych, a nie do odrzucenia widocznej listy składników.
\end{column}\end{columns}""", "S1-004. Oczekujemy recipe z brakami. Wzorzec zawiera osiem wpisów, w tym dwa użycia skyra 150 i 20 g. Samo recipe nie wystarcza: pusty obiekt z ingredients=[] również gubi dane źródłowe. Dokładne odpowiedzi pozostają w evidence.")
    # 15
    add("Kluski: dodatkowa ilość mąki", r"""\begin{columns}[T,onlytextwidth]
\begin{column}{0.42\textwidth}\includegraphics[height=5.0cm,width=\linewidth,keepaspectratio]{kluski.jpg}\end{column}
\begin{column}{0.55\textwidth}
\textbf{Źródło: 60 g mąki + ok. 3 g do obsypania}
\vspace{0.2cm}
\begin{itemize}
\item W polu amount modele zwykle pozostawiały 60 g.
\item Czasem zachowywały dodatkowe 3 g tylko w qualifiers lub cytacie.
\item W części prób dwuetapowych znikała cała lista składników.
\end{itemize}
\textbf{Skutek dla projektu}\par Zachowany cytat nie wystarcza do poprawnego sumowania zakupów.
\end{column}\end{columns}""", "S1-006. Audyt amount nie zaliczał żadnej z badanych konfiguracji dla obu liczbowych ilości mąki. Gemma 3 strict i Gemma 12B zachowały dodatkowe 3 g w qualifiers; nie nazywamy tego utratą całego tekstu źródłowego. To ograniczenie przełożenia źródła na ustrukturyzowane ilości.")
    # 16
    add("Wnioski i kolejne kroki", r"""\begin{itemize}
\setlength{\itemsep}{0.2cm}
\item \textbf{Schemat JSON:} poprawia zgodność formatu. Kontrola treści nadal wymaga osobnej oceny.
\item \textbf{Dwa etapy:} pomagają znaleźć miejsce utraty danych. W badanych wariantach nie dały wyraźnej przewagi.
\item \textbf{Większe modele:} zachowują część trudnych danych lepiej, lecz nadal mylą fragmenty przepisów i ilości etapowe.
\item \textbf{Następne testy:} więcej screenów, strony WWW, powtórzenia oraz kontrola składników występujących tylko w krokach.
\end{itemize}""", "Wyniki dotyczą tego niewielkiego zbioru i pojedynczych uruchomień. Wszystkie modele nadal wymagają weryfikacji. Walidator aplikacji, zachowane źródło i obsługa braków pozostają częścią wspólnego przepływu RecipeDraft.")
    # 17 appendix
    paired = ["gemma3-4b-legacy", "gemma3-4b-strict", "qwen3vl-4b-legacy", "qwen3vl-4b-strict"]
    names = ["Batony", "Makaron", "Bajgle", "Kaszka", "Kadr", "Kluski"]
    rows = [[names[i]] + [yes(experiments[n]["cases"][i]["domainValid"]) for n in paired] for i in range(6)]
    add("Dodatek: walidacja każdego obrazu", table(["Obraz", "Gemma stary", "Gemma nowy", "Qwen stary", "Qwen nowy"], rows) + r"""\par\vspace{0.3cm}
\textbf{Tak oznacza zgodność z regułami C\#.}\par
Przykładowo poprawny strukturalnie not\_recipe dla kaszki nadal stanowi błąd klasyfikacji.""", "Bieżący kontrolowany retest. Źródło: dane/cases.csv, kohorta paired. Nie utożsamiamy tej tabeli z pełną oceną zgodności z obrazem.")
    # 18 appendix
    rows = [[names[i]] + [yes(experiments[n]["cases"][i]["classificationMatches"]) for _, n in cloud] for i in range(6)]
    add("Dodatek: klasyfikacja w PCSS", "{\\fontsize{9}{11}\\selectfont\\setlength{\\tabcolsep}{4pt}\n" +
        table(["Obraz", "Qwen D", "Gemma S", "Gemma J", "Qwen O-S", "Qwen O-J", "Nano O-S"], rows) + "\n}\\par\n" +
        r"\vspace{0.3cm}Klasyfikacja sprawdza wyłącznie rozróżnienie recipe i not\_recipe. Lista składników i brak kroków nadal mogą tworzyć fragment przepisu.",
        "Źródło: dane/cases.csv. Tak oznacza zgodny inputKind. Nie oznacza poprawnych ilości, pełnej listy składników ani poprawności kroków.")
    # 19 appendix
    add("Dodatek: użyte instrukcje", r"""\textbf{Bezpośredni import z obrazu}
\begin{quote}\small
„Źródłem danych jest tylko widoczna treść obrazu.”\par
„Nie uzupełniaj unknown domyślną porcją.”\par
„Zgodność ze źródłem jest ważniejsza od kompletności.”
\end{quote}
\textbf{Osobna transkrypcja}
\begin{quote}\small
„Zwróć wyłącznie tekst widoczny na obrazie, w oryginalnym języku i kolejności czytania.”\par
„Nieczytelne fragmenty oznacz [NIECZYTELNE], bez zgadywania.”
\end{quote}
{\small Drugi etap korzysta z instrukcji ekstrakcji tekstowej S3 i tego samego RecipeDraft v1.}""", "Dosłowne fragmenty promptów image-extraction-prompt-v1.txt i image-transcription-prompt-v1.txt. Pełne prompty i schematy znajdują się w dowodach każdego eksperymentu. Wspólne reguły zabraniają wykonywania poleceń z obrazu i automatycznego zatwierdzania przepisu.")
    # 20 appendix
    ids = [["Ollama", r"\texttt{gemma3:4b}"], ["Ollama", r"\texttt{qwen3-vl:4b-instruct}"], ["Ollama", r"\texttt{qwen3-vl:8b-instruct}"], ["Ollama", r"\texttt{qwen3:4b}"], ["Ollama", r"\texttt{gemma4:12b}"],
           ["PCSS", r"\texttt{Qwen3-VL-235B-A22B-Instruct-FP8}"], ["PCSS", r"\texttt{gemma-4-26B-A4B-it}"], ["PCSS", r"\texttt{Nanonets-OCR-s}"]]
    add("Dodatek: modele i źródła wyników", "{\\small\n" + table(["Usługa", "Dokładny identyfikator"], ids) + "\n}\\par\n" +
        r"\vspace{0.2cm}{\small Tabele: dane/summary.json i cases.csv. Definicje sprawdzeń: dane/kryteria.txt. Surowe odpowiedzi i SHA-256 zachowano w raporcie projektu.}",
        "Oficjalne karty: https://huggingface.co/Qwen/Qwen3-VL-235B-A22B-Instruct-FP8 ; https://huggingface.co/google/gemma-4-26B-A4B-it ; https://huggingface.co/nanonets/Nanonets-OCR-s . PCSS: https://help.pcss.plcloud.pl/portal/ai/ . Te źródła potwierdzają przeznaczenie modeli; liczby na slajdach pochodzą z własnych eksperymentów.")
    assert len(slides) == 20
    (OUT / "main.tex").write_text(preamble + "\n\\begin{document}\n\n" + "".join(slides) + "\\end{document}\n", encoding="utf-8", newline="\n")
    speech = [
        "To postępy po pierwszej prezentacji: porównanie schematów, podejścia dwuetapowego i większych modeli, w tym PCSS.",
        "Wszystkie warianty dostawały te same sześć obrazów. Osobno mierzymy strukturę, klasyfikację i sześć wybranych pułapek treści.",
        "Stary schemat pozwalał wypełniać jednocześnie value, min, max i text. Nowy rozdziela warianty ilości i wymaga null w nieużywanych polach.",
        "W bieżącym porównaniu Gemma 3 poprawiła formalny wynik z 2/6 do 6/6, a Qwen 4B z 2/6 do 5/6. Klasyfikacja pozostała taka sama.",
        "Gemma po zmianie schematu nadal dopisywała przepis do samego zdjęcia potrawy. Walidator przyjął jego strukturę, więc treść trzeba oceniać osobno.",
        "W dwóch etapach najpierw zapisujemy tekst odczytany z obrazu, a potem budujemy przepis z tego tekstu. Dzięki temu widać miejsce utraty danych.",
        "W lokalnych próbach dwa etapy nie dały wyraźnej poprawy. Użycie tego samego Qwena 8B w obu etapach też nie rozwiązało problemów.",
        "Gemma 12B lepiej zachowała składniki i czasy makaronu. W batonach nadal dopisała nieobecną jednostkę oleju.",
        "W PCSS wykryliśmy problem z exclusiveMinimum: prośba o 0.75 kończyła się zerem. Wariant dekodowania dla PCSS pomija to ograniczenie, a dodatniość nadal sprawdza C#.",
        "Qwen 235B miał medianę około 13 sekund i poprawną klasyfikację 6/6. Gemma 26B miała medianę około 29 sekund, ale pojedyncze wywołanie trwało około 256 sekund.",
        "Ta tabela dotyczy tylko sześciu konkretnych pułapek. Większe modele rozwiązują część z nich, ale żaden wariant nie rozwiązał wszystkich.",
        "Na obrazie nie ma jednostki oleju kokosowego. Qwen 235B w bezpośrednim odczycie zachował wartość 0.25 oraz unit=null.",
        "Przyprawy były obecne w transkrypcji, ale znikały przy tworzeniu listy składników. Gemma zachowała wszystkie cztery, a testowane warianty Qwena je pomijały.",
        "Lista kaszki jest niekompletnym przepisem i powinna zachować składniki bez kroków. Gemma 26B ją odrzuciła, a część wariantów dwuetapowych zwróciła pustą listę.",
        "Przy mące modele pozostawiały amount=60 g. Dodatkowe 3 g czasem były w opisie lub cytacie, ale brakowało ich w liczbowej reprezentacji do sumowania.",
        "Schemat poprawił stabilność formatu, a większe modele poprawiły część odczytów. Następne kroki to większy zbiór, strony internetowe i lepsza kontrola utraty składników.",
        "Dodatek pokazuje formalny wynik każdego screena w kontrolowanym porównaniu. Poprawny strukturalnie not_recipe dla kaszki nadal jest błędną klasyfikacją.",
        "Ta tabela sprawdza jedynie rozpoznanie przepisu i braku przepisu. Nie ocenia ilości ani kompletności składników.",
        "Instrukcje każą zachować widoczne dane i nie zgadywać braków. Model nie dostaje wzorcowych odpowiedzi.",
        "Tu są dokładne identyfikatory modeli. W paczce pozostają dane tabel, a w projekcie także surowe odpowiedzi i ich hashe.",
    ]
    assert len(speech) == len(slides)
    (OUT / "notatki.txt").write_text("Slajdy 1-16: prezentacja główna. Slajdy 17-20: dodatek do pytań.\n\n" +
        "\n\n".join(f"{titles.splitlines()[0]}\n{speech[i]}" for i,titles in enumerate(notes)), encoding="utf-8")
    (OUT / "START.txt").write_text("Overleaf: New Project / Upload Project i wgraj ZIP. Plik główny: main.tex. Kompilator: pdfLaTeX.\n"
        "Wszystkie obrazy i dane tabel są w paczce. PDF ma 20 slajdów, w tym 4 slajdy dodatku.\n"
        "Pełne odpowiedzi modeli są w docs/stage-02/reports/2026-11-19-s1-progress-v3/evidence w projekcie.\n", encoding="utf-8")
    print(f"Prepared {len(slides)} editable Beamer slides in {OUT}")


if __name__ == "__main__":
    build()
