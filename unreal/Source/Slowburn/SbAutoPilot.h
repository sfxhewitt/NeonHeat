#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SbAutoPilot.generated.h"

/**
 * Plays by itself and takes pictures, so a build can be judged without anybody at the keyboard:
 *   Slowburn.exe -SbShots -RenderOffscreen -ResX=2560 -ResY=1440
 * Walks into the first fight, slows time, dives, shoots, watches the bodies fly, then writes the frame times and quits.
 */
UCLASS()
class SLOWBURN_API ASbAutoPilot : public AActor
{
	GENERATED_BODY()
public:
	ASbAutoPilot();
	virtual void Tick(float DeltaSeconds) override;
private:
	void Snap(const TCHAR* Name);
	void Finish();
	FRotator Way(const FVector& From, const class ASbDirector* D);
	FString Folder;
	TArray<float> Frames;
	TArray<FString> Log;
	float T = 0.f, NextBurn = 4.f, NextDive = 6.f, NextShot = 0.f, NextNote = 1.f, Over = 0.f, NextCheck = 4.f, Loose = 0.f;
	FVector LastAt = FVector::ZeroVector;
	int32 Taken = 0;
	bool bDone = false, bPath = false;
};
