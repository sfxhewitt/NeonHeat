#include "SbDirector.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbFoe.h"
#include "SbFx.h"
#include "SbGuns.h"
#include "SbRunner.h"
#include "SbThings.h"
#include "Slowburn.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"

namespace
{
	/** Every row of an array field, as objects. */
	template <typename Fn> void Each(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, Fn&& Do)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (O.IsValid() && O->TryGetArrayField(Key, A)) for (const TSharedPtr<FJsonValue>& V : *A) Do(V->AsObject());
	}
	const TMap<FString, FString>& Words()
	{
		static const TMap<FString, FString> W = {
			{TEXT("knockout"), TEXT("Knock-out")}, {TEXT("headshot"), TEXT("Headshot")}, {TEXT("airborne"), TEXT("Airborne")}, {TEXT("juggle"), TEXT("Juggle")}, {TEXT("wallsplat"), TEXT("Wall splat")},
			{TEXT("throughglass"), TEXT("Through the glass")}, {TEXT("bowled"), TEXT("Bowled over")}, {TEXT("longthrow"), TEXT("Long throw")}, {TEXT("explosive"), TEXT("Explosive")}, {TEXT("lastdown"), TEXT("Last one down")}, {TEXT("dive"), TEXT("From the dive")}};
		return W;
	}
}

ASbDirector::ASbDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	GetRootComponent()->SetMobility(EComponentMobility::Static);        // the walls hang on it, and walls do not move
}

ASbDirector* ASbDirector::Of(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	if (!W) return nullptr;
	for (TActorIterator<ASbDirector> It(W); It; ++It) return *It;
	return nullptr;
}

/** The simple solid shapes people and things bump into. What you see is separate, and far more detailed. */
void ASbDirector::Walls(const TSharedPtr<FJsonObject>& L)
{
	int32 N = 0;
	Each(L, TEXT("boxes"), [this, &N](const TSharedPtr<FJsonObject>& O)
	{
		UBoxComponent* B = NewObject<UBoxComponent>(this);
		B->SetupAttachment(GetRootComponent());
		B->SetMobility(EComponentMobility::Static);
		B->SetBoxExtent(FSbData::Vec(O, TEXT("h")).ComponentMax(FVector(0.5)), false);
		B->SetRelativeLocationAndRotation(FSbData::Vec(O, TEXT("c")), FSbData::Quat(O, TEXT("q")));
		B->SetCollisionProfileName(TEXT("BlockAll"));
		B->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Ignore);
		B->SetCanEverAffectNavigation(true);
		B->RegisterComponent();
		N++;
	});
	// Doorways have no floor of their own under the thickness of the wall: 30 cm that nobody sees, and that no path will cross.
	// Nothing in the level is lower than the street, so one slab under all of it closes every such gap.
	const TSharedPtr<FJsonObject>* Bounds = nullptr;
	if (L->TryGetObjectField(TEXT("bounds"), Bounds))
	{
		const FVector Lo = FSbData::Vec(*Bounds, TEXT("min")), Hi = FSbData::Vec(*Bounds, TEXT("max")), Mid = (Lo + Hi) * 0.5, Half = (Hi - Lo) * 0.5;
		UBoxComponent* B = NewObject<UBoxComponent>(this);
		B->SetupAttachment(GetRootComponent());
		B->SetMobility(EComponentMobility::Static);
		B->SetBoxExtent(FVector(Half.X, Half.Y, 10), false);
		B->SetRelativeLocation(FVector(Mid.X, Mid.Y, -10));
		B->SetCollisionProfileName(TEXT("BlockAll"));
		B->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Ignore);
		B->SetCanEverAffectNavigation(true);
		B->RegisterComponent();
	}
	// The real surfaces, tagged when the map was built, are there for bullets alone.
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		if (!It->ActorHasTag(TEXT("static"))) continue;
		UStaticMeshComponent* C = It->GetStaticMeshComponent();
		C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->SetCollisionResponseToChannel(Sb::BulletChannel, ECR_Block);
	}
	UE_LOG(LogSb, Log, TEXT("%d walls and floors"), N);
}

