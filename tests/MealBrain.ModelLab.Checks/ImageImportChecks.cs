using System.Net;
using System.Text.Json;
using MealBrain.ModelLab.Recipes;

static class ImageImportChecks
{
    public static async Task RunAsync()
    {
        static void Check(bool condition, string message)
        { if (!condition) throw new Exception("S1 v2: " + message); }
        static HttpResponseMessage Reply(object value) => new(HttpStatusCode.OK)
            { Content = new StringContent(JsonSerializer.Serialize(value)) };
        var prompts = ImageImportPrompts.Load();
        Check(ImageImportPrompts.Load("legacy").Schema == File.ReadAllText(ImageExtractionConsole.SchemaPath),
            "porównanie schematów nie korzysta z oryginalnego pliku v1.");
        var schema = JsonSerializer.Deserialize<JsonElement>(prompts.Schema);
        var variants = schema.GetProperty("$defs").GetProperty("amount").GetProperty("anyOf");
        var pcssSchema = JsonSerializer.Deserialize<JsonElement>(ImageImportPrompts.Load("pcss").Schema);
        Check(pcssSchema.GetProperty("$defs").GetProperty("amount").GetProperty("anyOf").GetArrayLength() == 4 &&
            !pcssSchema.GetRawText().Contains("\"exclusiveMinimum\""),
            "wariant PCSS nie zachowuje typów ilości lub zawiera niezgodne ograniczenie liczb.");
        Check(variants.GetArrayLength() == 4, "brak czterech wariantów ilości w schemacie.");
        foreach (var variant in variants.EnumerateArray())
        {
            var properties = variant.GetProperty("properties");
            var kind = properties.GetProperty("kind").GetProperty("enum")[0].GetString();
            foreach (var field in new[] { "value", "min", "max", "unit", "text" })
            {
                var active = kind switch
                { "exact" => field is "value" or "unit", "range" => field is "min" or "max" or "unit",
                    "text" => field == "text", _ => field == "unit" };
                Check(active || properties.GetProperty(field).GetProperty("type").GetString() == "null",
                    "nieużywane pole ilości nie jest wymuszone na null.");
            }
        }
        var settings = new ImageImportSettings("ollama", "http://localhost:11434/", "vision", "text", "ocr", new(), TextThink: false);
        var image = new RecipeImage([137, 80, 78, 71, 13, 10, 26, 10], ".png", "IMAGE_HASH");
        var documentText = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "recipe-draft-v1.example.json"));
        var expected = RecipeJson.Parse(documentText);
        var zeroAmount = expected with { Recipe = expected.Recipe! with { Ingredients =
            [expected.Recipe.Ingredients[0] with { Amount = new AmountDraft
                { Kind = "exact", Value = 0, Min = null, Max = null, Unit = "g", Text = null } }] } };
        Check(RecipeDraftValidator.Validate(zeroAmount).Status == "invalid_output",
            "obsługa PCSS dopuściła zerową ilość w walidatorze domenowym.");
        var transcription = string.Join("\n", expected.Recipe!.Ingredients.Select(x => x.SourceText)
            .Concat(expected.Recipe.Steps.Select(x => x.SourceText))
            .Concat(expected.Recipe.Conflicts.SelectMany(x => x.Candidates).Select(x => x.SourceText)));
        var requests = new List<JsonElement>();
        using var http = new HttpClient(new FakeHandler(async request =>
        {
            Check(request.RequestUri!.AbsolutePath == "/api/chat", "błędna trasa Ollamy.");
            var payload = JsonSerializer.Deserialize<JsonElement>(await request.Content!.ReadAsStringAsync());
            requests.Add(payload);
            var answer = requests.Count == 1 ? transcription : documentText;
            return Reply(new { message = new { content = answer }, done = true, done_reason = "stop" });
        }));
        var files = new Dictionary<string, string>();
        var pipeline = new ImageImportPipeline(new ImportModelClient(http, settings), settings, prompts,
            (name, value) => { files.Add(name, JsonSerializer.Serialize(value)); return Task.CompletedTask; });
        var result = await pipeline.ExtractAsync(image);
        Check(requests.Count == 2 && result.Transcription == transcription && result.VisualReviewRequired,
            "dwa etapy lub ręczna ocena obrazu zniknęły.");
        Check(result.Document is not null && result.Validation.Status != "invalid_output" && result.Validation.ReviewIssues.Length == 0,
            "nie użyto transkrypcji do kontroli cytatów.");
        Check(requests[0].GetProperty("messages")[1].TryGetProperty("images", out _) && !requests[0].TryGetProperty("format", out _),
            "OCR nie dostał obrazu lub został zmuszony do schematu RecipeDraft.");
        Check(!requests[1].GetProperty("messages")[1].TryGetProperty("images", out _) &&
            requests[1].GetProperty("messages")[1].GetProperty("content").GetString() == transcription &&
            requests[1].GetProperty("model").GetString() == "text" && !requests[1].GetProperty("think").GetBoolean(),
            "drugi etap nie używa samej transkrypcji i wybranego modelu tekstowego.");
        Check(files.ContainsKey("transcription.json") && files.Values.All(x => !x.Contains(Convert.ToBase64String(image.Bytes))),
            "brak transkrypcji lub wyciek base64 do logu.");
        await new ImportModelClient(http, settings with { VisionThink = false })
            .CompleteAsync(new("vision", "system", "user", image, schema));
        Check(!requests[2].GetProperty("think").GetBoolean(), "nie można wyłączyć rozumowania w modelu vision.");

        var pcss = settings with { Provider = "pcss", Endpoint = "https://llm.hpc.psnc.pl/", Pipeline = "direct" };
        var pcssRequests = new List<JsonElement>();
        using var pcssHttp = new HttpClient(new FakeHandler(async request =>
        {
            Check(request.Headers.Authorization?.ToString() == "Bearer TEST_SECRET_KEY", "brak nagłówka Bearer.");
            if (request.Method == HttpMethod.Get)
            {
                Check(request.RequestUri!.AbsolutePath == "/v1/models", "błędna trasa modeli PCSS.");
                return Reply(new { data = new[] { new { id = "account-specific-model" } } });
            }
            Check(request.RequestUri!.AbsolutePath == "/v1/chat/completions", "błędna trasa PCSS.");
            pcssRequests.Add(JsonSerializer.Deserialize<JsonElement>(await request.Content!.ReadAsStringAsync()));
            return Reply(new { choices = new[] { new { finish_reason = "stop", message = new { content = documentText } } },
                gateway_echo = "TEST_SECRET_KEY" });
        }));
        var pcssClient = new ImportModelClient(pcssHttp, pcss, "TEST_SECRET_KEY");
        var modelList = await pcssClient.InspectAsync();
        Check(modelList.GetProperty("data")[0].GetProperty("id").GetString() == "account-specific-model", "lista nie pochodzi z konta.");
        var answerPcss = await pcssClient.CompleteAsync(new("vision", "system", "user", image, schema));
        Check(!answerPcss.RawResponse.Contains("TEST_SECRET_KEY"), "klucz trafił do odpowiedzi zapisywanej w logu.");
        var p = pcssRequests.Single();
        var url = p.GetProperty("messages")[1].GetProperty("content")[1].GetProperty("image_url").GetProperty("url").GetString();
        Check(url == "data:image/png;base64," + Convert.ToBase64String(image.Bytes), "błędny transport obrazu PCSS.");
        Check(p.GetProperty("response_format").GetProperty("json_schema").GetProperty("strict").GetBoolean() &&
            !p.TryGetProperty("format", out _) && !p.TryGetProperty("options", out _) && !p.TryGetProperty("think", out _),
            "parametry Ollamy trafiły do PCSS.");
        await new ImportModelClient(pcssHttp, pcss with { ResponseFormat = "json_object" }, "TEST_SECRET_KEY")
            .CompleteAsync(new("text", "system", "user", Schema: schema));
        Check(pcssRequests[1].GetProperty("response_format").GetProperty("type").GetString() == "json_object" &&
            pcssRequests[1].GetProperty("messages")[1].GetProperty("content").ValueKind == JsonValueKind.String,
            "jawny tryb JSON lub tekstowy etap PCSS ma błędny format.");

        using var badHttp = new HttpClient(new FakeHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.BadRequest)
            { Content = new StringContent("TEST_SECRET_KEY base64 server echo") })));
        try
        {
            await new ImportModelClient(badHttp, pcss, "TEST_SECRET_KEY").CompleteAsync(new("vision", "system", "user", image, schema));
            throw new Exception("zaakceptowano HTTP 400");
        }
        catch (IOException ex) { Check(!ex.Message.Contains("TEST_SECRET_KEY"), "treść błędu ujawnia klucz."); }
        using var truncatedHttp = new HttpClient(new FakeHandler(_ => Task.FromResult(Reply(new
            { choices = new[] { new { finish_reason = "length", message = new { content = documentText } } } }))));
        try
        {
            await new ImportModelClient(truncatedHttp, pcss, "TEST_SECRET_KEY").CompleteAsync(new("vision", "system", "user"));
            throw new Exception("zaakceptowano ucięcie PCSS");
        }
        catch (IncompleteImportResponseException) { }

        // Reordered IDs must not cause false omissions; an added ingredient cannot silently disappear.
        var first = expected.Recipe.Ingredients[0];
        var changed = expected with { Recipe = expected.Recipe with { Ingredients =
            [first with { Id = "i99", Amount = first.Amount with { Value = 987m } },
             first with { Id = "i100", Name = "INVENTED", SourceText = "INVENTED" }] } };
        var metrics = ImageFieldMetrics.Compare(expected, changed, transcription);
        Check(metrics.MatchedIngredients.Length == 1 && metrics.MatchedIngredients[0].ActualId == "i99" &&
            !metrics.MatchedIngredients[0].AmountMatches && metrics.UnmatchedActual.Length == 1 &&
            metrics.UnmatchedExpected.Length == expected.Recipe.Ingredients.Length - 1 && metrics.Passed is null && metrics.ManualReviewRequired,
            "diagnostyka myli identyfikatory, ilości lub automatycznie nadaje pass.");

        // Run the real suite entry point against an isolated frozen dataset and fake model.
        var root = Path.Combine(Path.GetTempPath(), "mealbrain-import-check-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var configPath = Path.Combine(root, "config.json");
        var suitePath = Path.Combine(root, "suite.json");
        await File.WriteAllTextAsync(configPath, JsonSerializer.Serialize(settings with { Pipeline = "direct" }, RecipeJson.Options));
        await File.WriteAllBytesAsync(Path.Combine(root, "image.png"), image.Bytes);
        var reference = new ImageReference(true, "SECRET_GOLD " + transcription, RecipeDraftValidator.Validate(expected).Status,
            expected, ["SECRET_CHECK"], "https://invalid/SECRET_URL", null);
        await File.WriteAllTextAsync(Path.Combine(root, "reference.json"), JsonSerializer.Serialize(reference, RecipeJson.Options));
        var suite = new ImageEvaluationSuite("test-import", new(), [new("CASE-1", "image.png", "reference.json")]);
        await File.WriteAllTextAsync(suitePath, JsonSerializer.Serialize(suite, RecipeJson.Options));
        suite.Freeze(suitePath, File.ReadAllText(ImageExtractionConsole.PromptPath), File.ReadAllText(ImageExtractionConsole.SchemaPath));
        ImageImportConsole.Freeze(configPath, suitePath);
        using var runnerHttp = new HttpClient(new FakeHandler(async request =>
        {
            var body = request.Content is null ? "" : await request.Content.ReadAsStringAsync();
            Check(!body.Contains("SECRET_GOLD") && !body.Contains("SECRET_CHECK") && !body.Contains("SECRET_URL"), "wzorzec trafił do modelu.");
            return request.RequestUri!.AbsolutePath switch
            {
                "/api/tags" => Reply(new { models = Array.Empty<object>() }),
                "/api/show" => Reply(new { capabilities = new[] { "vision", "completion" } }),
                "/api/version" => Reply(new { version = "test" }),
                _ => Reply(new { message = new { content = documentText }, done = true, done_reason = "stop" })
            };
        }));
        var exit = await ImageImportConsole.RunAsync(configPath, suitePath, true, runnerHttp, Path.Combine(root, "runs"));
        var run = Directory.GetDirectories(Path.Combine(root, "runs")).Single();
        Check(exit == 0 && File.Exists(Path.Combine(run, "CASE-1", "metrics.json")) && File.Exists(Path.Combine(run, "protocol.json")),
            "brak wyników lub protokołu eksperymentu.");
        await File.AppendAllTextAsync(configPath, " ");
        try
        {
            await ImageImportConsole.RunAsync(configPath, suitePath, true, runnerHttp, Path.Combine(root, "runs"));
            throw new Exception("zaakceptowano zmienioną konfigurację po zamrożeniu");
        }
        catch (InvalidDataException) { }
        Console.WriteLine("OK: S1 v2 — warianty ilości, dwa etapy, transport PCSS, sekrety, ucięcia, diagnostyka i zamrożony eksperyment.");
    }
}
