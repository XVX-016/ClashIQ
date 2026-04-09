from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

lightgbm = pytest.importorskip("lightgbm")

from backend.app.models.attack_model import AttackOutcomeModel



def test_attack_outcome_model_train_predict_and_save_load(tmp_path) -> None:
    rng = np.random.default_rng(42)
    rows = []
    for index in range(48):
        matchup_type = index % 3
        stars = index % 4
        rows.append(
            {
                "war_start_time": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(days=index),
                "th_delta_from_avg": float((index % 5) - 2),
                "hero_score": float(0.35 + ((index % 10) * 0.05)),
                "troop_score": float(0.30 + ((index % 7) * 0.07)),
                "spell_score": float(0.25 + ((index % 6) * 0.08)),
                "composite_offense": float(0.40 + ((index % 8) * 0.06)),
                "offense_rating": float(1250 + (index * 18)),
                "composite_defense": float(0.38 + ((index % 9) * 0.05)),
                "defense_rating": float(1200 + (index * 14)),
                "town_hall_level": int(11 + (index % 6)),
                "matchup_type": matchup_type,
                "position_delta": int((index % 7) - 3),
                "attack_order": int(index + 1),
                "is_cleanup": int(index % 4 == 0),
                "base_already_damaged_pct": float((index % 5) * 12.5),
                "stars": stars,
                "destruction": float(min(100.0, 20.0 + (stars * 22.0) + rng.normal(0.0, 4.0))),
            }
        )

    df = pd.DataFrame(rows)
    model = AttackOutcomeModel()
    metrics = model.train(df)

    assert set(metrics) == {"logloss", "macro_f1", "destruction_mae", "calibration_error"}

    prediction = model.predict(
        {
            "town_hall_level": 15,
            "clan_avg_th": 14.2,
            "hero_score": 0.82,
            "troop_score": 0.77,
            "spell_score": 0.71,
            "composite_offense": 0.79,
            "offense_rating": 1675.0,
            "map_position": 2,
            "attack_order": 12,
            "is_cleanup": True,
            "base_already_damaged_pct": 53.0,
        },
        {
            "town_hall_level": 14,
            "composite_defense": 0.73,
            "defense_rating": 1540.0,
            "map_position": 3,
        },
    )

    assert 0.0 <= prediction["p0"] <= 1.0
    assert 0.0 <= prediction["p1"] <= 1.0
    assert 0.0 <= prediction["p2"] <= 1.0
    assert 0.0 <= prediction["p3"] <= 1.0
    assert pytest.approx(prediction["p0"] + prediction["p1"] + prediction["p2"] + prediction["p3"], rel=1e-5) == 1.0
    assert 0.0 <= prediction["exp_destruction"] <= 100.0
    assert 0.0 <= prediction["expected_stars"] <= 3.0

    model_path = tmp_path / "attack_model.joblib"
    model.save(str(model_path))
    loaded = AttackOutcomeModel.load(str(model_path))
    reloaded_prediction = loaded.predict(
        {
            "town_hall_level": 15,
            "clan_avg_th": 14.2,
            "hero_score": 0.82,
            "troop_score": 0.77,
            "spell_score": 0.71,
            "composite_offense": 0.79,
            "offense_rating": 1675.0,
            "map_position": 2,
            "attack_order": 12,
            "is_cleanup": True,
            "base_already_damaged_pct": 53.0,
        },
        {
            "town_hall_level": 14,
            "composite_defense": 0.73,
            "defense_rating": 1540.0,
            "map_position": 3,
        },
    )
    assert reloaded_prediction == prediction
