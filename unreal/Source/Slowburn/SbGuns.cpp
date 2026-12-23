#include "SbGuns.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbFoe.h"
#include "SbFx.h"
#include "SbRunner.h"
#include "SbThings.h"
#include "Slowburn.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"

USbGuns::USbGuns()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void USbGuns::BeginPlay()
{
	Super::BeginPlay();
	const auto Hold = [this](const TCHAR* Name)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(GetOwner(), Name);
		C->SetupAttachment(GetOwner()->GetRootComponent());
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->RegisterComponent();
		return C;
	};
	ModelR = Hold(TEXT("GunR"));
	ModelL = Hold(TEXT("GunL"));
	Reset();
}

void USbGuns::Reset()
{
	Ammo.Reset();
	Current = TEXT("twins");
	Cooldown = ReloadT = Heat = 0.f;
	Give(TEXT("twins"));
	ShowModel();
}

void USbGuns::ShowModel()
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Slowburn/Weapons/wpn_%s.wpn_%s"), *Current.ToString(), *Current.ToString()));
	ModelR->SetStaticMesh(M);
	ModelL->SetStaticMesh(M);
	ModelL->SetVisibility(FSbData::Get().Gun(Current).bDual);
}

int32 USbGuns::InMag() const { const FMag* M = Ammo.Find(Current); return M ? M->Mag : 0; }
int32 USbGuns::InReserve() const { const FMag* M = Ammo.Find(Current); return M ? M->Reserve : 0; }

bool USbGuns::Give(FName Id)
{
	const FSbGun& G = FSbData::Get().Gun(Id);
	if (FMag* Have = Ammo.Find(Id))
	{
		if (G.Reserve >= 0) Have->Reserve = FMath::Min(Have->Reserve + FMath::CeilToInt(G.Reserve * 0.6f), G.Reserve);
		return false;
	}
	FMag M;
	M.Mag = G.Mag;
	M.Reserve = G.Reserve;
	Ammo.Add(Id, M);
	return true;
}

void USbGuns::SwitchTo(FName Id)
{
	if (!Ammo.Contains(Id) || Id == Current) return;
	Current = Id;
	ReloadT = Heat = 0.f;
	Cooldown = 0.16f;
	ShowModel();
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("mech_rack"), GetOwner()->GetActorLocation(), 0.6f);
}

void USbGuns::Next(int32 Dir)
{
	TArray<FName> Own;
	for (const FName Id : FSbData::Get().GunOrder()) if (Ammo.Contains(Id)) Own.Add(Id);
	const int32 At = Own.Find(Current);
	for (int32 K = 1; K <= Own.Num(); K++)
	{
		const FName Id = Own[(At + Dir * K + Own.Num() * 4) % Own.Num()];
		const FMag& M = Ammo[Id];
		if (M.Mag > 0 || M.Reserve != 0) { SwitchTo(Id); return; }
	}
}

void USbGuns::Reload()
{
	const FSbGun& G = FSbData::Get().Gun(Current);
	const FMag& M = Ammo[Current];
	if (ReloadT > 0.f || M.Mag >= G.Mag || M.Reserve == 0) return;
	ReloadLen = ReloadT = G.Reload;
	CastChecked<ASbRunner>(GetOwner())->Anim.StartReload(ReloadLen);
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("mech_out"), GetOwner()->GetActorLocation(), 0.7f);
}

