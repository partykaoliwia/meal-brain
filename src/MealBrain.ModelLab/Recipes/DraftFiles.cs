using System.Text.Json;

namespace MealBrain.ModelLab.Recipes;

// Only explicit console commands can select files or acknowledge evidence. These are not LLM tools.
public static class DraftFiles
{
    public static DraftSession Load(string input)
    {
        var path = Path.GetFullPath(input.Trim().Trim('"'));
        if (Directory.Exists(path)) path = Path.Combine(path, "draft.json");
        var folder = Path.GetDirectoryName(path)!;
        var document = RecipeJson.Parse(File.ReadAllText(path));
        var error = RecipeDraftValidator.Validate(document);
        if (document.Recipe is null || error.Errors.Length > 0)
            throw new InvalidDataException("Wybierz prawidłowy szkic przepisu. " + string.Join(" ", error.Errors));
        var textPath = path.EndsWith(".draft.json", StringComparison.OrdinalIgnoreCase)
            ? path[..^".draft.json".Length] + ".source.txt" : Path.Combine(folder, "source.txt");
        var transcription = Path.Combine(folder, "transcription.json");
        if (File.Exists(textPath)) return new(document, File.ReadAllText(textPath));
        if (File.Exists(transcription))
        {
            using var json = JsonDocument.Parse(File.ReadAllText(transcription));
            if (json.RootElement.TryGetProperty("text", out var value) && value.GetString() is { Length: > 0 } text)
                return new(document, text, "ocr");
            throw new InvalidDataException("Brak tekstu transkrypcji.");
        }
        // Direct image runs have no independent text. Do not treat model quotes as the original.
        var evidence = Path.Combine(folder, "source.json");
        if (!File.Exists(evidence)) throw new InvalidDataException("Brakuje source.txt, transkrypcji lub metadanych obrazu.");
        using var source = JsonDocument.Parse(File.ReadAllText(evidence));
        if (!source.RootElement.TryGetProperty("image_sha256", out var hash) || hash.GetString() is not { Length: 64 } digest)
            throw new InvalidDataException("Brakuje identyfikatora obrazu.");
        return new(document, "SHA256 obrazu: " + digest, "image");
    }

    public static DraftSession? TryOpen(string line)
    {
        try
        {
            var draft = Load(line["/load ".Length..]);
            if (draft.SourceKind != "text")
                Console.WriteLine("Porównaj szkic z oryginalnym obrazem. Transkrypcja i cytaty mogą zawierać błędy.");
            return draft;
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or JsonException or UnauthorizedAccessException
            or ArgumentException or InvalidOperationException or NotSupportedException)
        {
            Console.WriteLine("Nie udało się otworzyć szkicu: " + ex.Message);
            return null;
        }
    }

    public static bool Confirm(DraftSession session, int revision, TextReader input)
    {
        DraftConsole.Print(session);
        if (session.SourceKind != "text") Console.WriteLine("Zatwierdź dopiero po porównaniu ze zdjęciem.");
        Console.Write($"Czy zapisać rewizję {revision} wraz ze źródłem w lokalnym katalogu? [t/N] ");
        return string.Equals(input.ReadLine()?.Trim(), "t", StringComparison.OrdinalIgnoreCase);
    }

    public static void Review(DraftSession session, string line)
    {
        var issues = session.OpenReviewIssues;
        if (!int.TryParse(line["/review".Length..].Trim(), out var number) || number < 1 || number > issues.Length)
        {
            Console.WriteLine("Wpisz /review i numer sprawdzonej uwagi z ostatniego /show.");
            return;
        }
        Console.WriteLine(session.AcknowledgeReviewIssue(issues[number - 1], line).Message);
        DraftConsole.Print(session);
    }
}
