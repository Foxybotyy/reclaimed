#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ReclaimedAnimTools.generated.h"

class UAnimBlueprint;

/** Editor helpers for anim graph edits that neither Python nor the Blueprint DSL can make. */
UCLASS()
class UReclaimedAnimTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Splices "Slot(SlotName) -> Layered blend per bone (from BranchBone up)" in front of the AnimGraph output, so
	 * montages on that slot drive the upper body while the original graph keeps driving the legs. Registers the slot
	 * in the skeleton's DefaultGroup and recompiles. Does nothing if the slot node already exists.
	 */
	UFUNCTION(BlueprintCallable, Category = "Reclaimed|Anim")
	static FString AddUpperBodySlot(UAnimBlueprint* AnimBlueprint, FName SlotName, FName BranchBone);
};
