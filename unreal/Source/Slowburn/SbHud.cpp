#include "SbHud.h"
#include "SbClock.h"
#include "SbData.h"
#include "SbDirector.h"
#include "SbGuns.h"
#include "SbRunner.h"
#include "Engine/World.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Misc/Paths.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/GameplayStatics.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SCanvas.h"

namespace
{
	/** Chakra Petch, the lettering of the whole game, straight from its file. */
	TSharedPtr<const FCompositeFont> Letters(bool bBold)
	{
		static const TSharedPtr<const FCompositeFont> Heavy = MakeShared<FStandaloneCompositeFont>(NAME_None, FPaths::ProjectContentDir() / TEXT("Slate/ChakraPetch-Bold.ttf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		static const TSharedPtr<const FCompositeFont> Plain = MakeShared<FStandaloneCompositeFont>(NAME_None, FPaths::ProjectContentDir() / TEXT("Slate/ChakraPetch-Regular.ttf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		return bBold ? Heavy : Plain;
	}

	/** Draws in units of a 1080-line screen, so everything is the same size on a laptop and on a 4K television. */
	struct FPen
	{
		const FGeometry& G;
		FSlateWindowElementList& Out;
		int32 Layer;
		float K;
		FVector2f Size;

		FPaintGeometry Box(FVector2f At, FVector2f Wide) const { return G.ToPaintGeometry(Wide * K, FSlateLayoutTransform(At * K)); }
		void Line(TArray<FVector2f> P, FLinearColor C, float Thick) const
		{
			for (FVector2f& V : P) V *= K;
			FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(), P, ESlateDrawEffect::None, C, true, Thick * K);
		}
		void Arc(FVector2f Mid, float R, float From, float To, FLinearColor C, float Thick) const
		{
			TArray<FVector2f> P;
			const int32 N = FMath::Max(2, FMath::CeilToInt(FMath::Abs(To - From) * 14.f));
			for (int32 I = 0; I <= N; I++)
			{
				const float A = FMath::Lerp(From, To, static_cast<float>(I) / N);
				P.Add(Mid + FVector2f(FMath::Sin(A), -FMath::Cos(A)) * R);
			}
			Line(MoveTemp(P), C, Thick);
		}
		void Fill(FVector2f At, FVector2f Wide, FLinearColor C) const
		{
			FSlateDrawElement::MakeBox(Out, Layer, Box(At, Wide), FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")), ESlateDrawEffect::None, C);
		}
		/** Align: 0 left, 0.5 middle, 1 right. */
		void Text(const FString& S, FVector2f At, float Points, FLinearColor C, float Align = 0.f, const TCHAR* Face = TEXT("Bold"), int32 Spacing = 40) const
		{
			FSlateFontInfo F(Letters(FCString::Strcmp(Face, TEXT("Bold")) == 0), static_cast<float>(FMath::Max(1, FMath::RoundToInt(Points * K))));
			F.LetterSpacing = Spacing;
			const FVector2D M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, F);
			const FVector2f P = At * K - FVector2f(static_cast<float>(M.X) * Align, static_cast<float>(M.Y) * 0.5f);
			const FLinearColor Shade(0, 0, 0, C.A * 0.6f);
			FSlateDrawElement::MakeText(Out, Layer, G.ToPaintGeometry(FVector2f(M), FSlateLayoutTransform(P + FVector2f(1.5f * K))), S, F, ESlateDrawEffect::None, Shade);
			FSlateDrawElement::MakeText(Out, Layer + 1, G.ToPaintGeometry(FVector2f(M), FSlateLayoutTransform(P)), S, F, ESlateDrawEffect::None, C);
		}
	};
	const FLinearColor White(0.92f, 0.95f, 1.f), Cyan(0.03f, 0.87f, 1.f), Red(1.f, 0.05f, 0.09f), Dim(0.92f, 0.95f, 1.f, 0.3f);
}

TSharedRef<SWidget> USbHud::RebuildWidget()
{
	SetVisibility(ESlateVisibility::HitTestInvisible);
	return SNew(SCanvas);
}

int32 USbHud::NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	Layer = Super::NativePaint(Args, Geometry, Cull, Out, Layer, Style, bEnabled);
	const ASbRunner* R = Cast<ASbRunner>(UGameplayStatics::GetPlayerPawn(this, 0));
	const ASbDirector* D = ASbDirector::Of(this);
	const USbClock* C = USbClock::Of(this);
	if (!R || !D || !C) return Layer;
	const FVector2f Whole(Geometry.GetLocalSize());
	const float K = Whole.Y / 1080.f;
	FPen P{Geometry, Out, Layer + 1, K, Whole / K};
	const FVector2f Mid = P.Size * 0.5f;
	const float Burn = C->GetBurn(), Real = C->Real();
	const bool bShow = C->Phase == ESbPhase::Cine;

