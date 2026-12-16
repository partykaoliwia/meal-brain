namespace MealBrain.ModelLab.Recipes;

public static class ImageCommands
{
    public static bool Handles(string command) => command is "--extract-image" or "--image-suite" or
        "--check-image-suite" or "--freeze-image-suite" or "--import-image" or "--import-suite" or
        "--freeze-import" or "--import-models";

    public static async Task<int> RunAsync(string[] args)
    {
        try
        {
            if (args is ["--import-image", var config, var imagePath])
                return await ImageImportConsole.RunAsync(config, imagePath, false);
            if (args is ["--import-suite", var suiteConfig, var suitePath])
                return await ImageImportConsole.RunAsync(suiteConfig, suitePath, true);
            if (args is ["--freeze-import", var freezeConfig, var freezeSuite])
            {
                Console.WriteLine("Zamrożono: " + ImageImportConsole.Freeze(freezeConfig, freezeSuite));
                return 0;
            }
            if (args is ["--import-models", var modelsConfig])
                return await ImageImportConsole.ListModelsAsync(modelsConfig);
            if (args is ["--extract-image", var model, var image])
                return await ImageExtractionConsole.RunAsync(model, image, false);
            if (args is ["--image-suite", var suiteModel, var manifest])
                return await ImageExtractionConsole.RunAsync(suiteModel, manifest, true);
            if (args.Length == 2 && args[0] is "--check-image-suite" or "--freeze-image-suite")
                return ImageExtractionConsole.Prepare(args[0], args[1]);
            Console.Error.WriteLine("S1: --extract-image <model> <obraz.png/jpg> | --image-suite <model> <suite.json> | --check-image-suite <suite.json> | --freeze-image-suite <suite.json>");
            Console.Error.WriteLine("S1 v2: --import-image <config.json> <obraz> | --import-suite <config.json> <suite.json> | --freeze-import <config.json> <suite.json> | --import-models <config.json>");
            return 1;
        }
        catch (Exception ex) when (ImageImportConsole.ExpectedError(ex))
        {
            Console.Error.WriteLine("S1: " + ImageImportConsole.SafeError(ex));
            return 1;
        }
    }
}
