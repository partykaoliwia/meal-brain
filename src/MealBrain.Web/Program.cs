using System.Text;
using System.Text.Json;
using MealBrain.Catalog;
using MealBrain.Core;
using MealBrain.Web;

var builder = WebApplication.CreateBuilder(new WebApplicationOptions
{
    Args = args,
    WebRootPath = Path.Combine(AppContext.BaseDirectory, "wwwroot")
});
// This prototype serves the local collection only, on loopback.
var port = builder.Configuration.GetValue("port", 5187);
builder.WebHost.ConfigureKestrel(server => server.ListenLocalhost(port));
var catalogDirectory = RecipeCatalog.FindDirectory(builder.Configuration["data"]);
builder.Services.AddSingleton(new CatalogReader(catalogDirectory));
var app = builder.Build();

app.Use(async (context, next) =>
{
    context.Response.Headers.ContentSecurityPolicy = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    context.Response.Headers["Referrer-Policy"] = "no-referrer";
    if (context.Request.Path.StartsWithSegments("/api")) context.Response.Headers.CacheControl = "no-store";
    try { await next(); }
    catch (Exception ex) when (ex is IOException or InvalidDataException or UnauthorizedAccessException or JsonException)
    {
        app.Logger.LogError(ex, "Could not read the recipe collection");
        if (!context.Response.HasStarted)
        {
            context.Response.StatusCode = 503;
            await context.Response.WriteAsJsonAsync(new { message = "Nie udało się odczytać kolekcji. Sprawdź pliki przepisów i spróbuj ponownie." });
        }
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/api/recipes", (HttpRequest request, CatalogReader reader) =>
{
    try { return Results.Ok(CatalogView.Search(reader.Load(), request.Query)); }
    catch (ArgumentException ex) { return Results.BadRequest(new { message = ex.Message }); }
});

app.MapGet("/api/recipes/{id}", (string id, CatalogReader reader) =>
{
    var item = reader.Load().Find(id);
    return item is null ? Results.NotFound(new { message = "Nie ma takiego przepisu w kolekcji." }) : Results.Ok(CatalogView.Detail(item));
});

app.MapGet("/api/recipes/{id}/json", (string id, CatalogReader reader) =>
{
    var item = reader.Load().Find(id);
    return item is null ? Results.NotFound() : Results.File(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(item.Document, RecipeJson.Options)),
        "application/json; charset=utf-8", item.Id + ".json");
});

app.MapGet("/api/recipes/{id}/image", (string id, CatalogReader reader) =>
{
    var catalog = reader.Load();
    var item = catalog.Find(id);
    if (item?.Metadata.Source is not { Kind: "screenshot", ImagePath: { } imagePath }) return Results.NotFound();
    var repository = Directory.GetParent(catalog.Root)?.Parent?.FullName;
    if (repository is null) return Results.NotFound();
    var allowed = Path.GetFullPath(Path.Combine(repository, "evals", "s1-images-v1", "images"));
    var path = Path.GetFullPath(Path.Combine(repository, imagePath));
    // Never serve arbitrary local files from user-editable source metadata.
    if (!string.Equals(Path.GetDirectoryName(path), allowed, StringComparison.OrdinalIgnoreCase) || !File.Exists(path) ||
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0) return Results.NotFound();
    var extension = Path.GetExtension(path).ToLowerInvariant();
    if (extension is not (".png" or ".jpg" or ".jpeg")) return Results.NotFound();
    return Results.File(path, extension == ".png" ? "image/png" : "image/jpeg");
});

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.Lifetime.ApplicationStarted.Register(() => app.Logger.LogInformation("MealBrAIn: http://localhost:{Port} — zatrzymaj przez Ctrl+C", port));
app.Run();
