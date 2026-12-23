#include "SbAnimDriver.h"
#include "SbBodyAnim.h"
#include "SbData.h"
#include "Slowburn.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "sb/Animator.h"

namespace
{
	/** Rig, tuning and clips: read once, shared by everybody. */
	const sb::AnimLibrary* Library()
	{
		static sb::AnimLibrary One;
		static bool bTried = false;
		if (!bTried)
		{
			bTried = true;
			FSbData& D = FSbData::Get();
			const auto Text = [&D](const TCHAR* File)
			{
				const TArray<uint8>& B = D.Bytes(File);
				return sb::AnimSources::Text{reinterpret_cast<const char*>(B.GetData()), static_cast<std::size_t>(B.Num())};
			};
			sb::AnimSources Files;
			Files.rig = Text(TEXT("rig.json"));
			Files.tune = Text(TEXT("anim.json"));
			Files.clips = Text(TEXT("clips.json"));
			const TArray<uint8>& Clips = D.Bytes(TEXT("clips.bin"));
			Files.bin.data = Clips.GetData();
			Files.bin.size = static_cast<std::size_t>(Clips.Num());
			std::string Why;
			if (!One.load(Files, &Why)) UE_LOG(LogSb, Error, TEXT("Animation: %hs"), Why.c_str());
		}
		return One.ready() ? &One : nullptr;
	}
	/** Where each body's coat bones are. */
	const sb::Json* Model(const FString& Id)
	{
		static sb::Json All;
		static bool bRead = false;
		if (!bRead)
		{
			bRead = true;
			const TArray<uint8>& B = FSbData::Get().Bytes(TEXT("bodies.json"));
			sb::Json::parse(reinterpret_cast<const char*>(B.GetData()), static_cast<std::size_t>(B.Num()), All);
		}
		return All.at(TCHAR_TO_ANSI(*Id));
	}
	sb::Vec3d Core(const FVector& V) { return sb::Vec3d{V.X * 0.01, V.Z * 0.01, V.Y * 0.01}; }
	sb::Vec3d CoreDir(const FVector& V) { return sb::Vec3d{V.X, V.Z, V.Y}; }
	FVector World(const sb::Vec3& V) { return Sb::FromCore(static_cast<float>(V.x), static_cast<float>(V.y), static_cast<float>(V.z)); }
	FQuat Turn(const sb::Quat& Q) { return Sb::FromCore(static_cast<float>(Q.x), static_cast<float>(Q.y), static_cast<float>(Q.z), static_cast<float>(Q.w)); }
	/** A turn in the core's axes, in degrees, as an Unreal rotation. */
	FQuat Twist(float X, float Y, float Z)
	{
		const auto About = [](FVector Axis, float Degrees)
		{
			const float H = FMath::DegreesToRadians(Degrees) * 0.5f, S = FMath::Sin(H);
			return Sb::FromCore(static_cast<float>(Axis.X) * S, static_cast<float>(Axis.Y) * S, static_cast<float>(Axis.Z) * S, FMath::Cos(H));
		};
		return About(FVector(0, 1, 0), Y) * About(FVector(1, 0, 0), X) * About(FVector(0, 0, 1), Z);
	}
	int32 BoneNumber(const FName Name)
	{
		static TMap<FName, int32> Known;
		if (Known.IsEmpty()) for (int32 I = 0; I < sb::kBoneCount; I++) Known.Add(FName(ANSI_TO_TCHAR(sb::coreBoneName(I))), I);
		const int32* I = Known.Find(Name);
		return I ? *I : INDEX_NONE;
	}
}

struct FSbAnimDriver::FCore
{
	FCore(const sb::AnimLibrary& L, sb::Style S, const sb::Json* M) : Body(L, S, M) {}
	sb::Animator Body;
	/** Mesh bone number to core bone number, or none. */
	TArray<int32> Map;
	TArray<FTransform> Rest;
	TArray<sb::Quat> Local;
	TArray<sb::Vec3> Place;
	FVector Feet = FVector::ZeroVector;
	FName Weapon;
};

