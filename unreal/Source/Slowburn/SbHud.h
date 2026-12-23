#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "SbHud.generated.h"

/** The few marks on the glass: crosshair with the chip's charge round it, health, rounds left, score and what you just did. */
UCLASS()
class SLOWBURN_API USbHud : public UUserWidget
{
	GENERATED_BODY()
public:
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
};