void ASbDirector::Dress(const TSharedPtr<FJsonObject>& L)
{
	UWorld* W = GetWorld();
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	for (AActor* A : Loose) if (IsValid(A)) A->Destroy();
	Loose.Reset();
	if (Panes.IsEmpty())
	{
		Each(L, TEXT("glass"), [&](const TSharedPtr<FJsonObject>& O)
		{
			const FString Kind = O->GetStringField(TEXT("kind"));
			ASbGlass* G = W->SpawnActor<ASbGlass>(ASbGlass::StaticClass(), FTransform(FSbData::Quat(O, TEXT("q")), FSbData::Vec(O, TEXT("pos"))), P);
			G->Setup(FSbData::Vec(O, TEXT("size")), FSbData::Colour(O, TEXT("tint")), FSbData::Get().Num(*(FString(TEXT("physics.glass.hp.")) + Kind), 45.f));
			Panes.Add(G);
		});
		Each(L, TEXT("gates"), [&](const TSharedPtr<FJsonObject>& O)
		{
			ASbGate* G = W->SpawnActor<ASbGate>(ASbGate::StaticClass(), FTransform::Identity, P);
			G->Setup(O);
			Gates.Add(O->GetStringField(TEXT("id")), G);
		});
	}
	else for (ASbGlass* G : Panes) G->Mend();
	Each(L, TEXT("props"), [&](const TSharedPtr<FJsonObject>& O)
	{
		ASbProp* A = W->SpawnActor<ASbProp>(ASbProp::StaticClass(), FTransform(FSbData::Quat(O, TEXT("q")), FSbData::Vec(O, TEXT("pos"))), P);
		A->Setup(FName(*O->GetStringField(TEXT("type"))));
		Loose.Add(A);
	});
	Each(L, TEXT("pickups"), [&](const TSharedPtr<FJsonObject>& O)
	{
		ASbPickup* A = W->SpawnActor<ASbPickup>(ASbPickup::StaticClass(), FTransform(FSbData::Vec(O, TEXT("pos"))), P);
		A->Setup(FName(*O->GetStringField(TEXT("kind"))));
		Loose.Add(A);
	});
}

void ASbDirector::BeginPlay()
{
	Super::BeginPlay();
	const TSharedPtr<FJsonObject> L = FSbData::Get().File(TEXT("lantern"));
	Walls(L);
	Dress(L);
	const TSharedPtr<FJsonObject>* O = nullptr;
	if (L->TryGetObjectField(TEXT("exit"), O)) { Exit = FSbData::Vec(*O, TEXT("pos")); ExitR = static_cast<float>((*O)->GetNumberField(TEXT("radius"))); }
	if (L->TryGetObjectField(TEXT("start"), O)) { Check = FSbData::Vec(*O, TEXT("pos")); CheckYaw = static_cast<float>((*O)->GetNumberField(TEXT("yaw"))); }
	Each(L, TEXT("covers"), [this](const TSharedPtr<FJsonObject>& R)
	{
		FCover C;
		C.Pos = FSbData::Vec(R, TEXT("pos"));
		C.Dir = FSbData::Vec(R, TEXT("dir"));
		R->TryGetBoolField(TEXT("low"), C.bLow);
		Covers.Add(C);
	});
	if (L->TryGetObjectField(TEXT("spawns"), O))
		for (const auto& Row : (*O)->Values)
		{
			const TSharedPtr<FJsonObject> R = Row.Value->AsObject();
			Spawns.Add(FString(*Row.Key), {FSbData::Vec(R, TEXT("pos")), static_cast<float>(R->GetNumberField(TEXT("yaw")))});
		}
	Each(L, TEXT("encounters"), [this](const TSharedPtr<FJsonObject>& R)
	{
		FFight F;
		F.Id = R->GetStringField(TEXT("id"));
		F.Title = R->GetStringField(TEXT("title"));
		const TSharedPtr<FJsonObject> T = R->GetObjectField(TEXT("trigger")), C = R->GetObjectField(TEXT("checkpoint"));
		F.Trigger = FBox({FSbData::Vec(T, TEXT("min")), FSbData::Vec(T, TEXT("max"))});
		F.Check = FSbData::Vec(C, TEXT("pos"));
		F.CheckYaw = static_cast<float>(C->GetNumberField(TEXT("yaw")));
		R->TryGetStringArrayField(TEXT("gates"), F.Gates);
		Each(R, TEXT("waves"), [&F](const TSharedPtr<FJsonObject>& V)
		{
			FWave W;
			W.Delay = static_cast<float>(V->GetNumberField(TEXT("delay")));
			W.WhenLeft = static_cast<int32>(V->GetNumberField(TEXT("whenLeft")));
			Each(V, TEXT("enemies"), [&W](const TSharedPtr<FJsonObject>& E) { W.Orders.Add({FName(*E->GetStringField(TEXT("type"))), E->GetStringField(TEXT("spawn"))}); });
			F.Waves.Add(W);
		});
		Fights.Add(F);
	});
	// Three stems of one piece of music, in step from the first sample: more of them come up as it gets hotter.
	for (const TCHAR* Stem : {TEXT("s"), TEXT("m"), TEXT("d")})
	{
		const FString Name = FString::Printf(TEXT("music_lantern_%s"), Stem);
		if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Slowburn/Audio/%s.%s"), *Name, *Name)))
			if (UAudioComponent* A = UGameplayStatics::SpawnSound2D(this, S, 0.01f, 1.f, 0.f, nullptr, true, false)) Stems.Add(A);
	}
	if (USoundBase* S = LoadObject<USoundBase>(nullptr, TEXT("/Game/Slowburn/Audio/amb_street_1.amb_street_1"))) UGameplayStatics::SpawnSound2D(this, S, 0.8f);
	Say(L->GetStringField(TEXT("title")), L->GetStringField(TEXT("subtitle")));
}

