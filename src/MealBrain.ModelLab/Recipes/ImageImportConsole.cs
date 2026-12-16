using System.Text.Json;

namespace MealBrain.ModelLab.Recipes;

public sealed record ImageImportProtocol(string SuiteId, string ConfigSha256, string DatasetLockSha256,
    string DirectPromptSha256, string TranscriptionPromptSha256, string ExtractionPromptSha256,
    string SchemaSha256, string ValidationVersion, string MetricsVersion);
public sealed record ImageImportCaseResult(string CaseId, string? ValidationStatus, long? ElapsedMs,
    ImageFieldMetrics? Metrics, string? Error, bool VisualReviewRequired = true, bool? Passed = null);

public static class ImageImportConsole
{
    private sealed record Input(string Id, RecipeImage Image, string? ReferenceJson, ImageReference? Reference);

    public static string Freeze(string settingsPath, string suitePath)
    {
        var settings = ImageImportSettings.Load(settingsPath);
        var suite = VerifyDataset(suitePath);
        var protocol = Snapshot(settingsPath, suitePath, suite.Id, ImageImportPrompts.Load(settings.SchemaVariant));
        var path = Path.ChangeExtension(settingsPath, ".lock.json");
        using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write);
        JsonSerializer.Serialize(stream, protocol, RecipeJson.Options);
        return path;
    }

    public static async Task<int> ListModelsAsync(string settingsPath)
    {
        var settings = ImageImportSettings.Load(settingsPath);
        using var http = CreateHttp();
        var result = await new ImportModelClient(http, settings).InspectAsync();
        // PCSS /models does not promise vision capability; verify that in the selected model documentation.
        var models = settings.Provider == "pcss" ? result.GetProperty("data") : result.GetProperty("models").GetProperty("models");
        foreach (var item in models.EnumerateArray())
            Console.WriteLine(item.GetProperty(settings.Provider == "pcss" ? "id" : "name").GetString());
        return 0;
    }

    public static async Task<int> RunAsync(string settingsPath, string inputPath, bool isSuite,
        HttpClient? httpClient = null, string? runRoot = null)
    {
        var settings = ImageImportSettings.Load(settingsPath);
        var settingsJson = File.ReadAllText(settingsPath);
        var prompts = ImageImportPrompts.Load(settings.SchemaVariant);
        ImageImportProtocol? protocol = null;
        Input[] inputs;
        string? suiteJson = null;
        if (isSuite)
        {
            var suite = VerifyDataset(inputPath);
            protocol = Snapshot(settingsPath, inputPath, suite.Id, prompts);
            var path = Path.ChangeExtension(settingsPath, ".lock.json");
            if (!File.Exists(path)) throw new InvalidDataException("Najpierw: --freeze-import <konfiguracja.json> <suite.json>.");
            var frozen = JsonSerializer.Deserialize<ImageImportProtocol>(File.ReadAllText(path), RecipeJson.Options);
            if (frozen != protocol) throw new InvalidDataException("Konfiguracja lub protokół zmieniły się. Utwórz nową konfigurację eksperymentu i zamroź ją.");
            var datasetLock = JsonSerializer.Deserialize<ImageEvaluationLock>(
                File.ReadAllText(ImageEvaluationSuite.LockPath(inputPath)), RecipeJson.Options)!;
            // Pin bytes before the first network call. References are used only by diagnostics, never by the model.
            inputs = suite.Cases.Select(item =>
            {
                var image = RecipeImage.Load(ImageEvaluationSuite.Resolve(inputPath, item.Image));
                var referencePath = ImageEvaluationSuite.Resolve(inputPath, item.Reference);
                var referenceJson = File.ReadAllText(referencePath);
                var hashes = datasetLock.Cases.Single(x => x.Id == item.Id);
                if (image.Sha256 != hashes.ImageSha256 || ImageEvaluationSuite.HashText(referenceJson) != hashes.ReferenceSha256)
                    throw new InvalidDataException("Dane zmieniły się podczas przygotowania: " + item.Id);
                return new Input(item.Id, image, referenceJson,
                    JsonSerializer.Deserialize<ImageReference>(referenceJson, RecipeJson.Options));
            }).ToArray();
            suiteJson = File.ReadAllText(inputPath);
        }
        else inputs = [new("PILOT-001", RecipeImage.Load(inputPath), null, null)];

        var run = Path.GetFullPath(Path.Combine(runRoot ?? "runs", DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") +
            "-s1-v2-" + Guid.NewGuid().ToString("N")));
        Directory.CreateDirectory(run);
        await File.WriteAllTextAsync(Path.Combine(run, "settings.json"), settingsJson);
        await File.WriteAllTextAsync(Path.Combine(run, "direct-prompt.txt"), prompts.Direct);
        await File.WriteAllTextAsync(Path.Combine(run, "transcription-prompt.txt"), prompts.Transcription);
        await File.WriteAllTextAsync(Path.Combine(run, "extraction-prompt.txt"), prompts.Extraction);
        await File.WriteAllTextAsync(Path.Combine(run, "schema.json"), prompts.Schema);
        if (suiteJson is not null) await File.WriteAllTextAsync(Path.Combine(run, "suite.json"), suiteJson);
        if (protocol is not null) await SaveAsync(Path.Combine(run, "protocol.json"), protocol);
        Console.WriteLine("Wyniki: " + run);
        using var ownedHttp = httpClient is null ? CreateHttp() : null;
        var client = new ImportModelClient(httpClient ?? ownedHttp!, settings);
        try
        {
            var inspection = await client.InspectAsync();
            await SaveAsync(Path.Combine(run, "metadata.json"), new { provider = settings.Provider, settings,
                inspection, started_at_utc = DateTimeOffset.UtcNow, runtime = Environment.Version.ToString(),
                implementation_module_id = typeof(ImageImportConsole).Module.ModuleVersionId,
                visual_review_required = true, approval_granted = false,
                latency_includes_model_loading = true, ollama_keep_alive = "0s" });
        }
        catch (Exception ex) when (ExpectedError(ex))
        {
            await File.WriteAllTextAsync(Path.Combine(run, "error.txt"), SafeError(ex));
            Console.Error.WriteLine(SafeError(ex));
            return 1;
        }
        var results = new List<ImageImportCaseResult>();
        foreach (var input in inputs)
        {
            var dir = Path.Combine(run, input.Id);
            Directory.CreateDirectory(dir);
            await File.WriteAllBytesAsync(Path.Combine(dir, "source" + input.Image.Extension), input.Image.Bytes);
            await SaveAsync(Path.Combine(dir, "source.json"), new { image_sha256 = input.Image.Sha256,
                visual_review_required = true, pipeline = settings.Pipeline,
                evidence_validation = settings.Pipeline == "ocr" ? "quotes_checked_against_model_transcription_only" : "visual_review_only" });
            if (input.ReferenceJson is not null) await File.WriteAllTextAsync(Path.Combine(dir, "reference.json"), input.ReferenceJson);
            try
            {
                var pipeline = new ImageImportPipeline(client, settings, prompts,
                    (name, value) => SaveAsync(Path.Combine(dir, name), value));
                var result = await pipeline.ExtractAsync(input.Image);
                await SaveAsync(Path.Combine(dir, "draft.json"), result.Document);
                await SaveAsync(Path.Combine(dir, "validation.json"), result.Validation);
                // Invalid structures can contain missing/null collections; never run diagnostics against them.
                var metrics = result.Document is not null && result.Validation.Status != "invalid_output" && input.Reference is not null
                    ? ImageFieldMetrics.Compare(input.Reference.ExpectedDraft!, result.Document, input.Reference.Transcription!) : null;
                if (metrics is not null) await SaveAsync(Path.Combine(dir, "metrics.json"), metrics);
                results.Add(new(input.Id, result.Validation.Status, result.ElapsedMs, metrics, null));
                Console.WriteLine(input.Id + ": " + result.Validation.Status + "; " + result.ElapsedMs + " ms" +
                    (metrics is null ? "" : $"; dopasowane składniki {metrics.MatchedIngredients.Length}/{metrics.ExpectedIngredients}, zgodne ilości {metrics.MatchedIngredients.Count(x => x.AmountMatches)}"));
            }
            catch (Exception ex) when (ExpectedError(ex))
            {
                var error = SafeError(ex);
                await File.WriteAllTextAsync(Path.Combine(dir, "error.txt"), error);
                results.Add(new(input.Id, null, null, null, error));
                Console.Error.WriteLine(input.Id + ": " + error);
            }
            await SaveAsync(Path.Combine(run, "summary.json"), results);
            await File.WriteAllLinesAsync(Path.Combine(run, "podsumowanie.txt"), SummaryLines(results));
        }
        Console.WriteLine("Ocena pól jest diagnostyką. Sprawdź screen, transkrypcję i draft; pełna ocena jakości pozostaje pusta.");
        return results.Any(x => x.Error is not null || x.ValidationStatus == "invalid_output") ? 1 : 0;
    }

    private static ImageEvaluationSuite VerifyDataset(string path)
    {
        var suite = ImageEvaluationSuite.Load(path);
        // V1 images and gold references remain frozen under their original protocol.
        suite.VerifyFrozen(path, File.ReadAllText(ImageExtractionConsole.PromptPath),
            File.ReadAllText(ImageExtractionConsole.SchemaPath));
        return suite;
    }

    private static ImageImportProtocol Snapshot(string settingsPath, string suitePath, string suiteId, ImageImportPrompts prompts) =>
        new(suiteId, ImageEvaluationSuite.HashFile(settingsPath), ImageEvaluationSuite.HashFile(ImageEvaluationSuite.LockPath(suitePath)),
            ImageEvaluationSuite.HashText(prompts.Direct), ImageEvaluationSuite.HashText(prompts.Transcription),
            ImageEvaluationSuite.HashText(prompts.Extraction), ImageEvaluationSuite.HashText(prompts.Schema),
            RecipeDraftValidator.Version, ImageFieldMetrics.Version);

    private static HttpClient CreateHttp() => new(new HttpClientHandler { AllowAutoRedirect = false }) { Timeout = TimeSpan.FromMinutes(10) };
    private static Task SaveAsync(string path, object? value) => File.WriteAllTextAsync(path, JsonSerializer.Serialize(value, RecipeJson.Options));
    public static bool ExpectedError(Exception ex) => ex is IOException or InvalidDataException or JsonException or
        HttpRequestException or TaskCanceledException or KeyNotFoundException or InvalidOperationException or UnauthorizedAccessException;
    public static string SafeError(Exception ex) => ex switch
    {
        TaskCanceledException => "Przekroczono czas oczekiwania lub anulowano próbę.",
        JsonException or KeyNotFoundException or InvalidOperationException => "Nieprawidłowy format odpowiedzi API lub pliku JSON.",
        _ => ex.Message
    };

    public static IEnumerable<string> SummaryLines(IEnumerable<ImageImportCaseResult> results)
    {
        yield return "Diagnostyka pól — wymaga przeglądu screena. Zgodność JSON nie oznacza poprawnego przepisu.";
        yield return "Dopasowanie używa nazwy lub cytatu, bez rozpoznawania synonimów, odmiany i tłumaczeń. Brak dopasowania wymaga sprawdzenia.";
        foreach (var row in results)
        {
            yield return "";
            yield return row.CaseId + ": " + (row.Error ?? row.ValidationStatus) + "; czas " + row.ElapsedMs + " ms";
            if (row.Metrics is not { } m) continue;
            yield return "Klasyfikacja: " + (m.ClassificationMatches ? "zgodna" : "różna") +
                $"; dopasowane składniki {m.MatchedIngredients.Length}/{m.ExpectedIngredients}; zgodne ilości {m.MatchedIngredients.Count(x => x.AmountMatches)}/{m.MatchedIngredients.Length}.";
            if (m.UnmatchedExpected.Length > 0) yield return "Bez dopasowania ze wzorca: " + string.Join(", ", m.UnmatchedExpected);
            if (m.UnmatchedActual.Length > 0) yield return "Bez dopasowania z odpowiedzi: " + string.Join(", ", m.UnmatchedActual);
            var quantities = m.MatchedIngredients.Where(x => !x.AmountMatches).Select(x => x.ExpectedId + " → " + x.ActualId).ToArray();
            if (quantities.Length > 0) yield return "Różne ilości (id wzorca → id odpowiedzi): " + string.Join(", ", quantities);
            var fields = m.Fields.Where(x => !x.Value).Select(x => x.Key).ToArray();
            if (fields.Length > 0) yield return "Różne pola: " + string.Join(", ", fields);
            yield return $"Cytaty znalezione w ręcznej transkrypcji: {m.QuotesInReference}/{m.QuotesChecked}. Zgodność znaczenia kroków i konfliktów wymaga ręcznej oceny.";
        }
    }
}
