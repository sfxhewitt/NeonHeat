#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "SbGuns.generated.h"

class ASbRunner;
class UStaticMeshComponent;

/** The Runner's guns: ammunition, rate of fire, reloads and where the rounds leave. */
UCLASS()
class SLOWBURN_API USbGuns : public UActorComponent
{
	GENERATED_BODY()

public:
	USbGuns();
	virtual void BeginPlay() override;

	/** Once a frame from the Runner. GunDt is the clock guns run on: faster than the world in Slowburn. */
	void Run(float GunDt);
	bool Give(FName Id);
	void SwitchTo(FName Id);
	void Next(int32 Dir = 1);
	void Reload();
	void Reset();

	FName Current = TEXT("twins");
	int32 InMag() const;
	int32 InReserve() const;
	float ReloadShare() const { return ReloadT > 0.f ? 1.f - ReloadT / ReloadLen : 0.f; }
	float GetHeat() const { return Heat; }

private:
	struct FMag { int32 Mag = 0, Reserve = -1; };
	bool FireAt(const FVector& Point);
	void ShowModel();

	TMap<FName, FMag> Ammo;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> ModelR;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> ModelL;
	float Cooldown = 0.f, ReloadT = 0.f, ReloadLen = 1.f, Heat = 0.f;
	bool bLeft = false;
	FRandomStream Rng{4711};
};

/** Every bullet in the air, the Runner's and theirs. They are real: they cross the room and can be dodged. */
UCLASS()
class SLOWBURN_API USbBullets : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	struct FBullet
	{
		FVector Pos, Prev, Dir;
		float Speed = 0, Damage = 0, Left = 0, Age = 0;
		int32 Pierce = 0;
		FName Gun;
		TWeakObjectPtr<AActor> Owner, Passed;
		bool bHero = false, bWhizzed = false;
	};

	static USbBullets* Of(const UObject* Context);
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(USbBullets, STATGROUP_Tickables); }

	void Shoot(const FBullet& B) { if (Live.Num() < 256) Live.Add(B); }
	void Clear() { Live.Reset(); }
	const TArray<FBullet>& All() const { return Live; }

	/** Everything in reach of a blast is thrown. */
	void Explode(const FVector& At, float Radius, float Push, float Lift, float Damage, AActor* By);

private:
	/** False when the bullet is spent. */
	bool Strike(FBullet& B, const FHitResult& Hit);
	TArray<FBullet> Live;
};
