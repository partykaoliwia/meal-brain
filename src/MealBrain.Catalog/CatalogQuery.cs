using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace MealBrain.Catalog;

public sealed record CatalogQuery(string[] Words, string[] Ingredients, string[] ExcludedIngredients,
    decimal? MaxMinutes, bool StrictLimit)
{
    public static CatalogQuery Parse(string input)
    {
        var text = SearchText.Normalize(input);
        decimal? max = null;
        var strict = false;
        var pattern = @"(?<op>mniej niz|ponizej|krocej niz|nie wiecej niz|maksymalnie|do|<=|<)\s*(?<value>\d+(?:[.,]\d+)?)?\s*(?<unit>minut\w*|min|godzin\w*|godz|h)\b";
        var matches = Regex.Matches(text, pattern);
        if (matches.Count > 1) throw new ArgumentException("Podaj jeden limit czasu, np. mniej niż 60 minut.");
        if (matches.Count == 1)
        {
            var match = matches[0];
            var hours = match.Groups["unit"].Value.StartsWith("godz", StringComparison.Ordinal) || match.Groups["unit"].Value == "h";
            var raw = match.Groups["value"].Value;
            if (raw.Length == 0 && !hours) throw new ArgumentException("Podaj liczbę minut.");
            if (!decimal.TryParse(raw.Length == 0 ? "1" : raw.Replace(',', '.'), NumberStyles.AllowDecimalPoint,
                    CultureInfo.InvariantCulture, out var value) || value <= 0 || value > (hours ? 168 : 10080))
                throw new ArgumentException("Limit czasu musi być dodatni i nie większy niż tydzień.");
            max = value * (hours ? 60 : 1);
            if (max is <= 0 or > 10080) throw new ArgumentException("Limit czasu musi być dodatni i nie większy niż tydzień.");
            strict = match.Groups["op"].Value is "mniej niz" or "ponizej" or "krocej niz" or "<";
            text = text.Remove(match.Index, match.Length);
        }
        if (Regex.IsMatch(text, @"\b\d+(?:[.,]\d+)?\s*(minut\w*|min|godzin\w*|godz|h)\b"))
            throw new ArgumentException("Nie rozpoznano warunku czasu. Użyj np. do 30 minut albo mniej niż godzinę.");
        var excluded = new List<string>();
        var ingredients = new List<string>();
        var clauses = Regex.Matches(text, @"\b(?<mode>bez|z)\s+(?<items>.*?)(?=\s+\b(?:bez|z)\s+|;|$)");
        foreach (Match clause in clauses.Reverse())
        {
            (clause.Groups["mode"].Value == "bez" ? excluded : ingredients).AddRange(SplitItems(clause.Groups["items"].Value));
            text = text.Remove(clause.Index, clause.Length);
        }
        text = Regex.Replace(text, @"\b(znajdz|szukaj|prosze|cos|jakis|przepis\w*|danie|potrawe|ktorego|przygotowanie|zajmie|gotowanie|gotowe|w|czasie|czas|i|oraz|ale|na)\b", " ");
        var words = text.Split([' ', ';', ',', '.', '?', '!'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (words.Length + ingredients.Count + excluded.Count == 0 && max is null)
            throw new ArgumentException("Podaj składnik, nazwę albo limit czasu, np. z kurczakiem mniej niż godzinę.");
        return new(words, ingredients.ToArray(), excluded.ToArray(), max, strict);
    }

    private static IEnumerable<string> SplitItems(string text) => Regex.Split(text.Trim(), @"\s+(?:i|oraz|ale)\s+|[,;]")
        .Select(x => x.Trim()).Where(x => x.Length > 0);
}

public static class SearchText
{
    private static readonly string[][] Aliases = [
        ["kurcz", "chicken"], ["losos", "salmon"], ["ryz", "rice"], ["makaron", "pasta", "penne", "fettuccine"],
        ["ciecierzyc", "chickpea"], ["fasol", "bean"], ["pomidor", "tomato"], ["szpin", "spinach"],
        ["jaj", "egg"], ["orzech", "peanut"], ["mlek", "milk"], ["ser", "feta", "cheddar"],
        ["platk", "ows", "oat"], ["soczewic", "lentil"], ["salatk", "salad"], ["zup", "soup"],
        ["czosn", "garlic"], ["cebul", "onion"]
    ];

    public static string Normalize(string? text)
    {
        var normalized = (text ?? "").ToLowerInvariant().Replace('ł', 'l').Normalize(NormalizationForm.FormD);
        var builder = new StringBuilder();
        foreach (var ch in normalized)
            if (CharUnicodeInfo.GetUnicodeCategory(ch) != UnicodeCategory.NonSpacingMark) builder.Append(ch);
        return builder.ToString().Normalize(NormalizationForm.FormC);
    }

    public static bool Matches(string? text, string term)
    {
        var haystack = Normalize(text);
        var needle = Normalize(term).Trim();
        if (needle.Length == 0) return false;
        var group = Aliases.FirstOrDefault(a => a.Any(stem => needle.StartsWith(stem, StringComparison.Ordinal)));
        return group is null ? haystack.Contains(needle, StringComparison.Ordinal) :
            group.Any(stem => Regex.IsMatch(haystack, @"\b" + Regex.Escape(stem)));
    }
}
