from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np


class WarSimulator:
    def __init__(self, n_simulations: int = 10000, random_seed: int | None = None) -> None:
        self.n_simulations = int(max(n_simulations, 1))
        self._rng = np.random.default_rng(random_seed)

    @staticmethod
    def _normalize_tag(tag: str | None) -> str:
        return (tag or "").strip().upper()

    @staticmethod
    def _clamp(value: float, lower: float, upper: float) -> float:
        return max(lower, min(upper, value))

    def simulate(self, war_state: dict[str, Any], attack_model, policy: str = "heuristic") -> dict[str, Any]:
        return self._simulate_core(war_state, attack_model, policy=policy, include_swing=True)

    def _simulate_core(
        self,
        war_state: dict[str, Any],
        attack_model,
        *,
        policy: str = "heuristic",
        include_swing: bool = True,
    ) -> dict[str, Any]:
        team_size = int(war_state.get("team_size") or max(len(war_state.get("home_members", [])), len(war_state.get("opp_members", [])), 1))
        max_stars = team_size * 3
        total_runs = self.n_simulations
        batch_size = min(1000, total_runs)
        star_distribution_home = np.zeros(max_stars + 1, dtype=int)
        total_home_stars = 0.0
        total_opp_stars = 0.0
        total_home_destruction = 0.0
        total_opp_destruction = 0.0
        total_home_win_score = 0.0

        home_members = war_state.get("home_members", []) or []
        opp_members = war_state.get("opp_members", []) or []
        completed_attacks = war_state.get("completed_attacks", []) or []

        for start in range(0, total_runs, batch_size):
            current_batch = min(batch_size, total_runs - start)
            batch_results = np.zeros((current_batch, 4), dtype=float)
            for index in range(current_batch):
                batch_results[index] = self._run_single_simulation(
                    home_members,
                    opp_members,
                    completed_attacks,
                    attack_model,
                    policy,
                )

            home_stars = batch_results[:, 0].astype(int)
            opp_stars = batch_results[:, 1].astype(int)
            home_destruction = batch_results[:, 2]
            opp_destruction = batch_results[:, 3]

            star_distribution_home += np.bincount(home_stars, minlength=max_stars + 1)[: max_stars + 1]
            total_home_stars += float(home_stars.sum())
            total_opp_stars += float(opp_stars.sum())
            total_home_destruction += float(home_destruction.sum())
            total_opp_destruction += float(opp_destruction.sum())

            home_wins = home_stars > opp_stars
            ties = home_stars == opp_stars
            home_wins = home_wins | (ties & (home_destruction > opp_destruction))
            exact_ties = ties & (np.isclose(home_destruction, opp_destruction))
            total_home_win_score += float(home_wins.sum()) + (0.5 * float(exact_ties.sum()))

        base_win_prob = total_home_win_score / float(total_runs)
        result = {
            "win_prob_home": round(base_win_prob, 6),
            "exp_home_stars": round(total_home_stars / float(total_runs), 6),
            "exp_opp_stars": round(total_opp_stars / float(total_runs), 6),
            "exp_home_destruction": round(total_home_destruction / float(total_runs), 6),
            "exp_opp_destruction": round(total_opp_destruction / float(total_runs), 6),
            "star_distribution_home": star_distribution_home.astype(int).tolist(),
            "swing_attacks": [],
        }
        if include_swing:
            result["swing_attacks"] = self._compute_swing_attacks(base_win_prob, war_state, attack_model)
        return result

    def _run_single_simulation(
        self,
        home_members,
        opp_members,
        completed_attacks,
        attack_model,
        policy,
    ) -> tuple[int, int, float, float]:
        home_state = [dict(member) for member in home_members]
        opp_state = [dict(member) for member in opp_members]
        home_map = {self._normalize_tag(member.get("player_tag")): member for member in home_state}
        opp_map = {self._normalize_tag(member.get("player_tag")): member for member in opp_state}

        state = {
            "home_best": {},
            "opp_best": {},
            "home_stars": 0,
            "opp_stars": 0,
            "home_destruction": 0.0,
            "opp_destruction": 0.0,
            "home_attackers": home_map,
            "opp_attackers": opp_map,
        }

        for member in home_state:
            attacks_used = int(member.get("attacks_used", 0) or 0)
            attacks_remaining = member.get("attacks_remaining")
            if attacks_remaining is None:
                attacks_remaining = max(2 - attacks_used, 0)
            member["attacks_used"] = attacks_used
            member["attacks_remaining"] = int(max(attacks_remaining, 0))

        for member in opp_state:
            attacks_used = int(member.get("attacks_used", 0) or 0)
            attacks_remaining = member.get("attacks_remaining")
            if attacks_remaining is None:
                attacks_remaining = max(2 - attacks_used, 0)
            member["attacks_used"] = attacks_used
            member["attacks_remaining"] = int(max(attacks_remaining, 0))

        for attack in completed_attacks:
            attacker_tag = self._normalize_tag(attack.get("attacker_tag"))
            defender_tag = self._normalize_tag(attack.get("defender_tag"))
            stars = int(attack.get("stars", 0) or 0)
            destruction = float(attack.get("destruction", 0.0) or 0.0)
            if attacker_tag in home_map:
                self._apply_attack_result(state, "home", attacker_tag, defender_tag, stars, destruction)
            elif attacker_tag in opp_map:
                self._apply_attack_result(state, "opponent", attacker_tag, defender_tag, stars, destruction)

        turn_order = self._build_turn_order(home_state, opp_state)
        for side, attacker_tag in turn_order:
            attacker_map = home_map if side == "home" else opp_map
            defender_list = opp_state if side == "home" else home_state
            attacker = attacker_map.get(attacker_tag)
            if attacker is None or int(attacker.get("attacks_remaining", 0) or 0) <= 0:
                continue

            available_defenders = [
                defender
                for defender in defender_list
                if not self._is_base_tripled(state, side, self._normalize_tag(defender.get("player_tag")))
            ]
            if not available_defenders:
                continue

            state["acting_side"] = side
            if policy == "heuristic":
                defender = self._heuristic_policy(attacker, available_defenders, state)
            else:
                defender = self._heuristic_policy(attacker, available_defenders, state)
            if defender is None:
                continue

            outcome = attack_model(attacker, defender)
            stars, destruction = self._sample_attack_outcome(outcome)
            self._apply_attack_result(
                state,
                side,
                attacker_tag,
                self._normalize_tag(defender.get("player_tag")),
                stars,
                destruction,
            )
            attacker["attacks_used"] = int(attacker.get("attacks_used", 0) or 0) + 1
            attacker["attacks_remaining"] = max(int(attacker.get("attacks_remaining", 0) or 0) - 1, 0)

        return (
            int(state["home_stars"]),
            int(state["opp_stars"]),
            float(state["home_destruction"]),
            float(state["opp_destruction"]),
        )

    def _build_turn_order(self, home_members: list[dict[str, Any]], opp_members: list[dict[str, Any]]) -> list[tuple[str, str]]:
        def queue_for_side(side: str, members: list[dict[str, Any]]) -> list[tuple[str, str]]:
            queue: list[tuple[str, str]] = []
            sorted_members = sorted(
                members,
                key=lambda member: (
                    int(member.get("map_position", 999) or 999),
                    -float(member.get("offense_rating", member.get("offense_score", member.get("composite_offense", 0.0))) or 0.0),
                ),
            )
            for member in sorted_members:
                tag = self._normalize_tag(member.get("player_tag"))
                for _ in range(int(member.get("attacks_remaining", 0) or 0)):
                    queue.append((side, tag))
            return queue

        home_queue = queue_for_side("home", home_members)
        opp_queue = queue_for_side("opponent", opp_members)
        turn_order: list[tuple[str, str]] = []
        max_len = max(len(home_queue), len(opp_queue))
        for index in range(max_len):
            if index < len(home_queue):
                turn_order.append(home_queue[index])
            if index < len(opp_queue):
                turn_order.append(opp_queue[index])
        return turn_order

    def _is_base_tripled(self, state: dict[str, Any], attacking_side: str, defender_tag: str) -> bool:
        if attacking_side == "home":
            best_map = state["home_best"]
        else:
            best_map = state["opp_best"]
        defender_result = best_map.get(defender_tag)
        return defender_result is not None and int(defender_result["stars"]) >= 3

    def _is_better_result(self, new_stars: int, new_destruction: float, existing: dict[str, float] | None) -> bool:
        if existing is None:
            return True
        if new_stars > int(existing["stars"]):
            return True
        return new_stars == int(existing["stars"]) and new_destruction > float(existing["destruction"])

    def _refresh_totals(self, state: dict[str, Any]) -> None:
        state["home_stars"] = int(sum(result["stars"] for result in state["home_best"].values()))
        state["opp_stars"] = int(sum(result["stars"] for result in state["opp_best"].values()))
        state["home_destruction"] = float(sum(result["destruction"] for result in state["home_best"].values()))
        state["opp_destruction"] = float(sum(result["destruction"] for result in state["opp_best"].values()))

    def _apply_attack_result(
        self,
        state: dict[str, Any],
        side: str,
        attacker_tag: str,
        defender_tag: str,
        stars: int,
        destruction: float,
    ) -> None:
        if side == "home":
            best_map = state["home_best"]
        else:
            best_map = state["opp_best"]
        current = best_map.get(defender_tag)
        if self._is_better_result(stars, destruction, current):
            best_map[defender_tag] = {
                "attacker_tag": attacker_tag,
                "stars": int(stars),
                "destruction": float(destruction),
            }
            self._refresh_totals(state)

    def _expected_value(self, attacker: dict[str, Any], defender: dict[str, Any]) -> float:
        attacker_rating = float(attacker.get("offense_rating", attacker.get("offense_score", attacker.get("composite_offense", 0.0) * 1500.0)) or 0.0)
        defender_rating = float(defender.get("defense_rating", defender.get("defense_score", defender.get("composite_defense", 0.0) * 1500.0)) or 0.0)
        attacker_th = float(attacker.get("town_hall_level", 0.0) or 0.0)
        defender_th = float(defender.get("town_hall_level", 0.0) or 0.0)
        return (attacker_rating - defender_rating) + ((attacker_th - defender_th) * 40.0)

    def _heuristic_policy(self, attacker, available_defenders, current_state):
        acting_side = str(current_state.get("acting_side", "home"))
        if acting_side == "home":
            star_gap = int(current_state.get("home_stars", 0)) - int(current_state.get("opp_stars", 0))
        else:
            star_gap = int(current_state.get("opp_stars", 0)) - int(current_state.get("home_stars", 0))

        attacker_position = int(attacker.get("map_position", 0) or 0)
        mirror_candidates = [
            defender for defender in available_defenders if abs(int(defender.get("map_position", 0) or 0) - attacker_position) <= 2
        ]

        if star_gap < -3:
            return max(available_defenders, key=lambda defender: self._expected_value(attacker, defender))

        if mirror_candidates:
            return min(
                mirror_candidates,
                key=lambda defender: (
                    abs(int(defender.get("map_position", 0) or 0) - attacker_position),
                    -self._expected_value(attacker, defender),
                ),
            )

        return min(
            available_defenders,
            key=lambda defender: (
                abs(int(defender.get("map_position", 0) or 0) - attacker_position),
                -self._expected_value(attacker, defender),
            ),
        )

    def _sample_attack_outcome(self, outcome: dict[str, Any]) -> tuple[int, float]:
        probabilities = np.array(
            [
                float(outcome.get("p0", 0.0)),
                float(outcome.get("p1", 0.0)),
                float(outcome.get("p2", 0.0)),
                float(outcome.get("p3", 0.0)),
            ],
            dtype=float,
        )
        total_probability = float(probabilities.sum())
        if total_probability <= 0.0:
            probabilities = np.array([0.15, 0.25, 0.4, 0.2], dtype=float)
        else:
            probabilities = probabilities / total_probability

        stars = int(self._rng.choice(np.arange(4), p=probabilities))
        expected_destruction = float(outcome.get("exp_destruction", 0.0) or 0.0)
        if stars >= 3:
            return 3, 100.0

        noise = float(self._rng.normal(0.0, 8.0))
        destruction = expected_destruction + noise
        if stars == 2:
            destruction = self._clamp(destruction, 50.0, 99.0)
        elif stars == 1:
            destruction = self._clamp(destruction, 1.0, 74.0)
        else:
            destruction = self._clamp(destruction, 0.0, 49.0)
        return stars, float(round(destruction, 3))

    def _deterministic_forced_outcome(self, outcome: dict[str, Any]) -> tuple[int, float]:
        probabilities = np.array(
            [
                float(outcome.get("p0", 0.0)),
                float(outcome.get("p1", 0.0)),
                float(outcome.get("p2", 0.0)),
                float(outcome.get("p3", 0.0)),
            ],
            dtype=float,
        )
        if float(probabilities.sum()) <= 0.0:
            probabilities = np.array([0.15, 0.25, 0.4, 0.2], dtype=float)
        stars = int(np.argmax(probabilities))
        expected_destruction = float(outcome.get("exp_destruction", 0.0) or 0.0)
        if stars >= 3:
            return 3, 100.0
        if stars == 2:
            return 2, float(self._clamp(expected_destruction, 50.0, 99.0))
        if stars == 1:
            return 1, float(self._clamp(expected_destruction, 1.0, 74.0))
        return 0, float(self._clamp(expected_destruction, 0.0, 49.0))

    def _plausible_targets(self, attacker: dict[str, Any], defenders: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not defenders:
            return []
        attacker_position = int(attacker.get("map_position", 0) or 0)
        ranked = sorted(
            defenders,
            key=lambda defender: (
                abs(int(defender.get("map_position", 0) or 0) - attacker_position),
                -self._expected_value(attacker, defender),
            ),
        )
        if len(ranked) <= 3:
            return ranked
        return ranked[:3]

    def _compute_swing_attacks(self, base_win_prob, war_state, attack_model) -> list:
        records: list[dict[str, Any]] = []
        home_members = [dict(member) for member in war_state.get("home_members", []) or []]
        opp_members = [dict(member) for member in war_state.get("opp_members", []) or []]
        base_completed_attacks = list(war_state.get("completed_attacks", []) or [])

        for side, attackers, defenders in (
            ("home", home_members, opp_members),
            ("opponent", opp_members, home_members),
        ):
            for attacker in attackers:
                if int(attacker.get("attacks_remaining", 0) or 0) <= 0:
                    continue
                plausible_targets = self._plausible_targets(attacker, defenders)
                for defender in plausible_targets:
                    forced_state = deepcopy(war_state)
                    forced_home_members = forced_state.get("home_members", []) or []
                    forced_opp_members = forced_state.get("opp_members", []) or []
                    target_members = forced_home_members if side == "home" else forced_opp_members
                    forced_attacker = next(
                        (
                            member for member in target_members
                            if self._normalize_tag(member.get("player_tag")) == self._normalize_tag(attacker.get("player_tag"))
                        ),
                        None,
                    )
                    if forced_attacker is None or int(forced_attacker.get("attacks_remaining", 0) or 0) <= 0:
                        continue

                    outcome = attack_model(attacker, defender)
                    stars, destruction = self._deterministic_forced_outcome(outcome)
                    forced_state.setdefault("completed_attacks", []).append(
                        {
                            "attacker_tag": self._normalize_tag(attacker.get("player_tag")),
                            "defender_tag": self._normalize_tag(defender.get("player_tag")),
                            "stars": stars,
                            "destruction": destruction,
                        }
                    )
                    forced_attacker["attacks_used"] = int(forced_attacker.get("attacks_used", 0) or 0) + 1
                    forced_attacker["attacks_remaining"] = max(int(forced_attacker.get("attacks_remaining", 0) or 0) - 1, 0)

                    mini_sim = WarSimulator(n_simulations=min(1000, max(250, self.n_simulations // 10)))
                    forced_result = mini_sim._simulate_core(
                        forced_state,
                        attack_model,
                        policy="heuristic",
                        include_swing=False,
                    )
                    delta = float(forced_result["win_prob_home"]) - float(base_win_prob)
                    records.append(
                        {
                            "attacker_tag": self._normalize_tag(attacker.get("player_tag")),
                            "defender_tag": self._normalize_tag(defender.get("player_tag")),
                            "delta_win_prob": round(delta, 6),
                        }
                    )

        records.sort(key=lambda item: abs(float(item["delta_win_prob"])), reverse=True)
        return records[:5]
