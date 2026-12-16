Katalog startowy MealBrAIn — 20 przepisów do Twojego przeglądu

Każdy podkatalog zawiera:
  recipe.json   — dokładnie obecny RecipeExtractionDocument / RecipeDraft v1
  metadata.json — id, czytelna nazwa, kategorie, autor, źródło i uwagi
  source.txt    — tekst będący podstawą pól sourceText
index.json określa, które podkatalogi wczytuje konsola.

Pięć screenów opracowano na podstawie oryginalnych obrazów i sprawdzonych
wzorców, nie odpowiedzi testowanych modeli. Pominięto S1-005, bo to zdjęcie
potrawy bez przepisu. Nie dopisano brakujących instrukcji, porcji ani czasów.
Tytuł displayTitle może być etykietą katalogu, gdy tytułu nie ma w źródle;
właściwe pole recipe.title wtedy pozostaje null.

Pozycje internetowe to krótkie polskie opracowania receptur z podanych stron,
z zachowaniem ilości, wariantu i jawnych braków. Autorzy oryginałów są
w metadata.json. sourceText odnosi się do lokalnej notatki redakcyjnej
source.txt (sourceTextBasis=curated-polish-note), a nie do rzekomych dosłownych
cytatów ze strony. Nie pobierano zdjęć ani nie kopiowano całych artykułów.
Dodane opisy nie stanowią wyniku testu ekstraktora.

Wszystkie rekordy mają pending-user-review. To materiały startowe, nie
zatwierdzone przez Ciebie przepisy. Część oryginałów jest niekompletna.
Nie zamieniano cup na szklankę ani ml na g bez podstawy w źródle. Część
jednostek (np. cup, oz, puszka) wywołuje uwagę starego walidatora; nie
oznacza to sama w sobie błędnego odczytu receptury. Nie dodawano kalorii.

JAK PRZEJRZEĆ
Uruchom konsolę według docs/catalog-start.txt, potem lista i pokaż R001.
Widok zawiera składniki, kroki, autora, braki oraz ścieżkę pliku do edycji.
Poprawiając dane według własnej wiedzy, zachowaj oryginalny sourceText
i opisz powód w metadata.review.notes. Nie zmieniaj oryginalnego źródła,
żeby sugerować, że dopisane przez Ciebie dane były już w poście.

JAK DODAĆ WŁASNY PRZEPIS
1. Utwórz katalog np. R021-moj-przepis, kopiując strukturę jednej pozycji.
2. Ustaw nowy metadata.id, displayTitle, tags i dane faktycznego źródła.
   Do własnego tekstu ustaw source.kind=text, source.url=null,
   source.imagePath=null i source.sourceTextBasis=user-note.
3. Wpisz własny RecipeDraft: id składników i1, i2... oraz kroków s1, s2...
   sourceText ma wskazywać fragmenty Twojego source.txt. Nie dopisuj
   approved ani innych dodatkowych pól do recipe.json.
4. Dodaj {"id":"R021","directory":"R021-moj-przepis"} do entries w index.json.
5. Uruchom: dotnet run --project .\src\MealBrain.Catalog.Cli -- sprawdz
   Zrestartuj konsolę po edycji plików, aby wczytać nowe dane.

tools/build_recipe_seed.py to jednorazowy generator zestawu startowego.
Nie nadpisuje istniejącego katalogu. Twoje późniejsze poprawki rób w JSON-ach.

ZAWARTOŚĆ
R001 — Batony proteinowe (screen, brak instrukcji i jednostki oleju)
R002 — Makaron z łososiem i fetą (screen)
R003 — Bajgle z serka wiejskiego (screen, uzysk 4 sztuki)
R004 — Kaszka manna ze skyrem (screen, brak instrukcji)
R005 — Kluski leniwe (screen)
R006 — Kurczak w kremowym sosie czosnkowym
R007 — Quesadille z czarną fasolą
R008 — Smażony ryż z kurczakiem
R009 — Makaron z pomidorami i szpinakiem
R010 — Hummus klasyczny
R011 — Zupa z soczewicy, warzyw i mleka kokosowego
R012 — Puszyste placuszki
R013 — Owsianka nocna z chia
R014 — Białe chili z kurczakiem z wolnowaru
R015 — Sałatka grecka
R016 — Szakszuka
R017 — Zupa pomidorowa ze świeżych pomidorów
R018 — Curry z ciecierzycy i szpinaku
R019 — Omlet podstawowy
R020 — Łosoś pieczony

Wersja integracyjna
R006, R008 i R011 sprawdzono 16 grudnia 2026 z kartami przepisów pod
adresami z metadata.json. To przegląd AI na potrzeby demonstracji.
Pole review.demoSha256 wiąże go z konkretnym recipe.json (UTF-8, LF).
Po zmianie danych przepis znika z Demo do ponownego sprawdzenia.
Nie kopiuj wartości tego pola przy tworzeniu nowego przepisu.

Zatwierdzone wersje użytkownika trafiają osobno do local/ jako pliki JSON.
Nie dodawaj tego folderu do indeksu ani do Gita.
