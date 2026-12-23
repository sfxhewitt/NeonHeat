#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "SbBodyAnim.generated.h"

/** Hands the pose worked out by the animation core to Unreal's skeleton: one local transform for each bone of the mesh. */
struct FSbBodyProxy : public FAnimInstanceProxy
{
	explicit FSbBodyProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	TArray<FTransform> Local;
};

UCLASS(Transient, NotBlueprintable)
class SLOWBURN_API USbBodyAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** Indexed by the mesh's own bone order, relative to each parent. Empty: bind pose. */
	TArray<FTransform> Local;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FSbBodyProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
};
