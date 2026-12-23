#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"

DECLARE_LOG_CATEGORY_EXTERN(LogSb, Log, All);

/** Names and conversions everything shares. */
namespace Sb
{
	/** Bullets have their own trace channel: they meet the real surfaces, people meet simple boxes. */
	constexpr ECollisionChannel BulletChannel = ECC_GameTraceChannel1;

	/** The tuning files are in metres and the browser game's axes (+Y up, facing +Z, left +X). (x, y, z) becomes (x, z, y) * 100. */
	inline FVector FromCore(float X, float Y, float Z) { return FVector(X, Z, Y) * 100.0; }
	inline FVector DirFromCore(float X, float Y, float Z) { return FVector(X, Z, Y); }
	inline FQuat FromCore(float X, float Y, float Z, float W) { return FQuat(-X, -Z, -Y, W); }
	inline FVector3f ToCore(const FVector& V) { return FVector3f(V.X * 0.01, V.Z * 0.01, V.Y * 0.01); }
	inline FVector3f DirToCore(const FVector& V) { return FVector3f(V.X, V.Z, V.Y); }
	/** Heading in the core's radians for a flat Unreal direction, and back to Unreal degrees. */
	inline float YawToCore(const FVector& Dir) { return FMath::Atan2(static_cast<float>(Dir.X), static_cast<float>(Dir.Y)); }
	inline float YawToCore(double UnrealYaw) { return FMath::DegreesToRadians(90.f - static_cast<float>(UnrealYaw)); }
	inline float YawFromCore(float Yaw) { return 90.f - FMath::RadiansToDegrees(Yaw); }

	/** Frame-rate independent approach: the same feel at 30 and at 240 frames a second. */
	inline float Damp(float From, float To, float Rate, float Dt) { return FMath::Lerp(From, To, 1.f - FMath::Exp(-Rate * Dt)); }
	inline FVector Damp(const FVector& From, const FVector& To, float Rate, float Dt) { return FMath::Lerp(From, To, 1.0 - FMath::Exp(-static_cast<double>(Rate) * Dt)); }
	inline float DampAngle(float From, float To, float Rate, float Dt) { return From + FMath::FindDeltaAngleDegrees(From, To) * (1.f - FMath::Exp(-Rate * Dt)); }
}
