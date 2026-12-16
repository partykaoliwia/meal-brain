using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace MealBrain.ModelLab.Recipes;

public sealed record IngredientFieldMatch(string ExpectedId, string ActualId, bool NameMatches,
    bool AmountMatches, bool OptionalMatches, bool QuoteMatches);
public sealed record ImageFieldMetrics(bool ClassificationMatches, int ExpectedIngredients, int ActualIngredients,
    IngredientFieldMatch[] MatchedIngredients, string[] UnmatchedExpected, string[] UnmatchedActual,
    Dictionary<string, bool> Fields, int QuotesInReference, int QuotesChecked,
    bool ManualReviewRequired = true, bool? Passed = null)
{
    public const string Version = "image-field-diagnostics-v1";

    // Diagnostics only: synonyms, inflections, translations and split ingredients need human assessment.
    // Matching never uses generated IDs, since a missed ingredient can shift all subsequent IDs.
    public static ImageFieldMetrics Compare(RecipeExtractionDocument expected, RecipeExtractionDocument actual,
        string referenceTranscription)
    {
        var wanted = expected.Recipe?.Ingredients ?? [];
        var got = actual.Recipe?.Ingredients ?? [];
        var unmatchedWanted = wanted.ToList();
        var unmatchedGot = got.ToList();
        var matches = new List<IngredientFieldMatch>();
        // Exact name takes precedence over exact quote. Consume each ingredient at most once.
        foreach (var byName in new[] { true, false })
        foreach (var ingredient in unmatchedWanted.ToArray())
        {
            var found = unmatchedGot.FirstOrDefault(x => byName
                ? !string.IsNullOrWhiteSpace(ingredient.Name) && Normalize(x.Name) == Normalize(ingredient.Name)
                : !string.IsNullOrWhiteSpace(ingredient.SourceText) && Normalize(x.SourceText) == Normalize(ingredient.SourceText));
            if (found is null) continue;
            matches.Add(new(ingredient.Id, found.Id, Normalize(ingredient.Name) == Normalize(found.Name),
                AmountEqual(ingredient.Amount, found.Amount), ingredient.Optional == found.Optional,
                Normalize(ingredient.SourceText) == Normalize(found.SourceText)));
            unmatchedWanted.Remove(ingredient);
            unmatchedGot.Remove(found);
        }
        var fields = new Dictionary<string, bool>();
        if (expected.Recipe is { } e && actual.Recipe is { } a)
        {
            fields["title"] = Normalize(e.Title) == Normalize(a.Title);
            fields["servings"] = e.Servings == a.Servings;
            fields["times.total"] = e.Times.Total == a.Times.Total;
            fields["times.preparation"] = e.Times.Preparation == a.Times.Preparation;
            fields["times.cooking"] = e.Times.Cooking == a.Times.Cooking;
            fields["times.resting"] = e.Times.Resting == a.Times.Resting;
            fields["stepCount"] = e.Steps.Length == a.Steps.Length;
            fields["conflictCount"] = e.Conflicts.Length == a.Conflicts.Length;
        }
        var quotes = got.Select(x => x.SourceText).Concat(actual.Recipe?.Steps.Select(x => x.SourceText) ?? [])
            .Concat(actual.Recipe?.Conflicts.SelectMany(x => x.Candidates).Select(x => x.SourceText) ?? []).ToArray();
        var reference = Normalize(referenceTranscription);
        return new(expected.InputKind == actual.InputKind, wanted.Length, got.Length, matches.ToArray(),
            unmatchedWanted.Select(x => x.Id + ": " + x.Name).ToArray(), unmatchedGot.Select(x => x.Id + ": " + x.Name).ToArray(),
            fields, quotes.Count(x => !string.IsNullOrWhiteSpace(x) && reference.Contains(Normalize(x), StringComparison.Ordinal)), quotes.Length);
    }

    private static bool AmountEqual(AmountDraft expected, AmountDraft actual) =>
        expected.Kind == actual.Kind && expected.Value == actual.Value && expected.Min == actual.Min &&
        expected.Max == actual.Max && Unit(expected.Unit) == Unit(actual.Unit) && Normalize(expected.Text) == Normalize(actual.Text);

    private static string Unit(string? unit) => Normalize(unit) switch
    {
        "łyżki" or "łyżek" or "tbsp" or "tablespoon" or "tablespoons" => "łyżka",
        "łyżeczki" or "łyżeczek" or "tsp" or "teaspoon" or "teaspoons" => "łyżeczka",
        "szklanki" or "szklanek" or "cup" or "cups" => "szklanka",
        "szt" or "sztuki" or "sztuk" or "sztuka" => "szt.",
        var value => value
    };

    private static string Normalize(string? text) => Regex.Replace((text ?? "").Normalize(NormalizationForm.FormC)
        .ToLower(CultureInfo.InvariantCulture).Trim(), @"\s+", " ");
}
