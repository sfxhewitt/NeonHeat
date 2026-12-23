#include "SbAutoPilot.h"
#include "SbClock.h"
#include "SbDirector.h"
#include "SbFoe.h"
#include "SbRunner.h"
#include "Slowburn.h"
#include "Camera/CameraComponent.h"
#include "HAL/PlatformMisc.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavMesh/RecastNavMesh.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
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

FRotator ASbAutoPilot::Way(const FVector& From, const ASbDirector* D)
{
	// On to the next fight by the navigation mesh, which is what the Syndicate walks on: if this gets there, so do they.
	FVector Stop;
	bPath = false;
	if (!D->NextStop(Stop)) return FRotator(-4.f, -90.f, 0.f);
	Stop.Z = From.Z;
	const UNavigationPath* Path = UNavigationSystemV1::FindPathToLocationSynchronously(GetWorld(), From, Stop);
	if (Path && Path->PathPoints.Num() > 1)
	{
		bPath = true;
		for (int32 I = 1; I < Path->PathPoints.Num(); I++) if (FVector::Dist2D(Path->PathPoints[I], From) > 90.0) { Stop = Path->PathPoints[I]; break; }
	}
	return FRotator(-4.f, (Stop - From).Rotation().Yaw, 0.f);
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
		// Whoever can be seen comes first.
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SbPilot), true, R);
		Q.AddIgnoredActor(F);
		const double Cost = Away + (GetWorld()->LineTraceSingleByChannel(Hit, R->Camera->GetComponentLocation(), F->GetTargetLocation(), Sb::BulletChannel, Q) ? 2500.0 : 0.0);
		if (Cost < Close) { Close = Cost; Best = F; }
	}
	const bool bFoe = Best && Close < 1e7;
	const FVector From = R->Camera->GetComponentLocation();
	const FRotator Want = bFoe ? (Best->GetTargetLocation() - From).Rotation() : Way(R->GetActorLocation(), D), Now = R->GetAim();
	const float Rate = FMath::Min(1.f, Dt * (bFoe ? 9.f : 3.f));
	R->Look(FMath::FindDeltaAngleDegrees(Now.Yaw, Want.Yaw) * Rate, FMath::FindDeltaAngleDegrees(Now.Pitch, Want.Pitch) * Rate);
	R->WantMove = bFoe ? FVector2D(FMath::Sin(T * 0.9f) * 0.9, Close > 650.0 ? (Close > 2500.0 ? 1.0 : 0.6) : 0.0) : FVector2D(0, 1);
	R->bWantFire = bFoe && FMath::Abs(FMath::FindDeltaAngleDegrees(Now.Yaw, Want.Yaw)) < 4.f;

	if (bFoe && T > NextBurn && C->CanStart() && C->Meter > 0.6f)
	{
		NextBurn = T + 7.f;
		NextDive = T + 0.12f;
		R->PressBurn();
	}
	if (bFoe && T > NextDive && C->IsSlow()) { NextDive = T + 4.f; R->WantMove = FVector2D(1, 0.15); R->PressJump(); }

	// Stood on a shelf or behind a counter: hop about until it is free, as anybody would.
	if (T > NextCheck)
	{
		if (FVector::Dist(R->GetActorLocation(), LastAt) < 60.0) Loose = T + 1.2f;
		LastAt = R->GetActorLocation();
		NextCheck = T + 2.f;
	}
	if (T < Loose)
	{
		const float Way = FMath::FloorToFloat(T / 1.2f) * 2.4f;
		R->WantMove = FVector2D(FMath::Sin(Way), FMath::Cos(Way));
		if (Was < Loose - 1.f && T >= Loose - 1.f) R->PressJump();
	}
	R->Drive();

	if (Was <= 0.f)
		for (TActorIterator<ARecastNavMesh> It(GetWorld()); It; ++It)
			Log.Add(FString::Printf(TEXT("ways: squares of %.0f cm, body %.0f cm"), It->GetCellSize(ENavigationDataResolution::Default), It->AgentRadius));
	if (T > NextNote)
	{
		NextNote = T + 2.5f;
		const FVector P = R->GetActorLocation();
		Log.Add(FString::Printf(TEXT("%6.2f  at %.0f %.0f %.0f, health %.0f, %d points, %s, %s"), T, P.X, P.Y, P.Z, R->HealthShare() * 100.f, D->Points, *D->State(), bPath ? TEXT("path") : TEXT("no path")));
		if (FMath::FloorToInt(T / 2.5f) % 4 == 0) for (const ASbFoe* F : D->Foes()) if (IsValid(F) && F->IsUp()) Log.Add(TEXT("          ") + F->State());
	}

	if (At(2.5f)) Snap(TEXT("start"));
	if (At(5.f)) Snap(TEXT("alley"));
	if (C->GetBurn() > 0.7f && T > NextShot && Taken < 40) { Snap(R->IsDiving() ? TEXT("dive") : TEXT("slow")); NextShot = T + 1.1f; }
	else if (T > 8.f && T > NextShot + (T > 60.f ? 7.f : 2.8f) && Taken < 60) { Snap(TEXT("play")); NextShot = T; }
	if (D->bFinished && Over <= 0.f) { Over = T + 2.f; Snap(TEXT("cleared")); }
	if (T > 400.f || (Over > 0.f && T > Over)) Finish();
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
