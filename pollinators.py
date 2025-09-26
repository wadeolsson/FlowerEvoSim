"""Pollinator agents that mediate flower reproduction based on trait preferences."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


def _weighted_choice(items: Sequence, weights: Sequence[float]) -> Optional[int]:
    total = sum(weights)
    if total <= 0:
        return None
    r = random.random() * total
    cumulative = 0.0
    for idx, weight in enumerate(weights):
        cumulative += weight
        if r <= cumulative:
            return idx
    return len(items) - 1 if items else None


@dataclass
class PollinatorSpecies:
    name: str
    color_preferences: Dict[str, float]
    openness_bias: Dict[str, float]
    nectar_bias: Dict[str, float]
    base_success: float = 0.75
    cross_species_penalty: float = 0.25
    biome_affinity: Optional[Dict[str, float]] = None
    display_color: Tuple[int, int, int] = (255, 255, 255)

    def color_weight(self, color: Optional[str]) -> float:
        return self.color_preferences.get(color or "", self.color_preferences.get("*", 1.0))

    def openness_weight(self, openness: Optional[str]) -> float:
        return self.openness_bias.get(openness or "", self.openness_bias.get("*", 1.0))

    def nectar_weight(self, nectar: Optional[str]) -> float:
        return self.nectar_bias.get(nectar or "", self.nectar_bias.get("*", 1.0))

    def biome_weight(self, biome_name: Optional[str]) -> float:
        if not self.biome_affinity:
            return 1.0
        return self.biome_affinity.get(biome_name or "", self.biome_affinity.get("*", 1.0))


class Pollinator:
    def __init__(self, species: PollinatorSpecies, biome, position=None):
        self.id = "P" + uuid.uuid4().hex[:6]
        self.species = species
        self.biome = biome
        self.position = position if position is not None else biome.random_point()
        self.idle_ticks = 0

    def move(self):
        self.position = self.biome.jitter_point(self.position, spread=0.03)

    def _score_flower(self, flower) -> float:
        if not getattr(flower, "alive", False):
            return 0.0
        if flower.biome is not None and flower.biome is not self.biome:
            return 0.2 * self.species.biome_weight(getattr(flower.biome, "name", None))
        traits = getattr(flower, "traits", {})
        score = 1.0
        score *= self.species.color_weight(traits.get("color"))
        score *= self.species.openness_weight(traits.get("openness"))
        score *= self.species.nectar_weight(traits.get("nectar"))
        return max(0.0, score)

    def select_pair(self, flowers: Sequence) -> Optional[Tuple]:
        if not flowers:
            return None
        scores = [self._score_flower(f) for f in flowers]
        idx_a = _weighted_choice(flowers, scores)
        if idx_a is None:
            self.idle_ticks += 1
            return None
        flower_a = flowers[idx_a]

        # increase preference for same-species partners
        partner_scores = []
        for idx, flower in enumerate(flowers):
            if idx == idx_a:
                partner_scores.append(0.0)
                continue
            score = self._score_flower(flower)
            if flower_a.species_id and flower.species_id and flower.species_id != flower_a.species_id:
                score *= self.species.cross_species_penalty
            partner_scores.append(score)

        idx_b = _weighted_choice(flowers, partner_scores)
        if idx_b is None:
            self.idle_ticks += 1
            return None
        flower_b = flowers[idx_b]
        self.idle_ticks = 0
        return flower_a, flower_b

    def visit(self, flowers: Sequence) -> Optional[Dict[str, object]]:
        pair = self.select_pair(flowers)
        if pair is None:
            return None
        success_chance = max(0.0, min(1.0, self.species.base_success))
        return {
            "pollinator": self,
            "pair": pair,
            "success_chance": success_chance,
        }


def create_default_pollinator_species() -> List[PollinatorSpecies]:
    return [
        PollinatorSpecies(
            name="Blue Bee",
            color_preferences={"blue": 2.5, "white": 1.2, "*": 0.8},
            openness_bias={"open": 1.5, "tubular": 0.6, "*": 1.0},
            nectar_bias={"high": 1.4, "low": 0.5, "*": 1.0},
            biome_affinity={"Meadow": 1.3, "*": 1.0},
            display_color=(90, 140, 255),
        ),
        PollinatorSpecies(
            name="Sun Moth",
            color_preferences={"yellow": 2.0, "white": 1.0, "red/purple": 0.6, "*": 0.7},
            openness_bias={"open": 0.8, "tubular": 1.6, "*": 1.0},
            nectar_bias={"high": 1.8, "low": 0.4, "*": 1.0},
            biome_affinity={"Desert": 1.2, "*": 0.9},
            base_success=0.8,
            display_color=(240, 210, 90),
        ),
        PollinatorSpecies(
            name="Frost Fly",
            color_preferences={"white": 1.8, "blue": 1.4, "*": 0.9},
            openness_bias={"open": 1.1, "tubular": 1.2, "*": 1.0},
            nectar_bias={"high": 1.0, "low": 0.8, "*": 1.0},
            biome_affinity={"Tundra": 1.5, "*": 0.8},
            base_success=0.7,
            display_color=(180, 220, 255),
        ),
    ]

