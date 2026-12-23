#include "SbMode.h"
#include "SbAutoPilot.h"
#include "SbClock.h"
#include "SbDirector.h"
#include "SbFx.h"
#include "SbGuns.h"
#include "SbHud.h"
#include "SbRunner.h"
#include "Slowburn.h"
#include "Blueprint/UserWidget.h"
#include "Engine/Engine.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "HAL/IConsoleManager.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Misc/CommandLine.h"

ASbGameMode::ASbGameMode()
{
	DefaultPawnClass = ASbRunner::StaticClass();
	PlayerControllerClass = ASbController::StaticClass();
	HUDClass = nullptr;
}

void ASbGameMode::StartPlay()
{
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	GetWorld()->SpawnActor<ASbFx>(ASbFx::StaticClass(), FTransform::Identity, P);
	GetWorld()->SpawnActor<ASbDirector>(ASbDirector::StaticClass(), FTransform::Identity, P);
	if (FParse::Param(FCommandLine::Get(), TEXT("SbShots"))) GetWorld()->SpawnActor<ASbAutoPilot>(ASbAutoPilot::StaticClass(), FTransform::Identity, P);
	Super::StartPlay();
}

/* ------------------------------------------------------------------ input */
ASbController::ASbController()
{
	bShowMouseCursor = false;
}

void ASbController::BeginPlay()
{
	Super::BeginPlay();
	SetInputMode(FInputModeGameOnly());
	if (UGameUserSettings* S = UGameUserSettings::GetGameUserSettings()) S->ApplySettings(false);
	if (GEngine) GEngine->bEnableOnScreenDebugMessages = false;
	// Never draw more than about 1440 lines before the upscaler: on a 4K screen the difference cannot be seen, and it doubles the frame rate.
	int32 Wide = 0, High = 0;
	GetViewportSize(Wide, High);
	if (High > 1500) if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"))) C->Set(144000.f / High, ECVF_SetByCode);
	Hud = CreateWidget<USbHud>(this, USbHud::StaticClass());
	if (Hud) Hud->AddToViewport();
}

UInputAction* ASbController::Make(const TCHAR* Name, bool bAxis2D)
{
	UInputAction* A = NewObject<UInputAction>(this, Name);
	A->ValueType = bAxis2D ? EInputActionValueType::Axis2D : EInputActionValueType::Boolean;
	Acts.Add(Name, A);
	return A;
}

void ASbController::SetupInputComponent()
{
	Super::SetupInputComponent();
	Keys = NewObject<UInputMappingContext>(this, TEXT("Keys"));
	UInputAction* AMove = Make(TEXT("Move"), true), *AMouse = Make(TEXT("Mouse"), true), *APad = Make(TEXT("Pad"), true);
	UInputAction* AFire = Make(TEXT("Fire"), false), *ABurn = Make(TEXT("Burn"), false), *AJump = Make(TEXT("Jump"), false), *AReload = Make(TEXT("Reload"), false);
	UInputAction* ANext = Make(TEXT("Next"), false), *APrev = Make(TEXT("Previous"), false), *ARetry = Make(TEXT("Retry"), false);
	UInputAction* AStop = Make(TEXT("Stop"), false), *ALeave = Make(TEXT("Leave"), false);
	AStop->bTriggerWhenPaused = ALeave->bTriggerWhenPaused = ARetry->bTriggerWhenPaused = true;
	const auto Key = [this](UInputAction* A, FKey K, bool bUp = false, bool bMinus = false)
	{
		FEnhancedActionKeyMapping& M = Keys->MapKey(A, K);
		if (bUp) M.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Keys));
		if (bMinus) M.Modifiers.Add(NewObject<UInputModifierNegate>(Keys));
	};
	Key(AMove, EKeys::W, true);
	Key(AMove, EKeys::S, true, true);
	Key(AMove, EKeys::A, false, true);
	Key(AMove, EKeys::D);
	Key(AMove, EKeys::Up, true);
	Key(AMove, EKeys::Down, true, true);
	Key(AMove, EKeys::Left, false, true);
	Key(AMove, EKeys::Right);
	Key(AMove, EKeys::Gamepad_Left2D);
	Key(AMouse, EKeys::Mouse2D);
	Key(APad, EKeys::Gamepad_Right2D);
	Key(AFire, EKeys::LeftMouseButton);
	Key(AFire, EKeys::Gamepad_RightTrigger);
	Key(ABurn, EKeys::RightMouseButton);
	Key(ABurn, EKeys::Gamepad_LeftShoulder);
	Key(AJump, EKeys::SpaceBar);
	Key(AJump, EKeys::Gamepad_FaceButton_Bottom);
	Key(AReload, EKeys::R);
	Key(AReload, EKeys::Gamepad_FaceButton_Left);
	Key(ANext, EKeys::E);
	Key(ANext, EKeys::MouseScrollDown);
	Key(ANext, EKeys::Gamepad_FaceButton_Top);
	Key(APrev, EKeys::Q);
	Key(APrev, EKeys::MouseScrollUp);
	Key(ARetry, EKeys::BackSpace);
	Key(AStop, EKeys::Escape);
	Key(AStop, EKeys::Gamepad_Special_Right);
	Key(ALeave, EKeys::F10);

	UEnhancedInputComponent* I = CastChecked<UEnhancedInputComponent>(InputComponent);
	I->BindAction(AMove, ETriggerEvent::Triggered, this, &ASbController::Move);
	I->BindAction(AMouse, ETriggerEvent::Triggered, this, &ASbController::LookMouse);
	I->BindAction(APad, ETriggerEvent::Triggered, this, &ASbController::LookPad);
	I->BindAction(AFire, ETriggerEvent::Started, this, &ASbController::FireOn);
	I->BindAction(AFire, ETriggerEvent::Completed, this, &ASbController::FireOff);
	I->BindAction(ABurn, ETriggerEvent::Started, this, &ASbController::Burn);
	I->BindAction(AJump, ETriggerEvent::Started, this, &ASbController::JumpPressed);
	I->BindAction(AReload, ETriggerEvent::Started, this, &ASbController::Reload);
	I->BindAction(ANext, ETriggerEvent::Started, this, &ASbController::NextGun);
	I->BindAction(APrev, ETriggerEvent::Started, this, &ASbController::PreviousGun);
	I->BindAction(ARetry, ETriggerEvent::Started, this, &ASbController::Retry);
	I->BindAction(AStop, ETriggerEvent::Started, this, &ASbController::Stop);
	I->BindAction(ALeave, ETriggerEvent::Started, this, &ASbController::Leave);
	if (const ULocalPlayer* LP = GetLocalPlayer())
		if (UEnhancedInputLocalPlayerSubsystem* S = LP->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>()) S->AddMappingContext(Keys, 0);
}

