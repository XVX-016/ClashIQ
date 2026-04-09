from __future__ import annotations

from pathlib import Path

import pandas as pd

from backend.app.models.attack_model import AttackOutcomeModel

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = PROJECT_ROOT / "data" / "attack_training.parquet"
MODEL_PATH = PROJECT_ROOT / "models" / "attack_model_v1.joblib"


def main() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Training parquet not found at {DATA_PATH}")

    df = pd.read_parquet(DATA_PATH)
    model = AttackOutcomeModel()
    metrics = model.train(df)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    model.save(str(MODEL_PATH))
    print(f"saved_model={MODEL_PATH}")
    for key, value in metrics.items():
        print(f"{key}={value:.6f}")


if __name__ == "__main__":
    main()
