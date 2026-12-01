using UnrealBuildTool;

public class ReclaimedEditorTarget : TargetRules
{
	public ReclaimedEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "Reclaimed", "ReclaimedEditor" });
	}
}
