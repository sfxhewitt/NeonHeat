#include "SbRunner.h"
#include "SbBodyAnim.h"
#include "SbBodyBuild.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbFx.h"
#include "SbGuns.h"
#include "Slowburn.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float Tall = 90.f, Low = 36.f, Girth = 32.f;
	/** The tuning gives a vertical field of view; Unreal's cameras take a horizontal one. */
	float Wide(float Vertical) { return FMath::RadiansToDegrees(2.f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(Vertical) * 0.5f) * (16.f / 9.f))); }
}

ASbRunner::ASbRunner(const FObjectInitializer& Init) : Super(Init)
{
	PrimaryActorTick.bCanEverTick = true;
	GetCapsuleComponent()->InitCapsuleSize(Girth, Tall);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	bUseControllerRotationYaw = false;

	USkeletalMeshComponent* M = GetMesh();
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Body(TEXT("/Game/Slowburn/Characters/SK_runner.SK_runner"));
	if (Body.Succeeded()) M->SetSkeletalMeshAsset(Body.Object);
	// The animation core works in world space, so the mesh stands at the feet and never turns.
	M->SetUsingAbsoluteLocation(true);
	M->SetUsingAbsoluteRotation(true);
	M->SetAnimInstanceClass(USbBodyAnim::StaticClass());
	M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	M->SetCastShadow(true);
	M->BoundsScale = 1.5f;

	UCharacterMovementComponent* C = GetCharacterMovement();
	C->bOrientRotationToMovement = false;
	C->GroundFriction = 6.f;
	C->BrakingFrictionFactor = 0.f;
	C->MaxStepHeight = 32.f;
	C->SetWalkableFloorAngle(46.f);
	C->AirControl = 0.35f;
	C->FallingLateralFriction = 0.f;
	C->NavAgentProps.bCanCrouch = false;
	C->bUseSeparateBrakingFriction = true;
	C->BrakingFriction = 0.f;
	C->bRunPhysicsWithNoController = true;

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetRootComponent());
	Camera->SetUsingAbsoluteLocation(true);
	Camera->SetUsingAbsoluteRotation(true);
	Camera->bUsePawnControlRotation = false;
	Camera->SetConstraintAspectRatio(false);
	// Wider screens see more at the sides, never less at the top.
	Camera->SetAspectRatioAxisConstraint(AspectRatio_MaintainYFOV);
	Camera->bOverrideAspectRatioAxisConstraint = true;

	Guns = CreateDefaultSubobject<USbGuns>(TEXT("Guns"));
	AddTickPrerequisiteComponent(C);
	M->AddTickPrerequisiteActor(this);
}

