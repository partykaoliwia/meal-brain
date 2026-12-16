using Microsoft.Extensions.AI;
using OllamaSharp;
using MealBrain.Catalog;

namespace MealBrain.ModelLab.Recipes;

// Rozmowa na szkicu z tool callingiem (lab 04): UseFunctionInvocation obsługuje cykl narzędzi.
public static class DraftToolConsole
{
    private static readonly Dictionary<string, int> Cases = new() { ["ryz"] = 1, ["ogorki"] = 2, ["kanapki"] = 3, ["sos"] = 6 };

    public const string PcssEndpoint = "https://llm.hpc.psnc.pl/v1";

    // Użycie: --tools [model] [--provider ollama|pcss] [--endpoint url]. PCSS: klucz w zmiennej PCSS_API_KEY.
    public static async Task<int> RunAsync(string[] args)
    {
        string? model = null, provider = "ollama", endpoint = null;
        for (var i = 0; i < args.Length; i++)
        {
            if (args[i] == "--provider" && i + 1 < args.Length) provider = args[++i];
            else if (args[i] == "--endpoint" && i + 1 < args.Length) endpoint = args[++i];
            else model ??= args[i];
        }
        if (provider is not ("ollama" or "pcss")) { Console.WriteLine("Nieznany provider. Dostępne: ollama, pcss."); return 1; }
        var prompt = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "draft-tools-prompt-v1.txt"));
        // Domyślny timeout HttpClient (100 s) jest za krótki przy pierwszym ładowaniu modelu.
        using var http = new HttpClient { BaseAddress = new Uri("http://localhost:11434"), Timeout = TimeSpan.FromMinutes(10) };
        IChatClient inner;
        if (provider == "pcss")
        {
            var key = Environment.GetEnvironmentVariable("PCSS_API_KEY");
            if (string.IsNullOrWhiteSpace(key))
            {
                Console.WriteLine("Brak zmiennej środowiskowej PCSS_API_KEY w tym procesie. Ustaw ją w tym samym oknie PowerShell, z którego uruchamiasz program.");
                return 1;
            }
            model ??= "DeepSeek-V3.1";
            var client = new OpenAI.OpenAIClient(new System.ClientModel.ApiKeyCredential(key),
                new OpenAI.OpenAIClientOptions { Endpoint = new Uri(endpoint ?? PcssEndpoint), NetworkTimeout = TimeSpan.FromMinutes(5) });
            inner = client.GetChatClient(model).AsIChatClient();
        }
        else
        {
            model ??= "gemma4:12b";
            inner = new OllamaApiClient(http, model);
        }
        Console.WriteLine($"Provider: {provider}, model: {model}");
        IChatClient chat = new ChatClientBuilder(inner).UseFunctionInvocation().Build();
        var options = new ChatOptions { Temperature = 0 };

        DraftSession? session = null;
        DraftTools? tools = null;
        var history = new List<ChatMessage>();
        var lastUser = "";
        var store = new LocalRecipeStore(RecipeCatalog.FindDirectory());

        Console.WriteLine($"Rozmowa z narzędziami, model {model}. Komendy: /case ryz|ogorki|kanapki|sos, /load <plik>, /show, /review N, /save, /history, /exit.");
        while (true)
        {
            Console.Write("> ");
            var line = Console.ReadLine()?.Trim();
            if (line is null || line == "/exit") break;
            if (line.Length == 0) continue;
            if (line.StartsWith("/case") || line.StartsWith("/load "))
            {
                if (line.StartsWith("/case"))
                {
                    if (!Cases.TryGetValue(line[5..].Trim(), out var file)) { Console.WriteLine("Dostępne: " + string.Join(", ", Cases.Keys)); continue; }
                    line = "/load " + Path.Combine(AppContext.BaseDirectory, "drafts", $"extract-{file:000}.draft.json");
                }
                var draft = DraftFiles.TryOpen(line);
                if (draft is null) { session = null; tools = null; continue; }
                session = draft;
                tools = new DraftTools(draft, revision => DraftFiles.Confirm(draft, revision, Console.In), () => lastUser, store);
                options.Tools = tools.Create();
                history = [new(ChatRole.System, prompt)];
                Console.WriteLine($"Źródło:\n{draft.OriginalText.Trim()}\n");
                DraftConsole.Print(session);
                continue;
            }
            if (session is null || tools is null) { Console.WriteLine("Najpierw: /case ogorki"); continue; }
            if (line == "/show") { DraftConsole.Print(session); continue; }
            if (line == "/save") { Console.WriteLine(tools.SaveRecipe()); continue; }
            if (line.StartsWith("/review")) { DraftFiles.Review(session, line); continue; }
            if (line == "/history")
            {
                foreach (var h in session.History) Console.WriteLine($"  r{h.Revision} {h.Operation} {h.Target}: {h.OldValue ?? "-"} → {h.NewValue ?? "-"}");
                continue;
            }

            lastUser = line;
            history.Add(new(ChatRole.User, line));
            var traceStart = tools.Trace.Count;
            try
            {
                var response = await chat.GetResponseAsync(history, options);
                history.AddMessages(response);
                foreach (var t in tools.Trace.Skip(traceStart)) Console.WriteLine("  [tool] " + t.Replace("\n", "\n         "));
                Console.WriteLine("Asystent: " + response.Text);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or InvalidOperationException)
            {
                Console.WriteLine($"Błąd modelu: {ex.Message}. Sprawdź wykonane operacje przez /show i /history.");
                foreach (var t in tools.Trace.Skip(traceStart)) Console.WriteLine("  [tool] " + t);
                history.RemoveAt(history.Count - 1);
            }
        }
        return 0;
    }

}
