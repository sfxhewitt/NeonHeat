#include "SbFoe.h"
#include "SbBodyAnim.h"
#include "SbBodyBuild.h"
#include "SbClock.h"
#include "SbDirector.h"
#include "SbFx.h"
#include "SbGuns.h"
#include "SbRunner.h"
#include "SbThings.h"
#include "Slowburn.h"
#include "AIController.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NavigationSystem.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "UObject/ConstructorHelpers.h"

ASbFoe::ASbFoe(const FObjectInitializer& Init) : Super(Init)
{
	PrimaryActorTick.bCanEverTick = true;
	Tags.Add(TEXT("foe"));
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	AIControllerClass = AAIController::StaticClass();
	bUseControllerRotationYaw = false;
	GetCapsuleComponent()->InitCapsuleSize(30.f, 90.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);

	USkeletalMeshComponent* M = GetMesh();
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Body(TEXT("/Game/Slowburn/Characters/SK_scrapper.SK_scrapper"));
	if (Body.Succeeded()) M->SetSkeletalMeshAsset(Body.Object);
	M->SetUsingAbsoluteLocation(true);
	M->SetUsingAbsoluteRotation(true);
	M->SetAnimInstanceClass(USbBodyAnim::StaticClass());
	M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	M->BoundsScale = 1.5f;
	// Alive, the ragdoll's shapes are there only to be shot at.
	M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	M->SetCollisionObjectType(ECC_PhysicsBody);
	M->SetCollisionResponseToAllChannels(ECR_Ignore);
	M->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Block);

	Gun = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Gun"));
	Gun->SetupAttachment(GetRootComponent());
	Gun->SetUsingAbsoluteLocation(true);
	Gun->SetUsingAbsoluteRotation(true);
	Gun->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	UCharacterMovementComponent* C = GetCharacterMovement();
	C->bOrientRotationToMovement = false;
	C->MaxStepHeight = 32.f;
	C->MaxAcceleration = 1700.f;
	C->BrakingDecelerationWalking = 1700.f;
	C->bUseRVOAvoidance = true;
	C->AvoidanceConsiderationRadius = 140.f;
	AddTickPrerequisiteComponent(C);
	M->AddTickPrerequisiteActor(this);
}

void ASbFoe::Setup(FName InType, ASbDirector* InDirector, int32 InSeed)
{
	Type = InType;
	Director = InDirector;
	Rng.Initialize(InSeed);
}

void ASbFoe::BeginPlay()
{
	Super::BeginPlay();
	Def = FSbData::Get().Foe(Type);
	Hp = Def.Hp;
	ActSeed = Rng.FRand();
	Anim.Init(GetMesh(), TEXT("scrapper"), Rng.RandHelper(1 << 20));
	Bones = SbBodyBuild::Make(this, GetMesh()->GetSkeletalMeshAsset());
	if (Bones) GetMesh()->SetPhysicsAsset(Bones, true);
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->OnComponentHit.AddDynamic(this, &ASbFoe::OnBodyHit);
	if (!Def.Weapon.IsNone())
	{
		const FString Name = FString::Printf(TEXT("wpn_%s"), *Def.Weapon.ToString());
		Gun->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Slowburn/Weapons/%s.%s"), *Name, *Name)));
	}
	// One body, four faces: show one of the spare kits, hide the rest.
	const int32 Kit = Rng.RandRange(1, 4);
	USkeletalMeshComponent* M = GetMesh();
	for (int32 I = 0; I < M->GetNumMaterials(); I++)
	{
		const FString Slot = M->GetMaterialSlotNames().IsValidIndex(I) ? M->GetMaterialSlotNames()[I].ToString() : FString();
		if (Slot.StartsWith(TEXT("kit")) && Slot != FString::Printf(TEXT("kit%d"), Kit)) M->ShowMaterialSection(I, I, false, 0);
	}
	Until = Rng.FRandRange(0.15f, 0.5f);
	Aim = GetActorRotation();
}

void ASbFoe::EndPlay(const EEndPlayReason::Type Why)
{
	if (Director) Director->Leave(this, Cover);
	Super::EndPlay(Why);
}

FVector ASbFoe::Feet() const { return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight()); }