FSbAnimDriver::FSbAnimDriver() = default;
FSbAnimDriver::~FSbAnimDriver() = default;

void FSbAnimDriver::Init(USkeletalMeshComponent* InMesh, const FString& BodyId, uint32)
{
	Mesh = InMesh;
	const sb::AnimLibrary* L = Library();
	if (!L || !Mesh || !Mesh->GetSkeletalMeshAsset())
	{
		UE_LOG(LogSb, Error, TEXT("No body to animate for %s: has the content been built?"), *BodyId);
		return;
	}
	sb::Style Style = sb::Style::Runner;
	sb::styleFromName(TCHAR_TO_ANSI(*BodyId), Style);
	Core = MakeUnique<FCore>(*L, Style, Model(BodyId));
	const FReferenceSkeleton& Rig = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Count = Core->Body.boneCount();
	TMap<FName, int32> Names;
	for (int32 I = 0; I < Count; I++) Names.Add(FName(ANSI_TO_TCHAR(Core->Body.boneName(I))), I);
	Core->Map.SetNum(Rig.GetNum());
	Core->Rest = Rig.GetRefBonePose();
	for (int32 I = 0; I < Rig.GetNum(); I++)
	{
		const int32* C = Names.Find(Rig.GetBoneName(I));
		Core->Map[I] = C ? *C : INDEX_NONE;
	}
	Core->Local.SetNum(Count);
	Core->Place.SetNum(Count);
	Skin = Mesh->CreateDynamicMaterialInstance(0);
	if (Skin) for (int32 I = 1; I < Mesh->GetNumMaterials(); I++) Mesh->SetMaterial(I, Skin);
	const FVector Wind = FSbData::Vec(FSbData::Get().Obj(TEXT("lantern.weather")), TEXT("wind"));
	Core->Body.setWind(sb::Vec3d{Wind.X, 0.0, Wind.Y});
}

void FSbAnimDriver::Update(const FSbAnimIn& In)
{
	if (!Core) return;
	if (In.Weapon != Core->Weapon)
	{
		Core->Weapon = In.Weapon;
		const FString W = In.Weapon.ToString();
		// Foes carry guns the Runner never does: tell the core how they are held.
		Core->Body.setHold(W == TEXT("enemy_smg") ? sb::HoldId::Smg : W == TEXT("enemy_shotgun") ? sb::HoldId::Shotgun : W == TEXT("enemy_rifle") ? sb::HoldId::Rifle
			: W == TEXT("enemy_cannon") ? sb::HoldId::Cannon : W == TEXT("enemy_pistol") ? sb::HoldId::Pistol : sb::HoldId::ByWeapon);
	}
	static const TMap<FName, sb::Weapon> Guns = {{TEXT("twins"), sb::Weapon::Twins}, {TEXT("hornet"), sb::Weapon::Hornet}, {TEXT("loudhailer"), sb::Weapon::Loudhailer}, {TEXT("longshot"), sb::Weapon::Longshot}, {TEXT("shunt"), sb::Weapon::Shunt}};
	const sb::Weapon* Gun = Guns.Find(In.Weapon);
	sb::AnimInput I;
	I.dt = In.Dt;
	I.pos = ::Core(In.Feet);
	I.vel = ::Core(In.Velocity);
	I.yaw = Sb::YawToCore(static_cast<double>(In.Yaw));
	I.grounded = In.bGrounded;
	I.aiming = In.Aiming;
	I.aimYaw = Sb::YawToCore(static_cast<double>(In.AimYaw));
	I.aimPitch = FMath::DegreesToRadians(In.AimPitch);
	I.weapon = Gun ? *Gun : sb::Weapon::None;
	I.crouch = In.Crouch;
	I.diveDir = CoreDir(In.DiveDir);
	I.diveT = In.DiveT;
	Core->Body.update(I);
	Core->Feet = In.Feet;
	Show();
}

