#include "RunnerPawn.h"
#include "Components/InputComponent.h"

ARunnerPawn::ARunnerPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	ForwardSpeed = 600.0f;
	StrafeSpeed = 450.0f;
	JumpVelocity = 700.0f;
	Gravity = -1960.0f;
	LaneHalfWidth = 300.0f;
	Coins = 0;
	Jumps = 0;
	Combo = 0;
	Score = 0;
	InputRight = 0.0f;
	ComboTimer = 0.0f;
	bGrounded = true;
}

void ARunnerPawn::BeginPlay()
{
	Super::BeginPlay();
	Velocity = FVector::ZeroVector;
	for (int32 i = 0; i < NumCoins; ++i)
	{
		CoinLocations[i] = FVector(400.0 + 350.0 * i, (i % 3 - 1) * 200.0, i % 2 == 0 ? 50.0 : 180.0);
		CoinTaken[i] = false;
	}
}

void ARunnerPawn::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	FVector Location = GetActorLocation();
	Velocity.X = ForwardSpeed;
	Velocity.Y = InputRight * StrafeSpeed;
	if (!bGrounded)
	{
		Velocity.Z += Gravity * DeltaTime;
	}
	Location += Velocity * DeltaTime;
	if (Location.Z <= 50.0)
	{
		Location.Z = 50.0;
		Velocity.Z = 0.0;
		bGrounded = true;
	}
	Location.Y = FMath::Clamp(Location.Y, (double)-LaneHalfWidth, (double)LaneHalfWidth);
	SetActorLocation(Location);
	ComboTimer = FMath::Max(0.0f, ComboTimer - DeltaTime);
	if (ComboTimer <= 0.0f)
	{
		Combo = 0;
	}
	CollectCoins();
}

void ARunnerPawn::CollectCoins()
{
	const FVector Location = GetActorLocation();
	for (int32 i = 0; i < NumCoins; ++i)
	{
		if (!CoinTaken[i] && FVector::Dist(Location, CoinLocations[i]) < 60.0)
		{
			CoinTaken[i] = true;
			Coins++;
			Combo++;
			Score += 100 * Combo;
			ComboTimer = 1.5f;
		}
	}
}

void ARunnerPawn::MoveRight(float Value)
{
	InputRight = FMath::Clamp(Value, -1.0f, 1.0f);
}

void ARunnerPawn::StartJump()
{
	if (bGrounded)
	{
		Velocity.Z = JumpVelocity;
		bGrounded = false;
		Jumps++;
	}
}

void ARunnerPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	PlayerInputComponent->BindAxis("MoveRight", this, &ARunnerPawn::MoveRight);
	PlayerInputComponent->BindAction("Jump", IE_Pressed, this, &ARunnerPawn::StartJump);
}