void ASbDirector::Say(const FString& Big, const FString& Small)
{
	Banner = Big;
	Under = Small;
	BannerAge = 0.f;
}

void ASbDirector::Music(float Dt)
{
	Heat = Sb::Damp(Heat, Now == INDEX_NONE ? 0.15f : 1.f, 1.2f, Dt);
	const float Burn = USbClock::Of(this)->GetBurn(), Levels[3] = {0.55f, 0.12f + 0.5f * Heat, 0.6f * Heat};
	for (int32 I = 0; I < Stems.Num(); I++) if (Stems[I])
	{
		Stems[I]->SetVolumeMultiplier(FMath::Max(0.001f, Levels[FMath::Min(I, 2)] * (1.f - 0.45f * Burn)));
		// The tune is dragged down into treacle and back up again.
		Stems[I]->SetPitchMultiplier(FMath::Lerp(1.f, 0.5f, Burn));
		Stems[I]->SetLowPassFilterEnabled(Burn > 0.02f);
		Stems[I]->SetLowPassFilterFrequency(FMath::Lerp(18000.f, 700.f, FMath::Sqrt(Burn)));
	}
}

void ASbDirector::Begin(int32 I)
{
	Now = I;
	Wave = 0;
	WaveT = 0.f;
	Check = Fights[I].Check;
	CheckYaw = Fights[I].CheckYaw;
	Say(Fights[I].Title, FString());
	Send(Fights[I].Waves[0]);
}

bool ASbDirector::NextStop(FVector& Where) const
{
	if (Now != INDEX_NONE || bFinished) return false;
	Where = Exit;
	for (const FFight& F : Fights) if (!F.bDone) { Where = F.Trigger.GetCenter(); break; }
	return true;
}

FString ASbDirector::State() const
{
	int32 Done = 0, Up = 0;
	for (const FFight& F : Fights) Done += F.bDone ? 1 : 0;
	for (const ASbFoe* F : Live) Up += IsValid(F) && F->IsUp() ? 1 : 0;
	return FString::Printf(TEXT("fight %d of %d done, now %d wave %d, %d up, %d waiting"), Done, Fights.Num(), Now, Wave, Up, Queue.Num());
}