FVector ASbFoe::GetTargetLocation(AActor*) const
{
	return IsUp() ? GetActorLocation() + FVector(0, 0, 20) : GetMesh()->GetSocketLocation(TEXT("spine2"));
}

void ASbFoe::Set(ESbAct To)
{
	Act = To;
	ActT = 0.f;
}

bool ASbFoe::Sees() const
{
	const ASbRunner* R = Director ? Director->Hero() : nullptr;
	if (!R || !R->IsUp()) return false;
	FHitResult Hit;
	// By what a bullet would meet, not by the plain blocks people walk against: those stand proud of the real walls. Windows do not count.
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbSee), true, this);
	Q.AddIgnoredActor(R);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Anim.Bone(TEXT("head")), R->Chest(), Sb::BulletChannel, Q)) return true;
	return Cast<ASbGlass>(Hit.GetActor()) || Cast<ASbFoe>(Hit.GetActor());
}

FString ASbFoe::State() const
{
	static const TCHAR* Names[] = {TEXT("spawn"), TEXT("move"), TEXT("hide"), TEXT("windup"), TEXT("fire"), TEXT("rest"), TEXT("stalk"), TEXT("swing"), TEXT("stagger"), TEXT("down")};
	const FVector P = GetActorLocation();
	return FString::Printf(TEXT("%s %s %.1fs at %.0f %.0f %.0f goal %.0f %.0f speed %.0f%s%s"), *Type.ToString(), Names[static_cast<int32>(Act)], ActT, P.X, P.Y, P.Z, Goal.X, Goal.Y, GetVelocity().Size2D(), Sees() ? TEXT(" sees") : TEXT(""), bToken ? TEXT(" token") : TEXT(""));
}

void ASbFoe::Go(const FVector& To, float Speed)
{
	Goal = To;
	GetCharacterMovement()->MaxWalkSpeed = Speed;
	if (AAIController* C = Cast<AAIController>(GetController())) C->MoveToLocation(To, 25.f, false, true, true, true);
}

void ASbFoe::Halt()
{
	if (AAIController* C = Cast<AAIController>(GetController())) C->StopMovement();
}

/** Choose where to fight from next, and set off. */
void ASbFoe::Place()
{
	const ASbRunner* R = Director->Hero();
	if (!R) return;
	Bursts = 0;
	if (Def.bMelee) { Set(ESbAct::Stalk); return; }
	const float Away = static_cast<float>(FVector::Dist2D(R->GetActorLocation(), GetActorLocation()));
	const float Want = Type == TEXT("shotgunner") ? FMath::Clamp(Away - 360.f, Def.Near + 80.f, Def.Best) : Def.Best;
	FVector Spot;
	Cover = Director->TakeCover(this, Cover, Want, Rng, Spot);
	if (Cover == INDEX_NONE)
	{
		// Nowhere to hide: keep moving sideways in the open.
		const FVector Out = (GetActorLocation() - R->GetActorLocation()).GetSafeNormal2D(), Across(-Out.Y, Out.X, 0);
		// Up on the bridge, or down below it, stay on your own level.
		const bool bLevel = FMath::Abs(GetActorLocation().Z - R->GetActorLocation().Z) < 150.0;
		Spot = bLevel ? R->GetActorLocation() + Out * Want + Across * Rng.FRandRange(-300.f, 300.f) : GetActorLocation();
		FNavLocation On;
		if (const UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(GetWorld())) if (Nav->GetRandomReachablePointInRadius(Spot, bLevel ? 250.f : 420.f, On)) Spot = On.Location;
	}
	Go(Spot, Def.Run);
	Until = 2.5f + static_cast<float>(FVector::Dist2D(Spot, GetActorLocation())) / Def.Run * 1.9f;
	Set(ESbAct::Move);
}

