#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "SbDirector.generated.h"

class ASbFoe;
class ASbGate;
class ASbGlass;
class ASbRunner;
class UAudioComponent;

struct FSbStylePop { FString Text; int32 Points = 0; float Age = 0.f; };

/** Runs the evening: lays down the level's walls, glass and furniture, starts each fight, sends in the waves and keeps score. */
UCLASS()
class SLOWBURN_API ASbDirector : public AActor
{
	GENERATED_BODY()

public:
	ASbDirector();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	static ASbDirector* Of(const UObject* Context);

	ASbRunner* Hero() const { return Runner.Get(); }
	const TArray<TObjectPtr<ASbFoe>>& Foes() const { return Live; }

	/** Give up a place and take a better one. Returns its number, or INDEX_NONE and leaves Spot alone. */
	int32 TakeCover(ASbFoe* Who, int32 Old, float Want, FRandomStream& Rng, FVector& Spot);
	bool IsLowCover(int32 I) const { return Covers.IsValidIndex(I) && Covers[I].bLow; }
	void Leave(ASbFoe* Who, int32 Cover);
	/** Hand back the right to shoot. */
	void Release(ASbFoe* Who);
	void Shout(ASbFoe* Who);
	void Score(const TCHAR* What, ASbFoe* Who);
	/** Everything back to the last checkpoint. */
	void Retry();
	/** Where to go when nobody is left to fight. False while somebody is. */
	bool NextStop(FVector& Where) const;
	FString State() const;

	int32 Points = 0, Combo = 1;
	float ComboLeft = 0.f, BannerAge = 99.f;
	FString Banner, Under;
	TArray<FSbStylePop> Pops;
	bool bFinished = false;

private:
	struct FCover { FVector Pos, Dir; bool bLow = false; TWeakObjectPtr<ASbFoe> By; };
	struct FOrder { FName Type; FString Spawn; };
	struct FWave { float Delay = 0; int32 WhenLeft = 0; TArray<FOrder> Orders; };
	struct FFight { FString Id, Title; FBox Trigger; TArray<FWave> Waves; TArray<FString> Gates; FVector Check; float CheckYaw = 0; bool bDone = false; };

	void Walls(const TSharedPtr<FJsonObject>& L);
	void Dress(const TSharedPtr<FJsonObject>& L);
	void Begin(int32 I);
	void Send(const FWave& W);
	void Say(const FString& Big, const FString& Small);
	void Music(float Heat);

	TWeakObjectPtr<ASbRunner> Runner;
	UPROPERTY() TArray<TObjectPtr<ASbFoe>> Live;
	UPROPERTY() TArray<TObjectPtr<ASbGlass>> Panes;
	UPROPERTY() TArray<TObjectPtr<AActor>> Loose;
	UPROPERTY() TMap<FString, TObjectPtr<ASbGate>> Gates;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Stems;
	TArray<FCover> Covers;
	TArray<FFight> Fights;
	TMap<FString, TPair<FVector, float>> Spawns;
	TArray<TPair<float, FOrder>> Queue;
	FVector Exit = FVector::ZeroVector, Check = FVector::ZeroVector;
	float ExitR = 140.f, CheckYaw = -90.f, WaveT = 0.f, DownT = 0.f, Heat = 0.f;
	int32 Now = INDEX_NONE, Wave = 0, Seed = 100;
	FRandomStream Rng{31};
};