void ASbRunner::BeginPlay()
{
	Super::BeginPlay();
	Clock = USbClock::Of(this);
	Clock->OnStart.AddUObject(this, &ASbRunner::OnSlowStart);
	Clock->OnSnap.AddUObject(this, &ASbRunner::OnSlowSnap);

	FSbData& D = FSbData::Get();
	const auto R = [&D](const TCHAR* Key, float Fallback) { return D.Num(*(FString(TEXT("feel.runner.")) + Key), Fallback); };
	MaxHp = Hp = R(TEXT("hp"), 100);
	RunSpeed = R(TEXT("run"), 5.3) * 100;
	RunFiring = R(TEXT("runFiring"), 4.4) * 100;
	SlowRun = R(TEXT("slowRun"), 5.6) * 100;
	Gravity = R(TEXT("gravity"), 22) * 100;
	TurnRate = R(TEXT("turn"), 14);
	TurnAim = R(TEXT("turnAim"), 26);
	DiveSpeed = R(TEXT("dive.speed"), 7.4) * 100;
	DiveUp = R(TEXT("dive.up"), 3.7) * 100;
	DiveGravity = R(TEXT("dive.gravity"), 9.6) * 100;
	SlideDrag = R(TEXT("dive.slide"), 7.5) * 100;
	DiveDamage = R(TEXT("dive.damageScale"), 0.45);
	RecoverT = R(TEXT("dive.recover"), 0.42);
	JumpEarly = R(TEXT("jump.early"), 0.14);
	RegenDelay = R(TEXT("regen.delay"), 4.5);
	RegenRate = R(TEXT("regen.rate"), 13);
	RegenCap = R(TEXT("regen.cap"), 0.62);
	const auto K = [&D](const TCHAR* Key, float Fallback) { return D.Num(*(FString(TEXT("feel.camera.")) + Key), Fallback); };
	Cam.Fov = K(TEXT("fov"), 52); Cam.BurnFov = K(TEXT("burnFov"), 45); Cam.DiveFov = K(TEXT("diveFov"), 50);
	Cam.Dist = K(TEXT("dist"), 2.75) * 100; Cam.BurnDist = K(TEXT("burnDist"), 2.35) * 100; Cam.DiveDist = K(TEXT("diveDist"), 3.15) * 100;
	Cam.Side = K(TEXT("side"), 0.56) * 100; Cam.Up = K(TEXT("up"), 1.52) * 100; Cam.DiveUp = K(TEXT("diveUp"), 1.05) * 100;
	Cam.PitchMin = FMath::RadiansToDegrees(K(TEXT("pitchMin"), -0.95)); Cam.PitchMax = FMath::RadiansToDegrees(K(TEXT("pitchMax"), 1.05));
	Cam.Follow = K(TEXT("follow"), 18); Cam.FollowY = K(TEXT("followY"), 10); Cam.R = K(TEXT("collideR"), 0.2) * 100;
	Cam.DiveRoll = FMath::RadiansToDegrees(K(TEXT("diveRoll"), 0.085)); Cam.Shake = FMath::RadiansToDegrees(K(TEXT("shake"), 0.035));
	Cam.TightDist = K(TEXT("tightDist"), 1.5) * 100; Cam.TightSide = K(TEXT("tightSide"), 0.34) * 100; Cam.TightLift = K(TEXT("tightLift"), 0.42) * 100;
	Cam.TightDive = K(TEXT("tightDive"), 1.9) * 100; Cam.TightDiveLift = K(TEXT("tightDiveLift"), 0.62) * 100;
	Cam.DiveFloor = K(TEXT("diveFloor"), 0.3) * 100; Cam.DiveFrame = K(TEXT("diveFrame"), 0.62);
	Dist = Cam.Dist;
	Side = Cam.Side;
	Fov = Cam.Fov;

	UCharacterMovementComponent* C = GetCharacterMovement();
	C->MaxAcceleration = R(TEXT("accel"), 42) * 100;
	C->BrakingDecelerationWalking = R(TEXT("decel"), 52) * 100;
	C->JumpZVelocity = R(TEXT("jump.up"), 5.9) * 100;
	C->GravityScale = Gravity / FMath::Abs(GetWorld()->GetDefaultGravityZ());

	Anim.Init(GetMesh(), TEXT("runner"), 7);
	if (UPhysicsAsset* PA = SbBodyBuild::Make(this, GetMesh()->GetSkeletalMeshAsset())) GetMesh()->SetPhysicsAsset(PA, true);
	Respawn(Feet(), GetActorRotation().Yaw);
}

FVector ASbRunner::Feet() const
{
	return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
}

void ASbRunner::Set(ESbRunState To)
{
	State = To;
	StateT = 0.f;
	Clock->bDiving = To == ESbRunState::Dive;
}

/** Lying down the capsule is a third as tall: a dive goes under a counter's edge, not into it. */
void ASbRunner::SetLow(bool bLow)
{
	UCapsuleComponent* Cap = GetCapsuleComponent();
	const float Was = Cap->GetUnscaledCapsuleHalfHeight(), Now = bLow ? Low : Tall;
	if (FMath::IsNearlyEqual(Was, Now)) return;
	Cap->SetCapsuleHalfHeight(Now, true);
	// In the air the body stays where it is; on the ground the feet do.
	AddActorWorldOffset(FVector(0, 0, Now - Was), false, nullptr, ETeleportType::TeleportPhysics);
}

