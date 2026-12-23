#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "SbThings.generated.h"

class UBoxComponent;
class UPointLightComponent;
class UStaticMeshComponent;

/** A pane of glass. Rounds go through it and leave cracks; enough of them, or one body, and it comes down in slivers. */
UCLASS()
class SLOWBURN_API ASbGlass : public AActor
{
	GENERATED_BODY()
public:
	ASbGlass();
	void Setup(const FVector& SizeCm, const FLinearColor& Tint, float InHp);
	void Shot(const FVector& At, const FVector& Dir, float Damage);
	void Smash(const FVector& At, const FVector& Velocity);
	void Mend();
private:
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Pane;
	FVector Size = FVector(100, 100, 1);
	float Hp = 45.f, Full = 45.f;
	bool bBroken = false;
};

/** Loose furniture: gets shoved, shot, thrown and broken. Barrels do what barrels do. */
UCLASS()
class SLOWBURN_API ASbProp : public AActor
{
	GENERATED_BODY()
public:
	ASbProp();
	void Setup(FName InType);
	void Shot(const FVector& At, const FVector& Dir, float Push, float Damage);
	FName Surface = TEXT("wood");
private:
	void Break(const FVector& Dir);
	UFUNCTION() void OnHit(UPrimitiveComponent* Mine, AActor* Other, UPrimitiveComponent* Theirs, FVector Impulse, const FHitResult& Hit);
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;
	FName Type, Breaks;
	float Hp = 20.f, Mass = 5.f, Fuse = -1.f, Quiet = 0.f;
	FTimerHandle FuseTimer;
	bool bGone = false;
};

/** Something worth walking over: a gun, health or a charge for the chip. */
UCLASS()
class SLOWBURN_API ASbPickup : public AActor
{
	GENERATED_BODY()
public:
	ASbPickup();
	virtual void Tick(float DeltaSeconds) override;
	void Setup(FName InKind);
private:
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY() TObjectPtr<UPointLightComponent> Glow;
	FName Kind;
	float T = 0.f;
};

/** A shutter or a tram that blocks the way until the fight is over. */
UCLASS()
class SLOWBURN_API ASbGate : public AActor
{
	GENERATED_BODY()
public:
	ASbGate();
	virtual void Tick(float DeltaSeconds) override;
	void Setup(const TSharedPtr<FJsonObject>& Row);
	void Open(bool bNow);
	bool IsOpen() const { return bOpen; }
private:
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Look;
	UPROPERTY() TObjectPtr<UBoxComponent> Box;
	FVector Move = FVector::ZeroVector, Home = FVector::ZeroVector;
	float K = 0.f;
	bool bOpen = false;
};
