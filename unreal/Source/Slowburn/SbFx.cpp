#include "SbFx.h"
#include "TextureResource.h"
#include "Engine/Texture2D.h"
#include "Async/ParallelFor.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbGuns.h"
#include "SbRunner.h"
#include "Slowburn.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

namespace
{
	const FTransform Nowhere(FQuat::Identity, FVector(0, 0, -100000), FVector::ZeroVector);
	template <typename AssetType> AssetType* Asset(const FString& Path)
	{
		return LoadObject<AssetType>(nullptr, *FString::Printf(TEXT("%s.%s"), *Path, *FPaths::GetBaseFilename(Path)));
	}
}

ASbFx::ASbFx()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

ASbFx* ASbFx::Of(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	if (!W) return nullptr;
	static TWeakObjectPtr<ASbFx> Known;
	if (Known.IsValid() && Known->GetWorld() == W) return Known.Get();
	for (TActorIterator<ASbFx> It(W); It; ++It) { Known = *It; return *It; }
	return nullptr;
}

FName ASbFx::SurfaceOf(const FHitResult& Hit)
{
	// The level's meshes have a slot for each material; its name tells us what was hit.
	if (const UPrimitiveComponent* C = Hit.GetComponent())
	{
		int32 Section = 0;
		if (const UMaterialInterface* M = Hit.FaceIndex != INDEX_NONE ? C->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, Section) : nullptr)
		{
			const FString N = M->GetName();
			for (const TCHAR* K : {TEXT("metal"), TEXT("corrugated"), TEXT("brass")}) if (N.Contains(K)) return TEXT("metal");
			if (N.Contains(TEXT("wood"))) return TEXT("wood");
			if (N.Contains(TEXT("marble")) || N.Contains(TEXT("tiles"))) return TEXT("marble");
			if (N.Contains(TEXT("velvet")) || N.Contains(TEXT("carpet")) || N.Contains(TEXT("leather"))) return TEXT("soft");
			if (N.Contains(TEXT("rubber"))) return TEXT("plastic");
		}
	}
	return TEXT("concrete");
}

UInstancedStaticMeshComponent* ASbFx::Kind(FPool& Pool, const FString& Mesh, const TCHAR* Material, int32 Count, int32 Data, bool bShadow)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
	C->SetupAttachment(GetRootComponent());
	C->SetStaticMesh(Asset<UStaticMesh>(Mesh));
	if (Material) C->SetMaterial(0, Asset<UMaterialInterface>(FString(TEXT("/Game/Slowburn/Materials/")) + Material));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bShadow);
	C->SetNumCustomDataFloats(Data);
	C->bAffectDynamicIndirectLighting = false;
	C->SetCanEverAffectNavigation(false);
	C->RegisterComponent();
	Pool.Mesh = C;
	Pool.Bits.SetNum(Count);
	Pool.Where.Init(Nowhere, Count);
	Pool.Data = Data;
	C->AddInstances(Pool.Where, false, true);
	Keep.Add(C);
	return C;
}

/** How high the town stands above every spot, so that it rains in the street and not in the noodle bar. */
void ASbFx::Shelter()
{
	FBox Town(ForceInit);
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		if (It->ActorHasTag(TEXT("static")))
			if (const FBox B = It->GetComponentsBoundingBox(true); B.GetSize().GetMax() < 14000.0) Town += B;
	UMaterialInstanceDynamic* Look = Rain->CreateDynamicMaterialInstance(0);
	if (!Town.IsValid || !Look) return;
	constexpr int32 N = 384;
	const FVector Size = Town.GetSize();
	TArray<float> High;
	High.SetNumUninitialized(N * N);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbRoof), true);
	const FCollisionObjectQueryParams Solid(ECC_WorldStatic);
	ParallelFor(N, [&](int32 Y)
	{
		for (int32 X = 0; X < N; X++)
		{
			const FVector At(Town.Min.X + (X + 0.5) / N * Size.X, Town.Min.Y + (Y + 0.5) / N * Size.Y, Town.Max.Z + 100.0);
			FHitResult Hit;
			High[Y * N + X] = GetWorld()->LineTraceSingleByObjectType(Hit, At, FVector(At.X, At.Y, Town.Min.Z - 100.0), Solid, Q) ? static_cast<float>(Hit.ImpactPoint.Z) : -1000.f;
		}
	});
	UTexture2D* Map = UTexture2D::CreateTransient(N, N, PF_R32_FLOAT);
	Map->SRGB = false;
	Map->Filter = TF_Nearest;
	Map->AddressX = Map->AddressY = TA_Clamp;
	FTexture2DMipMap& Mip = Map->GetPlatformData()->Mips[0];
	FMemory::Memcpy(Mip.BulkData.Lock(LOCK_READ_WRITE), High.GetData(), High.Num() * sizeof(float));
	Mip.BulkData.Unlock();
	Map->UpdateResource();
	Look->SetTextureParameterValue(TEXT("Roof"), Map);
	Look->SetVectorParameterValue(TEXT("RoofAt"), FLinearColor(Town.Min.X, Town.Min.Y, 0.f, 0.f));
	Look->SetVectorParameterValue(TEXT("RoofSize"), FLinearColor(Size.X, Size.Y, 1.f, 0.f));
}

