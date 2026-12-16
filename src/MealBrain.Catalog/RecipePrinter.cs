using System.Globalization;
using MealBrain.Core;

namespace MealBrain.Catalog;

public static class RecipePrinter
{
    private static string N(decimal value) => value.ToString("0.###", CultureInfo.GetCultureInfo("pl-PL"));
    public static string Time(MinuteRange? time) => time is null ? "brak danych" :
        time.MinMinutes == time.MaxMinutes ? N(time.MaxMinutes) + " min" : $"{N(time.MinMinutes)}–{N(time.MaxMinutes)} min";

    public static string Quantity(AmountDraft a) => a.Kind switch
    {
        "exact" => N(a.Value!.Value) + " " + Unit(a.Unit, a.Value.Value),
        "range" => $"{N(a.Min!.Value)}–{N(a.Max!.Value)} " + Unit(a.Unit, a.Max.Value),
        "text" => a.Text!,
        _ => "[ILOŚĆ DO UZUPEŁNIENIA]" + (a.Unit is null ? "" : " " + a.Unit)
    };

    private static string Unit(string? unit, decimal value)
    {
        if (unit is null) return "[BRAK JEDNOSTKI]";
        string[]? forms = unit switch
        {
            "łyżka" => ["łyżka", "łyżki", "łyżek", "łyżki"],
            "łyżeczka" => ["łyżeczka", "łyżeczki", "łyżeczek", "łyżeczki"],
            "ząbek" => ["ząbek", "ząbki", "ząbków", "ząbka"],
            "puszka" => ["puszka", "puszki", "puszek", "puszki"],
            "główka" => ["główka", "główki", "główek", "główki"],
            "łodyga" => ["łodyga", "łodygi", "łodyg", "łodygi"],
            "pęczek" => ["pęczek", "pęczki", "pęczków", "pęczka"],
            "słoik" => ["słoik", "słoiki", "słoików", "słoika"],
            _ => null
        };
        if (forms is null) return unit;
        if (value % 1 != 0) return forms[3];
        if (value == 1) return forms[0];
        return forms[value % 10 is >= 2 and <= 4 && value % 100 is not (>= 12 and <= 14) ? 1 : 2];
    }

    public static void List(TextWriter output, IEnumerable<CatalogRecipe> recipes)
    {
        foreach (var r in recipes)
            output.WriteLine($"{r.Id} | {r.Title} | całość: {Time(r.Recipe.Times.Total)} | porcje/uzysk: {r.Recipe.Servings?.ToString() ?? "brak"}" +
                (r.Validation.MissingFields.Length > 0 ? " | braki w źródle" : ""));
    }

    public static void Show(TextWriter output, CatalogRecipe item)
    {
        var r = item.Recipe;
        output.WriteLine($"\n{item.Id} — {item.Title}");
        output.WriteLine(item.IsApproved ? $"Zatwierdzona wersja {item.Metadata.Review.ApprovedRevision}."
            : item.IsDemo ? "Przepis demonstracyjny do Twojej oceny." : "Materiał startowy do Twojego przeglądu.");
        if (r.Title is null) output.WriteLine("Tytuł źródłowy: brak. Nazwa powyżej jest etykietą katalogu.");
        output.WriteLine($"Porcje / uzysk: {r.Servings?.ToString() ?? "nie podano"}");
        if (item.Metadata.YieldNote is not null) output.WriteLine(item.Metadata.YieldNote);
        output.WriteLine($"Czas całkowity: {Time(r.Times.Total)}");
        output.WriteLine($"Przygotowanie: {Time(r.Times.Preparation)}; obróbka: {Time(r.Times.Cooking)}; odpoczynek: {Time(r.Times.Resting)}");
        output.WriteLine("Kategorie: " + string.Join(", ", item.Metadata.Tags));
        output.WriteLine("\nSkładniki:");
        foreach (var ingredient in r.Ingredients)
        {
            output.WriteLine($"  • {ingredient.Name} — {Quantity(ingredient.Amount)}" + (ingredient.Optional ? " (opcjonalnie)" : ""));
            if (ingredient.Qualifiers.Length > 0) output.WriteLine("    " + string.Join("; ", ingredient.Qualifiers));
        }
        output.WriteLine("\nPrzygotowanie:");
        if (r.Steps.Length == 0) output.WriteLine("  Brak instrukcji w źródle — należy ją uzupełnić.");
        for (var i = 0; i < r.Steps.Length; i++) output.WriteLine($"  {i + 1}. {r.Steps[i].Text}");
        if (item.Validation.MissingFields.Length > 0)
        {
            output.WriteLine("\nDane do uzupełnienia:");
            foreach (var problem in item.Validation.MissingFields) output.WriteLine("  • " + problem);
        }
        if (item.Validation.ReviewIssues.Length > 0)
        {
            output.WriteLine("\nUwagi obecnego walidatora (także jednostki angielskie):");
            foreach (var problem in item.Validation.ReviewIssues) output.WriteLine("  • " + problem);
        }
        output.WriteLine($"\nŹródło: {item.Metadata.Source.Author} — {item.Metadata.Source.Title}");
        output.WriteLine(item.Metadata.Source.Url ?? item.Metadata.Source.ImagePath);
        foreach (var note in item.Metadata.Review.Notes) output.WriteLine("  • " + note);
        output.WriteLine(item.IsApproved ? "Zapisana wersja: " + Path.Combine(item.Directory, item.Id + ".json")
            : "Plik do edycji: " + Path.Combine(item.Directory, "recipe.json"));
    }
}
