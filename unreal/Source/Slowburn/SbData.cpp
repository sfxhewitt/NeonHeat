#include "SbData.h"
#include "Slowburn.h"
#include "HAL/PlatformFileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

FSbData& FSbData::Get()
{
	static FSbData One;
	return One;
}

const TArray<uint8>& FSbData::Bytes(const FString& FileName)
{
	if (TArray<uint8>* Have = Raw.Find(FileName)) return *Have;
	TArray<uint8>& Out = Raw.Add(FileName);
	const FString Path = FPaths::ProjectContentDir() / TEXT("Data") / FileName;
	if (!FFileHelper::LoadFileToArray(Out, *Path)) UE_LOG(LogSb, Error, TEXT("Missing data file %s"), *Path);
	return Out;
}

const TSharedPtr<FJsonObject>& FSbData::File(const FString& Name)
{
	if (TSharedPtr<FJsonObject>* Have = Files.Find(Name)) return *Have;
	const TArray<uint8>& B = Bytes(Name + TEXT(".json"));
	const FUTF8ToTCHAR Text(reinterpret_cast<const ANSICHAR*>(B.GetData()), B.Num());
	TSharedPtr<FJsonObject> O;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(FString(Text.Length(), Text.Get()));
	if (!FJsonSerializer::Deserialize(Reader, O)) UE_LOG(LogSb, Error, TEXT("%s.json does not parse"), *Name);
	return Files.Add(Name, O.IsValid() ? O : MakeShared<FJsonObject>());
}

TSharedPtr<FJsonObject> FSbData::Obj(const TCHAR* Path)
{
	TArray<FString> Parts;
	FString(Path).ParseIntoArray(Parts, TEXT("."));
	if (Parts.IsEmpty()) return nullptr;
	TSharedPtr<FJsonObject> O = File(Parts[0]);
	for (int32 I = 1; I < Parts.Num() && O.IsValid(); I++)
	{
		const TSharedPtr<FJsonObject>* Next = nullptr;
		if (!O->TryGetObjectField(Parts[I], Next)) return nullptr;
		O = *Next;
	}
	return O;
}

float FSbData::Num(const TCHAR* Path, float Fallback)
{
	const FString Key(Path);
	if (const float* Have = Cache.Find(Key)) return *Have;
	FString Way, Leaf;
	double V = Fallback;
	if (Key.Split(TEXT("."), &Way, &Leaf, ESearchCase::CaseSensitive, ESearchDir::FromEnd))
	{
		const TSharedPtr<FJsonObject> O = Obj(*Way);
		if (!O.IsValid() || !O->TryGetNumberField(Leaf, V)) UE_LOG(LogSb, Warning, TEXT("No number at %s, using %f"), Path, Fallback);
	}
	return Cache.Add(Key, static_cast<float>(V));
}

FVector FSbData::Vec(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, const FVector& Fallback)
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O.IsValid() || !O->TryGetArrayField(Key, A) || A->Num() < 3) return Fallback;
	return FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber());
}

FQuat FSbData::Quat(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O.IsValid() || !O->TryGetArrayField(Key, A) || A->Num() < 4) return FQuat::Identity;
	return FQuat((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber(), (*A)[3]->AsNumber()).GetNormalized();
}

FLinearColor FSbData::Colour(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
{
	const FVector V = Vec(O, Key, FVector::OneVector);
	return FLinearColor(V.X, V.Y, V.Z);
}

FVector2D FSbData::Pair(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, FVector2D Fallback)
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O.IsValid() || !O->TryGetArrayField(Key, A) || A->Num() < 2) return Fallback;
	return FVector2D((*A)[0]->AsNumber(), (*A)[1]->AsNumber());
}

