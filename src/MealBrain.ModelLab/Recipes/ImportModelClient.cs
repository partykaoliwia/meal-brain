using System.Diagnostics;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace MealBrain.ModelLab.Recipes;

// Credentials are read only from the environment, never from a tracked settings file.
public sealed record ImageImportSettings(string Provider, string Endpoint, string VisionModel,
    string TextModel, string Pipeline, ImageExtractionOptions Options,
    string ResponseFormat = "json_schema", string ApiKeyEnvironmentVariable = "PCSS_API_KEY", bool? TextThink = null,
    bool? VisionThink = null, string SchemaVariant = "strict")
{
    public static ImageImportSettings Load(string path)
    {
        var settings = JsonSerializer.Deserialize<ImageImportSettings>(File.ReadAllText(path), RecipeJson.Options)
            ?? throw new InvalidDataException("Pusta konfiguracja importu.");
        settings.Validate();
        return settings;
    }

    public void Validate()
    {
        if (Provider is not ("ollama" or "pcss") || Pipeline is not ("direct" or "ocr") ||
            ResponseFormat is not ("json_schema" or "json_object") || SchemaVariant is not ("strict" or "legacy" or "pcss") || Options is null ||
            string.IsNullOrWhiteSpace(VisionModel) || string.IsNullOrWhiteSpace(TextModel) ||
            string.IsNullOrWhiteSpace(ApiKeyEnvironmentVariable))
            throw new InvalidDataException("Sprawdź provider, pipeline, modele i responseFormat w konfiguracji.");
        Options.Validate();
        if (!Uri.TryCreate(Endpoint, UriKind.Absolute, out var uri) ||
            !(uri.Scheme == "https" || uri.Scheme == "http" && uri.IsLoopback) ||
            uri.UserInfo.Length > 0 || uri.Query.Length > 0 || uri.Fragment.Length > 0 || uri.AbsolutePath != "/")
            throw new InvalidDataException("Endpoint musi być głównym adresem HTTPS (lokalnie dozwolone HTTP), bez hasła i parametrów.");
    }
}

public sealed record ImportModelRequest(string Model, string System, string User,
    RecipeImage? Image = null, JsonElement? Schema = null);
public sealed record ImportModelReply(string Content, string RawResponse, long ElapsedMs);
public sealed class IncompleteImportResponseException(string message, string rawResponse) : IOException(message)
{
    public string RawResponse { get; } = rawResponse;
}

public interface IImportModelClient
{
    Task<JsonElement> InspectAsync(CancellationToken ct = default);
    Task<ImportModelReply> CompleteAsync(ImportModelRequest request, CancellationToken ct = default);
}

// The wire formats differ: Ollama images/format vs PCSS image_url/response_format.
public sealed class ImportModelClient : IImportModelClient
{
    private readonly HttpClient http;
    private readonly ImageImportSettings settings;
    private readonly string? apiKey;

    public ImportModelClient(HttpClient http, ImageImportSettings settings, string? apiKey = null)
    {
        settings.Validate();
        this.http = http;
        this.settings = settings;
        this.apiKey = settings.Provider == "pcss"
            ? apiKey ?? Environment.GetEnvironmentVariable(settings.ApiKeyEnvironmentVariable) : null;
        if (settings.Provider == "pcss" && string.IsNullOrWhiteSpace(this.apiKey))
            throw new InvalidDataException("Brak klucza w zmiennej " + settings.ApiKeyEnvironmentVariable + ". Nie zapisuj klucza w pliku konfiguracji.");
    }

    public async Task<JsonElement> InspectAsync(CancellationToken ct = default)
    {
        var models = await SendAsync(HttpMethod.Get, settings.Provider == "ollama" ? "api/tags" : "v1/models", null, ct);
        using var parsed = JsonDocument.Parse(models);
        if (settings.Provider == "pcss") return parsed.RootElement.Clone();
        var details = new Dictionary<string, JsonElement>();
        foreach (var model in (settings.Pipeline == "ocr"
                     ? new[] { settings.VisionModel, settings.TextModel } : new[] { settings.VisionModel }).Distinct())
        {
            using var show = JsonDocument.Parse(await SendAsync(HttpMethod.Post, "api/show", new { model }, ct));
            if (model == settings.VisionModel && (!show.RootElement.TryGetProperty("capabilities", out var capabilities) ||
                !capabilities.EnumerateArray().Any(x => x.GetString() == "vision")))
                throw new InvalidDataException("Model " + model + " nie obsługuje obrazów. Wybierz model vision/VL.");
            details.Add(model, show.RootElement.Clone());
        }
        using var version = JsonDocument.Parse(await SendAsync(HttpMethod.Get, "api/version", null, ct));
        return JsonSerializer.SerializeToElement(new { version = version.RootElement, models = parsed.RootElement, details });
    }

