#include "FloatingMarker.h"

AFloatingMarker::AFloatingMarker()
{
	PrimaryActorTick.bCanEverTick = true;
	Amplitude = 40.0f;
	Frequency = 0.5f;
	RunningTime = 0.0f;
}

void AFloatingMarker::BeginPlay()
{
	Super::BeginPlay();
	Origin = GetActorLocation();
}

void AFloatingMarker::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	RunningTime += DeltaTime;
	FVector Location = Origin;
	Location.Z += Amplitude * FMath::Sin(RunningTime * Frequency * 2.0f * PI);
	SetActorLocation(Location);
}