FSbData::FSbData()
{
	Order = {TEXT("twins"), TEXT("hornet"), TEXT("loudhailer"), TEXT("longshot"), TEXT("shunt")};
	const TSharedPtr<FJsonObject> Places = File(TEXT("guns"));
	const auto Socket = [&Places](const FString& Mesh, const TCHAR* Key)
	{
		const TSharedPtr<FJsonObject>* O = nullptr;
		const FVector V = Places->TryGetObjectField(Mesh, O) ? Vec(*O, Key) : FVector::ZeroVector;
		return Sb::FromCore(V.X, V.Y, V.Z);
	};
	const auto N = [](const TSharedPtr<FJsonObject>& O, const TCHAR* Key, double Fallback = 0.0)
	{
		double V = Fallback;
		O->TryGetNumberField(Key, V);
		return static_cast<float>(V);
	};
	const TSharedPtr<FJsonObject> W = File(TEXT("weapons"));
	for (const FName Id : Order)
	{
		const TSharedPtr<FJsonObject>* P = nullptr;
		if (!W->TryGetObjectField(Id.ToString(), P)) continue;
		const TSharedPtr<FJsonObject>& O = *P;
		FSbGun G;
		G.Id = Id;
		O->TryGetStringField(TEXT("name"), G.Name);
		G.Damage = N(O, TEXT("damage")); G.Headshot = N(O, TEXT("headshot"), 1); G.Rpm = N(O, TEXT("rpm"), 60); G.Spread = N(O, TEXT("spread"));
		G.Speed = N(O, TEXT("speed")) * 100; G.Reload = N(O, TEXT("reload"), 1);
		G.Push = N(O, TEXT("push")) * 100; G.Lift = N(O, TEXT("lift")) * 100; G.Spin = N(O, TEXT("spin")); G.Stack = N(O, TEXT("stack")) * 100;
		G.Recoil = N(O, TEXT("recoil")); G.Blast = N(O, TEXT("blast")) * 100;
		G.Pellets = FMath::RoundToInt(N(O, TEXT("pellets"), 1)); G.Mag = FMath::RoundToInt(N(O, TEXT("mag"), 1));
		G.Reserve = FMath::RoundToInt(N(O, TEXT("reserve"), -1)); G.Pierce = FMath::RoundToInt(N(O, TEXT("pierce")));
		O->TryGetBoolField(TEXT("auto"), G.bAuto);
		O->TryGetBoolField(TEXT("dual"), G.bDual);
		G.Muzzle = Socket(TEXT("wpn_") + Id.ToString(), TEXT("muzzle"));
		G.Eject = Socket(TEXT("wpn_") + Id.ToString(), TEXT("eject"));
		Guns.Add(Id, G);
	}
	for (const TCHAR* Id : {TEXT("enemy_smg"), TEXT("enemy_shotgun"), TEXT("enemy_rifle"), TEXT("enemy_cannon"), TEXT("enemy_pistol")})
	{
		FSbGun G;
		G.Id = Id;
		G.Muzzle = Socket(FString(TEXT("wpn_")) + Id, TEXT("muzzle"));
		G.Eject = Socket(FString(TEXT("wpn_")) + Id, TEXT("eject"));
		Guns.Add(G.Id, G);
	}
	const TSharedPtr<FJsonObject> Types = Obj(TEXT("enemies.types"));
	if (!Types.IsValid()) return;
	for (const auto& Row : Types->Values)
	{
		const TSharedPtr<FJsonObject> O = Row.Value->AsObject();
		FSbFoeDef D;
		D.Id = FName(*FString(*Row.Key));
		FString Gun;
		if (O->TryGetStringField(TEXT("weapon"), Gun)) D.Weapon = FName(*Gun);
		D.bMelee = D.Weapon.IsNone();
		D.Hp = N(O, TEXT("hp"), 100); D.Mass = N(O, TEXT("mass"), 78); D.Radius = N(O, TEXT("radius"), 0.3) * 100; D.Height = N(O, TEXT("height"), 1.8) * 100;
		D.Walk = N(O, TEXT("walk"), 1.5) * 100; D.Combat = N(O, TEXT("combat"), 2.5) * 100; D.Run = N(O, TEXT("run"), 4.7) * 100;
		const FVector R = Vec(O, TEXT("range"), FVector(4.5, 8.5, 16));
		D.Near = R.X * 100; D.Best = R.Y * 100; D.Far = R.Z * 100;
		D.Windup = N(O, TEXT("windup"), 0.6); D.Interval = N(O, TEXT("interval"), 0.1);
		const FVector2D Rest = Pair(O, TEXT("rest"), FVector2D(0.8, 1.7)), Hide = Pair(O, TEXT("hide"), FVector2D(0.35, 1)), Shots = Pair(O, TEXT("shots"), FVector2D(1, 1));
		D.RestMin = Rest.X; D.RestMax = Rest.Y; D.HideMin = Hide.X; D.HideMax = Hide.Y;
		D.ShotsMin = FMath::RoundToInt(Shots.X); D.ShotsMax = FMath::RoundToInt(Shots.Y);
		D.BurstsPerSpot = FMath::RoundToInt(N(O, TEXT("burstsPerSpot"), 1));
		D.Bullet = N(O, TEXT("bullet"), 37) * 100; D.Damage = N(O, TEXT("damage"), 5); D.Pellets = FMath::RoundToInt(N(O, TEXT("pellets"), 1));
		D.Spread = N(O, TEXT("spread")); D.Error = N(O, TEXT("error"), 0.4);
		D.Stagger = N(O, TEXT("stagger"), 40); D.StaggerTime = N(O, TEXT("staggerTime"), 0.48);
		Foes.Add(D.Id, D);
	}
}

const FSbGun& FSbData::Gun(FName Id)
{
	const FSbGun* G = Guns.Find(Id);
	return G ? *G : Guns.FindOrAdd(TEXT("twins"));
}

const FSbFoeDef& FSbData::Foe(FName Id)
{
	const FSbFoeDef* D = Foes.Find(Id);
	return D ? *D : Foes.FindOrAdd(TEXT("gunner"));
}