	// Cinema bars while we watch the last one fall.
	static float Bars = 0.f;
	Bars = FMath::FInterpTo(Bars, bShow ? 1.f : 0.f, C->RealDt(), 7.f);
	if (Bars > 0.01f)
	{
		const float H = P.Size.Y * 0.105f * Bars;
		P.Fill(FVector2f(0, 0), FVector2f(P.Size.X, H), FLinearColor::Black);
		P.Fill(FVector2f(0, P.Size.Y - H), FVector2f(P.Size.X, H), FLinearColor::Black);
	}
	const float A = 1.f - Bars;

	if (R->IsUp() && A > 0.05f)
	{
		const FSbGun& G = FSbData::Get().Gun(R->Guns->Current);
		const float Open = 7.f + R->Guns->GetHeat() * 9.f + G.Spread * 90.f * (1.f - 0.65f * Burn);
		const FLinearColor Mark = R->IsOnFoe() ? Red.CopyWithNewOpacity(A) : White.CopyWithNewOpacity(0.9f * A);
		for (const FVector2f V : {FVector2f(1, 0), FVector2f(-1, 0), FVector2f(0, 1), FVector2f(0, -1)}) P.Line({Mid + V * Open, Mid + V * (Open + 7.f)}, Mark, 2.f);
		P.Fill(Mid - FVector2f(1.2f), FVector2f(2.4f), Mark);

		// The chip: a ring round the crosshair that only shows when it is in use or not yet full.
		const float Ring = FMath::Max(Burn, C->Meter < 0.995f ? 0.55f : 0.f) * A;
		if (Ring > 0.02f)
		{
			P.Arc(Mid, 40.f, 0, 2 * PI, Dim.CopyWithNewOpacity(0.16f * Ring), 3.f);
			const bool bLow = C->Meter < 0.12f;
			P.Arc(Mid, 40.f, 0, 2 * PI * C->Meter, (bLow ? Red : Cyan).CopyWithNewOpacity(Ring * (bLow ? 0.6f + 0.4f * FMath::Sin(Real * 14.f) : 1.f)), 3.6f);
		}
		if (const float Rl = R->Guns->ReloadShare(); Rl > 0.f) P.Arc(Mid, 30.f, 0, 2 * PI * Rl, White.CopyWithNewOpacity(0.8f * A), 2.f);

		// Rounds, bottom right.
		const FVector2f Low(P.Size.X - 64.f, P.Size.Y - 70.f);
		P.Text(FString::FromInt(R->Guns->InMag()), Low, 40.f, White.CopyWithNewOpacity(A), 1.f);
		P.Text(G.Name.ToUpper(), Low + FVector2f(0, -44), 13.f, White.CopyWithNewOpacity(0.6f * A), 1.f, TEXT("Regular"), 220);
		if (R->Guns->InReserve() >= 0) P.Text(FString::Printf(TEXT("%d"), R->Guns->InReserve()), Low + FVector2f(0, 36), 15.f, White.CopyWithNewOpacity(0.55f * A), 1.f, TEXT("Regular"));

		// Health, bottom left: a slanted bar, quiet until it matters.
		const float H = R->HealthShare(), Loud = H > 0.99f ? 0.35f : 1.f;
		const FVector2f At(64.f, P.Size.Y - 58.f);
		for (int32 I = 0; I < 20; I++)
		{
			const FVector2f X = At + FVector2f(I * 13.f, 0);
			const bool bOn = I < FMath::CeilToInt(H * 20.f);
			P.Line({X + FVector2f(5, -9), X + FVector2f(-1, 9)}, (bOn ? (H < 0.3f ? Red : White) : Dim.CopyWithNewOpacity(0.18f)).CopyWithNewOpacity((bOn ? 0.95f : 0.18f) * Loud * A), 6.f);
		}
	}

