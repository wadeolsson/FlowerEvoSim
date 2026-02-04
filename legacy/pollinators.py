"""Pollinator agent models supporting the Flower evolution simulator.

Pollinators are individualistic insects that forage for nectar, reproduce independently,
and coevolve with flowers through preference-driven selection.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

Color = Tuple[int, int, int]
Point = Tuple[float, float]
Genome = Dict[str, object]

COLOR_OPTIONS: Sequence[str] = ("blue", "violet", "red/purple", "orange", "yellow", "white")
NECTAR_LEVELS: Sequence[str] = ("low", "medium", "high")
OPENNESS_LEVELS: Sequence[str] = ("open", "semi-open", "tubular")

# Pollinator constants
POLLINATOR_MAX_AGE = 800  # Ticks before natural death
POLLINATOR_STARVATION_THRESHOLD = 0.5  # Die if nectar drops below this


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass
class PollinatorSpecies:
    """Species template for pollinators - defines base traits and preferences."""
    name: str
    display_color: Color
    preferred_colors: Sequence[str]
    preferred_openness: Sequence[str]
    preferred_nectar: Sequence[str]
    base_reproduction_threshold: float = 80.0
    base_speed: float = 0.022
    base_body_mass: float = 1.0
    base_metabolic_rate: float = 2.0
    base_foraging_efficiency: float = 8.0

    def make_genome(self) -> Genome:
        return make_random_pollinator_genome(self)


def create_default_pollinator_species() -> List[PollinatorSpecies]:
    return [
        PollinatorSpecies(
            name="Sun Darter",
            display_color=(252, 196, 62),
            preferred_colors=("yellow", "orange"),
            preferred_openness=("open", "semi-open"),
            preferred_nectar=("high", "medium"),
            base_reproduction_threshold=75.0,
            base_speed=0.024,
            base_body_mass=1.05,
            base_metabolic_rate=2.2,
            base_foraging_efficiency=9.0,
        ),
        PollinatorSpecies(
            name="Twilight Hover",
            display_color=(140, 110, 240),
            preferred_colors=("violet", "blue"),
            preferred_openness=("semi-open", "tubular"),
            preferred_nectar=("medium", "high"),
            base_reproduction_threshold=70.0,
            base_speed=0.02,
            base_body_mass=0.9,
            base_metabolic_rate=1.8,
            base_foraging_efficiency=7.5,
        ),
        PollinatorSpecies(
            name="Marsh Skipper",
            display_color=(200, 220, 210),
            preferred_colors=("white", "yellow"),
            preferred_openness=("open", "semi-open"),
            preferred_nectar=("medium", "low"),
            base_reproduction_threshold=85.0,
            base_speed=0.021,
            base_body_mass=1.1,
            base_metabolic_rate=2.4,
            base_foraging_efficiency=10.0,
        ),
    ]


def make_random_pollinator_genome(species: Optional[PollinatorSpecies] = None) -> Genome:
    """Create a random genome for a pollinator, optionally based on species template."""
    if species is None:
        species = random.choice(create_default_pollinator_species())

    reproduction_threshold = random.uniform(
        species.base_reproduction_threshold * 0.85,
        species.base_reproduction_threshold * 1.2
    )
    max_store = reproduction_threshold * random.uniform(1.6, 2.2)

    genome: Genome = {
        # Preference genes - what flowers this pollinator likes
        "color_focus": random.choice(species.preferred_colors or COLOR_OPTIONS),
        "openness_focus": random.choice(species.preferred_openness or OPENNESS_LEVELS),
        "nectar_focus": random.choice(species.preferred_nectar or NECTAR_LEVELS),
        "color_bonus": random.uniform(1.1, 1.85),
        "nectar_bonus": random.uniform(1.05, 1.35),

        # Life history genes
        "reproduction_threshold": reproduction_threshold,
        "max_store": max_store,
        "offspring_investment": random.uniform(0.5, 0.7),  # Fraction of energy given to offspring

        # Foraging genes
        "move_speed": random.uniform(species.base_speed * 0.75, species.base_speed * 1.35),
        "forage_efficiency": random.uniform(
            species.base_foraging_efficiency * 0.8,
            species.base_foraging_efficiency * 1.3
        ),
        "search_radius": random.uniform(0.08, 0.15),  # How far to look for flowers

        # Metabolism genes
        "body_mass": random.uniform(species.base_body_mass * 0.85, species.base_body_mass * 1.25),
        "metabolic_rate": random.uniform(
            species.base_metabolic_rate * 0.8,
            species.base_metabolic_rate * 1.2
        ),

        # Longevity genes
        "lifespan_factor": random.uniform(0.8, 1.2),  # Multiplier on max age
    }
    return genome


def pollinator_validate_genome(genome: Genome) -> bool:
    """Validate that a pollinator genome has all required fields."""
    required = [
        "color_focus",
        "openness_focus",
        "nectar_focus",
        "color_bonus",
        "nectar_bonus",
        "reproduction_threshold",
        "move_speed",
        "forage_efficiency",
        "body_mass",
        "metabolic_rate",
    ]
    for key in required:
        if key not in genome:
            return False
    if genome["color_focus"] not in COLOR_OPTIONS:
        return False
    if genome["openness_focus"] not in OPENNESS_LEVELS:
        return False
    if genome["nectar_focus"] not in NECTAR_LEVELS:
        return False
    try:
        threshold = float(genome["reproduction_threshold"])
        speed = float(genome["move_speed"])
        if threshold <= 0 or speed <= 0:
            return False
    except (TypeError, ValueError):
        return False
    return True


def decode_pollinator_genome(genome: Genome) -> Dict[str, float | str]:
    """Convert genome to phenotypic traits."""
    reproduction_threshold = float(genome["reproduction_threshold"])
    max_store = float(genome.get("max_store", reproduction_threshold * 1.8))
    metabolic_rate = max(0.1, float(genome.get("metabolic_rate", 2.0)))
    body_mass = max(0.3, float(genome.get("body_mass", 1.0)))

    # Metabolic cost scales with body mass
    metabolic_cost = metabolic_rate * (0.7 + 0.3 * body_mass)

    traits = {
        "color_focus": str(genome["color_focus"]),
        "openness_focus": str(genome["openness_focus"]),
        "nectar_focus": str(genome["nectar_focus"]),
        "color_bonus": float(genome.get("color_bonus", 1.0)),
        "nectar_bonus": float(genome.get("nectar_bonus", 1.0)),
        "reproduction_threshold": reproduction_threshold,
        "max_store": max_store,
        "offspring_investment": clamp(float(genome.get("offspring_investment", 0.6)), 0.3, 0.8),
        "move_speed": max(0.003, float(genome.get("move_speed", 0.02))),
        "forage_efficiency": max(0.5, float(genome.get("forage_efficiency", 8.0))),
        "search_radius": clamp(float(genome.get("search_radius", 0.1)), 0.05, 0.25),
        "body_mass": body_mass,
        "metabolic_cost": metabolic_cost,
        "max_age": int(POLLINATOR_MAX_AGE * float(genome.get("lifespan_factor", 1.0))),
    }
    return traits


def mutate_pollinator_genome(genome: Genome, rate: float = 0.12) -> Genome:
    """Mutate a pollinator genome with given rate."""
    mutated = dict(genome)

    # Numeric traits - Gaussian jitter
    numeric_keys = [
        "color_bonus",
        "nectar_bonus",
        "reproduction_threshold",
        "max_store",
        "offspring_investment",
        "move_speed",
        "forage_efficiency",
        "search_radius",
        "body_mass",
        "metabolic_rate",
        "lifespan_factor",
    ]
    for key in numeric_keys:
        if key in mutated:
            value = float(mutated[key])
            scale = abs(value) if value else 1.0
            jitter = random.gauss(0.0, scale * rate * 0.25)
            mutated[key] = max(0.01, value + jitter)

    # Categorical traits - random switch
    if random.random() < rate:
        mutated["color_focus"] = random.choice(COLOR_OPTIONS)
    if random.random() < rate * 0.8:
        mutated["nectar_focus"] = random.choice(NECTAR_LEVELS)
    if random.random() < rate * 0.6:
        mutated["openness_focus"] = random.choice(OPENNESS_LEVELS)

    return mutated


def crossover_pollinator_genomes(parent_a: Genome, parent_b: Genome) -> Genome:
    """Create offspring genome by crossing two parent genomes."""
    child = {}
    all_keys = set(parent_a.keys()) | set(parent_b.keys())

    for key in all_keys:
        val_a = parent_a.get(key)
        val_b = parent_b.get(key)

        if val_a is None:
            child[key] = val_b
        elif val_b is None:
            child[key] = val_a
        elif isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)):
            # Blend numeric values
            blend = random.random()
            child[key] = val_a * blend + val_b * (1 - blend)
        else:
            # Pick one for non-numeric
            child[key] = random.choice([val_a, val_b])

    return child


class Pollinator:
    """An individual pollinator insect that forages, reproduces, and evolves."""

    def __init__(
        self,
        species: PollinatorSpecies,
        biome,
        position: Optional[Point] = None,
        genome: Optional[Genome] = None,
        parent: Optional["Pollinator"] = None,
    ):
        self.species = species
        self.biome = biome
        self.position: Point = position if position is not None else biome.random_point()
        self.genome: Genome = dict(genome) if genome is not None else species.make_genome()
        self.traits = decode_pollinator_genome(self.genome)
        self.parent_id = parent.uid if parent else None

        # Energy - start with enough to survive and forage
        initial_energy = self.traits["reproduction_threshold"] * random.uniform(0.6, 0.8)
        self.nectar_store = clamp(initial_energy, 10.0, self.traits["max_store"])

        self.alive = True
        self.age = 0
        self.last_visit_success = 0.0
        self.lifetime_offspring = 0
        self.uid = f"P{random.randint(10000, 99999)}"

    @property
    def body_mass(self) -> float:
        return float(self.traits.get("body_mass", 1.0))

    def ready_to_reproduce(self) -> bool:
        """Can this pollinator reproduce?"""
        return (
            self.alive
            and self.nectar_store >= self.traits["reproduction_threshold"]
            and self.age > 50  # Maturity requirement
        )

    def metabolize(self):
        """Burn energy each tick. Die if depleted or too old."""
        if not self.alive:
            return

        self.age += 1

        # Age-based mortality
        if self.age >= self.traits["max_age"]:
            self.alive = False
            return

        # Metabolic burn - increases slightly with age
        age_factor = 1.0 + 0.1 * max(0, self.age - 400) / 400
        burn = self.traits["metabolic_cost"] * age_factor
        self.nectar_store = max(0.0, self.nectar_store - burn)

        # Starvation
        if self.nectar_store <= POLLINATOR_STARVATION_THRESHOLD:
            self.alive = False

    def move(self):
        """Move randomly within biome, searching for flowers."""
        if not self.alive:
            return
        spread = self.traits["move_speed"]
        self.position = self.biome.jitter_point(self.position, spread=spread)

    def visit(self, flowers: Sequence[object]) -> Optional[Dict[str, object]]:
        """Visit flowers, collect nectar, and potentially facilitate pollination."""
        if not self.alive or not flowers:
            return None

        # Filter to living adult flowers within search radius
        candidates = []
        search_dist = self.traits["search_radius"] * 2400  # World width
        for flower in flowers:
            if not getattr(flower, "alive", True):
                continue
            if getattr(flower, "life_stage", "adult") == "seed":
                continue
            # Check distance
            fx, fy = getattr(flower, "position", (0, 0))
            px, py = self.position
            dist = math.hypot(fx - px, fy - py)
            if dist <= search_dist:
                candidates.append(flower)

        if not candidates:
            return None

        # Weight candidates by preference match
        weights: List[float] = []
        for flower in candidates:
            traits = getattr(flower, "traits", {})
            weight = 1.0

            # Color preference
            if traits.get("color") == self.traits["color_focus"]:
                weight *= self.traits["color_bonus"]

            # Nectar level preference
            if traits.get("nectar") == self.traits["nectar_focus"]:
                weight *= self.traits["nectar_bonus"]

            # Openness preference
            if traits.get("openness") == self.traits["openness_focus"]:
                weight *= 1.2

            # Prefer flowers in same biome
            if getattr(flower, "biome", None) is self.biome:
                weight *= 1.1

            weights.append(max(weight, 0.05))

        # Select mother flower
        mom = random.choices(candidates, weights=weights, k=1)[0]

        # Select father flower (different from mother if possible)
        dad_choices = [f for f in candidates if f is not mom]
        if dad_choices:
            dad_weights = [weights[candidates.index(f)] for f in dad_choices]
            dad = random.choices(dad_choices, weights=dad_weights, k=1)[0]
        else:
            dad = mom  # Self-pollination as fallback

        # Collect nectar from visited flower
        nectar_level = getattr(mom, "traits", {}).get("nectar", "medium")
        nectar_multiplier = {"low": 0.7, "medium": 1.0, "high": 1.35}.get(nectar_level, 1.0)
        nectar_gain = self.traits["forage_efficiency"] * nectar_multiplier * random.uniform(0.6, 1.4)
        self.nectar_store = clamp(self.nectar_store + nectar_gain, 0.0, self.traits["max_store"])

        # Calculate pollination success chance
        success = 0.35
        if mom.species_id == getattr(dad, "species_id", None):
            success += 0.25
        if getattr(mom, "traits", {}).get("color") == self.traits["color_focus"]:
            success += 0.1 * (self.traits["color_bonus"] - 1.0)
        if getattr(mom, "traits", {}).get("nectar") == self.traits["nectar_focus"]:
            success += 0.08 * (self.traits["nectar_bonus"] - 1.0)
        success = clamp(success, 0.05, 0.95)
        self.last_visit_success = success

        return {"pair": (mom, dad), "success_chance": success}

    def reproduce(self, partner: Optional["Pollinator"] = None) -> List["Pollinator"]:
        """Produce offspring. Partner is optional - if provided, do sexual reproduction."""
        if not self.ready_to_reproduce():
            return []

        threshold = self.traits["reproduction_threshold"]
        investment = self.traits["offspring_investment"]

        # Energy expenditure for reproduction
        expenditure = threshold * random.uniform(0.9, 1.1)
        self.nectar_store = max(0.0, self.nectar_store - expenditure)

        # Create offspring genome
        if partner is not None and getattr(partner, "alive", False):
            # Sexual reproduction with crossover
            child_genome = crossover_pollinator_genomes(self.genome, partner.genome)
        else:
            # Asexual reproduction (clone with mutation)
            child_genome = dict(self.genome)

        # Mutate offspring
        child_genome = mutate_pollinator_genome(child_genome, rate=0.15)

        # Spawn near parent
        child_position = self.biome.jitter_point(self.position, spread=0.02)
        child = Pollinator(
            self.species,
            self.biome,
            position=child_position,
            genome=child_genome,
            parent=self,
        )

        # Give offspring starting energy
        child_energy = expenditure * investment
        child.nectar_store = clamp(child_energy, 10.0, child.traits["max_store"] * 0.7)

        self.lifetime_offspring += 1

        return [child]

    @staticmethod
    def _distance(a: Point, b: Point) -> float:
        return math.hypot(a[0] - b[0], a[1] - b[1])


__all__ = [
    "Pollinator",
    "PollinatorSpecies",
    "create_default_pollinator_species",
    "decode_pollinator_genome",
    "make_random_pollinator_genome",
    "mutate_pollinator_genome",
    "crossover_pollinator_genomes",
    "pollinator_validate_genome",
]
