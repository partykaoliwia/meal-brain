# MealBrAIn

Budujemy w .NET asystenta, który pomoże zebrać przepisy i zaplanować posiłki na tydzień.

## Wersja integracyjna

Zacznij od gałęzi `codex/integration-skeleton` i .NET SDK 10. W katalogu repozytorium uruchom

```powershell
dotnet run --project src/MealBrain.Web
```

Otwórz [katalog demonstracyjny](http://localhost:5187/?collection=demo). Wybierz **Cały katalog**, żeby zobaczyć 20 przykładów oraz własne zapisy. Wyszukiwanie używa reguł C# i działa bez modelu.

Konsola obsługuje import tekstu i zdjęć, rozmowę na szkicu i wywoływanie narzędzi. Dopiero po potwierdzeniu konkretnej wersji w konsoli przepis trafia do lokalnego katalogu. Zespół może rozwijać planowanie na danych demonstracyjnych niezależnie od jakości odczytu zdjęć.

**Kolejny etap** to wybór przepisu na dany dzień i zapis planu. Kalendarz ICS przez MCP, wyszukiwanie RAG, import z linków i lista zakupów są w planach.

## Dokumentacja

- [Jak pobrać wspólną wersję, pokazać zapis i rozwijać moduły](docs/integracja.md)
- [Interfejs w przeglądarce](docs/web-start.txt)
- [Katalog w konsoli](docs/catalog-start.txt)
- [Rozmowa z użyciem narzędzi](docs/stage-03/demo-pl.md)

- [S1 — porównanie schematów i modeli PCSS](docs/stage-02/reports/2026-11-19-s1-progress-v3/wyniki.txt)
- [S1 — pełny raport z oceną odczytów (pobierz HTML i otwórz lokalnie)](docs/reports/s1-pelne-porownanie/pelne-porownanie-modeli.html)
- [S1 — szybki start: nowe modele, transkrypcja i PCSS](evals/s1-import-v2/START.txt)
- [S1 — krótkie wyniki nowych prób](docs/stage-02/reports/2026-11-05-s1-import-v2/wyniki.txt)
- [Wizja projektu](project-vision.md)
- [S1 — screeny, modele, uruchomienie i ocena importu obrazów](docs/stage-02/s1-images-how-to.md)
- [S1 — pierwsze wyniki Instagrama: Gemma 0/6, Qwen 1/6, brak poprawnego pełnego importu](docs/stage-02/reports/2026-11-05-s1-instagram-v1/report.md)
- [S1 — szablon raportu porównania modeli](docs/stage-02/s1-images-report-template.md)
- [S1 — miejsce na sześć screenów Patrycji](evals/s1-images-v1/images/README.md)
- [Propozycja wspólnego formatu szkicu przepisu — S1 i S3](docs/contracts/recipe-draft-v1.md)
- [S3 — podsumowanie pracy Oliwii na etap 2](docs/stage-02/s3-stage-02-summary.md)
- [Etap 2 — przekazanie dla Marii i Patrycji, przykłady i uruchomienie](docs/stage-02/team-handoff.md)
- [S3 — końcowy wynik tej serii: 5/6, czasy poprawione, otwarty problem cytatu](docs/stage-02/reports/2026-11-04-s3-extraction-check-v2/report.md)
- [S3 — protokół zakończonej regresji sześciu odczytów](docs/stage-02/s3-extraction-check-v2.md)
- [S3 — wynik szerszej próby ekstrakcji: 2/6](docs/stage-02/reports/2026-11-04-s3-extraction-check-v1/report.md)
- [S3 — wynik poprawionej instrukcji: konflikt i czas tostowania](docs/stage-02/reports/2026-11-04-s3-extraction-v2/report.md)
- [S3 — raport pierwszych trzech odczytów do JSON](docs/stage-02/reports/2026-11-04-s3-extraction-v1/report.md)
- [Etap 2 — instrukcja uruchomienia testów w C# i Ollamie](docs/stage-02/how-to-test.md)
- [Etap 2 — sześć przypadków testowych importu przepisu](docs/stage-02/test-cases.md)
- [Etap 2 — szablon wyników testów](docs/stage-02/results-template.md)
- [Etap 2 — porównanie modeli dla S3](docs/stage-02/model-comparison.md)
- [Etap 2 — następne kroki S3](docs/stage-02/s3-next-steps.md)
- [Etap 2 — automatyczna próba finalistów: 12 nowych scenariuszy i kryteria wyboru](docs/stage-02/finalists-v1.md)
- [Etap 2 — wyniki próby finalistów](docs/stage-02/reports/2026-11-04-finalists-v1/report.md)

## Struktura

```text
meal-brain/
├── README.md
├── project-vision.md
├── src/
│   └── MealBrain.ModelLab/  # konsola C#, instrukcja i logowanie rozmów
├── evals/
│   └── finalists-v1/        # nowe wejścia i ustalone wiadomości
├── tests/
│   └── MealBrain.ModelLab.Checks/  # sprawdzenie mechaniki testów bez modelu
└── docs/
    ├── contracts/          # propozycja formatu RecipeDraft i przykład JSON
    └── stage-02/
        ├── how-to-test.md
        ├── finalists-v1.md
        ├── model-comparison.md
        ├── s3-next-steps.md
        ├── test-cases.md
        ├── results-template.md
        ├── prompt-experiment-v2.md
        ├── prompts/
        └── reports/
```
## Autorzy

- Patrycja Borkowska
- Maria Deperas
- Oliwia Partyka

Grupa: 2
  
## Licencja

Kod źródłowy tego projektu jest udostępniany na licencji MIT.