	// Score and style, top right.
	P.Text(FString::FormatAsNumber(D->Points), FVector2f(P.Size.X - 64.f, 62.f), 26.f, White.CopyWithNewOpacity(0.9f * A), 1.f);
	if (D->Combo > 1) P.Text(FString::Printf(TEXT("x%d"), D->Combo), FVector2f(P.Size.X - 64.f, 98.f), 18.f, Cyan.CopyWithNewOpacity(A), 1.f);
	for (int32 I = 0; I < D->Pops.Num(); I++)
	{
		const FSbStylePop& S = D->Pops[D->Pops.Num() - 1 - I];
		const float In = FMath::Clamp(S.Age * 9.f, 0.f, 1.f), Fade = FMath::Clamp((2.4f - S.Age) * 2.f, 0.f, 1.f) * In;
		P.Text(FString::Printf(TEXT("%s  +%d"), *S.Text, S.Points), FVector2f(P.Size.X - 64.f + (1.f - In) * 40.f, 140.f + I * 30.f), 15.f, White.CopyWithNewOpacity(0.85f * Fade), 1.f, TEXT("Regular"), 60);
	}

	if (D->BannerAge < 3.6f && !D->Banner.IsEmpty())
	{
		const float V = FMath::Clamp(D->BannerAge * 2.5f, 0.f, 1.f) * FMath::Clamp((3.6f - D->BannerAge) * 1.6f, 0.f, 1.f);
		P.Text(D->Banner.ToUpper(), FVector2f(Mid.X, P.Size.Y * 0.24f), 46.f, White.CopyWithNewOpacity(V), 0.5f, TEXT("Bold"), FMath::RoundToInt(180.f + 60.f * D->BannerAge));
		P.Text(D->Under, FVector2f(Mid.X, P.Size.Y * 0.24f + 52.f), 18.f, White.CopyWithNewOpacity(V * 0.7f), 0.5f, TEXT("Regular"), 160);
	}
	// How to play, for the first half minute and whenever the game is paused.
	const bool bPaused = GetWorld()->IsPaused();
	const float Early = FMath::Clamp((26.f - Real) * 0.8f, 0.f, 1.f) * FMath::Clamp((Real - 1.5f) * 1.2f, 0.f, 1.f), Help = bPaused ? 1.f : Early * A;
	if (bPaused)
	{
		P.Fill(FVector2f(0, 0), P.Size, FLinearColor(0.f, 0.f, 0.01f, 0.72f));
		P.Layer += 2;
		P.Text(TEXT("PAUSED"), FVector2f(Mid.X, P.Size.Y * 0.2f), 54.f, White, 0.5f, TEXT("Bold"), 420);
	}
	if (Help > 0.02f)
	{
		struct FHint { const TCHAR* Key; const TCHAR* What; };
		static const FHint Hints[] = {{TEXT("WASD"), TEXT("move")}, {TEXT("Left click"), TEXT("shoot")}, {TEXT("Right click"), TEXT("slow time")}, {TEXT("Space"), TEXT("jump, or dive in slow time")}, {TEXT("R"), TEXT("reload")},
			{TEXT("E"), TEXT("next gun")}, {TEXT("Esc"), TEXT("pause")}, {TEXT("Backspace"), TEXT("last checkpoint")}, {TEXT("F10"), TEXT("quit")}};
		const int32 N = bPaused ? 9 : 7;
		const float Gap = bPaused ? 46.f : 30.f, Top = bPaused ? P.Size.Y * 0.34f : P.Size.Y - 130.f - 7 * Gap, X = bPaused ? Mid.X : 214.f, Big = bPaused ? 21.f : 14.f;
		for (int32 I = 0; I < N; I++)
		{
			P.Text(Hints[I].Key, FVector2f(X - 12.f, Top + I * Gap), Big, White.CopyWithNewOpacity(Help), 1.f);
			P.Text(Hints[I].What, FVector2f(X + 12.f, Top + I * Gap), Big, White.CopyWithNewOpacity(0.7f * Help), 0.f, TEXT("Regular"));
		}
	}
	if (!R->IsUp()) P.Text(TEXT("DOWN"), FVector2f(Mid.X, P.Size.Y * 0.42f), 60.f, Red.CopyWithNewOpacity(0.9f), 0.5f, TEXT("Bold"), 500);
	return Layer + 3;
}
