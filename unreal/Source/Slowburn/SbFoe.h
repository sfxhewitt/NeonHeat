#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "SbAnimDriver.h"
#include "SbData.h"
#include "SbFoe.generated.h"

class ASbDirector;
class ASbRunner;
class UPhysicsAsset;
class UStaticMeshComponent;

enum class ESbAct : uint8 { Spawn, Move, Hide, Windup, Fire, Rest, Stalk, Swing, Stagger, Down };

/**
 * Somebody who means the Runner harm, and, once hit hard enough, the star of the show.
 * Alive: a character that takes cover, leans out and shoots. Down: a full ragdoll whose joints still act,
 * which every further round pushes about, and which is hurled by everything banked when time snaps back.
 */
UCLASS()
class SLOWBURN_API ASbFoe : public ACharacter
{
	GENERATED_BODY()

public:
	ASbFoe(const FObjectInitializer& Init);
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual FVector GetTargetLocation(AActor* RequestedBy = nullptr) const override;

	/** Before spawning finishes. */
	void Setup(FName InType, ASbDirector* InDirector, int32 InSeed);
	void Struck(const FHitResult& Hit, const FVector& Dir, float Damage, const FSbGun& Gun, float Burn);
	void Blown(const FVector& From, const FVector& Dir, float Damage, float Push, float Lift);
	/** Hit by a body or a flying table. */
	void Bowled(const FVector& Velocity);

	bool IsUp() const { return Act != ESbAct::Down; }
	bool IsAirborne() const { return bAirborne; }
	float DownFor() const { return IsUp() ? 0.f : ActT; }
	const FSbFoeDef& GetDef() const { return Def; }
	FVector Feet() const;
	FString State() const;

	FSbAnimDriver Anim;
	/** Set by the director: only a few may shoot at once. */
	bool bToken = false, bWantsToken = false;

private:
	void Set(ESbAct To);
	void Think(float Dt);
	void Place();
	void Go(const FVector& To, float Speed);
	void Halt();
	bool Sees() const;
	void FireOne();
	void Punch();
	void Knock(const FVector& Dir, FName Bone, const FVector& At, float Push, float Lift, float Spin);
	void Push(FName Bone, const FVector& At, const FVector& Dir, float Push, float Lift, float Spin);
	void Tumble(float Dt);
	void Release();
	UFUNCTION() void OnBodyHit(UPrimitiveComponent* Mine, AActor* Other, UPrimitiveComponent* Theirs, FVector Impulse, const FHitResult& Hit);

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Gun;
	UPROPERTY() TObjectPtr<UPhysicsAsset> Bones;
	UPROPERTY() TObjectPtr<ASbDirector> Director;
	FName Type = TEXT("gunner");
	FSbFoeDef Def;
	FRandomStream Rng;
	ESbAct Act = ESbAct::Spawn;
	float CrouchNow = 0.f, Hp = 100.f, ActT = 0.f, Until = 0.f, NextShot = 0.f, Aiming = 0.f, ThinkT = 0.f, HitGlow = 0.f, StaggerLoad = 0.f, SlamWait = 0.f;
	int32 Shots = 0, Bursts = 0, Cover = INDEX_NONE;
	FRotator Aim = FRotator::ZeroRotator;
	FVector Goal = FVector::ZeroVector;

	/* Down */
	FVector Banked = FVector::ZeroVector;
	float BankedStack = 0.f, ActSeed = 0.f;
	int32 AirHits = 0;
	bool bAirborne = false, bHurled = false;
	double LaunchedFrom = 0;
	FVector LaunchedAt = FVector::ZeroVector;
};
