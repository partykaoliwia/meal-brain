using System.Text.Json;
using MealBrain.Core;

namespace MealBrain.Catalog;

public static class CatalogConsole
{
    public static int Run(string[] args, TextReader input, TextWriter output)
    {
        try
        {
            var arguments = args.ToList();
            string? directory = null;
            var dataIndex = arguments.IndexOf("--data");
            if (dataIndex >= 0)
            {
                if (dataIndex + 1 == arguments.Count) throw new ArgumentException("Po --data podaj katalog.");
                directory = arguments[dataIndex + 1];
                arguments.RemoveRange(dataIndex, 2);
            }
            var catalog = RecipeCatalog.Load(RecipeCatalog.FindDirectory(directory));
            if (arguments.Count > 0) return Execute(string.Join(' ', arguments), catalog, output);
            output.WriteLine($"MealBrAIn — liczba przepisów w katalogu: {catalog.Recipes.Count}");
            output.WriteLine("Działa lokalnie, bez modeli i bez połączenia z internetem.");
            output.WriteLine("Wyszukiwanie po nazwach, składnikach i jawnym czasie całkowitym; nie jest to jeszcze RAG.");
            Help(output);
            while (true)
            {
                output.Write("\nPrzepisy> ");
                var line = input.ReadLine();
                if (line is null || SearchText.Normalize(line.Trim()) is "koniec" or "exit" or "/exit") return 0;
                try { Execute(line, catalog, output); }
                catch (ArgumentException ex) { output.WriteLine("Nie rozpoznano polecenia: " + ex.Message); }
            }
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or UnauthorizedAccessException or JsonException or ArgumentException)
        {
            output.WriteLine("Nie można wykonać polecenia: " + ex.Message);
            return 1;
        }
    }

    private static int Execute(string line, RecipeCatalog catalog, TextWriter output)
    {
        line = line.Trim();
        if (line.Length == 0) return 0;
        var split = line.Split(' ', 2, StringSplitOptions.RemoveEmptyEntries);
        var command = SearchText.Normalize(split[0]);
        var rest = split.Length > 1 ? split[1].Trim() : "";
        switch (command)
        {
            case "pomoc": case "help": Help(output); return 0;
            case "lista": case "list":
                RecipePrinter.List(output, catalog.Recipes); return 0;
            case "demo": RecipePrinter.List(output, catalog.Recipes.Where(r => r.IsDemo)); return 0;
            case "zatwierdzone": RecipePrinter.List(output, catalog.Recipes.Where(r => r.IsApproved)); return 0;
            case "pokaz": case "show": case "json": case "zrodlo":
                var item = catalog.Find(rest) ?? throw new ArgumentException("Podaj identyfikator z listy, np. pokaż R006.");
                if (command == "json") output.WriteLine(JsonSerializer.Serialize(item.Document, RecipeJson.Options));
                else if (command == "zrodlo") output.WriteLine(item.SourceText);
                else RecipePrinter.Show(output, item);
                return 0;
            case "sprawdz": case "check":
                output.WriteLine($"OK: {catalog.Recipes.Count} RecipeDraftów odczytano i sprawdzono bez błędów struktury.");
                output.WriteLine($"Źródła: screeny {catalog.Recipes.Count(x => x.Metadata.Source.Kind == "screenshot")}, internet {catalog.Recipes.Count(x => x.Metadata.Source.Kind == "web")}, własny tekst {catalog.Recipes.Count(x => x.Metadata.Source.Kind == "text")}.");
                output.WriteLine($"Znany czas całkowity: {catalog.Recipes.Count(x => x.Recipe.Times.Total is not null)}; braki danych: {catalog.Recipes.Count(x => x.Validation.MissingFields.Length > 0)}.");
                output.WriteLine($"Demo: {catalog.Recipes.Count(x => x.IsDemo)}. Zatwierdzone lokalnie: {catalog.Recipes.Count(x => x.IsApproved)}.");
                return 0;
            case "szukaj": case "search": return Search(rest, catalog, output);
            case "znajdz": return Search(line, catalog, output);
            default:
                if (catalog.Find(line) is { } found) { RecipePrinter.Show(output, found); return 0; }
                throw new ArgumentException("Dostępne: lista, pokaż ID, szukaj, json ID, źródło ID, sprawdź, pomoc, koniec.");
        }
    }

    private static int Search(string text, RecipeCatalog catalog, TextWriter output)
    {
        var query = CatalogQuery.Parse(text);
        output.WriteLine("Rozpoznane filtry (proste reguły tekstowe):");
        if (query.Words.Length > 0) output.WriteLine("  Fraza w nazwie / składnikach / kategoriach: " + string.Join(", ", query.Words));
        if (query.Ingredients.Length > 0) output.WriteLine("  Wymagane składniki: " + string.Join(", ", query.Ingredients));
        if (query.ExcludedIngredients.Length > 0) output.WriteLine("  Wykluczone nazwy składników: " + string.Join(", ", query.ExcludedIngredients));
        if (query.MaxMinutes is not null)
        {
            output.WriteLine($"  Czas CAŁKOWITY { (query.StrictLimit ? "<" : "≤") } {query.MaxMinutes} min (górna granica zakresu).");
            output.WriteLine("  Przepisy bez czasu całkowitego pominięto; nie sumujemy samodzielnie etapów.");
        }
        var matches = catalog.Search(query);
        output.WriteLine($"Wyniki: {matches.Count}.");
        RecipePrinter.List(output, matches);
        if (matches.Count == 0) output.WriteLine("Brak dopasowań. Spróbuj innego składnika lub większego limitu czasu.");
        output.WriteLine("Szczegóły: pokaż R006 (albo inny identyfikator z wyników).");
        return 0;
    }

    private static void Help(TextWriter output)
    {
        output.WriteLine("\n  lista                       — dostępne przepisy");
        output.WriteLine("  demo / zatwierdzone         — sprawdzone przykłady / Twoje zapisy");
        output.WriteLine("  pokaż R006 / R006            — składniki, kroki, czas, źródło i braki");
        output.WriteLine("  szukaj kurczak              — nazwa, składniki i kategorie");
        output.WriteLine("  znajdź coś z kurczakiem mniej niż godzinę");
        output.WriteLine("  szukaj z ryżem bez kurczaka do 40 minut");
        output.WriteLine("  json R006 / źródło R006     — dane lub zapis źródłowy");
        output.WriteLine("  sprawdź / pomoc / koniec");
    }
}