void ASbFx::BeginPlay()
{
	Super::BeginPlay();
	const FString Cube = TEXT("/Engine/BasicShapes/Cube"), Ball = TEXT("/Engine/BasicShapes/Sphere"), Can = TEXT("/Engine/BasicShapes/Cylinder");
	Kind(Hot, Ball, TEXT("M_Hot"), 420, 4, false);
	Kind(Brass, Can, TEXT("M_Brass"), 160, 0, true);
	Kind(Puffs, Ball, TEXT("M_Smoke"), 110, 2, false);
	for (int32 I = 0; I < 8; I++) Kind(Glass[I], FString::Printf(TEXT("/Game/Slowburn/Fx/shard_%d"), I), nullptr, 90, 1, false);
	struct FBreak { const TCHAR* Key; TArray<const TCHAR*> Value; };
	const FBreak Kinds[] = {
		{TEXT("planks"), {TEXT("piece_plank_a"), TEXT("piece_plank_b"), TEXT("piece_plank_c")}}, {TEXT("plastic"), {TEXT("piece_plastic_a"), TEXT("piece_plastic_b")}},
		{TEXT("metal"), {TEXT("piece_metal_a"), TEXT("piece_metal_b")}}, {TEXT("stone"), {TEXT("piece_stone_a"), TEXT("piece_stone_b")}}, {TEXT("card"), {TEXT("piece_card_a"), TEXT("piece_card_b")}}};
	for (const auto& K : Kinds)
		for (int32 I = 0; I < K.Value.Num(); I++) Kind(Broken.Add(FName(*FString::Printf(TEXT("%s%d"), K.Key, I))), FString(TEXT("/Game/Slowburn/Props/")) + K.Value[I], nullptr, 36, 0, true);

	FPool Tmp;
	Trails = Kind(Tmp, Ball, TEXT("M_Hot"), 256, 4, false);

	for (int32 I = 0; I < 12; I++)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(GetRootComponent());
		L->SetUsingAbsoluteLocation(true);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(0.f);
		L->SetVisibility(false);
		L->SourceRadius = 4.f;
		L->RegisterComponent();
		Lamps0.Add(L);
		FLamp Row;
		Row.Light = L;
		Lamps.Add(Row);
	}
	if (UMaterialInterface* M = Asset<UMaterialInterface>(TEXT("/Game/Slowburn/Materials/M_Hole")))
		for (int32 I = 0; I < 6; I++)
		{
			UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, this);
			D->SetScalarParameterValue(TEXT("Seed"), 0.13f + I * 0.151f);
			HoleLooks.Add(D);
		}
	Near = Asset<USoundAttenuation>(TEXT("/Game/Slowburn/Audio/ATT_Near"));
	Shared = Asset<UMaterialParameterCollection>(TEXT("/Game/Slowburn/Materials/MPC_Sb"));
	const TSharedPtr<FJsonObject> Counts = FSbData::Get().File(TEXT("sounds"));
	for (const auto& Row : Counts->Values) Takes.Add(FString(*Row.Key).Replace(TEXT("."), TEXT("_")), static_cast<int32>(Row.Value->AsNumber()));

	const TSharedPtr<FJsonObject> Level = FSbData::Get().File(TEXT("lantern"));
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (Level->TryGetArrayField(TEXT("neon"), Rows))
		for (const auto& V : *Rows)
		{
			FSign S;
			S.At = FSbData::Vec(V->AsObject(), TEXT("pos"));
			S.Half = FSbData::Vec(V->AsObject(), TEXT("half"));
			S.C = FSbData::Colour(V->AsObject(), TEXT("color"));
			Signs.Add(S);
		}
	for (int32 I = 0; I < 3; I++) GroupDefs[I] = {NAME_None, 1.f, 1.f, 1.f};
	if (Level->TryGetArrayField(TEXT("groups"), Rows))
		for (const auto& V : *Rows)
		{
			const TSharedPtr<FJsonObject> O = V->AsObject();
			const int32 I = static_cast<int32>(O->GetNumberField(TEXT("channel")));
			if (I >= 0 && I < 3) GroupDefs[I] = {FName(*O->GetStringField(TEXT("mode"))), static_cast<float>(O->GetNumberField(TEXT("speed"))), static_cast<float>(O->GetNumberField(TEXT("min"))), static_cast<float>(O->GetNumberField(TEXT("max")))};
		}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		for (int32 G = 0; G < 3; G++)
			if (It->ActorHasTag(FName(*FString::Printf(TEXT("group%d"), G))))
				if (ULightComponent* L = It->FindComponentByClass<ULightComponent>()) GroupLights.Add({L, L->Intensity, G});

	// Rain: every streak sits at the lens and its own material carries it through the air around you.
	double Amount = 0;
	const TSharedPtr<FJsonObject>* Weather = nullptr;
	if (Level->TryGetObjectField(TEXT("weather"), Weather)) (*Weather)->TryGetNumberField(TEXT("rain"), Amount);
	if (Amount > 0)
	{
		FPool Sky;
		Rain = Kind(Sky, TEXT("/Game/Slowburn/Fx/rain_streak"), TEXT("M_Rain"), 1, 0, false);
		Rain->ClearInstances();
		Rain->SetUsingAbsoluteLocation(true);
		TArray<FTransform> Drops;
		for (int32 I = 0; I < FMath::RoundToInt(7000 * Amount); I++) Drops.Add(FTransform(FQuat::Identity, FVector::ZeroVector, FVector(0.0055, 0.0055, Rng.FRandRange(0.16f, 0.4f))));
		Rain->AddInstances(Drops, false);
		Shelter();
	}
}

