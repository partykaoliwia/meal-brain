using System.Text.Json;
using MealBrain.Catalog;
using MealBrain.Core;

var catalog = RecipeCatalog.Load(RecipeCatalog.FindDirectory(), includeLocal: false);
var checks = 0;
void Check(bool ok, string name)
{
    if (!ok) throw new InvalidOperationException("FAIL: " + name);
    checks++;
}
string[] Search(string query) => catalog.Search(CatalogQuery.Parse(query)).Select(r => r.Id).ToArray();
Check(catalog.Recipes.Count == 20, "20 unique recipes");
Check(catalog.Recipes.Count(r => r.Metadata.Source.Kind == "web") == 15, "15 attributed web recipes");
Check(catalog.Recipes.Count(r => r.Metadata.Source.Kind == "screenshot") == 5, "5 actual recipes from images, no recipe invented from S1-005");
Check(catalog.Recipes.All(r => r.Validation.Errors.Length == 0), "all drafts satisfy the shared contract");
Check(catalog.Recipes.All(r => r.Metadata.Review.Status == "pending-user-review"), "seed data are not presented as user approved");
Check(catalog.Recipes.Where(r => r.IsDemo).Select(r => r.Id).SequenceEqual(["R006","R008","R011"]), "three source-checked demo recipes");
var bars = catalog.Find("R001")!.Recipe;
var oil = bars.Ingredients.Single(i => i.Name == "coconut oil");
Check(oil.Amount.Value == .25m && oil.Amount.Unit is null && bars.Steps.Length == 0, "source oil unit and missing preparation preserved");
Check(catalog.Find("R002")!.Recipe.Ingredients.Length == 10, "four spices from pasta steps retained");
Check(catalog.Find("R004")!.Recipe.Ingredients.Where(i => i.Name!.StartsWith("skyr")).Sum(i => i.Amount.Value) == 170, "both skyr quantities preserved");
Check(catalog.Find("R005")!.Recipe.Ingredients.Where(i => i.Name == "mąka").Sum(i => i.Amount.Value) == 63, "flour 60g plus approximately 3g retained");
Check(Search("kurczak").Order().SequenceEqual(new[] {"R006","R008","R014"}), "ingredient alias finds three chicken recipes");
Check(Search("znajdź coś z kurczakiem mniej niż godzinę").SequenceEqual(new[] {"R008","R006"}), "Polish request combines chicken and strict time");
Check(Search("z kurczakiem poniżej 1 godziny").SequenceEqual(Search("z kurczakiem mniej niz 60 minut")), "accented and unaccented hour limits agree");
Check(Search("z ryżem bez kurczaka do 40 minut").Length == 0, "negative ingredient filter combines with time");
Check(Search("bez kurczaka z ryzem do 40 minut").Length == 0, "ingredient clause order does not change exclusion");
Check(!Search("mniej niż godzinę").Contains("R013"), "overnight oats use elapsed time, not five active minutes");
Check(!Search("mniej niż godzinę").Contains("R014"), "slow cooker recipe is not treated as a quick meal");
Check(!Search("do 60 minut").Contains("R002"), "cooking time is not substituted for missing total time");
Check(catalog.Find("R017")!.Recipe.Ingredients[0].Amount is { Kind: "range", Min: 1, Max: 1.25m }, "tomato source range not collapsed");
Check(RecipePrinter.Quantity(oil.Amount).Contains("BRAK JEDNOSTKI"), "missing unit visible in human-readable output");
Check(RecipePrinter.Quantity(catalog.Find("R006")!.Recipe.Ingredients.Single(i => i.Name == "oliwa").Amount) == "2 łyżki", "units formatted in readable Polish");
using (var output = new StringWriter())
{
    Check(CatalogConsole.Run([], new StringReader("pokaż R001\nznajdź coś z kurczakiem mniej niż godzinę\nkoniec\n"), output) == 0 &&
          output.ToString().Contains("BRAK JEDNOSTKI") && output.ToString().Contains("Wyniki: 2"), "interactive catalogue flow without a model");
}
using (var output = new StringWriter())
    Check(CatalogConsole.Run(["szukaj", "około 30 minut"], TextReader.Null, output) == 1, "unsupported time condition does not silently run an unfiltered search");
