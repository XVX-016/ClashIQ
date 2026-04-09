from backend.app.models.heuristic_predictor import HeuristicPredictor
from backend.app.simulation.simulator import WarSimulator


def deterministic_attack_model(attacker, defender):
    if float(attacker.get("offense_rating", 0.0)) > float(defender.get("defense_rating", 0.0)):
        return {"p0": 0.0, "p1": 0.0, "p2": 0.0, "p3": 1.0, "exp_destruction": 100.0}
    return {"p0": 1.0, "p1": 0.0, "p2": 0.0, "p3": 0.0, "exp_destruction": 20.0}



def test_war_simulator_deterministic_outcome() -> None:
    simulator = WarSimulator(n_simulations=100, random_seed=7)
    war_state = {
        "team_size": 1,
        "home_members": [
            {
                "player_tag": "#HOME1",
                "map_position": 1,
                "town_hall_level": 16,
                "offense_score": 1800.0,
                "defense_score": 1900.0,
                "offense_rating": 1800.0,
                "defense_rating": 1900.0,
                "attacks_remaining": 2,
                "attacks_used": 0,
            }
        ],
        "opp_members": [
            {
                "player_tag": "#OPP1",
                "map_position": 1,
                "town_hall_level": 16,
                "offense_score": 1200.0,
                "defense_score": 1000.0,
                "offense_rating": 1200.0,
                "defense_rating": 1000.0,
                "attacks_remaining": 2,
                "attacks_used": 0,
            }
        ],
        "completed_attacks": [],
    }

    result = simulator.simulate(war_state, deterministic_attack_model)

    assert result["win_prob_home"] == 1.0
    assert result["exp_home_stars"] == 3.0
    assert result["exp_opp_stars"] == 0.0
    assert result["star_distribution_home"] == [0, 0, 0, 100]



def test_predict_live_uses_montecarlo_branch() -> None:
    predictor = HeuristicPredictor()
    simulator = WarSimulator(n_simulations=50, random_seed=11)
    war_state = {
        "team_size": 1,
        "home_members": [
            {
                "player_tag": "#HOME1",
                "map_position": 1,
                "town_hall_level": 16,
                "offense_score": 1800.0,
                "defense_score": 1900.0,
                "offense_rating": 1800.0,
                "defense_rating": 1900.0,
                "attacks_remaining": 2,
                "attacks_used": 0,
            }
        ],
        "opp_members": [
            {
                "player_tag": "#OPP1",
                "map_position": 1,
                "town_hall_level": 16,
                "offense_score": 1200.0,
                "defense_score": 1000.0,
                "offense_rating": 1200.0,
                "defense_rating": 1000.0,
                "attacks_remaining": 2,
                "attacks_used": 0,
            }
        ],
        "completed_attacks": [],
    }

    prediction = predictor.predict_live(
        war_state,
        {"avg_offense_score": 0.9, "team_size": 1},
        {"avg_offense_score": 0.4, "team_size": 1},
        model_version="montecarlo-v1",
        attack_model=deterministic_attack_model,
        simulator=simulator,
    )

    assert prediction["confidence"] == "montecarlo"
    assert prediction["win_prob"] == 1.0
    assert prediction["exp_home_stars"] == 3.0
    assert "swing_attacks" in prediction
    assert "star_distribution_home" in prediction
