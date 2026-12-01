#include "ReclaimedAnimTools.h"

#include "Animation/AnimBlueprint.h"
#include "Animation/Skeleton.h"
#include "AnimGraphNode_LayeredBoneBlend.h"
#include "AnimGraphNode_Root.h"
#include "AnimGraphNode_Slot.h"
#include "EdGraph/EdGraph.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"

FString UReclaimedAnimTools::AddUpperBodySlot(UAnimBlueprint* AnimBlueprint, FName SlotName, FName BranchBone)
{
	if (!AnimBlueprint)
	{
		return TEXT("no anim blueprint");
	}
	UEdGraph* Graph = nullptr;
	for (UEdGraph* G : AnimBlueprint->FunctionGraphs)
	{
		if (G && G->GetFName() == TEXT("AnimGraph"))
		{
			Graph = G;
		}
	}
	if (!Graph)
	{
		return TEXT("no AnimGraph");
	}
	UAnimGraphNode_Root* Root = nullptr;
	for (UEdGraphNode* N : Graph->Nodes)
	{
		if (UAnimGraphNode_Slot* S = Cast<UAnimGraphNode_Slot>(N))
		{
			if (S->Node.SlotName == SlotName)
			{
				return TEXT("slot already present");
			}
		}
		if (UAnimGraphNode_Root* R = Cast<UAnimGraphNode_Root>(N))
		{
			Root = R;
		}
	}
	UEdGraphPin* Result = Root ? Root->FindPin(TEXT("Result")) : nullptr;
	if (!Result || Result->LinkedTo.Num() == 0)
	{
		return TEXT("output pose not connected");
	}
	UEdGraphPin* Source = Result->LinkedTo[0];

	Graph->Modify();
	FGraphNodeCreator<UAnimGraphNode_Slot> SlotCreator(*Graph);
	UAnimGraphNode_Slot* Slot = SlotCreator.CreateNode();
	Slot->Node.SlotName = SlotName;
	Slot->NodePosX = Root->NodePosX - 520;
	Slot->NodePosY = Root->NodePosY + 220;
	SlotCreator.Finalize();

	FGraphNodeCreator<UAnimGraphNode_LayeredBoneBlend> BlendCreator(*Graph);
	UAnimGraphNode_LayeredBoneBlend* Blend = BlendCreator.CreateNode();
	Blend->Node.bMeshSpaceRotationBlend = true;
	if (Blend->Node.LayerSetup.Num() == 0)
	{
		Blend->Node.LayerSetup.AddDefaulted();
	}
	FBranchFilter Filter;
	Filter.BoneName = BranchBone;
	Filter.BlendDepth = 0;
	Blend->Node.LayerSetup[0].BranchFilters.Add(Filter);
	Blend->NodePosX = Root->NodePosX - 260;
	Blend->NodePosY = Root->NodePosY;
	BlendCreator.Finalize();

	UEdGraphPin* BlendBase = Blend->FindPin(TEXT("BasePose"));
	UEdGraphPin* BlendLayer = Blend->FindPin(TEXT("BlendPoses_0"));
	UEdGraphPin* BlendOut = Blend->FindPin(TEXT("Pose"), EGPD_Output);
	UEdGraphPin* SlotIn = Slot->FindPin(TEXT("Source"));
	UEdGraphPin* SlotOut = Slot->FindPin(TEXT("Pose"), EGPD_Output);
	if (!BlendBase || !BlendLayer || !BlendOut || !SlotIn || !SlotOut)
	{
		return TEXT("unexpected pin names");
	}
	Source->BreakLinkTo(Result);
	Source->MakeLinkTo(BlendBase);
	Source->MakeLinkTo(SlotIn);
	SlotOut->MakeLinkTo(BlendLayer);
	BlendOut->MakeLinkTo(Result);

	if (USkeleton* Skeleton = AnimBlueprint->TargetSkeleton)
	{
		Skeleton->Modify();
		Skeleton->SetSlotGroupName(SlotName, FAnimSlotGroup::DefaultGroupName);
	}
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(AnimBlueprint);
	FKismetEditorUtilities::CompileBlueprint(AnimBlueprint);
	return TEXT("added");
}