ASbFx::FBit& ASbFx::Take(FPool& Pool)
{
	FBit& B = Pool.Bits[Pool.Next];
	Pool.Next = (Pool.Next + 1) % Pool.Bits.Num();
	B = FBit();
	B.bLive = true;
	B.Q = FQuat::Identity;
	B.W = FVector::ZeroVector;
	B.C = FLinearColor::White;
	return B;
}

/** Move one kind along. Things that matter are traced against the level so they bounce and come to rest. */
void ASbFx::Run(FPool& Pool, float Dt, bool bCollide)
{
	if (!Pool.Mesh) return;
	bool bAny = false;
	const UWorld* W = GetWorld();
	for (int32 I = 0; I < Pool.Bits.Num(); I++)
	{
		FBit& B = Pool.Bits[I];
		if (!B.bLive) continue;
		bAny = true;
		B.Age += Dt;
		if (B.Age >= B.Life) { B.bLive = false; Pool.Where[I] = Nowhere; continue; }
		if (!B.bRest)
		{
			B.V.Z -= 1157.0 * B.Gravity * Dt;
			B.V *= FMath::Exp(-B.Drag * Dt);
			const FVector To = B.P + B.V * Dt;
			FHitResult Hit;
			if (bCollide && B.V.SizeSquared() > 25.0 && W->LineTraceSingleByObjectType(Hit, B.P, To, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(SbBit), false)))
			{
				B.P = Hit.ImpactPoint + Hit.ImpactNormal * 0.4;
				const FVector Off = B.V.MirrorByVector(Hit.ImpactNormal);
				B.V = Off * B.Bounce;
				B.W *= 0.6;
				if (B.V.SizeSquared() < 900.0 && Hit.ImpactNormal.Z > 0.7) { B.bRest = true; B.V = FVector::ZeroVector; }
			}
			else B.P = To;
			const double Turn = B.W.Size();
			if (Turn > 0.01) B.Q = FQuat(B.W / Turn, Turn * Dt) * B.Q;
		}
		const float K = B.Age / B.Life;
		FVector S = B.S;
		if (B.bStretch)
		{
			// Hot bits are drawn as long as they are fast, and shrink away to nothing.
			const double Speed = B.V.Size();
			B.Q = B.V.IsNearlyZero() ? B.Q : FRotationMatrix::MakeFromX(B.V).ToQuat();
			S = FVector(FMath::Clamp(Speed * 0.022, 1.0, 26.0), 1, 1) * B.S * (1.f - K);
		}
		else if (Pool.Data == 2) S = B.S * (0.55f + 1.6f * FMath::Sqrt(K));
		else if (K > 0.85f) S = B.S * (1.f - K) / 0.15f;
		Pool.Where[I] = FTransform(B.Q, B.P, S);
		if (Pool.Data == 4)
		{
			const float Fade = B.C.A * (1.f - K);
			Pool.Mesh->SetCustomData(I, {B.C.R, B.C.G, B.C.B, Fade});
		}
		else if (Pool.Data == 2) Pool.Mesh->SetCustomData(I, {K, B.C.A * FMath::Min(1.f, K * 12.f) * FMath::Square(1.f - K)});
		else if (Pool.Data == 1) Pool.Mesh->SetCustomData(I, {FMath::Clamp((1.f - K) * 4.f, 0.f, 1.f)});
	}
	if (bAny) Pool.Mesh->BatchUpdateInstancesTransforms(0, Pool.Where, true, true, true);
}

