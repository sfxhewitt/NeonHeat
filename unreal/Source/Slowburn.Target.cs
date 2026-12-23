using UnrealBuildTool;

public class SlowburnTarget : TargetRules
{
	public SlowburnTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new[] { "SlowburnCore", "Slowburn" });
	}
}
