#include "SbBodyAnim.h"
#include "BonePose.h"

void FSbBodyProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
	Local = CastChecked<USbBodyAnim>(Instance)->Local;
}

bool FSbBodyProxy::Evaluate(FPoseContext& Output)
{
	Output.ResetToRefPose();
	if (Local.IsEmpty()) return true;
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
	{
		const int32 Mesh = Bones.MakeMeshPoseIndex(Bone).GetInt();
		if (Local.IsValidIndex(Mesh)) Output.Pose[Bone] = Local[Mesh];
	}
	return true;
}
