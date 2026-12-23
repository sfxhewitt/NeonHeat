#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SbFx.generated.h"

class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UPointLightComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/**
 * Everything small and quick: sparks, tracers, brass, slivers of glass, broken wood, smoke, flashes, holes, rain and sound.
 * Each kind is one instanced mesh with a fixed pool, so a hundred slivers cost one draw call and nothing is allocated in a fight.
 * It all runs on the world's clock: in Slowburn every spark hangs in the air.
 */
UCLASS()
class SLOWBURN_API ASbFx : public AActor
{
	GENERATED_BODY()

public:
	ASbFx();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	static ASbFx* Of(const UObject* Context);
	static FName SurfaceOf(const FHitResult& Hit);

	void Muzzle(const FVector& At, const FVector& Dir, float Size, const FLinearColor& Colour);
	void Shell(const FVector& At, const FVector& Dir, const FVector& Carry, float Size);
	void Hit(const FVector& At, const FVector& Normal, FName Surface, float Size);
	void HitBody(const FVector& At, const FVector& Out, bool bHead);
	void Slam(const FVector& At, const FVector& Normal, FName Surface, float Size);
	void Hole(const FVector& At, const FVector& Normal, float Size);
	void Splash(const FVector& At, const FVector& Dir, float Size);
	void Blast(const FVector& At, float Radius);
	/** Slivers over a box of the given half size, thrown outwards from Break (or evenly, if it is not given). */
	void Shards(const FVector& Middle, const FVector& Velocity, const FVector& Half, const FQuat& Turn, int32 Count, const FVector& Break = FVector::ZeroVector);
	void Pieces(FName Kind, const FVector& At, const FVector& Velocity, const FVector& Half);
	void Toss(UStaticMesh* Mesh, const FTransform& From, const FVector& Velocity, const FVector& Spin);
	/** A neon sign near this point takes a hit; the second one puts it out. */
	void NeonAt(const FVector& At);

	void SoundAt(const TCHAR* Name, const FVector& At, float Volume, float Pitch = 1.f);
	void Sound2D(const TCHAR* Name, float Volume, float Pitch = 1.f);
	void Clean();

private:
	struct FBit
	{
		FVector P, V, W;
		FQuat Q;
		FVector S;
		FLinearColor C;
		float Age = 0, Life = 1, Bounce = 0.3f, Drag = 0, Gravity = 1;
		bool bLive = false, bRest = false, bStretch = false;
	};
	struct FPool
	{
		TObjectPtr<UInstancedStaticMeshComponent> Mesh;
		TArray<FBit> Bits;
		TArray<FTransform> Where;
		int32 Next = 0;
		int32 Data = 0;
	};
	struct FLamp { TObjectPtr<UPointLightComponent> Light; float Age = 1, Life = 1, Peak = 0; };
	struct FSign { FVector At, Half; FLinearColor C; int32 Hits = 0; bool bOut = false; };

	FBit& Take(FPool& Pool);
	void Shelter();
	UInstancedStaticMeshComponent* Kind(FPool& Pool, const FString& Mesh, const TCHAR* Material, int32 Count, int32 Data, bool bShadow);
	void Run(FPool& Pool, float Dt, bool bCollide);
	void Lamp(const FVector& At, const FLinearColor& Colour, float Candela, float Life, float Radius);
	void Sparks(const FVector& At, const FVector& Dir, int32 Count, float Speed, const FLinearColor& Colour, float Cone);
	void Smoke(const FVector& At, const FVector& Velocity, float Size, float Life, int32 Count);
	void Tracers();
	void Groups();
	USoundBase* Take(const TCHAR* Name);

	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Keep;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lamps0;
	UPROPERTY() TArray<TObjectPtr<UDecalComponent>> Holes;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> HoleLooks;
	UPROPERTY() TMap<FString, TObjectPtr<USoundBase>> Waves;
	UPROPERTY() TObjectPtr<USoundAttenuation> Near;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Trails;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Rain;
	UPROPERTY() TObjectPtr<class UMaterialParameterCollection> Shared;
	FPool Hot, Brass, Puffs, Glass[8];
	TMap<FName, FPool> Broken;
	TArray<FLamp> Lamps;
	TArray<FSign> Signs;
	TMap<FString, int32> Takes;
	struct FGroupLight { TWeakObjectPtr<class ULightComponent> Light; float Full; int32 Group; };
	TArray<FGroupLight> GroupLights;
	struct FGroupDef { FName Mode; float Speed, Min, Max; };
	FGroupDef GroupDefs[3];
	int32 NextHole = 0, NextLamp = 0;
	FRandomStream Rng{99};
	float T = 0.f;
};
