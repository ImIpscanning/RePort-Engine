#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "RunnerPawn.generated.h"

// Runner pawn: runs forward along X, strafes on Y, jumps on Z and collects coins placed along the track.
UCLASS()
class RUNNERDEMO_API ARunnerPawn : public APawn
{
	GENERATED_BODY()

public:
	ARunnerPawn();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;

	// read-only views for presentation (HUD / Roblox host); they do not change state
	int32 GetNumCoins() const { return NumCoins; }
	FVector GetCoinLocation(int32 Index) const { return CoinLocations[Index]; }
	bool IsCoinTaken(int32 Index) const { return CoinTaken[Index]; }

	UFUNCTION(BlueprintCallable, Category = "Runner")
	void MoveRight(float Value);

	UFUNCTION(BlueprintCallable, Category = "Runner")
	void StartJump();

	UFUNCTION(BlueprintPure, Category = "Runner")
	int32 GetScore() const { return Score; }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Runner|Movement")
	float ForwardSpeed;

	UPROPERTY(EditAnywhere, Category = "Runner|Movement")
	float StrafeSpeed;

	UPROPERTY(EditAnywhere, Category = "Runner|Movement")
	float JumpVelocity;

	UPROPERTY(EditAnywhere, Category = "Runner|Movement")
	float Gravity;

	UPROPERTY(EditAnywhere, Category = "Runner|Track",
		meta = (ClampMin = "100.0"))
	float LaneHalfWidth;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Runner|Score")
	int32 Coins;

	UPROPERTY(VisibleAnywhere, Category = "Runner|Score")
	int32 Jumps;

	FVector Velocity;
	bool bGrounded;
	int32 Combo;

private:
	static constexpr int32 NumCoins = 6;
	FVector CoinLocations[NumCoins];
	bool CoinTaken[NumCoins];
	int32 Score;
	float InputRight;
	float ComboTimer;

	void CollectCoins();
};
