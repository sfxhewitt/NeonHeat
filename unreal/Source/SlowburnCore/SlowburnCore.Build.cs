using UnrealBuildTool;

// The game's own rules in plain C++17: no engine types, so the same files compile and are tested outside Unreal
// (see unreal/Tests).
public class SlowburnCore : ModuleRules
{
	public SlowburnCore(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.NoPCHs;
		bUseUnity = false;
		PublicDependencyModuleNames.Add("Core");
	}
}
