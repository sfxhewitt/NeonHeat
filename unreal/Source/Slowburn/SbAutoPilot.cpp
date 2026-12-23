#include "SbAutoPilot.h"
#include "SbClock.h"
#include "SbDirector.h"
#include "SbFoe.h"
#include "SbRunner.h"
#include "Slowburn.h"
#include "Camera/CameraComponent.h"
#include "HAL/PlatformMisc.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

ASbAutoPilot::ASbAutoPilot()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	Folder = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Shots"));
}

void ASbAutoPilot::Snap(const TCHAR* Name)
{
	const FString File = Folder / FString::Printf(TEXT("%02d_%s.png"), Taken++, Name);
	FScreenshotRequest::RequestScreenshot(File, true, false);
	Log.Add(FString::Printf(TEXT("%6.2f  %s"), T, *FPaths::GetCleanFilename(File)));
}

void ASbAutoPilot::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	USbClock* C = USbClock::Of(this);
	ASbDirector* D = ASbDirector::Of(this);
	ASbRunner* R = Cast<ASbRunner>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!C || !D || !R || bDone) return;
	const float Dt = C->RealDt(), Was = T;
	T += Dt;
	if (T > 3.f) Frames.Add(Dt * 1000.f);                // the first seconds are shaders arriving
	const auto At = [Was, this](float When) { return Was < When && T >= When; };

	// Nearest one standing, or straight on up the alley.
	const ASbFoe* Best = nullptr;
	double Close = 1e9;
	for (const ASbFoe* F : D->Foes())
	{
		if (!IsValid(F)) continue;
		// In slow motion keep going at whoever is already in the air: that is the point of the game.
		const double Away = FVector::Dist(F->GetTargetLocation(), R->GetActorLocation()) + (F->IsUp() ? 0.0 : F->IsAirborne() && C->GetBurn() > 0.4f ? -400.0 : 1e8);
		if (Away < Close) { Close = Away; Best = F; }
	}
	const bool bFoe = Best && Close < 1e7;
	const FVector From = R->Camera->GetComponentLocation();
	const FRotator Want = bFoe ? (Best->GetTargetLocation() - From).Rotation() : FRotator(-4.f, -90.f, 0.f), Now = R->GetAim();
	const float Rate = FMath::Min(1.f, Dt * (bFoe ? 9.f : 3.f));
	R->Look(FMath::FindDeltaAngleDegrees(Now.Yaw, Want.Yaw) * Rate, FMath::FindDeltaAngleDegrees(Now.Pitch, Want.Pitch) * Rate);
	R->WantMove = bFoe ? FVector2D(FMath::Sin(T * 0.9f) * 0.9, Close > 650.0 ? 0.6 : 0.0) : FVector2D(0, 1);
	R->bWantFire = bFoe && FMath::Abs(FMath::FindDeltaAngleDegrees(Now.Yaw, Want.Yaw)) < 4.f;

	if (bFoe && T > NextBurn && C->CanStart() && C->Meter > 0.6f)
	{
		NextBurn = T + 7.f;
		NextDive = T + 0.12f;
		R->PressBurn();
	}
	if (bFoe && T > NextDive && C->IsSlow()) { NextDive = T + 4.f; R->WantMove = FVector2D(1, 0.15); R->PressJump(); }

	R->Drive();

	if (At(2.5f)) Snap(TEXT("start"));
	if (At(5.f)) Snap(TEXT("alley"));
	if (C->GetBurn() > 0.7f && T > NextShot && Taken < 26) { Snap(R->IsDiving() ? TEXT("dive") : TEXT("slow")); NextShot = T + 0.55f; }
	else if (T > 8.f && T > NextShot + 2.2f && Taken < 26) { Snap(TEXT("play")); NextShot = T; }
	if (T > 75.f || D->bFinished) Finish();
}

void ASbAutoPilot::Finish()
{
	bDone = true;
	Frames.Sort();
	const int32 N = Frames.Num();
	double Sum = 0;
	for (const float F : Frames) Sum += F;
	const auto Pick = [this, N](double K) { return N ? Frames[FMath::Clamp(static_cast<int32>(N * K), 0, N - 1)] : 0.f; };
	Log.Insert(FString::Printf(TEXT("frames %d, average %.2f ms, middle %.2f, slowest 1%% %.2f, worst %.2f"), N, N ? Sum / N : 0.0, Pick(0.5), Pick(0.99), Pick(1.0)), 0);
	const ASbDirector* D = ASbDirector::Of(this);
	Log.Insert(FString::Printf(TEXT("points %d, finished %s"), D ? D->Points : 0, D && D->bFinished ? TEXT("yes") : TEXT("no")), 1);
	FFileHelper::SaveStringArrayToFile(Log, *(Folder / TEXT("report.txt")));
	UE_LOG(LogSb, Display, TEXT("AutoPilot finished: %s"), *Log[0]);
	FPlatformMisc::RequestExit(false);
}