void ASbFoe::Think(float Dt)
{
	const ASbRunner* R = Director ? Director->Hero() : nullptr;
	if (!R || !R->IsUp())
	{
		bToken = bWantsToken = false;
		if (Act != ESbAct::Stagger) Halt();
		Aiming = Sb::Damp(Aiming, 0.f, 3.f, Dt);
		return;
	}
	const FVector To = R->Chest() - Anim.Bone(TEXT("spine3"));
	const float Away = static_cast<float>(To.Size2D());
	const bool bShoots = Act == ESbAct::Windup || Act == ESbAct::Fire || Act == ESbAct::Rest || Act == ESbAct::Hide;
	Aiming = Sb::Damp(Aiming, bShoots || Act == ESbAct::Move ? 1.f : 0.3f, 8.f, Dt);
	// Their aim trails yours, less so the longer they line up: the wind-up is your warning.
	const float Track = Act == ESbAct::Fire ? 2.2f : 6.5f;
	Aim = FMath::RInterpTo(Aim, To.Rotation(), Dt, Track);
	const FVector V = GetVelocity();
	const bool bRunning = Act == ESbAct::Move && V.Size2D() > Def.Combat * 1.1f && Away > Def.Near;
	const float Face = bRunning ? static_cast<float>(V.Rotation().Yaw) : static_cast<float>(To.Rotation().Yaw);
	SetActorRotation(FRotator(0, Sb::DampAngle(GetActorRotation().Yaw, Face, 9.f, Dt), 0));

	switch (Act)
	{
	case ESbAct::Spawn:
		if (ActT > Until) { Director->Shout(this); Place(); }
		break;
	case ESbAct::Move:
		if (FVector::Dist2D(Goal, GetActorLocation()) < 60.0 || ActT > Until)
		{
			Halt();
			Until = Rng.FRandRange(Def.HideMin, Def.HideMax);
			Set(ESbAct::Hide);
		}
		break;
	case ESbAct::Hide:
		bWantsToken = ActT > Until;
		if (bToken && Sees()) { bWantsToken = false; Set(ESbAct::Windup); }
		else if (ActT > Until + 2.6f) { Director->Release(this); Place(); }
		break;
	case ESbAct::Windup:
		HitGlow = FMath::Max(HitGlow, 0.35f * ActT / Def.Windup);
		if (ActT > Def.Windup)
		{
			Shots = Rng.RandRange(Def.ShotsMin, Def.ShotsMax);
			NextShot = 0.f;
			Set(ESbAct::Fire);
		}
		break;
	case ESbAct::Fire:
		NextShot -= Dt;
		if (NextShot <= 0.f && Shots > 0)
		{
			FireOne();
			Shots--;
			NextShot = Def.Interval;
		}
		if (Shots <= 0)
		{
			Director->Release(this);
			Bursts++;
			Until = Rng.FRandRange(Def.RestMin, Def.RestMax);
			Set(ESbAct::Rest);
		}
		break;
	case ESbAct::Rest:
		if (ActT > Until)
		{
			if (Bursts >= Def.BurstsPerSpot || !Sees()) Place();
			else { Until = Rng.FRandRange(Def.HideMin, Def.HideMax); Set(ESbAct::Hide); }
		}
		break;
	case ESbAct::Stalk:
		ThinkT -= Dt;
		if (ThinkT <= 0.f) { ThinkT = 0.25f; Go(R->GetActorLocation(), Away > 350.f ? Def.Run : Def.Combat * 1.3f); }
		if (Away < 140.f && FMath::Abs(To.Z) < 120.0) { Halt(); Anim.Play(TEXT("punch")); Set(ESbAct::Swing); }
		break;
	case ESbAct::Swing:
		if (ActT > Def.Windup && Shots == 0) { Punch(); Shots = 1; }
		if (ActT > Def.Windup + 0.7f) { Shots = 0; Set(ESbAct::Stalk); }
		break;
	case ESbAct::Stagger:
		if (ActT > Def.StaggerTime) { if (Def.bMelee) Set(ESbAct::Stalk); else Place(); }
		break;
	default: break;
	}
}