void ASbFx::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	T += DeltaSeconds;
	Run(Hot, DeltaSeconds, true);
	Run(Brass, DeltaSeconds, true);
	Run(Puffs, DeltaSeconds, false);
	for (FPool& P : Glass) Run(P, DeltaSeconds, true);
	for (auto& P : Broken) Run(P.Value, DeltaSeconds, true);
	Tracers();
	Groups();
	for (FLamp& L : Lamps)
	{
		if (L.Age >= L.Life) continue;
		L.Age += DeltaSeconds;
		const float K = FMath::Clamp(1.f - L.Age / L.Life, 0.f, 1.f);
		L.Light->SetIntensity(L.Peak * K * K);
		L.Light->SetVisibility(K > 0.f);
	}
	if (Rain) if (const APlayerCameraManager* C = UGameplayStatics::GetPlayerCameraManager(this, 0)) Rain->SetWorldLocation(C->GetCameraLocation());
	if (Shared) UKismetMaterialLibrary::SetScalarParameterValue(this, Shared, TEXT("Burn"), USbClock::Of(this)->GetBurn());
}

/** Bullets in the air, drawn as short bright streaks: long and thin at speed, fat and slow in Slowburn. */
void ASbFx::Tracers()
{
	const USbBullets* Bullets = USbBullets::Of(this);
	const float Burn = USbClock::Of(this)->GetBurn();
	static TArray<FTransform> Where;
	Where.Init(Nowhere, 256);
	int32 I = 0;
	for (const USbBullets::FBullet& B : Bullets->All())
	{
		if (I >= 256) break;
		const double Long = FMath::Clamp(FVector::Dist(B.Prev, B.Pos), 14.0, 420.0) * FMath::Lerp(1.0, 0.0, static_cast<double>(Burn)) + (B.bHero ? 46.0 : 34.0) * Burn + 12.0;
		const double Fat = FMath::Lerp(1.1, B.bHero ? 1.9 : 2.6, static_cast<double>(Burn));
		Where[I] = FTransform(FRotationMatrix::MakeFromX(B.Dir).ToQuat(), B.Pos - B.Dir * Long * 0.5, FVector(Long, Fat, Fat) / 100.0);
		// Yours are cool, theirs are hot: you always know which ones to dodge.
		if (B.bHero) Trails->SetCustomData(I, {0.45f, 0.95f, 1.f, 26.f});
		else Trails->SetCustomData(I, {1.f, 0.42f, 0.08f, 34.f});
		I++;
	}
	Trails->BatchUpdateInstancesTransforms(0, Where, true, true, true);
}