void ASbDirector::Send(const FWave& W)
{
	float At = 0.f;
	for (const FOrder& O : W.Orders)
	{
		Queue.Add({At, O});
		At += Rng.FRandRange(0.12f, 0.34f);
	}
}

void ASbDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Real = USbClock::Of(this)->RealDt();
	if (!Runner.IsValid()) Runner = Cast<ASbRunner>(UGameplayStatics::GetPlayerPawn(this, 0));
	ASbRunner* R = Runner.Get();
	if (!R) return;
	BannerAge += Real;
	Music(Real);
	for (FSbStylePop& P : Pops) P.Age += Real;
	Pops.RemoveAll([](const FSbStylePop& P) { return P.Age > 2.4f; });
	ComboLeft -= DeltaSeconds;
	if (ComboLeft <= 0.f) Combo = 1;

	if (!R->IsUp())
	{
		DownT += Real;
		if (DownT > 3.2f) Retry();
		return;
	}
	DownT = 0.f;

	for (int32 I = Queue.Num() - 1; I >= 0; I--)
	{
		Queue[I].Key -= DeltaSeconds;
		if (Queue[I].Key > 0.f) continue;
		const FOrder O = Queue[I].Value;
		Queue.RemoveAt(I);
		const TPair<FVector, float>* At = Spawns.Find(O.Spawn);
		if (!At) continue;
		const FTransform Where(FRotator(0, At->Value, 0), At->Key + FVector(0, 0, 94));
		ASbFoe* F = GetWorld()->SpawnActorDeferred<ASbFoe>(ASbFoe::StaticClass(), Where, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
		F->Setup(O.Type, this, Seed++);
		F->FinishSpawning(Where);
		Live.Add(F);
	}

	int32 Up = 0, Shooting = 0;
	for (int32 I = Live.Num() - 1; I >= 0; I--)
	{
		ASbFoe* F = Live[I];
		if (!IsValid(F)) { Live.RemoveAt(I); continue; }
		if (F->IsUp()) { Up++; Shooting += F->bToken ? 1 : 0; }
		else if (F->DownFor() > 25.f) { F->Destroy(); Live.RemoveAt(I); }
	}
	// Only so many may shoot at once; the rest wait their turn. Nearest and longest-waiting first.
	for (ASbFoe* F : Live)
	{
		if (Shooting >= 3) break;
		if (F->IsUp() && F->bWantsToken && !F->bToken) { F->bToken = true; Shooting++; }
	}

	if (Now == INDEX_NONE)
	{
		const FVector P = R->GetActorLocation();
		for (int32 I = 0; I < Fights.Num(); I++) if (!Fights[I].bDone && Fights[I].Trigger.IsInsideXY(P)) { Begin(I); break; }
		if (!bFinished && Fights.Num() && Fights.Last().bDone && FVector::Dist2D(P, Exit) < ExitR) { bFinished = true; Say(TEXT("Lantern Row, cleared"), FString::Printf(TEXT("%d points. Esc to stop here."), Points)); }
		return;
	}
	FFight& F = Fights[Now];
	WaveT += DeltaSeconds;
	const int32 Left = Up + Queue.Num();
	if (Wave + 1 < F.Waves.Num())
	{
		const FWave& Next = F.Waves[Wave + 1];
		if (Left <= Next.WhenLeft || WaveT > Next.Delay) { Wave++; WaveT = 0.f; Send(Next); }
	}
	else if (Left == 0)
	{
		F.bDone = true;
		for (const FString& G : F.Gates) if (const TObjectPtr<ASbGate>* Gate = Gates.Find(G)) (*Gate)->Open(false);
		Now = INDEX_NONE;
	}
}