void ASbFoe::FireOne()
{
	const ASbRunner* R = Director->Hero();
	const FSbGun& G = FSbData::Get().Gun(Def.Weapon);
	const FTransform Hand = Anim.Socket(false);
	const FVector Muzzle = Hand.TransformPosition(G.Muzzle);
	const float Away = static_cast<float>(FVector::Dist(R->Chest(), Muzzle));
	// They lead you, but only so far, and miss by a set amount at the target rather than by an angle: fair at any range.
	const FVector At = R->Chest() + R->GetVelocity() * (Away / Def.Bullet) * Rng.FRandRange(0.4f, 0.9f) + Rng.GetUnitVector() * Def.Error * 100.f * Rng.FRandRange(0.3f, 1.f);
	const FVector Dir = (At - Muzzle).GetSafeNormal();
	for (int32 I = 0; I < Def.Pellets; I++)
	{
		USbBullets::FBullet B;
		B.Pos = B.Prev = Muzzle;
		B.Dir = Def.Spread > 0.f ? Rng.VRandCone(Dir, Def.Spread) : Dir;
		B.Speed = Def.Bullet;
		B.Damage = Def.Damage;
		B.Left = 9000.f;
		B.Gun = Def.Weapon;
		B.Owner = this;
		USbBullets::Of(this)->Shoot(B);
	}
	Anim.Recoil(Type == TEXT("shotgunner") ? 1.4f : 0.45f, 0);
	if (ASbFx* Fx = ASbFx::Of(this))
	{
		Fx->Muzzle(Muzzle, Dir, 0.8f, FLinearColor(1.f, 0.72f, 0.2f));
		Fx->Shell(Hand.TransformPosition(G.Eject), Hand.GetRotation().RotateVector(FVector(1, 0, 0.6)), GetVelocity(), 1.f);
		Fx->SoundAt(Type == TEXT("shotgunner") ? TEXT("foe_shotgun") : TEXT("foe_smg"), Muzzle, 0.9f);
	}
}

void ASbFoe::Punch()
{
	ASbRunner* R = Director->Hero();
	const FVector To = R->GetActorLocation() - GetActorLocation();
	if (To.Size2D() < 175.0 && FMath::Abs(To.Z) < 110.0 && (GetActorForwardVector() | To.GetSafeNormal2D()) > 0.4)
	{
		R->TakeDamage(Def.Damage, FDamageEvent(), nullptr, this);
		if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("hit_soft"), R->GetActorLocation(), 1.f);
	}
}

void ASbFoe::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ActT += DeltaSeconds;
	HitGlow = Sb::Damp(HitGlow, 0.f, 14.f, DeltaSeconds);
	if (Anim.Skin) Anim.Skin->SetScalarParameterValue(TEXT("Hit"), HitGlow);
	if (!IsUp()) { Tumble(DeltaSeconds); return; }
	StaggerLoad = FMath::Max(0.f, StaggerLoad - DeltaSeconds * 40.f);
	Think(DeltaSeconds);
	const FVector At = Feet();
	GetMesh()->SetWorldLocationAndRotation(At, FQuat::Identity);
	FSbAnimIn In;
	In.Dt = DeltaSeconds;
	In.Feet = At;
	In.Velocity = GetVelocity();
	In.Yaw = GetActorRotation().Yaw;
	In.AimYaw = Aim.Yaw;
	In.AimPitch = Aim.Pitch;
	In.Aiming = Def.bMelee ? 0.f : Aiming;
	CrouchNow = Sb::Damp(CrouchNow, Act == ESbAct::Hide && Cover != INDEX_NONE && Director->IsLowCover(Cover) ? 1.f : 0.f, 10.f, DeltaSeconds);
	In.Crouch = CrouchNow;
	In.bGrounded = GetCharacterMovement()->IsMovingOnGround();
	In.Weapon = Def.Weapon;
	Anim.Update(In);
	const FTransform Hand = Anim.Socket(false);
	Gun->SetWorldLocationAndRotation(Hand.GetLocation(), Hand.GetRotation());
}

/* ------------------------------------------------------------------ being hit */