/** Signs that flicker or breathe: the lamps and the glass tubes share one number, so the light on the wall agrees with the sign. */
void ASbFx::Groups()
{
	float Level[3] = {1.f, 1.f, 1.f};
	for (int32 G = 0; G < 3; G++)
	{
		const FGroupDef& D = GroupDefs[G];
		float K = 1.f;
		if (D.Mode == TEXT("flicker"))
		{
			const float N = FMath::PerlinNoise1D(T * 7.f * D.Speed + G * 19.f), Dip = FMath::PerlinNoise1D(T * 1.3f * D.Speed + G * 7.f);
			K = Dip > 0.28f ? FMath::Clamp(0.5f + N * 1.8f, 0.f, 1.f) : 0.96f + 0.04f * N;
		}
		else if (D.Mode == TEXT("pulse")) K = 0.5f + 0.5f * FMath::Sin(T * D.Speed * 2.f);
		Level[G] = FMath::Lerp(D.Min, D.Max, K);
		if (Shared) UKismetMaterialLibrary::SetScalarParameterValue(this, Shared, *FString::Printf(TEXT("Group%d"), G), Level[G]);
	}
	for (const FGroupLight& L : GroupLights) if (L.Light.IsValid()) L.Light->SetIntensity(L.Full * Level[L.Group]);
}

void ASbFx::Lamp(const FVector& At, const FLinearColor& Colour, float Candela, float Life, float Radius)
{
	FLamp& L = Lamps[NextLamp];
	NextLamp = (NextLamp + 1) % Lamps.Num();
	L.Age = 0.f;
	L.Life = Life;
	L.Peak = Candela;
	L.Light->SetWorldLocation(At);
	L.Light->SetLightColor(Colour);
	L.Light->SetAttenuationRadius(Radius);
	L.Light->SetIntensity(Candela);
	L.Light->SetVisibility(true);
}

void ASbFx::Sparks(const FVector& At, const FVector& Dir, int32 Count, float Speed, const FLinearColor& Colour, float Cone)
{
	for (int32 I = 0; I < Count; I++)
	{
		FBit& B = Take(Hot);
		B.P = At;
		B.V = Rng.VRandCone(Dir, Cone) * Speed * Rng.FRandRange(0.25f, 1.f);
		B.S = FVector(0.01, 0.009, 0.009) * Rng.FRandRange(0.6f, 1.3f);
		B.C = Colour;
		B.C.A = Rng.FRandRange(14.f, 40.f);
		B.Life = Rng.FRandRange(0.12f, 0.6f);
		B.Bounce = 0.42f;
		B.Drag = 1.2f;
		B.Gravity = 0.8f;
		B.bStretch = true;
	}
}

void ASbFx::Smoke(const FVector& At, const FVector& Velocity, float Size, float Life, int32 Count)
{
	for (int32 I = 0; I < Count; I++)
	{
		FBit& B = Take(Puffs);
		B.P = At + Rng.GetUnitVector() * Size * 0.3;
		B.V = Velocity * Rng.FRandRange(0.4f, 1.1f) + Rng.GetUnitVector() * Size * 0.9;
		B.S = FVector(Size / 100.f * Rng.FRandRange(0.6f, 1.2f));
		B.C.A = Rng.FRandRange(0.25f, 0.55f);
		B.Life = Life * Rng.FRandRange(0.6f, 1.2f);
		B.Drag = 3.2f;
		B.Gravity = -0.03f;
	}
}

void ASbFx::Muzzle(const FVector& At, const FVector& Dir, float Size, const FLinearColor& Colour)
{
	Lamp(At + Dir * 12.0, Colour, 26.f * Size, 0.07f, 1100.f);
	Sparks(At, Dir, FMath::RoundToInt(5 * Size) + 2, 900.f, FLinearColor(1.f, 0.55f, 0.16f), 0.35f);
	for (int32 I = 0; I < 4; I++)
	{
		// The flash itself: a few short fat streaks thrown forwards and sideways.
		FBit& B = Take(Hot);
		B.P = At;
		B.V = (I == 0 ? Dir : Rng.VRandCone(Dir, 1.2f)) * (I == 0 ? 700.0 : 330.0) * Size;
		B.S = FVector(0.02, 0.05, 0.05) * Size;
		B.C = FLinearColor(1.f, 0.7f, 0.35f, 60.f);
		B.Life = 0.045f;
		B.Gravity = 0.f;
		B.bStretch = true;
	}
	Smoke(At + Dir * 10.0, Dir * 160.0, 11.f * Size, 0.9f, 2);
}