using (var output = new StringWriter())
    Check(CatalogConsole.Run(["szukaj", "do 999999999999999999999999999999999 minut"], TextReader.Null, output) == 1, "out-of-range input handled as a user error");

// Synthetic fixture checks boundaries that are not represented by real seed
// recipes. It never changes the curated catalogue.
var fixture = Path.Combine(Environment.CurrentDirectory, "runs", "catalog-checks-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(fixture);
var template = catalog.Find("R006")!;
var entries = new List<CatalogIndexEntry>();
foreach (var (id, time) in new (string, MinuteRange?)[] {
    ("T60", new() {MinMinutes=60,MaxMinutes=60}), ("T65", new() {MinMinutes=50,MaxMinutes=65}), ("Tunknown",null) })
{
    var folder = Path.Combine(fixture, id);
    Directory.CreateDirectory(folder);
    entries.Add(new(id,id));
    File.WriteAllText(Path.Combine(folder,"metadata.json"), JsonSerializer.Serialize(template.Metadata with {Id=id,
        Source=template.Metadata.Source with {Kind="text",Url=null,ImagePath=null,SourceTextBasis="user-note"}},RecipeJson.Options));
    File.WriteAllText(Path.Combine(folder,"recipe.json"),JsonSerializer.Serialize(template.Document with {
        Recipe=template.Recipe with {Times=template.Recipe.Times with {Total=time}}},RecipeJson.Options));
    File.WriteAllText(Path.Combine(folder,"source.txt"),template.SourceText);
}
File.WriteAllText(Path.Combine(fixture,"index.json"),JsonSerializer.Serialize(new CatalogIndex(1,"test",entries.ToArray()),RecipeJson.Options));
var synthetic = RecipeCatalog.Load(fixture);
Check(!synthetic.Recipes.Any(r => r.IsDemo), "manual edits invalidate demo selection");
var session = new DraftSession(template.Document, template.SourceText);
foreach (var issue in session.OpenReviewIssues) session.AcknowledgeReviewIssue(issue, "test");
var store = new LocalRecipeStore(fixture);
try { store.Save(session, 1); Check(false, "unapproved save allowed"); }
catch (InvalidOperationException) { Check(true, "unapproved save blocked"); }
Check(session.Approve(1, "test").Applied, "approve demo copy for isolated check");
var savedId = store.Save(session, 1);
var reloaded = RecipeCatalog.Load(fixture);
Check(reloaded.Find(savedId) is { IsApproved: true, IsDemo: false, Metadata.Review.ApprovedRevision: 1 } saved &&
    saved.SourceText == template.SourceText && saved.Recipe.Title == template.Recipe.Title, "reopen approved snapshot");
Check(reloaded.Search(CatalogQuery.Parse("kurczak")).Any(r => r.Id == savedId), "search local records after reopening");
Check(RecipeCatalog.Load(fixture, includeLocal: false).Recipes.Count == 3, "seed is read only");
Check(synthetic.Search(CatalogQuery.Parse("mniej niż godzinę")).Count == 0, "strict below-60 excludes exactly 60, a range ending at 65, and unknown time");
Check(synthetic.Search(CatalogQuery.Parse("do godziny")).Single().Id == "T60", "up-to-60 includes exactly 60 and uses upper range bound");
File.WriteAllText(Path.Combine(fixture,"index.json"),JsonSerializer.Serialize(new CatalogIndex(1,"test",[new("escape","../outside")]),RecipeJson.Options));
try { RecipeCatalog.Load(fixture); Check(false,"traversal rejected"); }
catch (InvalidDataException) { Check(true,"traversal rejected"); }
Console.WriteLine($"OK: {checks} checks; catalogue, source pitfalls, filters, time boundaries, console and invalid inputs. No model/network calls.");
