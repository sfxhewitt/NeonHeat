#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "SbClock.generated.h"

DECLARE_MULTICAST_DELEGATE(FSbMoment);

enum class ESbPhase : uint8 { Off, On, Snap, Cine };

/**
 * Time. Decides how fast the world and the Runner move and how much Slowburn is left.
 * The whole world slows through Unreal's global time dilation, so physics, rain, smoke and sound all follow by themselves;
 * the Runner gets some of their own speed back through their actor's custom dilation.
 */
UCLASS()
class SLOWBURN_API USbClock : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(USbClock, STATGROUP_Tickables); }
	virtual bool IsTickableWhenPaused() const override { return false; }
	virtual void OnWorldBeginPlay(UWorld& World) override;

	static USbClock* Of(const UObject* Context);

	bool CanStart() const { return Phase == ESbPhase::Off && Meter >= MinToStart; }
	void Start();
	/** Leave Slowburn: a beat of near-freeze, then the snap. */
	void Stop();
	/** The last one down gets a free, slower look. */
	void Cinematic(float ForSeconds = -1.f);
	/** A few hundredths of a second of drag on a heavy hit at normal speed. */
	void HitStop(float ForSeconds, float ToScale);
	void Refill(float Amount) { Meter = FMath::Clamp(Meter + Amount, 0.f, 1.f); }
	void Reset(float ToMeter = 1.f);

	bool IsSlow() const { return Phase == ESbPhase::On || Phase == ESbPhase::Cine; }
	/** Speed of the world: 1 normally, about 0.16 in Slowburn. */
	float GetScale() const { return Scale; }
	/** 0..1: how deep in Slowburn we are, for the look of things. */
	float GetBurn() const { return Burn; }
	/** Seconds on the Runner's own clock per real second. */
	float GetHeroRate() const { return HeroRate; }
	float GetGunRate() const { return GunRate; }
	float RealDt() const;
	float Real() const { return RealTime; }

	/** 0..1 left in the chip. */
	float Meter = 1.f;
	bool bDiving = false;
	ESbPhase Phase = ESbPhase::Off;

	FSbMoment OnStart;
	/** The instant time comes back: everything banked is hurled. */
	FSbMoment OnSnap;

private:
	float Scale = 1.f, Burn = 0.f, HeroRate = 1.f, GunRate = 1.f, RealTime = 0.f;
	float SnapT = 0.f, CineT = 0.f, StopT = 0.f, StopScale = 1.f;
	float WorldScale = 0.16f, HeroScale = 0.46f, DiveHeroScale = 0.36f, GunScale = 0.62f, EaseIn = 26.f, EaseOut = 16.f, SnapHold = 0.075f, SnapScale = 0.035f;
	float Seconds = 5.2f, MinToStart = 0.12f, Passive = 0.04f, PassiveCap = 0.4f, LastScale = 0.11f, LastSeconds = 2.6f;
};
