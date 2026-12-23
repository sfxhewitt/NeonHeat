#pragma once

#include "CoreMinimal.h"

class UPhysicsAsset;
class USkeletalMesh;

/** Builds the ragdoll from content/physics.json: shapes, weights and joint limits that were tuned for these bodies. */
namespace SbBodyBuild
{
	UPhysicsAsset* Make(UObject* Outer, USkeletalMesh* Mesh);
}
