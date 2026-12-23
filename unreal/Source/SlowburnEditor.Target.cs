using UnrealBuildTool;

public class SlowburnEditorTarget : TargetRules
{
	public SlowburnEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new[] { "SlowburnCore", "Slowburn" });
	}
}