void USbGuns::Run(float GunDt)
{
	ASbRunner* R = CastChecked<ASbRunner>(GetOwner());
	const FTransform Right = R->Anim.Socket(false), Left = R->Anim.Socket(true);
	ModelR->SetWorldLocationAndRotation(Right.GetLocation(), Right.GetRotation());
	ModelL->SetWorldLocationAndRotation(Left.GetLocation(), Left.GetRotation());
	const bool bHide = R->GetMesh()->bOwnerNoSee || !R->IsUp();
	ModelR->SetHiddenInGame(bHide && !R->IsUp());
	ModelL->SetHiddenInGame(bHide && !R->IsUp());

	Cooldown -= GunDt;
	Heat = FMath::Max(0.f, Heat - GunDt * 2.2f);
	if (ReloadT > 0.f)
	{
		ReloadT -= GunDt;
		if (ReloadT <= 0.f)
		{
			ReloadT = 0.f;
			FMag& M = Ammo[Current];
			const int32 Want = FSbData::Get().Gun(Current).Mag - M.Mag, Got = M.Reserve < 0 ? Want : FMath::Min(Want, M.Reserve);
			M.Mag += Got;
			if (M.Reserve > 0) M.Reserve -= Got;
			if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("mech_in"), R->GetActorLocation(), 0.7f);
		}
	}
	// Holding the button works every gun at its own pace: nobody should have to hammer a mouse in slow motion.
	if (R->bWantFire && R->IsUp()) FireAt(R->GetAimPoint());
}

bool USbGuns::FireAt(const FVector& Point)
{
	if (Cooldown > 0.f || ReloadT > 0.f) return false;
	ASbRunner* R = CastChecked<ASbRunner>(GetOwner());
	ASbFx* Fx = ASbFx::Of(this);
	const FSbGun& G = FSbData::Get().Gun(Current);
	FMag& M = Ammo[Current];
	if (M.Mag <= 0)
	{
		if (M.Reserve == 0)
		{
			if (Fx) Fx->SoundAt(TEXT("mech_dry"), R->GetActorLocation(), 0.6f);
			Cooldown = 0.3f;
			Next();
		}
		else Reload();
		return false;
	}
	M.Mag--;
	const float Burn = R->Clock->GetBurn();
	Cooldown = 60.f / G.Rpm;
	bLeft = G.bDual ? !bLeft : false;
	const FTransform Hand = R->Anim.Socket(bLeft);
	FVector Muzzle = Hand.TransformPosition(G.Muzzle);
	// Never shoot from inside a wall the gun is poking through.
	const FVector Chest = R->Chest();
	FHitResult Wall;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SbMuzzle), true, R);
	if (GetWorld()->LineTraceSingleByObjectType(Wall, Chest, Muzzle, FCollisionObjectQueryParams(ECC_WorldStatic), Q)) Muzzle = Wall.ImpactPoint + (Chest - Muzzle).GetSafeNormal() * 8.0;
	FVector Dir = Point - Muzzle;
	if (Dir.SizeSquared() < 900.0) Dir = R->GetAim().Vector();
	Dir.Normalize();
	const float Spread = G.Spread * (1.f + Heat * 1.2f) * (Burn > 0.4f ? 0.35f : 1.f);
	for (int32 I = 0; I < G.Pellets; I++)
	{
		USbBullets::FBullet B;
		B.Pos = B.Prev = Muzzle;
		B.Dir = Spread > 0.f && (I > 0 || G.Pellets == 1) ? Rng.VRandCone(Dir, Spread) : Dir;
		B.Speed = G.Speed * (G.Pellets > 1 ? 0.88f + Rng.FRand() * 0.24f : 1.f);
		B.Damage = G.Damage;
		B.Pierce = G.Pierce;
		B.Left = 14000.f;
		B.Gun = Current;
		B.Owner = R;
		B.bHero = true;
		USbBullets::Of(this)->Shoot(B);
	}
	Heat = FMath::Min(1.f, Heat + 0.12f * G.Recoil + 0.05f);
	R->Anim.Recoil(G.Recoil, G.bDual ? (bLeft ? -1 : 1) : 0);
	R->Kick = FMath::Min(3.f, R->Kick + G.Recoil * 0.5f);
	R->Shake(0.05f * G.Recoil);
	if (Fx)
	{
		Fx->Muzzle(Muzzle, Dir, G.Recoil, FLinearColor(1.f, 0.62f, 0.26f));
		Fx->Shell(Hand.TransformPosition(G.Eject), Hand.GetRotation().RotateVector(FVector(1, -0.2, 0.7)), R->GetVelocity(), Current == TEXT("loudhailer") ? 1.7f : 1.f);
		Fx->SoundAt(*FString::Printf(TEXT("gun_%s"), *Current.ToString()), Muzzle, 1.f);
		if (Burn > 0.4f) Fx->Sound2D(TEXT("gun_slow"), 0.5f);
	}
	if (M.Mag == 0 && M.Reserve != 0) Reload();
	return true;
}

