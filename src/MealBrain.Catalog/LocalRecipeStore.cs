using System.Security.Cryptography;
using System.Text.Json;
using MealBrain.Core;

namespace MealBrain.Catalog;

public interface IApprovedRecipeStore
{
    string Save(DraftSession session, int revision);
}

// Each file is a complete snapshot. The shared index and original evidence stay read-only.
public sealed class LocalRecipeStore(string root) : IApprovedRecipeStore
{
    private readonly string directory = Path.Combine(Path.GetFullPath(root), "local");
    private sealed record Snapshot(int Revision, RecipeExtractionDocument Document, string SourceText,
        string SourceKind, string[] ReviewedIssues, DateTimeOffset SavedAt);

    private static string Id(Snapshot item)
    {
        var key = JsonSerializer.SerializeToUtf8Bytes(new
        {
            item.Document, item.Revision, item.SourceKind, source = item.SourceText.ReplaceLineEndings("\n")
        });
        return "U" + Convert.ToHexString(SHA256.HashData(key))[..16];
    }

    public string Save(DraftSession session, int revision)
    {
        if (session.State != DraftState.Approved || session.ApprovedRevision != revision ||
            string.IsNullOrWhiteSpace(session.OriginalText))
            throw new InvalidOperationException("Zapis wymaga źródła i zgody na bieżącą wersję.");
        var item = new Snapshot(revision, session.Document, session.OriginalText, session.SourceKind,
            session.Validation.ReviewIssues, DateTimeOffset.UtcNow);
        var id = Id(item);
        var target = Path.Combine(directory, id + ".json");
        Directory.CreateDirectory(directory);
        var temp = Path.Combine(directory, Guid.NewGuid().ToString("N") + ".tmp");
        try
        {
            using (var stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                JsonSerializer.Serialize(stream, item, RecipeJson.Options);
            try { File.Move(temp, target); }
            catch (IOException) when (File.Exists(target))
            {
                // Retry a completed write without overwriting an existing file.
                var existing = Read(target);
                if (existing.Id != id) throw new InvalidDataException("Kolizja identyfikatorów w katalogu.");
            }
        }
        finally { File.Delete(temp); }
        return id;
    }

    internal IEnumerable<CatalogRecipe> ReadAll() => Directory.Exists(directory)
        ? Directory.EnumerateFiles(directory, "U*.json").Order(StringComparer.Ordinal).Select(Read)
        : [];

    private CatalogRecipe Read(string path)
    {
        var item = JsonSerializer.Deserialize<Snapshot>(File.ReadAllText(path), RecipeJson.Options)
            ?? throw new InvalidDataException("Pusty zapis przepisu.");
        if (item.Revision < 1 || item.Document is null || item.Document.Recipe is null ||
            string.IsNullOrWhiteSpace(item.SourceText) || item.ReviewedIssues is null ||
            item.SourceKind is not ("text" or "image" or "ocr") || Path.GetFileNameWithoutExtension(path) != Id(item))
            throw new InvalidDataException($"Uszkodzona wersja przepisu w {Path.GetFileName(path)}.");
        var validation = RecipeDraftValidator.Validate(item.Document, item.SourceText);
        if (validation.Errors.Length > 0 || validation.MissingFields.Length > 0 ||
            !validation.ReviewIssues.SequenceEqual(item.ReviewedIssues))
            throw new InvalidDataException("Zapis wymaga ponownego przeglądu.");
        var id = Id(item);
        var title = item.Document.Recipe.Title!;
        var author = item.SourceKind switch
        {
            "ocr" => "Transkrypcja obrazu po przeglądzie",
            "image" => "Odczyt bezpośrednio z obrazu po przeglądzie",
            _ => "Lokalny szkic tekstowy"
        };
        var source = new CatalogSource("text", null, author, title, null, item.SavedAt.ToString("yyyy-MM-dd"), item.SourceKind);
        var metadata = new CatalogMetadata(id, title, [], source, new("approved", [], ApprovedRevision: item.Revision), null);
        return new(id, directory, metadata, item.Document, item.SourceText, validation);
    }
}