void ASbController::Move(const FInputActionValue& V) { Stick = V.Get<FVector2D>(); }
void ASbController::LookPad(const FInputActionValue& V) { Pad = V.Get<FVector2D>(); }
void ASbController::LookMouse(const FInputActionValue& V)
{
	const FVector2D D = V.Get<FVector2D>() * 0.055 * USbUserSettings::Get()->MouseSpeed;
	if (ASbRunner* R = GetPawn<ASbRunner>()) R->Look(D.X, D.Y);
}
void ASbController::FireOn() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->bWantFire = true; }
void ASbController::FireOff() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->bWantFire = false; }
void ASbController::Burn() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->PressBurn(); }
void ASbController::JumpPressed() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->PressJump(); }
void ASbController::Reload() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->Guns->Reload(); }
void ASbController::NextGun() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->Guns->Next(1); }
void ASbController::PreviousGun() { if (ASbRunner* R = GetPawn<ASbRunner>()) R->Guns->Next(-1); }
void ASbController::Retry()
{
	SetPause(false);
	if (ASbDirector* D = ASbDirector::Of(this)) D->Retry();
}
void ASbController::Stop()
{
	SetPause(!IsPaused());
	if (ASbRunner* R = GetPawn<ASbRunner>()) R->bWantFire = false;
}
void ASbController::Leave() { if (IsPaused()) ConsoleCommand(TEXT("quit")); }

void ASbController::PlayerTick(float DeltaTime)
{
	Stick = Pad = FVector2D::ZeroVector;           // filled again below by whatever is held this frame
	Super::PlayerTick(DeltaTime);
	ASbRunner* R = GetPawn<ASbRunner>();
	if (!R || FParse::Param(FCommandLine::Get(), TEXT("SbShots"))) return;
	R->WantMove = Stick.GetClampedToMaxSize(1.0);
	R->Drive();
	// The pad looks on real time, with a gentle middle and a quick edge.
	const float Real = USbClock::Of(this)->RealDt(), L = FMath::Min(1.f, static_cast<float>(Pad.Size()));
	if (L > 0.12f) R->Look(Pad.X / L * FMath::Pow(L, 1.8f) * 210.f * Real, Pad.Y / L * FMath::Pow(L, 1.8f) * 140.f * Real);
}

/* ------------------------------------------------------------------ settings */
USbUserSettings* USbUserSettings::Get() { return CastChecked<USbUserSettings>(UGameUserSettings::GetGameUserSettings()); }

void USbUserSettings::SetToDefaults()
{
	Super::SetToDefaults();
	SetFullscreenMode(EWindowMode::WindowedFullscreen);
	SetVSyncEnabled(false);
	SetFrameRateLimit(0.f);
	SetOverallScalabilityLevel(3);
	MouseSpeed = ShakeScale = 1.f;
	bWantHdr = true;
	HdrNits = 1000;
	RayTracing = 2;
}

void USbUserSettings::ApplyNonResolutionSettings()
{
	Super::ApplyNonResolutionSettings();
	// HDR only where the screen really has it; anywhere else the picture is graded for an ordinary one.
	EnableHDRDisplayOutput(bWantHdr && SupportsHDRDisplayOutput(), HdrNits);
	const auto Var = [](const TCHAR* Name, int32 V) { if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(V, ECVF_SetByGameSetting); };
	Var(TEXT("r.Lumen.HardwareRayTracing"), RayTracing > 0 ? 1 : 0);
	Var(TEXT("r.Lumen.HardwareRayTracing.LightingMode"), RayTracing > 1 ? 2 : 0);
}