/* ------------------------------------------------------------------ bullets */

USbBullets* USbBullets::Of(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	return W ? W->GetSubsystem<USbBullets>() : nullptr;
}

void USbBullets::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || !W->HasBegunPlay()) return;
	ASbRunner* Hero = nullptr;
	for (TActorIterator<ASbRunner> It(W); It; ++It) { Hero = *It; break; }
	for (int32 I = Live.Num() - 1; I >= 0; I--)
	{
		FBullet& B = Live[I];
		B.Age += DeltaTime;
		B.Prev = B.Pos;
		float Step = FMath::Min(B.Speed * DeltaTime, B.Left);
		bool bAlive = true;
		for (int32 Guard = 0; Step > 0.01f && bAlive && Guard < 6; Guard++)
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(SbBullet), true);
			if (B.Owner.IsValid()) Q.AddIgnoredActor(B.Owner.Get());
			if (B.Passed.IsValid()) Q.AddIgnoredActor(B.Passed.Get());
			if (!B.bHero && Hero) Q.AddIgnoredActor(Hero);
			Q.bReturnFaceIndex = true;                    // tells us which material was hit
			const FVector To = B.Pos + B.Dir * Step;
			FHitResult Hit;
			// Two questions at once: the real surfaces, and the bodies and loose things in the way.
			const bool bHit = W->LineTraceSingleByChannel(Hit, B.Pos, To, Sb::BulletChannel, Q);
			const FVector End = bHit ? Hit.ImpactPoint : To;
			if (!B.bHero && Hero && Hero->IsUp())
			{
				// Their rounds are tested against the Runner's own body line, thinner than the capsule: a dive really does dodge.
				const FVector Head = Hero->Anim.Bone(TEXT("head")) + FVector(0, 0, 10), Foot = (Hero->Anim.Bone(TEXT("foot_l")) + Hero->Anim.Bone(TEXT("foot_r"))) * 0.5;
				FVector P1, P2;
				FMath::SegmentDistToSegmentSafe(B.Pos, End, Foot, Head, P1, P2);
				const double Miss = FVector::Dist(P1, P2);
				if (Miss < 25.0)
				{
					Hero->TakeDamage(B.Damage, FPointDamageEvent(B.Damage, Hit, B.Dir, nullptr), nullptr, B.Owner.Get());
					if (ASbFx* Fx = ASbFx::Of(W)) Fx->Hit(P1, -B.Dir, TEXT("soft"), 0.6f);
					bAlive = false;
					break;
				}
				if (!B.bWhizzed && Miss < 95.0)
				{
					B.bWhizzed = true;
					Hero->NearMiss();
					if (ASbFx* Fx = ASbFx::Of(W)) Fx->SoundAt(USbClock::Of(W)->GetBurn() > 0.4f ? TEXT("miss_slow") : TEXT("miss_fast"), P1, 0.8f);
				}
			}
			const float Went = static_cast<float>(FVector::Dist(B.Pos, End));
			B.Pos = End;
			B.Left -= Went;
			Step -= Went;
			if (bHit)
			{
				bAlive = Strike(B, Hit);
				if (bAlive)
				{
					B.Pos += B.Dir * 3.0;
					Step -= 3.f;
				}
			}
		}
		if (!bAlive || B.Left <= 0.f) Live.RemoveAtSwap(I);
	}
}