void ASbRunner::Respawn(const FVector& At, float Yaw)
{
	USkeletalMeshComponent* M = GetMesh();
	M->SetAllBodiesSimulatePhysics(false);
	M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	M->AttachToComponent(GetRootComponent(), FAttachmentTransformRules::KeepWorldTransform);
	M->SetWorldRotation(FRotator::ZeroRotator);
	SetLow(false);
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	GetCharacterMovement()->Velocity = FVector::ZeroVector;
	SetActorLocationAndRotation(At + FVector(0, 0, Tall + 2.f), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
	Hp = MaxHp;
	Hurt = Aiming = Combat = ShakeT = Kick = Roll = Rise = Sink = 0.f;
	SinceHurt = 99.f;
	AimYaw = Yaw;
	AimPitch = 0.f;
	Subject.Reset();
	Set(ESbRunState::Move);
	Anim.Play(TEXT("none"));
	Pivot = At + FVector(0, 0, Cam.Up);
	Dist = Cam.Dist;
}

void ASbRunner::Look(float Yaw, float Pitch)
{
	AimYaw = FRotator::NormalizeAxis(AimYaw + Yaw);
	AimPitch = FMath::Clamp(AimPitch + Pitch, Cam.PitchMin, Cam.PitchMax);
}

void ASbRunner::PressBurn()
{
	if (Clock->IsSlow()) Clock->Stop();
	else if (Clock->CanStart() && IsUp()) Clock->Start();
}

void ASbRunner::OnSlowStart()
{
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->Sound2D(TEXT("slow_enter"), 0.9f);
}
void ASbRunner::OnSlowSnap()
{
	Shake(0.35f);
	Flash = 1.f;
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->Sound2D(TEXT("slow_crack"), 1.f);
}

void ASbRunner::Dive(const FVector& Dir)
{
	DiveDir = Dir.GetSafeNormal2D();
	Set(ESbRunState::Dive);
	Flight = 2.f * DiveUp / DiveGravity;
	UCharacterMovementComponent* C = GetCharacterMovement();
	C->SetMovementMode(MOVE_Falling);
	C->GravityScale = DiveGravity / FMath::Abs(GetWorld()->GetDefaultGravityZ());
	C->AirControl = 0.f;
	C->Velocity = DiveDir * DiveSpeed + FVector(0, 0, DiveUp);
	// The body lies along the dive at hip height, so the low capsule starts from there.
	SetLow(true);
	AddActorWorldOffset(FVector(0, 0, 40.f), true);
	Anim.Play(TEXT("dive"));
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("dive"), GetActorLocation(), 0.8f);
}

void ASbRunner::Drive()
{
	if (State != ESbRunState::Move && State != ESbRunState::Recover) return;
	const FVector Forward = FRotator(0, AimYaw, 0).Vector(), Right(-Forward.Y, Forward.X, 0);
	AddMovementInput((Forward * WantMove.Y + Right * WantMove.X).GetClampedToMaxSize(1.0));
}

void ASbRunner::Legs(float Dt)
{
	UCharacterMovementComponent* C = GetCharacterMovement();
	const float Burn = Clock->GetBurn();
	const FVector Forward = FRotator(0, AimYaw, 0).Vector(), Right = FVector(-Forward.Y, Forward.X, 0);
	FVector Want = Forward * WantMove.Y + Right * WantMove.X;
	const float Len = FMath::Min(1.f, static_cast<float>(Want.Size()));
	const bool bGround = C->IsMovingOnGround();
	JumpBuffer -= Clock->RealDt();

	if (State == ESbRunState::Move || State == ESbRunState::Recover)
	{
		C->GravityScale = Gravity / FMath::Abs(GetWorld()->GetDefaultGravityZ());
		C->AirControl = 0.35f;
		const float Top = (bWantFire ? RunFiring : RunSpeed) * (State == ESbRunState::Recover ? 0.55f : 1.f) * (1.f + 0.1f * Burn);
		C->MaxWalkSpeed = Top;
		if (JumpBuffer > 0.f && bGround && State == ESbRunState::Move)
		{
			JumpBuffer = 0.f;
			if (Len > 0.3f) { Dive(Want); return; }
			Jump();
		}
		else StopJumping();
		const float To = Aiming > 0.35f || Len < 0.1f ? AimYaw : static_cast<float>(Want.Rotation().Yaw);
		if (Aiming > 0.35f || Len > 0.1f) SetActorRotation(FRotator(0, Sb::DampAngle(GetActorRotation().Yaw, To, Aiming > 0.35f ? TurnAim : TurnRate, Dt), 0));
		if (State == ESbRunState::Recover && StateT > RecoverT) Set(ESbRunState::Move);
		if (bGround)
		{
			ASbFx* Fx = ASbFx::Of(this);
			if (!bWasGrounded && Fx) Fx->SoundAt(TEXT("land"), Feet(), 0.45f);
			StepRun += GetVelocity().Size2D() * Dt;
			if (StepRun > 155.f)
			{
				StepRun = 0.f;
				if (Fx) Fx->SoundAt(TEXT("step_wet"), Feet(), 0.35f);
			}
		}
	}
	else if (State == ESbRunState::Dive)
	{
		SetActorRotation(FRotator(0, Sb::DampAngle(GetActorRotation().Yaw, AimYaw, 16.f, Dt), 0));
		if (bGround && StateT > 0.12f)
		{
			Set(ESbRunState::Slide);
			C->Velocity = FVector(C->Velocity.X, C->Velocity.Y, 0);
			Anim.Play(TEXT("diveland"));
			Shake(0.18f);
			if (ASbFx* Fx = ASbFx::Of(this))
			{
				Fx->SoundAt(TEXT("land"), Feet(), 0.9f);
				Fx->Splash(Feet(), DiveDir, 1.f);
			}
		}
	}
	else if (State == ESbRunState::Slide)
	{
		// Friction alone, whatever the stick says.
		C->MaxWalkSpeed = DiveSpeed;
		const float Speed = C->Velocity.Size2D(), Left = FMath::Max(0.f, Speed - SlideDrag * Dt);
		if (Speed > 1.f) C->Velocity *= Left / Speed;
		C->BrakingDecelerationWalking = 0.f;
		SetActorRotation(FRotator(0, Sb::DampAngle(GetActorRotation().Yaw, AimYaw, 12.f, Dt), 0));
		if (StateT > 0.35f && (Len > 0.3f || Burn < 0.2f))
		{
			C->BrakingDecelerationWalking = FSbData::Get().Num(TEXT("feel.runner.decel"), 52) * 100;
			Set(ESbRunState::Recover);
			SetLow(false);
			Anim.Play(Len > 0.5f ? TEXT("roll") : TEXT("getup"), 1.35f);
		}
	}
	bWasGrounded = bGround;
}

void ASbRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Real = Clock->RealDt(), Scale = FMath::Max(Clock->GetScale(), 0.001f);
	// Our own clock: the world crawls, the Runner only slows down.
	CustomTimeDilation = Clock->GetHeroRate() / Scale;
	const float Dt = DeltaSeconds;
	StateT += Dt;
	Hurt = Sb::Damp(Hurt, 0.f, 2.6f, Real);
	Combat = FMath::Max(0.f, Combat - Real);
	if (bWantFire) Combat = 3.f;

	if (State != ESbRunState::Down)
	{
		SinceHurt += Dt;
		if (SinceHurt > RegenDelay && Hp < MaxHp * RegenCap) Hp = FMath::Min(MaxHp * RegenCap, Hp + RegenRate * Dt);
		const bool bUp = Combat > 0.f || bWantFire || Clock->GetBurn() > 0.3f || State != ESbRunState::Move;
		Aiming = Sb::Damp(Aiming, bUp ? 1.f : 0.f, bUp ? 18.f : 5.f, Dt);
		Legs(Dt);

		const FVector At = Feet();
		GetMesh()->SetWorldLocationAndRotation(At, FQuat::Identity);
		FSbAnimIn In;
		In.Dt = Dt;
		In.Feet = At;
		In.Velocity = GetVelocity();
		In.DiveDir = DiveDir;
		In.Yaw = GetActorRotation().Yaw;
		In.AimYaw = AimYaw;
		In.AimPitch = AimPitch;
		In.Aiming = Aiming;
		In.DiveT = State == ESbRunState::Dive ? FMath::Clamp(StateT / Flight, 0.f, 1.f) : 1.f;
		In.bGrounded = GetCharacterMovement()->IsMovingOnGround();
		In.Weapon = Guns->Current;
		Anim.Update(In);
	}
	Aim();
	Guns->Run(Real * Clock->GetGunRate());
	if (Subject.IsValid() && Clock->Phase == ESbPhase::Cine) OrbitCamera(Real);
	else
	{
		Subject.Reset();
		MoveCamera(Real);
	}
	DressCamera(Clock->GetBurn(), Real);
}

void ASbRunner::Aim()
{
	const FVector From = Camera->GetComponentLocation(), Dir = Camera->GetForwardVector();
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbAim), true, this);
	// Start level with the Runner: nothing between them and the lens can be a target.
	const float Skip = FMath::Max(0.f, static_cast<float>((GetActorLocation() - From) | Dir));
	bOnFoe = false;
	if (GetWorld()->LineTraceSingleByChannel(Hit, From + Dir * Skip, From + Dir * 12000.0, Sb::BulletChannel, Q))
	{
		AimPoint = Hit.ImpactPoint;
		bOnFoe = Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("foe"));
	}
	else AimPoint = From + Dir * 12000.0;
}