/** Core pose to mesh pose, seen from the feet. The core stretches a joint by a hair here and there to plant a foot or reach a grip, so places are copied as well as turns. */
void FSbAnimDriver::Show()
{
	USbBodyAnim* A = Cast<USbBodyAnim>(Mesh->GetAnimInstance());
	if (!A) return;
	Core->Body.localTransforms(Core->Place.GetData(), Core->Local.GetData(), Core->Local.Num(), ::Core(Core->Feet), 0.0);
	A->Local = Core->Rest;
	for (int32 I = 0; I < A->Local.Num(); I++)
	{
		const int32 C = Core->Map[I];
		if (C != INDEX_NONE) A->Local[I] = FTransform(Turn(Core->Local[C]), World(Core->Place[C]));
	}
}

void FSbAnimDriver::Play(const TCHAR* Action, float Speed, bool bFaceUp)
{
	if (!Core) return;
	static const TMap<FString, sb::Action> All = {{TEXT("none"), sb::Action::None}, {TEXT("dive"), sb::Action::Dive}, {TEXT("diveland"), sb::Action::DiveLand}, {TEXT("roll"), sb::Action::Roll}, {TEXT("getup"), sb::Action::GetUp},
		{TEXT("stagger"), sb::Action::Stagger}, {TEXT("punch"), sb::Action::Melee}, {TEXT("slide"), sb::Action::Slide}, {TEXT("talk"), sb::Action::Talk}, {TEXT("vault"), sb::Action::Vault}};
	if (const sb::Action* A = All.Find(Action)) Core->Body.play(*A, Speed, bFaceUp ? sb::Facing::Up : sb::Facing::Auto);
}

FString FSbAnimDriver::Action() const
{
	return Core && Core->Body.action() != sb::Action::None ? TEXT("busy") : TEXT("none");
}

void FSbAnimDriver::Recoil(float Strength, int32 Side)
{
	if (Core) Core->Body.recoil(Strength, Side < 0 ? sb::Hands::Left : Side > 0 ? sb::Hands::Right : sb::Hands::Both);
}

void FSbAnimDriver::StartReload(float Seconds) { if (Core) Core->Body.startReload(Seconds); }

void FSbAnimDriver::Flinch(FName BoneName, const FVector& Dir, float Power)
{
	const int32 I = BoneNumber(BoneName);
	if (Core) Core->Body.flinch(I == INDEX_NONE ? 3 : I, CoreDir(Dir), Power);
}

FTransform FSbAnimDriver::Socket(bool bLeft) const
{
	if (!Core) return Mesh ? Mesh->GetComponentTransform() : FTransform::Identity;
	sb::Vec3 P;
	sb::Quat Q;
	Core->Body.weaponSocket(bLeft ? sb::Side::Left : sb::Side::Right, P, Q);
	return FTransform(Turn(Q), World(P));
}

FVector FSbAnimDriver::Bone(FName Name) const
{
	if (!Mesh) return FVector::ZeroVector;
	// Physics has the body: only the mesh knows where it is.
	const int32 I = BoneNumber(Name);
	if (!Core || I == INDEX_NONE || Mesh->IsAnySimulatingPhysics()) return Mesh->GetSocketLocation(Name);
	return World(Core->Body.positions()[I]);
}

