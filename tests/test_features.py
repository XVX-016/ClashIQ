from backend.app.features.clan_features import build_clan_features
from backend.app.features.matchup_features import build_matchup_features
from backend.app.features.player_features import build_player_features
from backend.app.features.war_state_features import build_war_state_features


def test_build_player_features_handles_missing_heroes() -> None:
    snapshot = {
        "player_tag": "#ABC",
        "town_hall_level": 14,
        "war_stars": 90,
        "attack_wins": 60,
        "heroes_json": [],
        "troops_json": [
            {"name": "Barbarian", "level": 11, "maxLevel": 12, "village": "home"},
            {"name": "Electro Dragon", "level": 6, "maxLevel": 8, "village": "home"},
        ],
        "spells_json": [
            {"name": "Lightning Spell", "level": 10, "maxLevel": 11, "village": "home"},
        ],
    }

    features = build_player_features(snapshot)

    assert features["town_hall_level"] == 14
    assert features["hero_score"] == 0.0
    assert 0.0 < features["troop_score"] <= 1.0
    assert 0.0 < features["spell_score"] <= 1.0
    assert features["war_stars_proxy"] == 1.5
    assert 0.0 <= features["attack_wins_proxy"] <= 1.0


def test_build_player_features_for_th1_player() -> None:
    snapshot = {
        "player_tag": "#TH1",
        "town_hall_level": 1,
        "war_stars": 0,
        "attack_wins": 0,
        "heroes_json": None,
        "troops_json": [],
        "spells_json": [],
    }

    features = build_player_features(snapshot)

    assert features["town_hall_level"] == 1
    assert features["hero_score"] == 0.0
    assert features["troop_score"] == 0.0
    assert features["spell_score"] == 0.0
    assert features["war_stars_proxy"] == 0.0
    assert features["attack_wins_proxy"] == 0.0
    assert features["composite_offense"] == 0.0
    assert features["composite_defense"] == 0.0


def test_build_clan_and_matchup_features() -> None:
    players = [
        {
            "town_hall_level": 16,
            "hero_score": 0.95,
            "troop_score": 0.92,
            "spell_score": 0.88,
            "war_stars_proxy": 2.6,
            "composite_offense": 0.94,
            "composite_defense": 0.93,
        },
        {
            "town_hall_level": 15,
            "hero_score": 0.82,
            "troop_score": 0.80,
            "spell_score": 0.74,
            "war_stars_proxy": 2.2,
            "composite_offense": 0.84,
            "composite_defense": 0.83,
        },
        {
            "town_hall_level": 14,
            "hero_score": 0.70,
            "troop_score": 0.66,
            "spell_score": 0.61,
            "war_stars_proxy": 1.8,
            "composite_offense": 0.71,
            "composite_defense": 0.69,
        },
        {
            "town_hall_level": 13,
            "hero_score": 0.64,
            "troop_score": 0.58,
            "spell_score": 0.55,
            "war_stars_proxy": 1.5,
            "composite_offense": 0.62,
            "composite_defense": 0.60,
        },
        {
            "town_hall_level": 12,
            "hero_score": 0.51,
            "troop_score": 0.49,
            "spell_score": 0.44,
            "war_stars_proxy": 1.1,
            "composite_offense": 0.49,
            "composite_defense": 0.48,
        },
        {
            "town_hall_level": 11,
            "hero_score": 0.44,
            "troop_score": 0.41,
            "spell_score": 0.38,
            "war_stars_proxy": 0.9,
            "composite_offense": 0.39,
            "composite_defense": 0.40,
        },
    ]

    clan = build_clan_features(players)
    matchup = build_matchup_features(
        {**players[0], "map_position": 1},
        {**players[2], "map_position": 3},
    )

    assert clan["avg_th"] == 13.5
    assert clan["top5_offense_mean"] > clan["bottom5_liability"]
    assert clan["clan_strength"] > 0.0
    assert matchup["th_delta"] == 2.0
    assert matchup["matchup_type"] == "uphit"
    assert matchup["position_delta"] == -2.0


def test_build_war_state_features_all_attacks_used() -> None:
    current_war = {
        "teamSize": 2,
        "attacksPerMember": 2,
        "clan": {
            "tag": "#HOME",
            "stars": 8,
            "destructionPercentage": 95.0,
            "members": [
                {"tag": "#H1", "offense_rating": 1700},
                {"tag": "#H2", "offense_rating": 1600},
            ],
        },
        "opponent": {
            "tag": "#OPP",
            "stars": 7,
            "destructionPercentage": 88.5,
            "members": [
                {"tag": "#O1", "offense_rating": 1680},
                {"tag": "#O2", "offense_rating": 1550},
            ],
        },
    }
    attacks_so_far = [
        {"attacker_tag": "#H1", "defender_tag": "#O1", "stars": 2, "destruction": 82.0},
        {"attacker_tag": "#H1", "defender_tag": "#O2", "stars": 1, "destruction": 61.0},
        {"attacker_tag": "#H2", "defender_tag": "#O1", "stars": 3, "destruction": 100.0},
        {"attacker_tag": "#H2", "defender_tag": "#O2", "stars": 2, "destruction": 89.0},
        {"attacker_tag": "#O1", "defender_tag": "#H1", "stars": 3, "destruction": 100.0},
        {"attacker_tag": "#O1", "defender_tag": "#H2", "stars": 1, "destruction": 58.0},
        {"attacker_tag": "#O2", "defender_tag": "#H1", "stars": 2, "destruction": 87.0},
        {"attacker_tag": "#O2", "defender_tag": "#H2", "stars": 1, "destruction": 55.0},
    ]

    features = build_war_state_features(current_war, attacks_so_far)

    assert features["attacks_remaining_home"] == 0
    assert features["attacks_remaining_opp"] == 0
    assert features["current_star_gap"] == 1.0
    assert features["destruction_gap"] == 6.5
    assert features["bases_tripled_home"] == 1
    assert features["top3_hitters_unused_home"] == 0
    assert features["expected_cleanup_value"] == 0

def test_build_war_state_features_prefers_nested_player_rating() -> None:
    current_war = {
        "attacksPerMember": 1,
        "clan": {
            "tag": "#HOME",
            "stars": 1,
            "destructionPercentage": 50.0,
            "members": [
                {"tag": "#H1", "composite_offense": 0.95, "player_war_rating": {"offense_rating": 1100}},
                {"tag": "#H2", "composite_offense": 0.10, "player_war_rating": {"offense_rating": 1900}},
                {"tag": "#H3", "composite_offense": 0.80, "player_war_rating": {"offense_rating": 1800}},
                {"tag": "#H4", "composite_offense": 0.70, "player_war_rating": {"offense_rating": 1700}},
            ],
        },
        "opponent": {
            "tag": "#OPP",
            "stars": 0,
            "destructionPercentage": 0.0,
            "members": [
                {"tag": "#O1"},
                {"tag": "#O2"},
                {"tag": "#O3"},
                {"tag": "#O4"},
            ],
        },
    }
    attacks_so_far = [
        {"attacker_tag": "#H1", "defender_tag": "#O1", "stars": 1, "destruction": 50.0},
    ]

    features = build_war_state_features(current_war, attacks_so_far)

    assert features["top3_hitters_unused_home"] == 3
