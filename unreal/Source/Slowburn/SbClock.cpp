#include "SbClock.h"
#include "SbData.h"
#include "Slowburn.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

USbClock* USbClock::Of(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	return W ? W->GetSubsystem<USbClock>() : nullptr;
}

void USbClock::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	FSbData& D = FSbData::Get();
	WorldScale = D.Num(TEXT("feel.slowburn.worldScale"), WorldScale);
	HeroScale = D.Num(TEXT("feel.slowburn.heroScale"), HeroScale);
	DiveHeroScale = D.Num(TEXT("feel.slowburn.diveHeroScale"), DiveHeroScale);
	GunScale = D.Num(TEXT("feel.slowburn.gunScale"), GunScale);
	EaseIn = D.Num(TEXT("feel.slowburn.easeIn"), EaseIn);
	EaseOut = D.Num(TEXT("feel.slowburn.easeOut"), EaseOut);
	SnapHold = D.Num(TEXT("feel.slowburn.snapHold"), SnapHold);
	SnapScale = D.Num(TEXT("feel.slowburn.snapScale"), SnapScale);
	Seconds = D.Num(TEXT("feel.slowburn.seconds"), Seconds);
	MinToStart = D.Num(TEXT("feel.slowburn.minToStart"), MinToStart);
	Passive = D.Num(TEXT("feel.slowburn.passive"), Passive);
	PassiveCap = D.Num(TEXT("feel.slowburn.passiveCap"), PassiveCap);
	LastScale = D.Num(TEXT("feel.slowburn.lastScale"), LastScale);
	LastSeconds = D.Num(TEXT("feel.slowburn.lastSeconds"), LastSeconds);
}

float USbClock::RealDt() const
{
	const UWorld* W = GetWorld();
	return W ? FMath::Min(W->DeltaRealTimeSeconds, 0.1f) : 0.f;
}

void USbClock::Start()
{
	Phase = ESbPhase::On;
	OnStart.Broadcast();
}

void USbClock::Stop()
{
	if (!IsSlow()) return;
	Phase = ESbPhase::Snap;
	SnapT = SnapHold;
}

void USbClock::Cinematic(float ForSeconds)
{
	Phase = ESbPhase::Cine;
	CineT = ForSeconds > 0.f ? ForSeconds : LastSeconds;
}

void USbClock::HitStop(float ForSeconds, float ToScale)
{
	if (Phase != ESbPhase::Off) return;
	StopT = FMath::Max(StopT, ForSeconds);
	StopScale = ToScale;
}

void USbClock::Reset(float ToMeter)
{
	Phase = ESbPhase::Off;
	Meter = ToMeter;
	Scale = 1.f;
	Burn = 0.f;
	StopT = 0.f;
}

void USbClock::Tick(float)
{
	UWorld* W = GetWorld();
	if (!W || !W->HasBegunPlay() || W->IsPaused()) return;
	const float Dt = RealDt();
	RealTime += Dt;
	float Target = 1.f, Rate = EaseOut;
	if (Phase == ESbPhase::On)
	{
		Target = WorldScale;
		Rate = EaseIn;
		Meter -= Dt / Seconds;
		if (Meter <= 0.f)
		{
			Meter = 0.f;
			Stop();
		}
	}
	else if (Phase == ESbPhase::Cine)
	{
		Target = LastScale;
		Rate = EaseIn;
		CineT -= Dt;
		if (CineT <= 0.f) Stop();
	}
	if (Phase == ESbPhase::Snap)
	{
		Target = SnapScale;
		Rate = 60.f;
		SnapT -= Dt;
		if (SnapT <= 0.f)
		{
			Phase = ESbPhase::Off;
			OnSnap.Broadcast();
		}
	}
	if (Phase == ESbPhase::Off)
	{
		if (Meter < PassiveCap) Meter = FMath::Min(PassiveCap, Meter + Passive * Dt);
		if (StopT > 0.f)
		{
			StopT -= Dt;
			Target = StopScale;
			Rate = 80.f;
		}
	}
	Scale = Sb::Damp(Scale, Target, Rate, Dt);
	if (FMath::Abs(Scale - Target) < 0.002f) Scale = Target;
	const bool bOut = Phase == ESbPhase::Off;
	Burn = Sb::Damp(Burn, bOut ? 0.f : 1.f, bOut ? 11.f : 9.f, Dt);
	if (Burn < 0.002f) Burn = 0.f;
	// The Runner shares hit-stop and the snap, but keeps more of their own speed in Slowburn.
	const float Hero = FMath::Lerp(1.f, bDiving ? DiveHeroScale : HeroScale, Burn);
	HeroRate = bOut || Phase == ESbPhase::Snap ? FMath::Max(Scale, Hero * Scale) : Hero;
	GunRate = IsSlow() ? GunScale : Scale;
	UGameplayStatics::SetGlobalTimeDilation(W, FMath::Max(Scale, 0.001f));
}