void ASbFx::Shell(const FVector& At, const FVector& Dir, const FVector& Carry, float Size)
{
	FBit& B = Take(Brass);
	B.P = At;
	B.V = Rng.VRandCone(Dir.GetSafeNormal(), 0.25f) * Rng.FRandRange(190.f, 300.f) + Carry * 0.6;
	B.W = Rng.GetUnitVector() * Rng.FRandRange(18.f, 42.f);
	B.Q = FQuat(Rng.GetUnitVector(), Rng.FRandRange(0.f, 6.f));
	B.S = FVector(0.0095, 0.0095, 0.022) * Size;
	B.Life = 14.f;
	B.Bounce = 0.38f;
}

void ASbFx::Hit(const FVector& At, const FVector& Normal, FName Surface, float Size)
{
	const bool bMetal = Surface == TEXT("metal");
	Sparks(At, Normal, FMath::RoundToInt((bMetal ? 16 : 7) * Size), bMetal ? 950.f : 560.f, bMetal ? FLinearColor(1.f, 0.6f, 0.22f) : FLinearColor(1.f, 0.72f, 0.42f), 1.0f);
	if (bMetal) Lamp(At + Normal * 6.0, FLinearColor(1.f, 0.6f, 0.25f), 5.f * Size, 0.08f, 320.f);
	else Smoke(At + Normal * 4.0, Normal * 120.0, 13.f * Size, 1.1f, 3);
	if (Surface == TEXT("wood")) Pieces(TEXT("planks"), At, Normal * 260.0, FVector(3));
	const TCHAR* Name = bMetal ? TEXT("hit_metal") : Surface == TEXT("wood") ? TEXT("hit_wood") : Surface == TEXT("marble") ? TEXT("hit_marble") : Surface == TEXT("plastic") ? TEXT("hit_plastic") : Surface == TEXT("soft") || Surface == TEXT("fabric") ? TEXT("hit_soft") : TEXT("hit_concrete");
	SoundAt(Name, At, 0.7f * Size);
	if (bMetal && Rng.FRand() < 0.35f) SoundAt(TEXT("ricochet"), At, 0.5f);
}

/** No blood, ever: armour sparks, neon fluid and grit. */
void ASbFx::HitBody(const FVector& At, const FVector& Out, bool bHead)
{
	Sparks(At, Out, bHead ? 22 : 11, 780.f, FLinearColor(0.86f, 1.f, 0.12f), 0.9f);
	Sparks(At, Out, bHead ? 10 : 4, 620.f, FLinearColor(1.f, 0.5f, 0.15f), 1.2f);
	Lamp(At + Out * 8.0, FLinearColor(0.8f, 1.f, 0.2f), bHead ? 9.f : 4.f, 0.1f, 380.f);
	SoundAt(bHead ? TEXT("hit_head") : TEXT("hit_armour"), At, bHead ? 1.f : 0.75f);
}

void ASbFx::Slam(const FVector& At, const FVector& Normal, FName Surface, float Size)
{
	Smoke(At, Normal * 90.0, 30.f * Size, 1.4f, FMath::RoundToInt(4 * Size) + 1);
	if (Normal.Z > 0.6) Splash(At, FVector::ZeroVector, Size * 0.8f);
	SoundAt(Surface == TEXT("metal") ? TEXT("slam_metal") : Surface == TEXT("wood") ? TEXT("slam_wood") : Size > 0.7f ? TEXT("slam_concrete") : TEXT("body_fall"), At, FMath::Clamp(Size, 0.25f, 1.f));
}

void ASbFx::Splash(const FVector& At, const FVector& Dir, float Size)
{
	for (int32 I = 0; I < 22 * Size; I++)
	{
		FBit& B = Take(Hot);
		const float A = Rng.FRandRange(0.f, 2.f * PI);
		B.P = At + FVector(FMath::Cos(A), FMath::Sin(A), 0) * Rng.FRandRange(5.f, 35.f) + FVector(0, 0, 2);
		B.V = (FVector(FMath::Cos(A), FMath::Sin(A), 0) * 180.0 + Dir * 220.0 + FVector(0, 0, Rng.FRandRange(120.f, 330.f))) * Size;
		B.S = FVector(0.006, 0.006, 0.006);
		B.C = FLinearColor(0.35f, 0.5f, 0.8f, 0.7f);
		B.Life = Rng.FRandRange(0.25f, 0.6f);
		B.bStretch = true;
	}
}