void ASbFoe::Struck(const FHitResult& Hit, const FVector& Dir, float Damage, const FSbGun& G, float Burn)
{
	FSbData& D = FSbData::Get();
	const FName Bone = Hit.BoneName.IsNone() ? FName(TEXT("spine3")) : Hit.BoneName;
	const bool bHead = Bone == TEXT("head") || Bone == TEXT("neck");
	const FString Name = Bone.ToString();
	const bool bLimb = Name.Contains(TEXT("arm")) || Name.StartsWith(TEXT("calf")) || Name.StartsWith(TEXT("foot"));
	const float Dealt = Damage * (bHead ? G.Headshot : bLimb ? 0.8f : 1.f);
	const float Slow = FMath::Clamp(Burn * 1.4f, 0.f, 1.f);
	const float P = G.Push * FMath::Lerp(1.f, D.Num(TEXT("feel.hits.burnPush"), 0.5f), Slow);
	const float L = G.Lift * FMath::Lerp(1.f, D.Num(TEXT("feel.hits.burnLift"), 0.95f), Slow);
	const float S = G.Spin * FMath::Lerp(1.f, D.Num(TEXT("feel.hits.burnSpin"), 0.8f), Slow);
	HitGlow = 1.f;
	ASbFx* Fx = ASbFx::Of(this);
	if (Fx) Fx->HitBody(Hit.ImpactPoint, -Dir, bHead);
	USbClock* Clock = USbClock::Of(this);

	if (!IsUp())
	{
		// Juggling: each round in slow motion is felt a little now and mostly later.
		Push(Bone, Hit.ImpactPoint, Dir, P, L, S);
		if (Burn > 0.35f)
		{
			Banked += Dir * G.Stack;
			BankedStack += G.Stack;
		}
		if (bAirborne) { AirHits++; Clock->Refill(D.Num(TEXT("feel.slowburn.juggle"), 0.012f)); Director->Score(TEXT("juggle"), this); }
		return;
	}
	Hp -= Dealt;
	Anim.Flinch(Bone, Dir, FMath::Clamp(Dealt / 40.f, 0.2f, 1.f));
	if (bHead) Clock->Refill(D.Num(TEXT("feel.slowburn.headshot"), 0.07f));
	if (Hp <= 0.f)
	{
		Knock(Dir, Bone, Hit.ImpactPoint, P, L, S);
		if (Burn > 0.35f) { Banked = Dir * G.Stack; BankedStack = G.Stack; }
		Director->Score(bHead ? TEXT("headshot") : TEXT("knockout"), this);
		if (Burn < 0.1f) Clock->HitStop(0.045f, 0.12f);
		return;
	}
	StaggerLoad += Dealt;
	if (StaggerLoad > Def.Stagger && Act != ESbAct::Stagger)
	{
		StaggerLoad = 0.f;
		Director->Release(this);
		Halt();
		LaunchCharacter(Dir.GetSafeNormal2D() * 160.0, true, false);
		Set(ESbAct::Stagger);
	}
}

void ASbFoe::Blown(const FVector& From, const FVector& Dir, float Damage, float PushBy, float LiftBy)
{
	Hp -= Damage;
	const FVector At = GetTargetLocation();
	if (IsUp() && Hp <= 0.f) { Knock(Dir, TEXT("spine2"), At, PushBy, LiftBy, 9.f); Director->Score(TEXT("explosive"), this); }
	else if (!IsUp()) Push(TEXT("spine2"), At, Dir, PushBy, LiftBy, 9.f);
}

void ASbFoe::Bowled(const FVector& Velocity)
{
	if (!IsUp()) return;
	Hp = 0.f;
	Knock(Velocity.GetSafeNormal(), TEXT("spine2"), GetTargetLocation(), FMath::Min(700.f, static_cast<float>(Velocity.Size()) * 0.7f), 160.f, 6.f);
	Director->Score(TEXT("bowled"), this);
}

/** Lights out: from a character to a physical body, carrying on whatever it was doing. */
void ASbFoe::Knock(const FVector& Dir, FName Bone, const FVector& At, float PushBy, float LiftBy, float SpinBy)
{
	const FVector Was = GetVelocity();
	Director->Release(this);
	Director->Leave(this, Cover);
	Cover = INDEX_NONE;
	Set(ESbAct::Down);
	Halt();
	GetCharacterMovement()->DisableMovement();
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	USkeletalMeshComponent* M = GetMesh();
	M->SetCollisionObjectType(ECC_PhysicsBody);
	M->SetCollisionResponseToAllChannels(ECR_Block);
	M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	M->SetNotifyRigidBodyCollision(true);
	M->bUpdateJointsFromAnimation = true;
	M->SetAllBodiesSimulatePhysics(true);
	M->SetAllBodiesPhysicsBlendWeight(1.f);
	// We apply gravity ourselves: bodies hang in slow motion.
	M->SetEnableGravity(false);
	M->SetPhysicsLinearVelocity(Was * 0.7);
	M->SetAllMotorsAngularPositionDrive(true, true);
	M->SetAllMotorsAngularVelocityDrive(true, true);
	M->SetAllUseCCD(true);
	M->WakeAllRigidBodies();
	Push(Bone, At, Dir, PushBy, LiftBy, SpinBy);
	// The gun has its own ideas.
	if (Gun->GetStaticMesh())
	{
		Gun->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		if (ASbFx* Fx = ASbFx::Of(this)) Fx->Toss(Gun->GetStaticMesh(), Gun->GetComponentTransform(), Was + Dir * 160.0 + FVector(0, 0, 240), Rng.GetUnitVector() * 9.0);
		Gun->SetVisibility(false);
	}
	LaunchedAt = At;
}

