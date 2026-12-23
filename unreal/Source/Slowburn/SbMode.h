#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "SbMode.generated.h"

class UInputAction;
class UInputMappingContext;
class USbHud;
struct FInputActionValue;

/** Puts the game's pieces in place. The map itself holds only looks, lights and air. */
UCLASS()
class SLOWBURN_API ASbGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	ASbGameMode();
	virtual void StartPlay() override;
};

/** Keyboard, mouse and pad. Right click slows time and does nothing else; Space jumps and does nothing else. */
UCLASS()
class SLOWBURN_API ASbController : public APlayerController
{
	GENERATED_BODY()
public:
	ASbController();
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;
	virtual void PlayerTick(float DeltaTime) override;

private:
	UInputAction* Make(const TCHAR* Name, bool bAxis2D);
	void Move(const FInputActionValue& V);
	void LookMouse(const FInputActionValue& V);
	void LookPad(const FInputActionValue& V);
	void FireOn();
	void FireOff();
	void Burn();
	void JumpPressed();
	void Reload();
	void NextGun();
	void PreviousGun();
	void Retry();
	void Stop();
	void Leave();

	UPROPERTY() TObjectPtr<UInputMappingContext> Keys;
	UPROPERTY() TMap<FName, TObjectPtr<UInputAction>> Acts;
	UPROPERTY() TObjectPtr<USbHud> Hud;
	FVector2D Stick = FVector2D::ZeroVector, Pad = FVector2D::ZeroVector;
};

/** Saved settings. Adds the ones Unreal does not keep for us. */
UCLASS(config = GameUserSettings, configdonotcheckdefaults)
class SLOWBURN_API USbUserSettings : public UGameUserSettings
{
	GENERATED_BODY()
public:
	virtual void SetToDefaults() override;
	virtual void ApplyNonResolutionSettings() override;
	static USbUserSettings* Get();

	UPROPERTY(config) float MouseSpeed = 1.f;
	UPROPERTY(config) float ShakeScale = 1.f;
	UPROPERTY(config) bool bWantHdr = true;
	UPROPERTY(config) int32 HdrNits = 1000;
	/** 0 lights only, 1 reflections too, 2 everything traced against the real scene. */
	UPROPERTY(config) int32 RayTracing = 2;
};