void ASbFx::Hole(const FVector& At, const FVector& Normal, float Size)
{
	if (HoleLooks.IsEmpty()) return;
	const FRotator Face = (FQuat(Normal, Rng.FRandRange(0.f, 6.28f)) * (-Normal).ToOrientationQuat()).Rotator();
	UDecalComponent* D = nullptr;
	if (Holes.Num() < 160)
	{
		D = NewObject<UDecalComponent>(this);
		D->SetUsingAbsoluteLocation(true);
		D->SetUsingAbsoluteRotation(true);
		D->SetUsingAbsoluteScale(true);
		D->SetupAttachment(GetRootComponent());
		D->RegisterComponent();
		Holes.Add(D);
	}
	else
	{
		D = Holes[NextHole];
		NextHole = (NextHole + 1) % Holes.Num();
	}
	D->DecalSize = FVector(6.f + Size * 0.15f, Size, Size) * Rng.FRandRange(0.8f, 1.25f);
	D->SetDecalMaterial(HoleLooks[Rng.RandHelper(HoleLooks.Num())]);
	D->SetWorldLocationAndRotation(At, Face);
	D->SetFadeScreenSize(0.002f);
	D->MarkRenderStateDirty();
}

void ASbFx::Shards(const FVector& Middle, const FVector& Velocity, const FVector& Half, const FQuat& Turn, int32 Count, const FVector& Break)
{
	for (int32 I = 0; I < Count; I++)
	{
		FBit& B = Take(Glass[Rng.RandHelper(8)]);
		const FVector Off(Rng.FRandRange(-1.f, 1.f) * Half.X, Rng.FRandRange(-1.f, 1.f) * Half.Y, Rng.FRandRange(-1.f, 1.f) * Half.Z);
		B.P = Middle + Turn.RotateVector(Off);
		const double Close = Break.IsZero() ? 0.7 : FMath::Exp(-FVector::Dist(B.P, Break) / 70.0);
		// What is near the blow goes with it; the rest simply loses its grip and falls.
		B.V = Velocity * (0.25 + 1.3 * Close) + Rng.GetUnitVector() * (40.0 + 170.0 * Close);
		B.W = Rng.GetUnitVector() * Rng.FRandRange(2.f, 16.f);
		B.Q = Turn * FQuat(FVector(0, 1, 0), Rng.FRandRange(0.f, 6.28f));
		B.S = FVector(FMath::Pow(Rng.FRandRange(0.25f, 1.f), 1.7f) * (Count > 20 ? 0.34f : 0.12f));
		B.Life = Rng.FRandRange(5.f, 9.f);
		B.Bounce = 0.24f;
	}
}

void ASbFx::Pieces(FName Kind0, const FVector& At, const FVector& Velocity, const FVector& Half)
{
	if (Kind0 == TEXT("glass"))
	{
		Shards(At, Velocity, Half, FQuat::Identity, 14);
		SoundAt(TEXT("glass_small"), At, 0.8f);
		return;
	}
	const bool bSmall = Half.Size() < 12.0;
	for (int32 I = 0; I < (bSmall ? 3 : 12); I++)
	{
		FPool* P = Broken.Find(FName(*FString::Printf(TEXT("%s%d"), *Kind0.ToString(), Rng.RandHelper(2))));
		if (!P) return;
		FBit& B = Take(*P);
		B.P = At + FVector(Rng.FRandRange(-1.f, 1.f) * Half.X, Rng.FRandRange(-1.f, 1.f) * Half.Y, Rng.FRandRange(-1.f, 1.f) * Half.Z) * 0.7;
		B.V = Velocity + Rng.GetUnitVector() * 220.0 + FVector(0, 0, 160);
		B.W = Rng.GetUnitVector() * Rng.FRandRange(4.f, 18.f);
		B.Q = FQuat(Rng.GetUnitVector(), Rng.FRandRange(0.f, 6.28f));
		B.S = FVector(bSmall ? Rng.FRandRange(0.1f, 0.22f) : Rng.FRandRange(0.6f, 1.1f));
		B.Life = bSmall ? 2.5f : Rng.FRandRange(9.f, 14.f);
		B.Bounce = 0.3f;
	}
	if (!bSmall)
	{
		Smoke(At, FVector(0, 0, 60), static_cast<float>(Half.Size()) * 0.7f, 1.6f, 5);
		SoundAt(*FString::Printf(TEXT("break_%s"), Kind0 == TEXT("planks") ? TEXT("wood") : *Kind0.ToString()), At, 1.f);
	}
}

