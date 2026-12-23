#include "SbThings.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbDirector.h"
#include "SbFx.h"
#include "SbGuns.h"
#include "SbRunner.h"
#include "Slowburn.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	UStaticMesh* Model(const FString& Folder, const FString& Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Slowburn/%s/%s.%s"), *Folder, *Name, *Name));
	}
}

/* ------------------------------------------------------------------ glass */
ASbGlass::ASbGlass()
{
	Pane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Pane"));
	SetRootComponent(Pane);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (Cube.Succeeded()) Pane->SetStaticMesh(Cube.Object);
	Pane->SetMobility(EComponentMobility::Movable);
	Pane->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Pane->SetCollisionObjectType(ECC_WorldDynamic);
	Pane->SetCollisionResponseToAllChannels(ECR_Block);
	Pane->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Pane->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Pane->SetCastShadow(false);
}

void ASbGlass::Setup(const FVector& SizeCm, const FLinearColor& Tint, float InHp)
{
	Size = SizeCm;
	Hp = Full = InHp;
	// The pane's own axes: width along X, height along Z after the level's turn, thickness along Y.
	SetActorScale3D(FVector(Size.X, FMath::Max(Size.Z, 1.2), Size.Y) / 100.0);
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Slowburn/Materials/M_Glass.M_Glass")))
	{
		UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, this);
		D->SetVectorParameterValue(TEXT("Tint"), Tint);
		Pane->SetMaterial(0, D);
	}
}

void ASbGlass::Shot(const FVector& At, const FVector& Dir, float Damage)
{
	if (bBroken) return;
	Hp -= Damage;
	if (ASbFx* Fx = ASbFx::Of(this))
	{
		Fx->SoundAt(TEXT("glass_crack"), At, 0.9f);
		Fx->Shards(At, Dir * 260.0, FVector(14, 2, 14), GetActorQuat(), 8);
	}
	if (Hp <= 0.f) Smash(At, Dir * 300.0);
}

void ASbGlass::Smash(const FVector& At, const FVector& Velocity)
{
	if (bBroken) return;
	bBroken = true;
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	const double Area = Size.X * Size.Y;
	if (ASbFx* Fx = ASbFx::Of(this))
	{
		Fx->Shards(GetActorLocation(), Velocity * 0.45, FVector(Size.X * 0.5, 1, Size.Y * 0.5), GetActorQuat(), FMath::Clamp(FMath::RoundToInt32(Area / 210.0), 40, 220), At);
		Fx->SoundAt(Area > 25000 ? TEXT("glass_big") : TEXT("glass_mid"), At, 1.f);
	}
}

void ASbGlass::Mend()
{
	bBroken = false;
	Hp = Full;
	SetActorHiddenInGame(false);
	SetActorEnableCollision(true);
}

/* ------------------------------------------------------------------ props */
ASbProp::ASbProp()
{
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	SetRootComponent(Body);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Block);
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Body->SetNotifyRigidBodyCollision(true);
}

void ASbProp::Setup(FName InType)
{
	Type = InType;
	const TSharedPtr<FJsonObject> O = FSbData::Get().Obj(*FString::Printf(TEXT("props.%s"), *Type.ToString()));
	if (!O.IsValid()) { Destroy(); return; }
	Body->SetStaticMesh(Model(TEXT("Props"), O->GetStringField(TEXT("mesh"))));
	Mass = static_cast<float>(O->GetNumberField(TEXT("mass")));
	Hp = static_cast<float>(O->GetNumberField(TEXT("hp")));
	Surface = FName(*O->GetStringField(TEXT("surface")));
	Breaks = FName(*O->GetStringField(TEXT("breaks")));
	Body->SetSimulatePhysics(true);
	Body->SetMassOverrideInKg(NAME_None, Mass, true);
	Body->SetLinearDamping(0.05f);
	Body->SetAngularDamping(0.12f);
	Body->OnComponentHit.AddDynamic(this, &ASbProp::OnHit);
	Body->PutAllRigidBodiesToSleep();
}

void ASbProp::Shot(const FVector& At, const FVector& Dir, float Push, float Damage)
{
	if (bGone) return;
	// Light things would leave the street: cap what one round can do to them.
	const float Kick = FMath::Min(Push / FMath::Max(Mass, 0.5f), 700.f) * Mass;
	Body->AddImpulseAtLocation(Dir * Kick + FVector(0, 0, Kick * 0.12f), At);
	Hp -= Damage;
	if (Hp > 0.f) return;
	if (Breaks == TEXT("explode") && Fuse < 0.f)
	{
		Fuse = 0.07f;
		GetWorldTimerManager().SetTimer(FuseTimer, FTimerDelegate::CreateWeakLambda(this, [this, Dir] { Break(Dir); }), Fuse, false);
	}
	else if (Breaks != TEXT("explode")) Break(Dir);
}

void ASbProp::Break(const FVector& Dir)
{
	if (bGone) return;
	bGone = true;
	const FVector At = Body->Bounds.Origin, V = Body->GetPhysicsLinearVelocity();
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	Body->SetSimulatePhysics(false);
	if (ASbFx* Fx = ASbFx::Of(this))
	{
		if (Breaks != TEXT("explode")) Fx->Pieces(Breaks, At, V + Dir * 180.0, Body->Bounds.BoxExtent);
		else Fx->Pieces(TEXT("metal"), At, V, Body->Bounds.BoxExtent);
	}
	if (Breaks == TEXT("explode"))
	{
		FSbData& D = FSbData::Get();
		USbBullets::Of(this)->Explode(At, D.Num(TEXT("physics.props.explosive.radius"), 4.6f) * 100, D.Num(TEXT("physics.props.explosive.push"), 11) * 100, D.Num(TEXT("physics.props.explosive.lift"), 4.5f) * 100, D.Num(TEXT("physics.blast.damage"), 90), this);
	}
	SetLifeSpan(0.5f);
}

