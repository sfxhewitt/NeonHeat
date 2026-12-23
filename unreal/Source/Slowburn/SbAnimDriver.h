#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USbBodyAnim;

/** What a body is doing this frame, in Unreal's units: centimetres and degrees, on the actor's own clock. */
struct FSbAnimIn
{
	float Dt = 0.f;
	FVector Feet = FVector::ZeroVector;
	FVector Velocity = FVector::ZeroVector;
	FVector DiveDir = FVector::ForwardVector;
	float Yaw = 0.f, AimYaw = 0.f, AimPitch = 0.f;
	/** 0..1: guns up. */
	float Aiming = 0.f;
	float Crouch = 0.f;
	/** 0 at take-off, 1 at touch-down. */
	float DiveT = 0.f;
	bool bGrounded = true;
	FName Weapon;
};

/** Runs the engine-independent animation core for one body and shows the result on its skeletal mesh. */
class FSbAnimDriver
{
public:
	FSbAnimDriver();
	~FSbAnimDriver();

	/** BodyId names a character file ("runner", "scrapper"). The mesh must sit at the feet with no rotation. */
	void Init(USkeletalMeshComponent* InMesh, const FString& BodyId, uint32 Seed);
	void Update(const FSbAnimIn& In);
	void Play(const TCHAR* Action, float Speed = 1.f, bool bFaceUp = false);
	FString Action() const;
	/** Side: -1 left, 1 right, 0 both hands on one gun. */
	void Recoil(float Strength, int32 Side);
	void StartReload(float Seconds);
	void Flinch(FName Bone, const FVector& Dir, float Power);
	/** Where a gun sits in a hand: +Y down the barrel, +Z up. */
	FTransform Socket(bool bLeft) const;
	FVector Bone(FName Name) const;
	/** While physics has the body: a pose for the joint motors to strain towards, so it flails and folds instead of hanging. */
	void Act(float Age, bool bAirborne, float Speed, float Spin, float Seed);

	/** Tint the body's own light and flash it on a hit. */
	class UMaterialInstanceDynamic* Skin = nullptr;

private:
	struct FCore;
	TUniquePtr<FCore> Core;
	USkeletalMeshComponent* Mesh = nullptr;
	void Show();
};
