using MealBrain.ModelLab.Recipes;
using MealBrain.Catalog;

// Sprawdzenia narzędzi Etapu 3 bez modelu: błędy wracają jako tekst, szkic nie ulega zniszczeniu.
static class DraftToolsChecks
{
    public static void Run()
    {
        static void Check(bool condition, string message)
        {
            if (!condition) throw new Exception(message);
        }
        var prefix = Path.Combine(AppContext.BaseDirectory, "extraction-check-v2", "extract-002");
        var session = new DraftSession(RecipeJson.Parse(File.ReadAllText(prefix + ".draft.json")), File.ReadAllText(prefix + ".source.txt"));
        var consent = false;
        var root = Path.Combine(Path.GetTempPath(), "mealbrain-store-" + Guid.NewGuid().ToString("N"));
        var store = new LocalRecipeStore(root);
        var tools = new DraftTools(session, _ => consent, () => "test", store);

        Check(tools.GetDraft().Contains("[BRAK ILOŚCI]"), "get_draft nie pokazuje braku ilości.");
        var rev = session.Revision;
        foreach (var bad in new[] { tools.SetIngredientAmount("i2", text: "tyle co zwykle"), tools.SetIngredientAmount("i2", value: 0, unit: "g"),
            tools.SetIngredientAmount("i2", value: 100), tools.SetIngredientAmount("i2", value: 100, unit: "kilogramoidy"),
            tools.SetIngredientAmount("i99", value: 100, unit: "g"), tools.SetTime("total", -5), tools.SetTime("nope", 5) })
            Check(bad.StartsWith("BŁĄD"), "Błędne wywołanie nie zwróciło BŁĄD: " + bad);
        Check(session.Revision == rev, "Odrzucone wywołanie zmieniło rewizję.");

        Check(tools.SaveRecipe().StartsWith("BŁĄD"), "Zapisano niekompletny szkic.");
        Check(tools.SetIngredientAmount("i2", value: 100, unit: "g").StartsWith("OK"), "Odrzucono poprawną ilość.");
        Check(tools.SetIngredientAmount("i3", text: "do smaku").StartsWith("OK"), "Odrzucono „do smaku”.");
        Check(tools.SetServings(0).StartsWith("BŁĄD"), "Przyjęto 0 porcji.");
        Check(tools.SetServings(2).StartsWith("OK"), "Nie ustawiono porcji.");
        Check(tools.AddIngredient("sól", 1, "łyżeczka").StartsWith("OK"), "Nie dodano składnika.");
        Check(tools.AddIngredient("Sól", 1, "łyżeczka").StartsWith("BŁĄD"), "Dodano duplikat.");
        Check(tools.RemoveIngredient("i4").StartsWith("OK"), "Nie usunięto składnika.");
        Check(tools.SetTime("total", 10).StartsWith("OK"), "Nie ustawiono czasu.");
        Check(session.State == DraftState.ReadyForReview, $"Oczekiwano ReadyForReview, jest {session.State}.");
        Check(tools.SaveRecipe().StartsWith("ODMOWA") && session.ApprovedRevision is null, "Zapis bez zgody.");
        var race = new DraftTools(session, _ => session.SetServings(3, "zmiana").Applied, () => "test", store);
        Check(race.SaveRecipe().StartsWith("BŁĄD") && !Directory.Exists(root), "Zapisano inną wersję niż pokazana.");
        consent = true;
        var savedRevision = session.Revision;
        Check(tools.SaveRecipe().StartsWith("OK") && session.State == DraftState.Approved, "Zapis ze zgodą nie zadziałał.");
        var id = store.Save(session, savedRevision);
        var file = Directory.GetFiles(Path.Combine(root, "local")).Single();
        Check(Path.GetFileNameWithoutExtension(file) == id, "Ponowna próba zdublowała zapis.");
        var before = File.ReadAllText(file);
        tools.SetServings(4);
        try { store.Save(session, savedRevision); throw new Exception("Stara zgoda obejmuje nową wersję."); }
        catch (InvalidOperationException) { }
        Check(File.ReadAllText(file) == before && tools.SaveRecipe().StartsWith("OK"), "Utracono zatwierdzoną wersję.");
        Check(Directory.GetFiles(Path.Combine(root, "local")).Length == 2, "Brak nowej wersji.");
        var draft = DraftFiles.Load(prefix + ".draft.json");
        Check(draft.OriginalText == session.OriginalText, "Utracono źródło S3.");
        var image = Path.Combine(root, "draft.json");
        File.WriteAllText(image, System.Text.Json.JsonSerializer.Serialize(session.Document, RecipeJson.Options));
        File.WriteAllText(Path.Combine(root, "transcription.json"), """{"text":"tekst OCR"}""");
        Check(DraftFiles.Load(image) is { SourceKind: "ocr", OriginalText: "tekst OCR" }, "Utracono transkrypcję S1.");
        File.Delete(Path.Combine(root, "transcription.json"));
        File.WriteAllText(Path.Combine(root, "source.json"), "{\"image_sha256\":\"" + new string('A', 64) + "\"}");
        var direct = DraftFiles.Load(image);
        Check(direct.SourceKind == "image" && direct.OpenReviewIssues.Length > 0 &&
            !direct.Approve(direct.Revision, "test").Applied, "Obraz wymaga sprawdzenia cytatów.");
        Directory.Delete(root, true);
        Console.WriteLine("OK: narzędzia, import S1 i S3, odmowa, zmiana wersji i ponowienie zapisu.");
    }
}