    public async Task<ImportModelReply> CompleteAsync(ImportModelRequest request, CancellationToken ct = default)
    {
        object userContent = request.User;
        var image = request.Image;
        if (settings.Provider == "pcss" && image is not null)
            userContent = new object[]
            {
                new { type = "text", text = request.User },
                new { type = "image_url", image_url = new { url = "data:image/" +
                    (image.Extension == ".png" ? "png" : "jpeg") + ";base64," + Convert.ToBase64String(image.Bytes) } }
            };
        var user = new Dictionary<string, object?> { ["role"] = "user", ["content"] = userContent };
        if (settings.Provider == "ollama" && image is not null)
            user["images"] = new[] { Convert.ToBase64String(image.Bytes) };
        var body = new Dictionary<string, object?>
        {
            ["model"] = request.Model,
            ["messages"] = new object[] { new { role = "system", content = request.System }, user },
            ["stream"] = false
        };
        if (settings.Provider == "ollama")
        {
            body["options"] = new { temperature = settings.Options.Temperature,
                num_ctx = settings.Options.NumCtx, num_predict = settings.Options.NumPredict };
            body["keep_alive"] = "0s"; // Release VRAM between the vision and text stages.
            var thinking = image is null ? settings.TextThink : settings.VisionThink;
            if (thinking is { } think) body["think"] = think;
            if (request.Schema is { } schema)
                body["format"] = settings.ResponseFormat == "json_schema" ? (object)schema : "json";
        }
        else
        {
            body["temperature"] = settings.Options.Temperature;
            body["max_tokens"] = settings.Options.NumPredict;
            if (request.Schema is { } schema)
                body["response_format"] = settings.ResponseFormat == "json_schema"
                    ? new { type = "json_schema", json_schema = new { name = "recipe_draft", strict = true, schema } }
                    : (object)new { type = "json_object" };
        }
        var watch = Stopwatch.StartNew();
        var raw = await SendAsync(HttpMethod.Post, settings.Provider == "ollama" ? "api/chat" : "v1/chat/completions", body, ct);
        using var parsed = JsonDocument.Parse(raw);
        var root = parsed.RootElement;
        string? content;
        if (settings.Provider == "ollama")
        {
            if (!root.TryGetProperty("done", out var done) || done.ValueKind != JsonValueKind.True ||
                !root.TryGetProperty("done_reason", out var reason) || reason.GetString() != "stop")
                throw new IncompleteImportResponseException("Ollama: odpowiedź niekompletna lub limit tokenów.", raw);
            content = root.GetProperty("message").GetProperty("content").GetString();
        }
        else
        {
            var choices = root.GetProperty("choices");
            if (choices.GetArrayLength() != 1 || choices[0].GetProperty("finish_reason").GetString() != "stop")
                throw new IncompleteImportResponseException("PCSS: brak pojedynczej odpowiedzi końcowej; możliwy limit tokenów lub odmowa.", raw);
            content = choices[0].GetProperty("message").GetProperty("content").GetString();
        }
        if (string.IsNullOrWhiteSpace(content)) throw new IncompleteImportResponseException("Model zwrócił pustą odpowiedź.", raw);
        return new(content, raw, watch.ElapsedMilliseconds);
    }

    private async Task<string> SendAsync(HttpMethod method, string path, object? body, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(method, new Uri(new Uri(settings.Endpoint), path));
        if (apiKey is not null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
        if (body is not null) request.Content = JsonContent.Create(body);
        HttpResponseMessage response;
        try { response = await http.SendAsync(request, ct); }
        catch (HttpRequestException) { throw new IOException("Nie można połączyć się z " + settings.Provider + ". Sprawdź endpoint i połączenie."); }
        using (response)
        {
            // Do not copy error bodies/headers: a gateway can echo credentials or request images.
            if (!response.IsSuccessStatusCode)
                throw new IOException(settings.Provider + ": HTTP " + (int)response.StatusCode +
                    ". Sprawdź uprawnienia, model i responseFormat. Format nie jest zmieniany automatycznie.");
            var raw = await response.Content.ReadAsStringAsync(ct);
            return apiKey is null ? raw : raw.Replace(apiKey, "[REDACTED]", StringComparison.Ordinal);
        }
    }
}