void FSbAnimDriver::Act(float Age, bool bAirborne, float Speed, float Spin, float Seed)
{
	USbBodyAnim* A = Mesh ? Cast<USbBodyAnim>(Mesh->GetAnimInstance()) : nullptr;
	if (!Core || !A || A->Local.IsEmpty()) return;
	const FReferenceSkeleton& Rig = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
	const auto Set = [&](const TCHAR* Name, const FQuat& Q)
	{
		const int32 I = Rig.FindBoneIndex(Name);
		if (A->Local.IsValidIndex(I)) A->Local[I].SetRotation(Q);
	};
	// In the air: back arched, arms and legs reaching for anything. Spinning hard: tucked. On the floor: folding up.
	const float Air = bAirborne ? FMath::Clamp(Speed / 260.f, 0.35f, 1.f) : 0.f, Tuck = FMath::Clamp((Spin - 6.f) / 6.f, 0.f, 1.f) * Air;
	const float W = Age * (5.5f + 4.f * Seed), Ph = Seed * 6.28f;
	const float Arch = FMath::Lerp(-1.f, 1.1f, Tuck) * Air + 0.35f * (1.f - Air);
	Set(TEXT("spine2"), Twist(26.f * Arch, 10.f * FMath::Sin(W * 0.4f + Ph) * Air, 0));
	Set(TEXT("spine3"), Twist(24.f * Arch, 8.f * FMath::Sin(W * 0.5f + Ph) * Air, 0));
	Set(TEXT("head"), Twist(30.f * Arch, 0, 0));
	const float F1 = FMath::Sin(W + Ph), F2 = FMath::Sin(W * 1.13f + Ph + 2.1f);
	Set(TEXT("uarm_l"), Twist(0, FMath::Lerp(-18.f - 30.f * F2, 40.f, Tuck) * -Air, FMath::Lerp(-55.f, 18.f + 42.f * F1, Air)));
	Set(TEXT("uarm_r"), Twist(0, FMath::Lerp(-18.f - 30.f * F1, 40.f, Tuck) * Air, FMath::Lerp(55.f, -18.f - 42.f * F2, Air)));
	const float Elbow = FMath::Lerp(28.f + 22.f * F2 * Air, 95.f, Tuck), Elbow2 = FMath::Lerp(28.f + 22.f * F1 * Air, 95.f, Tuck);
	Set(TEXT("farm_l"), Twist(0, -Elbow, 0));
	Set(TEXT("farm_r"), Twist(0, Elbow2, 0));
	Set(TEXT("thigh_l"), Twist(FMath::Lerp(-20.f, FMath::Lerp(14.f + 32.f * F2, -85.f, Tuck), Air), 0, 6.f));
	Set(TEXT("thigh_r"), Twist(FMath::Lerp(-26.f, FMath::Lerp(14.f - 32.f * F2, -80.f, Tuck), Air), 0, -6.f));
	Set(TEXT("calf_l"), Twist(FMath::Lerp(34.f, FMath::Lerp(38.f - 22.f * F1, 110.f, Tuck), Air), 0, 0));
	Set(TEXT("calf_r"), Twist(FMath::Lerp(42.f, FMath::Lerp(38.f + 22.f * F1, 105.f, Tuck), Air), 0, 0));

	// The coat goes on moving like cloth, hung from wherever physics has put the body.
	sb::Vec3 P[sb::kBoneCount];
	sb::Quat Q[sb::kBoneCount];
	for (int32 I = 0; I < sb::kBoneCount; I++)
	{
		const FTransform B = Mesh->GetSocketTransform(FName(ANSI_TO_TCHAR(sb::coreBoneName(I))));
		const FVector3f V = Sb::ToCore(B.GetLocation());
		const FQuat R = B.GetRotation();
		P[I] = sb::Vec3{V.X, V.Y, V.Z};
		Q[I] = sb::Quat{static_cast<float>(-R.X), static_cast<float>(-R.Z), static_cast<float>(-R.Y), static_cast<float>(R.W)};
	}
	Core->Body.updateExtras(P, Q, FMath::Min(0.05f, Mesh->GetWorld()->GetDeltaSeconds()), sb::Vec3d{0.7, 0.0, -0.35});
	sb::Vec3 Hips;
	Core->Body.localPose(Hips, Core->Local.GetData(), Core->Local.Num());
	for (int32 I = 0; I < A->Local.Num(); I++) if (Core->Map[I] >= sb::kBoneCount) A->Local[I].SetRotation(Turn(Core->Local[Core->Map[I]]));
}