/** One hit on a loose body: a shove for all of it, a lift, a whip at the bone that was struck, and a turn. */
void ASbFoe::Push(FName Bone, const FVector& At, const FVector& Dir, float PushBy, float LiftBy, float SpinBy)
{
	FSbData& D = FSbData::Get();
	USkeletalMeshComponent* M = GetMesh();
	const float Cap = USbClock::Of(this)->GetBurn() > 0.35f ? D.Num(TEXT("physics.hit.maxSpeedBurn"), 5.5f) * 100 : D.Num(TEXT("physics.hit.maxSpeed"), 15) * 100;
	const float MaxRise = D.Num(TEXT("physics.hit.maxRise"), 3.7f) * 100;
	const FVector Add = Dir * PushBy + FVector(0, 0, LiftBy);
	const FVector Spun = (FVector::UpVector ^ Dir).GetSafeNormal() * SpinBy * D.Num(TEXT("physics.hit.spin"), 0.55f);
	for (FBodyInstance* B : M->Bodies)
	{
		if (!B || !B->IsInstanceSimulatingPhysics()) continue;
		FVector V = B->GetUnrealWorldVelocity() + Add;
		V.Z = FMath::Min(V.Z, static_cast<double>(MaxRise));
		B->SetLinearVelocity(V.GetClampedToMaxSize(Cap), false);
		B->SetAngularVelocityInRadians(Spun, true);
	}
	if (FBodyInstance* Struck = M->GetBodyInstance(Bone))
		Struck->AddImpulseAtPosition(Dir * Struck->GetBodyMass() * FMath::Max(120.f, PushBy * D.Num(TEXT("physics.hit.whip"), 0.95f)), At);
}

/** Time is back: everything banked lets go at once. */
void ASbFoe::Release()
{
	FSbData& D = FSbData::Get();
	const float Gain = D.Num(TEXT("physics.stack.base"), 3) * 100 + BankedStack * D.Num(TEXT("physics.stack.gain"), 1);
	const float Speed = FMath::Min(Gain, D.Num(TEXT("physics.stack.maxSpeed"), 16) * 100);
	FVector Dir = Banked.GetSafeNormal();
	const float Lift = FMath::Clamp(D.Num(TEXT("physics.stack.lift"), 0.16f) + static_cast<float>(Dir.Z), D.Num(TEXT("physics.stack.minElevation"), 0.2f), D.Num(TEXT("physics.stack.maxElevation"), 0.95f));
	Dir = FVector(Dir.X, Dir.Y, 0).GetSafeNormal() * FMath::Sqrt(1.f - Lift * Lift) + FVector(0, 0, Lift);
	const FVector Spun = (FVector::UpVector ^ Dir).GetSafeNormal() * Speed * 0.01f * D.Num(TEXT("physics.stack.spin"), 0.42f);
	for (FBodyInstance* B : GetMesh()->Bodies)
	{
		if (!B || !B->IsInstanceSimulatingPhysics()) continue;
		B->SetLinearVelocity(B->GetUnrealWorldVelocity() * D.Num(TEXT("physics.stack.keep"), 0.35f) + Dir * Speed * Rng.FRandRange(0.92f, 1.08f), false);
		B->SetAngularVelocityInRadians(Spun, true);
	}
	Banked = FVector::ZeroVector;
	BankedStack = 0.f;
	bHurled = true;
	LaunchedAt = GetTargetLocation();
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("body_launch"), LaunchedAt, 1.f);
}

