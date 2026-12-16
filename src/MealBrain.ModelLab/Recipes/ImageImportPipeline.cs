using System.Text.Json;

namespace MealBrain.ModelLab.Recipes;

public sealed record ImageImportPrompts(string Direct, string Transcription, string Extraction, string Schema)
{
    public static ImageImportPrompts Load(string schemaVariant = "strict")
    {
        var schemaFile = schemaVariant switch
        {
            "strict" => "recipe-draft-v1.strict.schema.json",
            "legacy" => "recipe-draft-v1.schema.json",
            "pcss" => "recipe-draft-v1.pcss.schema.json",
            _ => throw new InvalidDataException("Nieznana wersja schematu eksperymentu.")
        };
        return new(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "image-extraction-prompt-v1.txt")),
            File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "image-transcription-prompt-v1.txt")),
            File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "extraction-prompt-v3.txt")),
            File.ReadAllText(Path.Combine(AppContext.BaseDirectory, schemaFile)));
    }
}

public sealed record ImageImportResult(RecipeExtractionDocument? Document, DraftValidation Validation,
    string? Transcription, long ElapsedMs, bool VisualReviewRequired = true);

public sealed class ImageImportPipeline(IImportModelClient client, ImageImportSettings settings,
    ImageImportPrompts prompts, Func<string, object, Task> save)
{
    public async Task<ImageImportResult> ExtractAsync(RecipeImage image, CancellationToken ct = default)
    {
        settings.Validate();
        var schema = JsonSerializer.Deserialize<JsonElement>(prompts.Schema);
        string? transcription = null;
        long elapsed = 0;
        if (settings.Pipeline == "ocr")
        {
            var ocrRequest = new ImportModelRequest(settings.VisionModel, prompts.Transcription,
                "Przepisz widoczny tekst z załączonego obrazu.", image);
            var ocr = await CallAsync("transcription", ocrRequest, ct);
            transcription = ocr.Content;
            elapsed += ocr.ElapsedMs;
            await save("transcription.json", new { text = transcription, image_sha256 = image.Sha256,
                model = settings.VisionModel, visual_review_required = true });
        }
        var request = new ImportModelRequest(settings.Pipeline == "ocr" ? settings.TextModel : settings.VisionModel,
            (settings.Pipeline == "ocr" ? prompts.Extraction : prompts.Direct) + "\n\nSchemat odpowiedzi:\n" + prompts.Schema,
            transcription ?? RecipeImageExtractor.UserInstruction, settings.Pipeline == "ocr" ? null : image, schema);
        var reply = await CallAsync("extraction", request, ct);
        elapsed += reply.ElapsedMs;
        RecipeExtractionDocument? document = null;
        DraftValidation validation;
        try
        {
            document = RecipeJson.Parse(reply.Content);
            // A quote found in model transcription does not establish that it was visible in the screenshot.
            validation = RecipeDraftValidator.Validate(document, transcription);
        }
        catch (JsonException ex)
        {
            validation = new("invalid_output", ["Niepoprawny RecipeDraft: " + ex.Message], [], []);
        }
        return new(document, validation, transcription, elapsed);
    }

    private async Task<ImportModelReply> CallAsync(string stage, ImportModelRequest request, CancellationToken ct)
    {
        await save(stage + ".request.json", new { model = request.Model, system = request.System,
            user = request.User, image_sha256 = request.Image?.Sha256,
            image_bytes = request.Image?.Bytes.Length, image_payload_omitted = true,
            format = request.Schema, response_format = settings.ResponseFormat, settings.Options,
            text_think = settings.TextThink, vision_think = settings.VisionThink, ollama_keep_alive = "0s" });
        try
        {
            var reply = await client.CompleteAsync(request, ct);
            await save(stage + ".response.json", JsonSerializer.Deserialize<JsonElement>(reply.RawResponse));
            return reply;
        }
        catch (IncompleteImportResponseException ex)
        {
            await save(stage + ".response.json", JsonSerializer.Deserialize<JsonElement>(ex.RawResponse));
            throw;
        }
    }
}
