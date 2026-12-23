#include "SbBodyBuild.h"
#include "SbData.h"
#include "Slowburn.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Algo/Find.h"

namespace
{
	/** Left and right limbs share one description; the right one is mirrored across the body. */
	struct FPart
	{
		FName Bone, ParentBone;
		FString Key;
		bool bRight = false;
	};

	FVector Mirror(FVector V, bool bRight) { return bRight ? FVector(-V.X, V.Y, V.Z) : V; }

	/** Where a bone's head is in the bind pose. Bones have no rotation of their own there, so offsets simply add up. */
	FVector BindHead(const FReferenceSkeleton& Rig, int32 Bone)
	{
		FVector P = FVector::ZeroVector;
		for (int32 I = Bone; I != INDEX_NONE; I = Rig.GetParentIndex(I)) P += Rig.GetRefBonePose()[I].GetTranslation();
		return P;
	}
	FVector At(const FVector& V) { return Sb::FromCore(V.X, V.Y, V.Z); }
	FVector Dir(const FVector& V) { return Sb::DirFromCore(V.X, V.Y, V.Z); }
}

UPhysicsAsset* SbBodyBuild::Make(UObject* Outer, USkeletalMesh* Mesh)
{
	FSbData& D = FSbData::Get();
	const TSharedPtr<FJsonObject> Parts = D.Obj(TEXT("physics.parts")), Joints = D.Obj(TEXT("physics.joints"));
	if (!Mesh || !Parts.IsValid() || !Joints.IsValid()) return nullptr;
	const FReferenceSkeleton& Rig = Mesh->GetRefSkeleton();
	const float Total = D.Num(TEXT("physics.body.mass"), 75.f);

	UPhysicsAsset* PA = NewObject<UPhysicsAsset>(Outer, NAME_None, RF_Transient);
	TMap<FString, FPart> Built;
	// Parents first: the file lists them in that order.
	for (const TCHAR* Name : {TEXT("pelvis"), TEXT("abdomen"), TEXT("chest"), TEXT("head"), TEXT("uarm"), TEXT("farm"), TEXT("thigh"), TEXT("calf"), TEXT("foot")})
	{
		const TSharedPtr<FJsonObject>* Row = nullptr;
		if (!Parts->TryGetObjectField(Name, Row)) continue;
		const TSharedPtr<FJsonObject>& O = *Row;
		bool bSided = false;
		O->TryGetBoolField(TEXT("side"), bSided);
		FString Bone = O->GetStringField(TEXT("bone")), Parent;
		O->TryGetStringField(TEXT("parent"), Parent);
		for (int32 S = 0; S < (bSided ? 2 : 1); S++)
		{
			const bool bRight = S == 1;
			const FString Suffix = bSided ? (bRight ? TEXT("_r") : TEXT("_l")) : TEXT("");
			const FName BoneName(*(Bone + Suffix));
			const int32 Index = Rig.FindBoneIndex(BoneName);
			if (Index == INDEX_NONE)
			{
				UE_LOG(LogSb, Warning, TEXT("Ragdoll: no bone %s"), *BoneName.ToString());
				continue;
			}
			const FVector Head = BindHead(Rig, Index);
			USkeletalBodySetup* B = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transient);
			B->BoneName = BoneName;
			B->CollisionTraceFlag = CTF_UseSimpleAsComplex;
			B->PhysicsType = PhysType_Default;
			B->CollisionReponse = EBodyCollisionResponse::BodyCollision_Enabled;
			FString Shape = O->GetStringField(TEXT("shape"));
			if (Shape == TEXT("box"))
			{
				const FVector Half = FSbData::Vec(O, TEXT("size")), C = At(Mirror(FSbData::Vec(O, TEXT("at")), bRight)) - Head;
				FKBoxElem Box(Half.X * 200.0, Half.Z * 200.0, Half.Y * 200.0);
				Box.Center = C;
				B->AggGeom.BoxElems.Add(Box);
			}
			else
			{
				const FVector A = At(Mirror(FSbData::Vec(O, TEXT("from")), bRight)) - Head, C = At(Mirror(FSbData::Vec(O, TEXT("to")), bRight)) - Head;
				FKSphylElem Cap(static_cast<float>(O->GetNumberField(TEXT("radius"))) * 100.f, static_cast<float>((C - A).Size()));
				Cap.Center = (A + C) * 0.5;
				Cap.Rotation = FRotationMatrix::MakeFromZ((C - A).GetSafeNormal()).Rotator();
				B->AggGeom.SphylElems.Add(Cap);
			}
			FBodyInstance& Body = B->DefaultInstance;
			Body.SetMassOverride(static_cast<float>(O->GetNumberField(TEXT("mass"))) * Total, true);
			Body.LinearDamping = D.Num(TEXT("physics.body.linearDrag"), 0.03f);
			Body.AngularDamping = D.Num(TEXT("physics.body.angularDrag"), 0.35f);
			// Small hands and feet on heavy limbs shake unless their inertia is evened out.
			Body.InertiaTensorScale = FVector(D.Num(TEXT("physics.body.inertia"), 1.3f));
			Body.PositionSolverIterationCount = 12;
			Body.VelocitySolverIterationCount = 4;
			B->CreatePhysicsMeshes();
			PA->SkeletalBodySetups.Add(B);

			FPart P;
			P.Bone = BoneName;
			P.Key = Name;
			P.bRight = bRight;
			const FString Id = FString(Name) + Suffix;
			if (!Parent.IsEmpty())
			{
				const FPart* Up = Built.Find(Parent + Suffix);
				if (!Up) Up = Built.Find(Parent);
				const TSharedPtr<FJsonObject>* JointRow = nullptr;
				if (Up && Joints->TryGetObjectField(Name, JointRow))
				{
					P.ParentBone = Up->Bone;
					const TSharedPtr<FJsonObject>& J = *JointRow;
					const FVector Pin = At(Mirror(FSbData::Vec(J, TEXT("at")), bRight));
					// Mirroring a rotation axis: the part across the mirror keeps its sign, the parts along it flip.
					const auto Axis = [&J, bRight](const TCHAR* Key)
					{
						const FVector V = FSbData::Vec(J, Key, FVector(1, 0, 0));
						return Dir(bRight ? FVector(V.X, -V.Y, -V.Z) : V).GetSafeNormal();
					};
					const FVector Twist = Axis(TEXT("twistAxis")), Plane = Axis(TEXT("planeAxis"));
					const FVector2D Range = FSbData::Pair(J, TEXT("twist"), FVector2D(-30, 30));
					const double Mid = FMath::DegreesToRadians((Range.X + Range.Y) * 0.5), HalfTwist = (Range.Y - Range.X) * 0.5;
					const FQuat Frame = FRotationMatrix::MakeFromXZ(Twist, Plane).ToQuat();
					// Turning about an axis reverses when the axes are re-ordered, so the middle of the range is turned the other way.
					const FQuat Middle(Twist, -Mid);

					UPhysicsConstraintTemplate* T = NewObject<UPhysicsConstraintTemplate>(PA, NAME_None, RF_Transient);
					FConstraintInstance& C = T->DefaultInstance;
					C.JointName = BoneName;
					C.ConstraintBone1 = BoneName;
					C.ConstraintBone2 = P.ParentBone;
					C.SetRefFrame(EConstraintFrame::Frame1, FTransform(Frame, Pin - Head));
					C.SetRefFrame(EConstraintFrame::Frame2, FTransform(Middle * Frame, Pin - BindHead(Rig, Rig.FindBoneIndex(P.ParentBone))));
					C.SetLinearXMotion(LCM_Locked);
					C.SetLinearYMotion(LCM_Locked);
					C.SetLinearZMotion(LCM_Locked);
					C.SetAngularTwistLimit(ACM_Limited, HalfTwist);
					// Swing 1 turns about the frame's Z (the plane axis), swing 2 about its Y.
					C.SetAngularSwing1Limit(ACM_Limited, static_cast<float>(J->GetNumberField(TEXT("normal"))));
					C.SetAngularSwing2Limit(ACM_Limited, static_cast<float>(J->GetNumberField(TEXT("plane"))));
					C.ProfileInstance.TwistLimit.bSoftConstraint = false;
					C.ProfileInstance.ConeLimit.bSoftConstraint = false;
					C.ProfileInstance.bDisableCollision = true;
					C.ProfileInstance.bEnableProjection = true;
					C.ProfileInstance.ProjectionLinearAlpha = 0.6f;
					C.ProfileInstance.ProjectionAngularAlpha = 0.3f;
					C.SetAngularDriveMode(EAngularDriveMode::SLERP);
					T->SetDefaultProfile(C);
					PA->ConstraintSetup.Add(T);
				}
			}
			Built.Add(Id, P);
		}
	}
	PA->UpdateBodySetupIndexMap();
	PA->UpdateBoundsBodiesArray();
	// Neighbours may overlap a little by design.
	for (int32 A = 0; A < PA->SkeletalBodySetups.Num(); A++)
		for (int32 B = A + 1; B < PA->SkeletalBodySetups.Num(); B++)
		{
			const FName NameA = PA->SkeletalBodySetups[A]->BoneName, NameB = PA->SkeletalBodySetups[B]->BoneName;
			const FName Trunk[] = {TEXT("hips"), TEXT("spine2"), TEXT("spine3")};
			const bool bA = Algo::Find(Trunk, NameA) != nullptr, bB = Algo::Find(Trunk, NameB) != nullptr;
			if (bA && bB) PA->DisableCollision(A, B);
		}
	return PA;
}