void ASbFoe::Tumble(float Dt)
{
	USbClock* Clock = USbClock::Of(this);
	USkeletalMeshComponent* M = GetMesh();
	FSbData& D = FSbData::Get();
	if (BankedStack > 0.f && Clock->Phase == ESbPhase::Off) Release();
	SlamWait -= Dt;
	const FVector V = M->GetPhysicsLinearVelocity(TEXT("spine2"));
	const float Speed = static_cast<float>(V.Size()), Spin = static_cast<float>(M->GetPhysicsAngularVelocityInRadians(TEXT("spine2")).Size());
	FHitResult Under;
	const FVector Hip = M->GetSocketLocation(TEXT("hips"));
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbAir), false, this);
	bAirborne = !GetWorld()->LineTraceSingleByObjectType(Under, Hip, Hip - FVector(0, 0, 55), FCollisionObjectQueryParams(ECC_WorldStatic), Q);
	if (!bAirborne) AirHits = 0;

	// Heavier than real when time runs, so throws land with a thump; light as a coat when it does not.
	const float G = 981.f * FMath::Lerp(D.Num(TEXT("physics.world.gravityScale"), 1.18f), D.Num(TEXT("physics.world.gravityBurn"), 0.466f), Clock->GetBurn());
	for (FBodyInstance* B : M->Bodies) if (B && B->IsInstanceAwake()) B->AddForce(FVector(0, 0, -G), true, true);

	// The joints keep acting: braced and flailing in the air, letting go once it lies still.
	const float Tone = D.Num(TEXT("physics.acting.tone"), 0.46f) * (bAirborne ? 1.35f : FMath::Clamp(1.6f - ActT * 0.5f, 0.05f, 1.f) * FMath::Clamp(Speed / 200.f, 0.1f, 1.f));
	const float W = 2.f * PI * 3.f * Tone;
	M->SetAllMotorsAngularDriveParams(W * W, 2.f * 0.75f * W, 0.f);
	Anim.Act(ActT, bAirborne, Speed, Spin, ActSeed);

	// Bodies clear a path through whoever is still standing.
	if (Speed > 320.f)
		for (ASbFoe* F : Director->Foes()) if (F && F != this && F->IsUp() && FVector::Dist(F->GetTargetLocation(), GetTargetLocation()) < 95.0) F->Bowled(V);
	if (bHurled && !bAirborne && Speed < 300.f)
	{
		if (FVector::Dist2D(LaunchedAt, GetTargetLocation()) > D.Num(TEXT("feel.score.longThrow"), 9) * 100) Director->Score(TEXT("longthrow"), this);
		bHurled = false;
	}
}

void ASbFoe::OnBodyHit(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, FVector Impulse, const FHitResult& Hit)
{
	if (IsUp()) return;
	const FVector V = GetMesh()->GetPhysicsLinearVelocity(TEXT("spine2"));
	const float Into = static_cast<float>(FMath::Abs(V | Hit.ImpactNormal)), Force = FMath::Max(Into, static_cast<float>(Impulse.Size()) / 40.f);
	if (ASbGlass* Pane = Cast<ASbGlass>(Other))
	{
		if (V.Size() > 220.0) { Pane->Smash(Hit.ImpactPoint, V); Director->Score(TEXT("throughglass"), this); }
		return;
	}
	if (SlamWait > 0.f || Force < 220.f) return;
	SlamWait = 0.11f;
	ASbFx* Fx = ASbFx::Of(this);
	if (!Fx) return;
	const FName Surface = ASbFx::SurfaceOf(Hit);
	const bool bWall = FMath::Abs(Hit.ImpactNormal.Z) < 0.5;
	Fx->Slam(Hit.ImpactPoint, Hit.ImpactNormal, Surface, FMath::Clamp(Force / 900.f, 0.2f, 1.5f));
	if (bWall && Force > FSbData::Get().Num(TEXT("feel.score.splatSpeed"), 8.5f) * 100)
	{
		Fx->Hole(Hit.ImpactPoint, Hit.ImpactNormal, 70.f);
		Director->Score(TEXT("wallsplat"), this);
		if (ASbRunner* R = Director->Hero()) R->Shake(0.25f);
	}
}