float ASbRunner::Clear(const FVector& From, const FVector& Dir, float Max) const
{
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbCamera), false, this);
	const bool bHit = GetWorld()->SweepSingleByObjectType(Hit, From, From + Dir * Max, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(Cam.R * 0.8f), Q);
	return bHit ? FMath::Max(4.f, Hit.Distance) : Max;
}

/** Over the shoulder in a fight, low and rolling in a dive. Runs on real time: the player's eye never slows down. */
void ASbRunner::MoveCamera(float Dt)
{
	const float Burn = Clock->GetBurn(), D = State == ESbRunState::Dive || State == ESbRunState::Slide ? 1.f : 0.f;
	ShakeT = FMath::Max(0.f, ShakeT - Dt * 2.4f);
	Kick = Sb::Damp(Kick, 0.f, 9.f, Dt);
	const FVector ChestAt = Chest();
	FVector At = Feet();
	if (State == ESbRunState::Down) At = Anim.Bone(TEXT("hips"));
	else if (D > 0.f) At = FVector(ChestAt.X, ChestAt.Y, At.Z);
	const float Flat = 1.f - FMath::Exp(-Cam.Follow * Dt);
	Pivot.X = FMath::Lerp(Pivot.X, At.X, Flat);
	Pivot.Y = FMath::Lerp(Pivot.Y, At.Y, Flat);
	Pivot.Z = Sb::Damp(static_cast<float>(Pivot.Z), static_cast<float>(At.Z) + (D > 0.f ? Cam.DiveUp : Cam.Up), Cam.FollowY, Dt);

	const float Pitch = FMath::Clamp(AimPitch + Kick, Cam.PitchMin, Cam.PitchMax);
	const FRotator Look3(Pitch, AimYaw, 0);
	const FVector F = Look3.Vector(), R = FRotationMatrix(FRotator(0, AimYaw, 0)).GetUnitAxis(EAxis::Y);

	// With no room to pull back, step out to the side and up instead, so the Runner's back never fills the picture.
	const float Near = D > 0.f ? Cam.TightDive : Cam.TightDist, Close = FMath::Clamp((Near - Dist) / (Near - 40.f), 0.f, 1.f);
	const float WantSide = Cam.Side * (1.f + 0.15f * Burn) + Close * Cam.TightSide, Room = Clear(Pivot, R, WantSide);
	Side = Sb::Damp(Side, Room, Room < Side ? 40.f : 8.f, Dt);
	const FVector Base = Pivot + R * Side;
	const float WantBack = FMath::Lerp(FMath::Lerp(Cam.Dist, Cam.BurnDist, Burn), Cam.DiveDist, D) * (1.f - 0.12f * FMath::Max(0.f, FMath::DegreesToRadians(Pitch)));
	const float Free = Clear(Base, -F, WantBack);
	Dist = FMath::Min(Sb::Damp(Dist, Free, Free < Dist ? 45.f : 6.f, Dt), Free + 2.f);
	FVector Lens = Base - F * Dist;
	const float Tight = Close * (D > 0.f ? Cam.TightDiveLift : Cam.TightLift);
	Rise = Sb::Damp(Rise, Tight > 1.f ? Clear(Lens, FVector::UpVector, Tight) : 0.f, 9.f, Dt);
	Lens.Z += Rise;
	float Drop = 0.f;
	if (D > 0.f)
	{
		const double Away = FVector::Dist2D(ChestAt, Lens);
		const double Floor = FMath::Max(Feet().Z + Cam.DiveFloor, ChestAt.Z + Away * FMath::Tan(FMath::DegreesToRadians(Fov * 0.5f * Cam.DiveFrame - Pitch)));
		Drop = FMath::Max(0.0, Lens.Z - Floor) * (1.f - Close);
	}
	Sink = Sb::Damp(Sink, Drop, Drop > Sink ? 14.f : 5.f, Dt);
	Lens.Z -= Sink;

	const float Lateral = D * static_cast<float>(DiveDir | R);
	Roll = Sb::Damp(Roll, Lateral * Cam.DiveRoll * (0.4f + 0.6f * Burn), 5.f, Dt);
	const float S = ShakeT * ShakeT * Cam.Shake, N = Clock->Real() * 31.f;
	FRotator Turn = Look3;
	Turn.Roll = Roll + S * FMath::Sin(N * 1.3f) * 0.8f;
	Turn.Pitch += S * FMath::Sin(N * 1.7f + 1.1f);
	Turn.Yaw += S * FMath::Sin(N * 1.1f + 2.3f);
	Camera->SetWorldLocationAndRotation(Lens, Turn);
	Fov = Sb::Damp(Fov, FMath::Lerp(FMath::Lerp(Cam.Fov, Cam.BurnFov, Burn), Cam.DiveFov, D), 7.f, Dt);
	Camera->SetFieldOfView(Wide(Fov));

	// The lens is all but inside the Runner: draw the shot without them until there is room again.
	const double Body = FMath::Min(FVector::Dist(Lens, Anim.Bone(TEXT("head"))), FVector::Dist(Lens, ChestAt));
	GetMesh()->SetOwnerNoSee(Body < 42.0);
}

