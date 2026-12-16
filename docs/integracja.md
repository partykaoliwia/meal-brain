# Wspólna wersja MealBrAIn

## Start zespołu

W istniejącym klonie z zapisanymi zmianami utwórz własną gałąź od wspólnej wersji. Zamiast `kalendarz` wpisz nazwę swojej części.

```powershell
git fetch origin
git switch -c codex/kalendarz origin/codex/integration-skeleton
dotnet build MealBrain.slnx
dotnet run --project src/MealBrain.Web
```

Potrzebujesz .NET SDK 10. Pierwsza kompilacja pobierze pakiety NuGet. Otwórz [Demo](http://localhost:5187/?collection=demo). Wybór **Cały katalog** pokazuje 20 przykładów i własne zapisy. Pull request kieruj na **codex/integration-skeleton**. Nie wysyłaj zmian na `main`.

## Pokaz bez modelu

Zostaw serwer włączony. W drugim terminalu, w katalogu repozytorium, uruchom

```powershell
dotnet run --project src/MealBrain.ModelLab -- --tools
```

1. Wpisz `/case ryz`, potem `/save`. Po sprawdzeniu przepisu wpisz `t`, aby zapisać go lokalnie. Enter odmawia zapisu.
2. W przeglądarce wybierz **Zatwierdzone**. Zobaczysz „Ryż z groszkiem”. Jeśli filtr był już wybrany, odśwież katalog.
3. Zakończ rozmowę przez `/exit`. Te polecenia wykonuje aplikacja. Dopiero zwykła wiadomość uruchamia model z [przykładu tool calling](stage-03/demo-pl.md).

## Własny import i zgoda

W `--tools` i `--draft` działa `/load ścieżka-do-pliku`. Przykład na wyniku zapisanym wcześniej przez S1, bez ponownego odczytu zdjęcia

```text
/load docs/stage-02/reports/2026-11-19-s1-progress-v3/evidence/pcss-qwen235-ocr/S1-002/draft.json
```

- Dla S1 transkrypcja jest obok szkicu w `transcription.json`. Przy odczycie bezpośrednim aplikacja zna tylko identyfikator obrazu. W obu wariantach porównaj dane z oryginalnym zdjęciem. W S3 plikowi `*.draft.json` odpowiada `*.source.txt`.
- `/show` pokazuje braki. Popraw dane w rozmowie. Po sprawdzeniu konkretnej uwagi wpisz np. `/review 1`. Numeracja zmienia się po każdej decyzji. Uwaga nie zastąpi brakującej ilości.
- Aplikacja przy `/save` lub wywołaniu `save_recipe` wymaga zgody na wyświetloną wersję. Samo zatwierdzenie w rozmowie `--draft` zostaje w pamięci, dopóki nie użyjesz `/save`.
- Pliki `data/recipes/local/U*.json` zawierają przepis, źródło i numer wersji. Git je pomija. Ponowienie tego samego zapisu zachowuje jeden plik, kolejna wersja dostaje nowy identyfikator. Zespół dzieli zestaw startowy, każdy ma własne zapisy.

## Podział pracy

| Moduł | Z czego korzysta kolejna osoba |
| --- | --- |
| MealBrain.Core | `RecipeDraft`, walidator i `DraftSession`. Zmiany wspólnego formatu omawiamy przed wdrożeniem. |
| MealBrain.ModelLab | Import S1 i S3, rozmowa i narzędzia. Modele można wymieniać niezależnie od interfejsu. |
| MealBrain.Catalog | `RecipeCatalog.Load`, `Search`, `Find` i `IApprovedRecipeStore`. Przykłady mają `IsDemo`, zapisy użytkownika mają `IsApproved`. |
| MealBrain.Web i MealBrain.Catalog.Cli | Dwa widoki jednego katalogu. Filtry działają w C#. |

**Następny etap**. Kalendarz może czytać przykładowy plik ICS i zwracać zajęte przedziały. Planer może równolegle korzystać z `/api/recipes?collection=demo` oraz przykładowych limitów czasu. Pierwszy cel to zapis wyboru dania na konkretny dzień. Później udostępnimy kalendarz przez MCP, a agent wykorzysta wyszukane przepisy jako źródła odpowiedzi RAG.

## Testy po zmianach

```powershell
dotnet build MealBrain.slnx
dotnet run --project tests/MealBrain.Catalog.Checks
dotnet run --project tests/MealBrain.ModelLab.Checks
node tools/check_integration.mjs
node tools/check_recipe_web.mjs
```

Dwa ostatnie polecenia wymagają Node.js. Pierwsze uruchamia własny serwer i tymczasowy katalog, drugie sprawdza już działający serwer na porcie 5187. Testy nie wywołują modeli.
