using UnrealBuildTool;

public class ReclaimedTarget : TargetRules
{
	public ReclaimedTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Reclaimed");
	}
}
