from backend.app.models.heuristic_predictor import HeuristicPredictor


def test_predict_pre_war_prefers_stronger_clan() -> None:
    predictor = HeuristicPredictor()
    result = predictor.predict_pre_war(
        {"clan_strength": 0.72, "team_size": 15},
        {"clan_strength": 0.58, "team_size": 15},
    )

    assert result["win_prob"] > 0.5
    assert result["exp_home_stars"] > result["exp_opp_stars"]
    assert result["confidence"] == "heuristic"



def test_predict_live_uses_remaining_attacks_and_locked_score() -> None:
    predictor = HeuristicPredictor()
    result = predictor.predict_live(
        {
            "current_home_stars": 12.0,
            "current_opp_stars": 10.0,
            "current_home_destruction": 88.0,
            "current_opp_destruction": 81.0,
            "attacks_remaining_home": 6,
            "attacks_remaining_opp": 4,
        },
        {"avg_offense_score": 0.82, "team_size": 15},
        {"avg_offense_score": 0.61, "team_size": 15},
    )

    assert result["exp_home_stars"] > 12.0
    assert result["exp_opp_stars"] > 10.0
    assert result["win_prob"] > 0.5
    assert result["exp_home_destruction"] >= 88.0
    assert result["exp_opp_destruction"] >= 81.0
