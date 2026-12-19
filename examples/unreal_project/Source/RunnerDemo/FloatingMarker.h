#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FloatingMarker.generated.h"

// Finish-line marker that floats up and down around its spawn location.
UCLASS()
class RUNNERDEMO_API AFloatingMarker : public AActor
{
	GENERATED_BODY()

public:
	AFloatingMarker();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	UPROPERTY(EditAnywhere, Category = "Marker")
	float Amplitude;

	UPROPERTY(EditAnywhere, Category = "Marker")
	float Frequency;

	float RunningTime;
	FVector Origin;
};