void ASbProp::OnHit(UPrimitiveComponent*, AActor*, UPrimitiveComponent*, FVector Impulse, const FHitResult& Hit)
{
	const float Now = GetWorld()->GetTimeSeconds(), Speed = static_cast<float>(Impulse.Size()) / FMath::Max(Mass, 0.1f);
	if (bGone || Speed < 160.f || Now - Quiet < 0.12f) return;
	Quiet = Now;
	const FString Key = FString::Printf(TEXT("physics.props.breakSpeed.%s"), *Breaks.ToString());
	if (Speed > FSbData::Get().Num(*Key, 9.f) * 100) { Hp = 0.f; Break(-Hit.ImpactNormal); return; }
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(*FString::Printf(TEXT("hit_%s"), Surface == TEXT("fabric") ? TEXT("soft") : Surface == TEXT("tile") ? TEXT("glass") : *Surface.ToString()), Hit.ImpactPoint, FMath::Clamp(Speed / 900.f, 0.1f, 0.8f));
}

/* ------------------------------------------------------------------ pickups */
ASbPickup::ASbPickup()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(GetRootComponent());
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Glow = CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));
	Glow->SetupAttachment(GetRootComponent());
	Glow->SetRelativeLocation(FVector(0, 0, 45));
	Glow->SetIntensityUnits(ELightUnits::Candelas);
	Glow->SetIntensity(3.f);
	Glow->SetAttenuationRadius(260.f);
}

void ASbPickup::Setup(FName InKind)
{
	Kind = InKind;
	const bool bGun = FSbData::Get().GunOrder().Contains(Kind);
	Body->SetStaticMesh(bGun ? Model(TEXT("Weapons"), FString::Printf(TEXT("wpn_%s"), *Kind.ToString())) : Model(TEXT("Props"), Kind == TEXT("burn") ? TEXT("prop_coolant") : TEXT("prop_toolbox")));
	Body->SetRelativeLocation(FVector(0, 0, bGun ? 70 : 35));
	Body->SetRelativeScale3D(FVector(bGun ? 1.25 : 0.7));
	Glow->SetLightColor(bGun ? FLinearColor(1.f, 0.75f, 0.35f) : Kind == TEXT("burn") ? FLinearColor(0.024f, 0.87f, 1.f) : FLinearColor(0.25f, 1.f, 0.4f));
}

void ASbPickup::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	T += DeltaSeconds;
	Body->SetRelativeRotation(FRotator(0, T * 70.f, 0));
	ASbDirector* Dir = ASbDirector::Of(this);
	ASbRunner* R = Dir ? Dir->Hero() : nullptr;
	if (!R || !R->IsUp() || FVector::Dist2D(R->GetActorLocation(), GetActorLocation()) > 90.0 || FMath::Abs(R->Feet().Z - GetActorLocation().Z) > 120.0) return;
	ASbFx* Fx = ASbFx::Of(this);
	if (Kind == TEXT("health"))
	{
		if (R->HealthShare() > 0.99f) return;
		R->Heal(45.f);
		if (Fx) Fx->Sound2D(TEXT("pickup_health"), 0.8f);
	}
	else if (Kind == TEXT("burn"))
	{
		USbClock::Of(this)->Refill(1.f);
		if (Fx) Fx->Sound2D(TEXT("pickup_burn"), 0.8f);
	}
	else
	{
		if (R->Guns->Give(Kind)) R->Guns->SwitchTo(Kind);
		if (Fx) Fx->Sound2D(TEXT("pickup_weapon"), 0.8f);
	}
	Destroy();
}

/* ------------------------------------------------------------------ gates */
ASbGate::ASbGate()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Look = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Look"));
	Look->SetupAttachment(GetRootComponent());
	Look->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Look->SetCollisionResponseToAllChannels(ECR_Ignore);
	Look->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Block);
	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	Box->SetupAttachment(GetRootComponent());
	Box->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Box->SetCollisionObjectType(ECC_WorldStatic);
	Box->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Ignore);
	Box->SetCanEverAffectNavigation(true);
}

void ASbGate::Setup(const TSharedPtr<FJsonObject>& Row)
{
	Look->SetStaticMesh(Model(TEXT("Level"), Row->GetStringField(TEXT("mesh"))));
	Box->SetBoxExtent(FSbData::Vec(Row, TEXT("h")));
	Box->SetRelativeLocation(FSbData::Vec(Row, TEXT("c")));
	Move = FSbData::Vec(Row, TEXT("move"));
	Home = GetActorLocation();
	bool bStartsOpen = false;
	Row->TryGetBoolField(TEXT("open"), bStartsOpen);
	if (bStartsOpen) Open(true);
}

void ASbGate::Open(bool bNow)
{
	bOpen = true;
	if (bNow) K = 1.f;
	else if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("gate_open"), Box->GetComponentLocation(), 1.f);
}

void ASbGate::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bOpen || K >= 1.f) return;
	K = FMath::Min(1.f, K + DeltaSeconds / 1.4f);
	SetActorLocation(Home + Move * FMath::SmoothStep(0.f, 1.f, K));
}
