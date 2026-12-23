#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "SbAnimDriver.h"
#include "SbRunner.generated.h"

class UCameraComponent;
class USbGuns;
class USbClock;

enum class ESbRunState : uint8 { Move, Dive, Slide, Recover, Down };

/** The Runner: legs, dive, health and the camera over their shoulder. Shooting lives in USbGuns. */
UCLASS()
class SLOWBURN_API ASbRunner : public ACharacter
{
	GENERATED_BODY()

public:
	ASbRunner(const FObjectInitializer& Init);
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Amount, const FDamageEvent& Event, AController* By, AActor* Causer) override;

	/* What the player wants, set every frame by the controller. */
	/** Stick or keys, relative to the camera: X right, Y forward. */
	FVector2D WantMove = FVector2D::ZeroVector;
	bool bWantFire = false;
	/** Turn WantMove into steps. Called by whoever is steering, before the body moves, so there is no frame of delay. */
	void Drive();
	void Look(float Yaw, float Pitch);
	/** Slow motion on or off. Nothing else. */
	void PressBurn();
	/** On the run this throws you into a dive; standing still it is a hop. */
	void PressJump() { JumpBuffer = JumpEarly; }

	void Respawn(const FVector& Feet, float Yaw);
	void Heal(float Amount);
	void Shake(float Amount) { ShakeT = FMath::Min(1.f, ShakeT + Amount); }
	/** Circle the last one down while time crawls. */
	void Finish(AActor* Subject);
	void NearMiss();

	FVector Feet() const;
	FVector Chest() const { return Anim.Bone(TEXT("spine3")); }
	bool IsUp() const { return State != ESbRunState::Down; }
	bool IsDiving() const { return State == ESbRunState::Dive; }
	ESbRunState GetState() const { return State; }
	float HealthShare() const { return Hp / MaxHp; }
	float GetHurt() const { return Hurt; }
	/** Where the crosshair points in the world, and whether that is somebody. */
	const FVector& GetAimPoint() const { return AimPoint; }
	bool IsOnFoe() const { return bOnFoe; }
	FRotator GetAim() const { return FRotator(AimPitch, AimYaw, 0.f); }

	FSbAnimDriver Anim;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USbGuns> Guns;

private:
	void Set(ESbRunState To);
	void Dive(const FVector& Dir);
	void SetLow(bool bLow);
	void Legs(float Dt);
	void Aim();
	void MoveCamera(float Dt);
	void OrbitCamera(float Dt);
	void DressCamera(float Burn, float Dt);
	float Clear(const FVector& From, const FVector& Dir, float Max) const;
	void Fall(const FVector& Dir);
	void OnSlowStart();
	void OnSlowSnap();

	UPROPERTY() TObjectPtr<USbClock> Clock;
	ESbRunState State = ESbRunState::Move;
	float StateT = 0.f, Flight = 0.75f, JumpBuffer = 0.f, SinceHurt = 99.f, Hurt = 0.f, Aiming = 0.f, StepRun = 0.f, Combat = 0.f;
	float Hp = 100.f, MaxHp = 100.f;
	float AimYaw = 0.f, AimPitch = 0.f;
	FVector DiveDir = FVector::ForwardVector, AimPoint = FVector::ZeroVector, Spin = FVector::ZeroVector;
	bool bOnFoe = false, bWasGrounded = true;

	/* Camera */
	FVector Pivot = FVector::ZeroVector, Focus = FVector::ZeroVector;
	float Dist = 275.f, Side = 56.f, Rise = 0.f, Sink = 0.f, Roll = 0.f, Fov = 80.f, ShakeT = 0.f, Kick = 0.f, OrbitAngle = 0.f, OrbitT = 0.f, OrbitLift = 80.f, Flash = 0.f;
	TWeakObjectPtr<AActor> Subject;

	/* Tuning, read once from feel.json */
	float RunSpeed = 530.f, RunFiring = 440.f, SlowRun = 560.f, TurnRate = 14.f, TurnAim = 26.f;
	float DiveSpeed = 740.f, DiveUp = 370.f, DiveGravity = 960.f, SlideDrag = 750.f, DiveDamage = 0.45f, RecoverT = 0.42f, JumpEarly = 0.14f, Gravity = 2200.f;
	float RegenDelay = 4.5f, RegenRate = 13.f, RegenCap = 0.62f;
	struct FCam { float Fov, BurnFov, DiveFov, Dist, BurnDist, DiveDist, Side, Up, DiveUp, PitchMin, PitchMax, Follow, FollowY, R, DiveRoll, Shake, TightDist, TightSide, TightLift, TightDive, TightDiveLift, DiveFloor, DiveFrame; };
	FCam Cam;

	friend class USbGuns;
};