void ASbRunner::Finish(AActor* Who)
{
	Subject = Who;
	OrbitT = 0.f;
	const FVector V = Camera->GetComponentLocation() - Who->GetActorLocation();
	OrbitAngle = FMath::Atan2(V.Y, V.X);
	OrbitLift = FMath::Clamp(static_cast<float>(V.Z), 35.f, 160.f);
	Focus = Who->GetTargetLocation();
	Dist = FMath::Clamp(static_cast<float>(V.Size2D()), 260.f, 700.f);
	Clock->Cinematic();
}

void ASbRunner::OrbitCamera(float Dt)
{
	OrbitT += Dt;
	Focus = Sb::Damp(Focus, Subject->GetTargetLocation(), 9.f, Dt);
	OrbitAngle += Dt * 0.62f;
	OrbitLift = Sb::Damp(OrbitLift, 75.f, 1.6f, Dt);
	const float WantBack = FMath::Lerp(440.f, 310.f, FMath::SmoothStep(0.f, 1.f, OrbitT * 0.5f));
	const auto Way = [this, WantBack](float A) { return FVector(FMath::Cos(A), FMath::Sin(A), OrbitLift / WantBack).GetSafeNormal(); };
	const FVector From = Focus + FVector(0, 0, 35);
	float Free = Clear(From, Way(OrbitAngle), WantBack), To = OrbitAngle;
	// A wall in the way: swing round to the nearest side with space.
	for (int32 K = 1; K <= 9 && Free < 230.f; K++)
		for (const float S : {1.f, -1.f})
		{
			const float A = OrbitAngle + S * K * 0.35f, R = Clear(From, Way(A), WantBack);
			if (R > Free + 15.f) { Free = R; To = A; }
		}
	OrbitAngle = OrbitT < 0.05f ? To : Sb::Damp(OrbitAngle, To, 4.5f, Dt);
	Dist = Sb::Damp(Dist, Free, Free < Dist ? 14.f : 3.f, Dt);
	const float K = FMath::SmoothStep(0.f, 1.f, FMath::Min(1.f, OrbitT * 2.f));
	const FVector Lens = Sb::Damp(Camera->GetComponentLocation(), From + Way(OrbitAngle) * FMath::Min(Dist, Free), 5.f + 20.f * K, Dt);
	const FQuat Turn = FQuat::Slerp(Camera->GetComponentQuat(), (Focus + FVector(0, 0, 10) - Lens).ToOrientationQuat(), 1.f - FMath::Exp(-(7.f + 14.f * K) * Dt));
	Camera->SetWorldLocationAndRotation(Lens, Turn);
	Fov = Sb::Damp(Fov, 36.f, 3.f, Dt);
	Camera->SetFieldOfView(Wide(Fov));
	GetMesh()->SetOwnerNoSee(FVector::Dist(Lens, Chest()) < 60.0);
}

