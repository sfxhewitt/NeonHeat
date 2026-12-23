#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

/** One gun, or one kind of foe's way of shooting. Speeds in cm/s, distances in cm, angles in radians. */
struct FSbGun
{
	FName Id;
	FString Name;
	float Damage = 0, Headshot = 1, Rpm = 60, Spread = 0, Speed = 0, Reload = 1;
	float Push = 0, Lift = 0, Spin = 0, Stack = 0, Recoil = 0, Blast = 0;
	int32 Pellets = 1, Mag = 1, Reserve = -1, Pierce = 0;
	bool bAuto = true, bDual = false;
	FVector Muzzle = FVector::ZeroVector, Eject = FVector::ZeroVector;
};

struct FSbFoeDef
{
	FName Id, Weapon;
	float Hp = 100, Mass = 78, Radius = 30, Height = 180, Walk = 150, Combat = 250, Run = 470;
	float Near = 450, Best = 850, Far = 1600, Windup = 0.6f, Interval = 0.1f, RestMin = 0.8f, RestMax = 1.7f, HideMin = 0.35f, HideMax = 1.f;
	float Bullet = 3700, Damage = 5, Spread = 0, Error = 0.4f, Stagger = 40, StaggerTime = 0.48f;
	int32 ShotsMin = 1, ShotsMax = 1, Pellets = 1, BurstsPerSpot = 1;
	bool bMelee = false;
};

/** Everything under Content/Data, read once. Numbers a designer would touch live there, not in code. */
class SLOWBURN_API FSbData
{
public:
	static FSbData& Get();

	/** A parsed file by name without its extension, or null. */
	const TSharedPtr<FJsonObject>& File(const FString& Name);
	/** "feel.runner.dive.speed": file name first, then the way down. */
	float Num(const TCHAR* Path, float Fallback);
	TSharedPtr<FJsonObject> Obj(const TCHAR* Path);
	/** The raw bytes of a file, with its extension. Kept for the life of the game: the animation core reads from them. */
	const TArray<uint8>& Bytes(const FString& FileName);

	const FSbGun& Gun(FName Id);
	const FSbFoeDef& Foe(FName Id);
	const TArray<FName>& GunOrder() const { return Order; }

	static FVector Vec(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, const FVector& Fallback = FVector::ZeroVector);
	static FQuat Quat(const TSharedPtr<FJsonObject>& O, const TCHAR* Key);
	static FLinearColor Colour(const TSharedPtr<FJsonObject>& O, const TCHAR* Key);
	static FVector2D Pair(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, FVector2D Fallback = FVector2D::ZeroVector);

private:
	FSbData();
	TMap<FString, TSharedPtr<FJsonObject>> Files;
	TMap<FString, TArray<uint8>> Raw;
	TMap<FString, float> Cache;
	TMap<FName, FSbGun> Guns;
	TMap<FName, FSbFoeDef> Foes;
	TArray<FName> Order;
};