void ASbFx::Toss(UStaticMesh* Mesh, const FTransform& From, const FVector& Velocity, const FVector& Spin)
{
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), From, P);
	if (!A) return;
	A->SetMobility(EComponentMobility::Movable);
	UStaticMeshComponent* C = A->GetStaticMeshComponent();
	C->SetStaticMesh(Mesh);
	C->SetCollisionProfileName(TEXT("PhysicsActor"));
	C->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	C->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	C->SetSimulatePhysics(true);
	C->SetMassOverrideInKg(NAME_None, 2.6f, true);
	C->SetPhysicsLinearVelocity(Velocity);
	C->SetPhysicsAngularVelocityInRadians(Spin);
	A->SetLifeSpan(30.f);
}

void ASbFx::Blast(const FVector& At, float Radius)
{
	Lamp(At + FVector(0, 0, 40), FLinearColor(1.f, 0.52f, 0.18f), 900.f, 0.55f, 2600.f);
	Lamp(At + FVector(0, 0, 90), FLinearColor(1.f, 0.3f, 0.08f), 160.f, 1.4f, 1600.f);
	Sparks(At, FVector::UpVector, 90, 1700.f, FLinearColor(1.f, 0.5f, 0.14f), 1.5f);
	Smoke(At + FVector(0, 0, 30), FVector(0, 0, 260), Radius * 0.24f, 2.8f, 16);
	SoundAt(TEXT("boom_near"), At, 1.4f);
	if (const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0))
		if (ASbRunner* R = const_cast<ASbRunner*>(Cast<ASbRunner>(P))) R->Shake(FMath::Clamp(1.4f - static_cast<float>(FVector::Dist(P->GetActorLocation(), At)) / 1400.f, 0.f, 1.f));
}

void ASbFx::NeonAt(const FVector& At)
{
	for (FSign& S : Signs)
	{
		if (S.bOut) continue;
		const FVector D = (At - S.At).GetAbs() - S.Half - FVector(16);
		if (D.X > 0 || D.Y > 0 || D.Z > 0) continue;
		if (++S.Hits < 2) return;
		S.bOut = true;
		Sparks(S.At, FVector(0, 0, -1), 60, 900.f, S.C, 1.6f);
		Lamp(S.At, S.C, 90.f, 0.25f, 1200.f);
		SoundAt(TEXT("neon_burst"), S.At, 1.f);
		// The light it gave goes with it, bounce and all.
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			if (ULightComponent* L = It->FindComponentByClass<ULightComponent>())
				if (*It != this && FVector::Dist(It->GetActorLocation(), S.At) < S.Half.GetMax() + 60.0) L->SetVisibility(false);
		return;
	}
}

/* ------------------------------------------------------------------ sound */
USoundBase* ASbFx::Take(const TCHAR* Name)
{
	const int32* Count = Takes.Find(Name);
	if (!Count || *Count < 1) return nullptr;
	const FString Full = FString::Printf(TEXT("%s_%d"), Name, Rng.RandRange(1, *Count));
	if (const TObjectPtr<USoundBase>* Have = Waves.Find(Full)) return *Have;
	USoundBase* S = Asset<USoundBase>(FString(TEXT("/Game/Slowburn/Audio/")) + Full);
	Waves.Add(Full, S);
	return S;
}

void ASbFx::SoundAt(const TCHAR* Name, const FVector& At, float Volume, float Pitch)
{
	USoundBase* S = Take(Name);
	if (!S || Volume < 0.02f) return;
	// Slow motion drags every sound down with it, but not so far that it stops being a gunshot.
	const float Slow = FMath::Lerp(1.f, 0.42f, USbClock::Of(this)->GetBurn());
	UGameplayStatics::PlaySoundAtLocation(this, S, At, FRotator::ZeroRotator, Volume, Pitch * Slow * Rng.FRandRange(0.96f, 1.04f), 0.f, Near);
}

void ASbFx::Sound2D(const TCHAR* Name, float Volume, float Pitch)
{
	if (USoundBase* S = Take(Name)) UGameplayStatics::PlaySound2D(this, S, Volume, Pitch, 0.f, nullptr, nullptr, false);
}

void ASbFx::Clean()
{
	for (UDecalComponent* D : Holes) if (D) D->SetDecalMaterial(nullptr);
	NextHole = 0;
}
