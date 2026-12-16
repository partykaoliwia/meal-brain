using System.Text.Json;
using System.Security.Cryptography;
using System.Text;
using MealBrain.Core;

namespace MealBrain.Catalog;

public sealed record CatalogIndex(int FormatVersion, string CreatedOn, CatalogIndexEntry[] Entries);
public sealed record CatalogIndexEntry(string Id, string Directory);
public sealed record CatalogSource(string Kind, string? Url, string Author, string Title, string? ImagePath,
    string AccessedOn, string SourceTextBasis);
public sealed record CatalogReview(string Status, string[] Notes, string? DemoSha256 = null, int? ApprovedRevision = null);
public sealed record CatalogMetadata(string Id, string DisplayTitle, string[] Tags, CatalogSource Source,
    CatalogReview Review, string? YieldNote);
public sealed record CatalogRecipe(string Id, string Directory, CatalogMetadata Metadata,
    RecipeExtractionDocument Document, string SourceText, DraftValidation Validation)
{
    public RecipeDraft Recipe => Document.Recipe!;
    public string Title => Metadata.DisplayTitle;
    public bool IsDemo { get; init; }
    public bool IsApproved => Metadata.Review.Status == "approved";
}

// Read-only file repository. RecipeDraft stays unchanged; catalogue metadata
// (source, display label, review status) is in a separate file.
public sealed class RecipeCatalog
{
    public string Root { get; }
    public IReadOnlyList<CatalogRecipe> Recipes { get; }

    private RecipeCatalog(string root, IReadOnlyList<CatalogRecipe> recipes) => (Root, Recipes) = (root, recipes);

    public static string FindDirectory(string? explicitDirectory = null)
    {
        if (explicitDirectory is not null) return Path.GetFullPath(explicitDirectory);
        for (var directory = new DirectoryInfo(Environment.CurrentDirectory); directory is not null; directory = directory.Parent)
        {
            var path = Path.Combine(directory.FullName, "data", "recipes");
            if (File.Exists(Path.Combine(path, "index.json"))) return path;
        }
        var bundled = Path.Combine(AppContext.BaseDirectory, "data", "recipes");
        if (File.Exists(Path.Combine(bundled, "index.json"))) return bundled;
        throw new InvalidDataException("Nie znaleziono katalogu przepisów. Użyj --data <katalog z index.json>.");
    }

    public static RecipeCatalog Load(string root, bool includeLocal = true)
    {
        root = Path.GetFullPath(root);
        var index = Read<CatalogIndex>(Path.Combine(root, "index.json"));
        if (index.FormatVersion != 1 || index.Entries is null || index.Entries.Length == 0)
            throw new InvalidDataException("index.json: wymagana wersja 1 i niepusta lista entries.");
        var ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var folders = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var recipes = new List<CatalogRecipe>();
        foreach (var entry in index.Entries)
        {
            if (entry is null || string.IsNullOrWhiteSpace(entry.Id) || !ids.Add(entry.Id))
                throw new InvalidDataException("index.json: pusty lub powtórzony identyfikator przepisu.");
            // Flat directory names make the dataset portable and forbid escaping the catalogue.
            if (string.IsNullOrWhiteSpace(entry.Directory) || entry.Directory is "." or ".." ||
                entry.Directory.IndexOfAny(['/', '\\', ':']) >= 0 || !folders.Add(entry.Directory))
                throw new InvalidDataException($"{entry.Id}: nieprawidłowy lub powtórzony katalog.");
            var folder = Path.Combine(root, entry.Directory);
            var metadata = Read<CatalogMetadata>(Path.Combine(folder, "metadata.json"));
            if (metadata.Id != entry.Id || string.IsNullOrWhiteSpace(metadata.DisplayTitle) || metadata.Tags is null ||
                metadata.Tags.Any(string.IsNullOrWhiteSpace) || metadata.Source is null || metadata.Review is null ||
                metadata.Review.Notes is null || metadata.Review.Status != "pending-user-review" ||
                metadata.Review.ApprovedRevision is not null)
                throw new InvalidDataException($"{entry.Id}: nieprawidłowe metadane; ta wersja katalogu zawiera materiały do przeglądu.");
            if (metadata.Source.Kind is not ("web" or "screenshot" or "text") ||
                string.IsNullOrWhiteSpace(metadata.Source.Author) || string.IsNullOrWhiteSpace(metadata.Source.SourceTextBasis))
                throw new InvalidDataException($"{entry.Id}: niepełne dane pochodzenia przepisu.");
            if (metadata.Source.Kind == "web" && (!Uri.TryCreate(metadata.Source.Url, UriKind.Absolute, out var uri) || uri.Scheme != "https"))
                throw new InvalidDataException($"{entry.Id}: źródło internetowe wymaga adresu HTTPS.");
            var source = File.ReadAllText(Path.Combine(folder, "source.txt"));
            if (string.IsNullOrWhiteSpace(source)) throw new InvalidDataException($"{entry.Id}: pusty tekst źródłowy.");
            var json = File.ReadAllText(Path.Combine(folder, "recipe.json"));
            var document = RecipeJson.Parse(json);
            var validation = RecipeDraftValidator.Validate(document, source);
            if (document.InputKind != "recipe" || document.Recipe is null || validation.Errors.Length > 0)
                throw new InvalidDataException($"{entry.Id}: błędny RecipeDraft: {string.Join(" ", validation.Errors)}");
            if (validation.ReviewIssues.Any(x => x.Contains("cytat nie występuje", StringComparison.Ordinal)))
                throw new InvalidDataException($"{entry.Id}: sourceText nie występuje w source.txt.");
            // Editing a reviewed recipe removes it from the demo until the next review.
            var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(json.ReplaceLineEndings("\n"))));
            recipes.Add(new(entry.Id, folder, metadata, document, source, validation)
            {
                IsDemo = validation.MissingFields.Length == 0 && hash == metadata.Review.DemoSha256
            });
        }
        if (includeLocal)
            foreach (var item in new LocalRecipeStore(root).ReadAll())
            {
                if (!ids.Add(item.Id)) throw new InvalidDataException($"Powtórzony identyfikator {item.Id}.");
                recipes.Add(item);
            }
        return new(root, recipes);
    }

    public CatalogRecipe? Find(string id) => Recipes.FirstOrDefault(r => string.Equals(r.Id, id, StringComparison.OrdinalIgnoreCase));

    public IReadOnlyList<CatalogRecipe> Search(CatalogQuery query) => Recipes.Where(r =>
        query.Words.All(w => SearchText.Matches(r.Title + " " + string.Join(' ', r.Metadata.Tags) + " " +
            string.Join(' ', r.Recipe.Ingredients.Select(i => i.Name)), w)) &&
        query.Ingredients.All(w => r.Recipe.Ingredients.Any(i => SearchText.Matches(i.Name, w))) &&
        query.ExcludedIngredients.All(w => !r.Recipe.Ingredients.Any(i => SearchText.Matches(i.Name, w))) &&
        (query.MaxMinutes is null || r.Recipe.Times.Total is { } time &&
            (query.StrictLimit ? time.MaxMinutes < query.MaxMinutes : time.MaxMinutes <= query.MaxMinutes)))
        .OrderBy(r => r.Recipe.Times.Total?.MaxMinutes ?? decimal.MaxValue).ThenBy(r => r.Id, StringComparer.Ordinal).ToArray();

    private static T Read<T>(string path) => JsonSerializer.Deserialize<T>(File.ReadAllText(path), RecipeJson.Options)
        ?? throw new InvalidDataException($"Pusty dokument: {path}");
}
