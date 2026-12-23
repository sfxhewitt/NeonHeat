using UnrealBuildTool;

public class Slowburn : ModuleRules
{
	public Slowburn(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;
		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AIModule", "NavigationSystem", "GameplayTasks",
			"PhysicsCore", "Json", "Slate", "SlateCore", "UMG", "RenderCore", "RHI", "ApplicationCore", "SlowburnCore"
		});
	}
}
