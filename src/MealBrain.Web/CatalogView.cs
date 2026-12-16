using MealBrain.Catalog;
using MealBrain.Core;

namespace MealBrain.Web;

public sealed class CatalogReader(string directory)
{
    // Re-read the small, file-based collection so manual JSON edits become
    // visible after refreshing. The browser never changes source records.
    public RecipeCatalog Load() => RecipeCatalog.Load(directory);
}

public static class CatalogView
{
    public static object Search(RecipeCatalog catalog, IQueryCollection parameters)
    {
        string Text(string name) => parameters[name].ToString().Trim();
        var q = Text("q");
        if (q.Length > 300 || Text("ingredient").Length > 150 || Text("without").Length > 150)
            throw new ArgumentException("Skróć zapytanie lub listę składników.");
        var query = q.Length == 0 ? new CatalogQuery([], [], [], null, false) : CatalogQuery.Parse(q);
        var maxText = Text("maxMinutes");
        decimal? max = null;
        if (maxText.Length > 0)
        {
            if (!int.TryParse(maxText, out var value) || value <= 0 || value > 10080)
                throw new ArgumentException("Wybierz prawidłowy limit czasu.");
            max = value;
        }
        var limit = query.MaxMinutes is null ? max : max is null ? query.MaxMinutes : Math.Min(query.MaxMinutes.Value, max.Value);
        var strict = query.MaxMinutes is not null && (max is null || query.MaxMinutes <= max) && query.StrictLimit;
        query = query with { Ingredients = [..query.Ingredients, ..Split(Text("ingredient"))],
            ExcludedIngredients = [..query.ExcludedIngredients, ..Split(Text("without"))], MaxMinutes = limit, StrictLimit = strict };
        var category = Text("category");
        var sort = Text("sort");
        if (sort.Length == 0) sort = "time";
        if (sort is not ("time" or "name" or "catalog")) throw new ArgumentException("Nieznana kolejność przepisów.");
        var categories = catalog.Recipes.SelectMany(x => x.Metadata.Tags).Distinct().Order().ToArray();
        if (category.Length > 0 && !categories.Contains(category)) throw new ArgumentException("Nie ma takiej kategorii w kolekcji.");
        IEnumerable<CatalogRecipe> found = catalog.Search(query);
        found = Text("collection") switch
        {
            "" => found,
            "demo" => found.Where(r => r.IsDemo),
            "approved" => found.Where(r => r.IsApproved),
            _ => throw new ArgumentException("Nieznany zbiór przepisów.")
        };
        if (category.Length > 0) found = found.Where(r => r.Metadata.Tags.Contains(category));
        found = sort switch
        {
            "name" => found.OrderBy(r => r.Title, StringComparer.Create(System.Globalization.CultureInfo.GetCultureInfo("pl-PL"), true)),
            "catalog" => found.OrderBy(r => r.Id, StringComparer.Ordinal),
            _ => found
        };
        return new
        {
            items = found.Select(Summary).ToArray(),
            filters = new { query.Words, query.Ingredients, query.ExcludedIngredients, query.MaxMinutes, query.StrictLimit, category, sort },
            catalog = new { count = catalog.Recipes.Count, ids = catalog.Recipes.Select(x => x.Id).ToArray(), categories,
                screenshots = catalog.Recipes.Count(x => x.Metadata.Source.Kind == "screenshot"),
                websites = catalog.Recipes.Count(x => x.Metadata.Source.Kind == "web"),
                approved = catalog.Recipes.Count(x => x.IsApproved),
                knownTime = catalog.Recipes.Count(x => x.Recipe.Times.Total is not null) }
        };
    }

    private static IEnumerable<string> Split(string value) => value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

    public static object Summary(CatalogRecipe item) => new
    {
        item.Id, item.Title, item.Metadata.Tags, item.IsApproved, item.IsDemo, totalTime = item.Recipe.Times.Total,
        servings = item.Recipe.Servings, ingredientCount = item.Recipe.Ingredients.Length,
        ingredients = item.Recipe.Ingredients.Take(4).Select(x => x.Name).ToArray(),
        hasMissingData = item.Validation.MissingFields.Length > 0,
        sourceKind = item.Metadata.Source.Kind
    };

    public static object Detail(CatalogRecipe item)
    {
        var recipe = item.Recipe;
        var missing = new List<string>();
        if (recipe.Title is null) missing.Add("W źródle nie podano tytułu. Nazwa w kolekcji jest etykietą pomocniczą.");
        if (recipe.Servings is null) missing.Add("Nie podano liczby porcji.");
        if (recipe.Times.Total is null) missing.Add("Brak czasu całkowitego. Czasy etapów pokazujemy osobno.");
        foreach (var ingredient in recipe.Ingredients)
        {
            if (ingredient.Optional) continue;
            if (ingredient.Amount.Kind == "unknown") missing.Add($"{ingredient.Name}: nie podano ilości.");
            else if (ingredient.Amount.Kind is "exact" or "range" && ingredient.Amount.Unit is null)
                missing.Add($"{ingredient.Name}: nie podano jednostki.");
        }
        if (recipe.Steps.Length == 0) missing.Add("W źródle nie ma instrukcji przygotowania.");
        if (recipe.Conflicts.Length > 0) missing.Add("Przepis zawiera nierozstrzygnięte różnice w danych.");
        return new
        {
            item.Id, item.Title, item.Metadata.Tags, recipe.Servings, recipe.Times, item.Metadata.YieldNote,
            ingredients = recipe.Ingredients.Select(x => new { x.Id, x.Name, quantity = RecipePrinter.Quantity(x.Amount), x.Optional, x.Qualifiers }),
            steps = recipe.Steps.Select(x => new { x.Id, x.Text }), missing,
            source = new { item.Metadata.Source.Kind, item.Metadata.Source.Author, item.Metadata.Source.Url,
                imageUrl = item.Metadata.Source.Kind == "screenshot" ? $"/api/recipes/{Uri.EscapeDataString(item.Id)}/image" : null,
                basis = item.Metadata.Source.SourceTextBasis },
            notes = item.Metadata.Review.Notes,
            hasOriginalMeasures = recipe.Ingredients.Any(x => x.Amount.Unit is "cup" or "oz"),
            item.IsDemo, item.Metadata.Review.ApprovedRevision, reviewStatus = item.Metadata.Review.Status
        };
    }
}