/** The look of slow motion, of being hurt and of the snap back, all as settings on the lens. */
void ASbRunner::DressCamera(float Burn, float Dt)
{
	Flash = FMath::Max(0.f, Flash - Dt * 3.2f);
	FPostProcessSettings& P = Camera->PostProcessSettings;
	const float Low3 = FMath::Clamp(1.f - Hp / (MaxHp * 0.4f), 0.f, 1.f), Bad = FMath::Max(Hurt, Low3 * 0.35f);
	P.bOverride_SceneFringeIntensity = true;
	P.SceneFringeIntensity = 0.2f + 0.3f * Burn + 1.6f * Flash + 1.2f * Hurt;
	P.bOverride_VignetteIntensity = true;
	P.VignetteIntensity = 0.4f + 0.25f * Burn + 0.4f * Bad;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = 0.55f + 0.35f * Burn + 0.8f * Flash;
	P.bOverride_ColorSaturation = true;
	const float Sat = FMath::Lerp(1.06f, 1.12f, Burn) * (State == ESbRunState::Down ? 0.25f : 1.f);
	P.ColorSaturation = FVector4(Sat, Sat, Sat, 1);
	P.bOverride_ColorGain = true;
	P.ColorGain = FVector4(FMath::Lerp(1.f, 0.84f, Burn) + 0.5f * Bad, FMath::Lerp(1.f, 0.98f, Burn) * (1.f - 0.35f * Bad), FMath::Lerp(1.f, 1.2f, Burn) * (1.f - 0.3f * Bad), 1);
	P.bOverride_ColorContrast = true;
	const float Con = FMath::Lerp(1.06f, 1.14f, Burn);
	P.ColorContrast = FVector4(Con, Con, Con, 1);
	P.bOverride_AutoExposureBias = true;
	P.AutoExposureBias = 0.6f - 0.15f * Burn + 0.8f * Flash;
	P.bOverride_MotionBlurAmount = true;
	P.MotionBlurAmount = FMath::Lerp(0.3f, 0.22f, Burn);     // slow motion is for seeing things clearly
	// Focus on what you are aiming at; the rest goes soft only while time is slow, or while we watch the last one fall.
	const bool bShow = Subject.IsValid();
	P.bOverride_DepthOfFieldFstop = true;
	P.DepthOfFieldFstop = bShow ? 1.6f : FMath::Lerp(22.f, 4.f, Burn);
	P.bOverride_DepthOfFieldSensorWidth = true;
	P.DepthOfFieldSensorWidth = 36.f;
	P.bOverride_DepthOfFieldFocalDistance = true;
	const float Far = static_cast<float>(FVector::Dist(Camera->GetComponentLocation(), bShow ? Focus : AimPoint));
	P.DepthOfFieldFocalDistance = Sb::Damp(FMath::Max(P.DepthOfFieldFocalDistance, 50.f), FMath::Clamp(Far, 220.f, 3500.f), 10.f, Dt);
}

float ASbRunner::TakeDamage(float Amount, const FDamageEvent& Event, AController* By, AActor* Causer)
{
	if (!IsUp()) return 0.f;
	const float Taken = Amount * (IsDiving() ? DiveDamage : 1.f);
	Hp -= Taken;
	SinceHurt = 0.f;
	Hurt = FMath::Min(1.f, Hurt + Taken / 35.f);
	FVector Dir = Causer ? (GetActorLocation() - Causer->GetActorLocation()).GetSafeNormal() : -GetActorForwardVector();
	if (Event.IsOfType(FPointDamageEvent::ClassID)) Dir = static_cast<const FPointDamageEvent&>(Event).ShotDirection;
	Anim.Flinch(TEXT("spine3"), Dir, FMath::Min(1.f, Taken / 22.f));
	Shake(0.12f + Taken / 60.f);
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->Sound2D(TEXT("hero_hurt"), 0.7f);
	if (Hp <= 0.f) Fall(Dir);
	return Taken;
}

void ASbRunner::NearMiss()
{
	Clock->Refill(FSbData::Get().Num(TEXT("feel.slowburn.nearMiss"), 0.03f));
}

void ASbRunner::Heal(float Amount)
{
	if (IsUp()) Hp = FMath::Min(MaxHp, Hp + Amount);
}

void ASbRunner::Fall(const FVector& Dir)
{
	Hp = 0.f;
	Set(ESbRunState::Down);
	const FVector V = GetVelocity() * 0.8;
	GetCharacterMovement()->DisableMovement();
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	USkeletalMeshComponent* M = GetMesh();
	M->SetCollisionProfileName(TEXT("Ragdoll"));
	M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	M->SetAllBodiesSimulatePhysics(true);
	M->SetAllBodiesPhysicsBlendWeight(1.f);
	M->SetPhysicsLinearVelocity(V);
	M->AddImpulse(Dir * 550.0 + FVector(0, 0, 260), TEXT("spine3"), true);
	if (Clock->IsSlow()) Clock->Stop();
}