bool USbBullets::Strike(FBullet& B, const FHitResult& Hit)
{
	ASbFx* Fx = ASbFx::Of(this);
	const FSbGun& G = FSbData::Get().Gun(B.Gun);
	const float Burn = USbClock::Of(this)->GetBurn();
	AActor* A = Hit.GetActor();
	if (ASbFoe* Foe = Cast<ASbFoe>(A))
	{
		if (!B.bHero) return true;                     // they do not shoot each other
		Foe->Struck(Hit, B.Dir, B.Damage, G, Burn);
		if (G.Blast > 0.f) Explode(Hit.ImpactPoint, G.Blast, G.Push, G.Lift, G.Damage, B.Owner.Get());
		B.Passed = Foe;
		return B.Pierce-- > 0;
	}
	if (ASbGlass* Pane = Cast<ASbGlass>(A))
	{
		Pane->Shot(Hit.ImpactPoint, B.Dir, B.Damage);
		B.Passed = Pane;
		return true;                                    // straight on through
	}
	FName Surface = TEXT("concrete");
	if (ASbProp* Prop = Cast<ASbProp>(A))
	{
		Surface = Prop->Surface;
		Prop->Shot(Hit.ImpactPoint, B.Dir, B.bHero ? G.Push * 9.f : 600.f, B.Damage);
	}
	else Surface = ASbFx::SurfaceOf(Hit);
	if (Fx)
	{
		Fx->Hit(Hit.ImpactPoint, Hit.ImpactNormal, Surface, FMath::Clamp(B.Damage / 34.f, 0.5f, 1.6f));
		if (!Cast<ASbProp>(A)) Fx->Hole(Hit.ImpactPoint, Hit.ImpactNormal, 9.f);
		Fx->NeonAt(Hit.ImpactPoint);
	}
	if (B.bHero && G.Blast > 0.f) Explode(Hit.ImpactPoint, G.Blast, G.Push, G.Lift, G.Damage, B.Owner.Get());
	return false;
}

void USbBullets::Explode(const FVector& At, float Radius, float Push, float Lift, float Damage, AActor* By)
{
	UWorld* W = GetWorld();
	if (ASbFx* Fx = ASbFx::Of(W)) Fx->Blast(At, Radius);
	TArray<FOverlapResult> Near;
	FCollisionObjectQueryParams Kinds;
	Kinds.AddObjectTypesToQuery(ECC_Pawn);
	Kinds.AddObjectTypesToQuery(ECC_PhysicsBody);
	Kinds.AddObjectTypesToQuery(ECC_WorldDynamic);
	W->OverlapMultiByObjectType(Near, At, FQuat::Identity, Kinds, FCollisionShape::MakeSphere(Radius));
	TSet<AActor*> Done;
	for (const FOverlapResult& O : Near)
	{
		AActor* A = O.GetActor();
		if (!A || Done.Contains(A)) continue;
		Done.Add(A);
		const FVector Where = A->GetTargetLocation(), Away = (Where - At).GetSafeNormal();
		const float Share = 1.f - 0.7f * FMath::Clamp(static_cast<float>(FVector::Dist(Where, At)) / Radius, 0.f, 1.f);
		if (ASbFoe* Foe = Cast<ASbFoe>(A)) Foe->Blown(At, Away, Damage * Share, Push * Share, Lift * Share);
		else if (ASbGlass* Pane = Cast<ASbGlass>(A)) Pane->Shot(Where, Away, 500.f);
		else if (ASbProp* Prop = Cast<ASbProp>(A)) Prop->Shot(Where, (Away + FVector(0, 0, 0.5)).GetSafeNormal(), Push * 30.f * Share, Damage * Share);
		else if (ASbRunner* R = Cast<ASbRunner>(A))
		{
			R->Shake(0.7f);
			if (A != By) R->TakeDamage(Damage * 0.35f * Share, FDamageEvent(), nullptr, nullptr);
		}
	}
}