int32 ASbDirector::TakeCover(ASbFoe* Who, int32 Old, float Want, FRandomStream& R, FVector& Spot)
{
	Leave(Who, Old);
	const ASbRunner* H = Hero();
	if (!H) return INDEX_NONE;
	const FVector Me = Who->GetActorLocation(), Them = H->GetActorLocation();
	int32 Best = INDEX_NONE;
	float BestCost = 1e9f;
	for (int32 I = 0; I < Covers.Num(); I++)
	{
		const FCover& C = Covers[I];
		if (C.By.IsValid() || I == Old || FMath::Abs(C.Pos.Z - (Me.Z - 90)) > 260.0) continue;
		const FVector To = Them - C.Pos;
		const float Away = static_cast<float>(To.Size2D()), Walk = static_cast<float>(FVector::Dist2D(C.Pos, Me));
		// It has to be between them and the Runner, not merely near a wall.
		if ((To.GetSafeNormal2D() | C.Dir) < 0.35 || Walk > 1900.f || Away < Who->GetDef().Near * 0.8f) continue;
		const float Cost = FMath::Abs(Away - Want) + Walk * 0.45f + R.FRandRange(0.f, 260.f);
		if (Cost < BestCost) { BestCost = Cost; Best = I; }
	}
	if (Best == INDEX_NONE) return INDEX_NONE;
	Covers[Best].By = Who;
	Spot = Covers[Best].Pos;
	return Best;
}

void ASbDirector::Leave(ASbFoe* Who, int32 I)
{
	if (Covers.IsValidIndex(I) && Covers[I].By == Who) Covers[I].By.Reset();
}

void ASbDirector::Release(ASbFoe* Who)
{
	Who->bToken = Who->bWantsToken = false;
}

void ASbDirector::Shout(ASbFoe* Who)
{
	if (Rng.FRand() < 0.5f) if (ASbFx* Fx = ASbFx::Of(this)) Fx->SoundAt(TEXT("alert_rustmouth"), Who->GetActorLocation(), 0.8f);
}

void ASbDirector::Score(const TCHAR* What, ASbFoe* Who)
{
	FSbData& D = FSbData::Get();
	const FString Key(What);
	const bool bDown = Key == TEXT("knockout") || Key == TEXT("headshot") || Key == TEXT("bowled") || Key == TEXT("explosive");
	const auto Add = [&](const FString& K)
	{
		const int32 N = FMath::RoundToInt(D.Num(*(FString(TEXT("feel.score.")) + K), 50.f) * Combo);
		Points += N;
		if (K == TEXT("juggle"))
		{
			// Juggles come thick and fast: keep one line and let it count up.
			for (FSbStylePop& P : Pops) if (P.Text.StartsWith(TEXT("Juggle"))) { P.Points += N; P.Age = FMath::Min(P.Age, 0.25f); return; }
		}
		const FString* W = Words().Find(K);
		Pops.Add({W ? *W : K, N, 0.f});
		if (Pops.Num() > 6) Pops.RemoveAt(0);
	};
	Add(Key);
	if (!bDown) return;
	Combo = FMath::Min(8, Combo + 1);
	ComboLeft = D.Num(TEXT("feel.score.comboWindow"), 4.5f);
	USbClock* Clock = USbClock::Of(this);
	Clock->Refill(D.Num(TEXT("feel.slowburn.knockout"), 0.24f));
	ASbRunner* R = Hero();
	if (R) R->Heal(D.Num(TEXT("feel.runner.healOnKnockout"), 5.f));
	if (R && R->IsDiving()) Add(TEXT("dive"));
	int32 Up = Queue.Num();
	for (const ASbFoe* F : Live) if (IsValid(F) && F != Who && F->IsUp()) Up++;
	// The last one of the fight: a free, slow look at what you did.
	if (Up == 0 && Now != INDEX_NONE && Wave + 1 >= Fights[Now].Waves.Num() && R)
	{
		Add(TEXT("lastdown"));
		R->Finish(Who);
	}
}

void ASbDirector::Retry()
{
	DownT = 0.f;
	for (ASbFoe* F : Live) if (IsValid(F)) F->Destroy();
	Live.Reset();
	Queue.Reset();
	Now = INDEX_NONE;
	Combo = 1;
	USbBullets::Of(this)->Clear();
	USbClock::Of(this)->Reset();
	Dress(FSbData::Get().File(TEXT("lantern")));
	if (ASbFx* Fx = ASbFx::Of(this)) Fx->Clean();
	if (ASbRunner* R = Hero()) { R->Respawn(Check, CheckYaw); R->Guns->Reload(); }
}
