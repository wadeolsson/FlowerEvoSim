"""Core simulation models for the flower evolution world."""

from __future__ import annotations

import colorsys
import json
import math
import random
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from pollinators import Pollinator, PollinatorSpecies, create_default_pollinator_species, mutate_pollinator_genome

# ---------------------------
# GLOBAL CONFIGURATION
# ---------------------------
HARD_SPECIES_BARRIER = False  # Use soft barrier for realistic gene flow
FERTILITY_PENALTY_PER_DIST = 1.2  # Gradual fertility reduction with genetic distance

INITIAL_POP_SIZE = 100
TARGET_POP_SIZE = 160
GENERATIONS = 20

MIN_LIFESPAN = 5
MAX_LIFESPAN = 15

WORLD_WIDTH = 2400
WORLD_HEIGHT = 1200

SPECIES_BASE_RADIUS = 48
SPECIES_RADIUS_STEP = 54
SPECIES_MEMBER_SPREAD = 42

POLLINATORS_PER_BIOME = 3
POLLINATOR_VISITS_PER_STEP = 3

ENVIRONMENTAL_BASE_SURVIVAL = 0.97

DEFAULT_MUTATION_RATE = 0.03  # ~2 mutations per offspring for visible evolution
DEFAULT_SPECIATION_THRESHOLD = 0.6

NEAR_ZERO = 1e-6

BASE_PHOTOSYNTHESIS_RATE = 6.5
ENERGY_RESERVE_BUFFER = 5.0
SEED_INITIAL_RESERVE_FRACTION = 0.4
SEED_RESPIRATION_LOSS = 0.15
GERMINATION_ENERGY_THRESHOLD = 12.0
SEED_CREATION_COST = 14.0
ENERGY_STARVATION_TOLERANCE = 2.5

DEFAULT_YEAR_LENGTH = 720
SEASON_PHASES = [
    (0.0, 0.25, "Winter"),
    (0.25, 0.5, "Spring"),
    (0.5, 0.75, "Summer"),
    (0.75, 1.0, "Fall"),
]

TEMP_OPTIMA = {
    "hardy": 35.0,
    "moderate": 55.0,
    "sensitive": 75.0,
}
TEMP_TOLERANCE = 35.0

NECTAR_CAPACITY_MAP = {
    "low": 4.0,
    "medium": 8.0,
    "high": 12.0,
}

NECTAR_REFILL_COST_MAP = {
    "low": 1.1,
    "medium": 1.8,
    "high": 2.8,
}

WATER_NOISE_SCALE = 4.5
WATER_LEVEL = -0.1
WATER_EDGE_WIDTH = 0.22
WATER_SURVIVAL_BONUS = 0.22

CLIMATE_NOISE_SCALE = 7.0
CLIMATE_TEMP_NOISE = 14.0
CLIMATE_UV_NOISE = 18.0
CLIMATE_PRECIP_NOISE = 0.28

# Pollinator population settings
POLLINATOR_TARGET_PER_BIOME = 8  # Target pollinator count per biome
POLLINATOR_MIN_POPULATION = 5   # Minimum before emergency spawning

EXPORT_ROOT = Path("exports")
EXPORT_TREE_SUBDIR = EXPORT_ROOT / "trees"


# ---------------------------
# HELPER FUNCTIONS
# ---------------------------
def clamp(value, low, high):
    return max(low, min(high, value))


def hsv_tuple_to_rgb(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return (
        int(clamp(r * 255, 0, 255)),
        int(clamp(g * 255, 0, 255)),
        int(clamp(b * 255, 0, 255)),
    )


def lighten_color(rgb, amount=0.45):
    return tuple(int(clamp(c + (255 - c) * amount, 0, 255)) for c in rgb)


# ---------------------------
# GENOME SCHEMA
# ---------------------------
GENE_SCHEMAS = {
    "H": {
        "length": 6,
        "alphabet": ("H", "T", "M", "h", "t", "m"),
        "weights": {"H": 2.0, "T": 1.6, "M": 1.2, "h": 0.2, "t": -0.4, "m": -1.0},
    },
    "S": {
        "length": 5,
        "alphabet": ("S", "R", "B", "s", "r", "b"),
        "weights": {"S": 1.8, "R": 1.3, "B": 0.8, "s": 0.1, "r": -0.4, "b": -1.0},
    },
    "L": {
        "length": 4,
        "alphabet": ("L", "M", "S", "l", "s"),
        "weights": {"L": 1.6, "M": 1.0, "S": 0.7, "l": 0.3, "s": -0.6},
    },
    "T": {
        "length": 4,
        "alphabet": ("H", "G", "F", "h", "g", "f"),
        "weights": {"H": 1.4, "G": 1.0, "F": 0.6, "h": 0.2, "g": -0.2, "f": -0.6},
    },
    "C1": {
        "length": 4,
        "alphabet": ("C", "c", "N"),
        "weights": {"C": 1.6, "c": 0.6, "N": 0.2},
    },
    "C2": {
        "length": 4,
        "alphabet": ("Y", "y", "N"),
        "weights": {"Y": 1.5, "y": 0.6, "N": 0.2},
    },
    "C3": {
        "length": 4,
        "alphabet": ("B", "b", "N"),
        "weights": {"B": 1.5, "b": 0.6, "N": 0.2},
    },
    "F": {
        "length": 4,
        "alphabet": ("F", "f", "M"),
        "weights": {"F": 1.4, "f": 0.6, "M": 1.0},
    },
    "O": {
        "length": 4,
        "alphabet": ("O", "S", "T", "o"),
        "weights": {"O": 1.6, "S": 1.2, "T": 0.8, "o": 0.4},
    },
    "P": {
        "length": 4,
        "alphabet": ("P", "p", "M"),
        "weights": {"P": 1.5, "p": 0.8, "M": 1.0},
    },
    "N": {
        "length": 4,
        "alphabet": ("N", "n", "L"),
        "weights": {"N": 1.5, "n": 0.9, "L": 0.4},
    },
    "D": {
        "length": 4,
        "alphabet": ("D", "d", "M"),
        "weights": {"D": 1.4, "d": 0.8, "M": 1.0},
    },
    "C": {
        "length": 4,
        "alphabet": ("W", "M", "S", "w"),
        "weights": {"W": 1.5, "M": 1.0, "S": 0.6, "w": 0.2},
    },
    "R": {
        "length": 4,
        "alphabet": ("R", "r", "S"),
        "weights": {"R": 1.4, "r": 0.8, "S": 0.5},
    },
    "RT": {
        "length": 4,
        "alphabet": ("D", "M", "S", "d"),
        "weights": {"D": 1.4, "M": 1.1, "S": 0.6, "d": 0.2},
    },
    "PS": {
        "length": 4,
        "alphabet": ("H", "M", "L", "h", "l"),
        "weights": {"H": 1.6, "M": 1.1, "L": 0.7, "h": 0.4, "l": -0.2},
    },
    "DM": {
        "length": 4,
        "alphabet": ("L", "M", "S", "l"),
        "weights": {"L": 1.4, "M": 1.0, "S": 0.8, "l": 0.3},
    },
}

GENE_ORDER = list(GENE_SCHEMAS.keys())

LOCUS_LENGTHS = {name: schema["length"] for name, schema in GENE_SCHEMAS.items()}
LOCUS_OFFSETS = {}
offset = 0
for name in GENE_ORDER:
    LOCUS_OFFSETS[name] = offset
    offset += LOCUS_LENGTHS[name]
GENOME_LENGTH = offset

LOCUS_ALPHABETS = {name: tuple(schema["alphabet"]) for name, schema in GENE_SCHEMAS.items()}
LOCUS_WEIGHTS = {name: dict(schema["weights"]) for name, schema in GENE_SCHEMAS.items()}

LOCUS_RANDOM_WEIGHTS = {}
for locus, letters in LOCUS_ALPHABETS.items():
    weights = LOCUS_WEIGHTS[locus]
    min_w = min(weights.values())
    offset_weight = 0.25 - min_w if min_w < 0.0 else 0.25
    LOCUS_RANDOM_WEIGHTS[locus] = [max(0.01, weights.get(letter, 0.0) + offset_weight) for letter in letters]

LOCUS_WEIGHT_MIN = {locus: min(weights.values()) for locus, weights in LOCUS_WEIGHTS.items()}
LOCUS_WEIGHT_MAX = {locus: max(weights.values()) for locus, weights in LOCUS_WEIGHTS.items()}


def locus_slice(locus: str) -> slice:
    start = LOCUS_OFFSETS[locus]
    return slice(start, start + LOCUS_LENGTHS[locus])


def locus_string(genome: str, locus: str) -> str:
    return genome[locus_slice(locus)]


def locus_letters(genome: str, locus: str) -> List[str]:
    return list(locus_string(genome, locus))


def locus_weight_average(genome: str, locus: str) -> float:
    letters = locus_letters(genome, locus)
    if not letters:
        return 0.0
    weights = LOCUS_WEIGHTS[locus]
    total = sum(weights.get(ch, 0.0) for ch in letters)
    return total / len(letters)


def locus_normalized_score(genome: str, locus: str) -> float:
    avg = locus_weight_average(genome, locus)
    min_w = LOCUS_WEIGHT_MIN[locus]
    max_w = LOCUS_WEIGHT_MAX[locus]
    if math.isclose(max_w, min_w):
        return 0.5
    return clamp((avg - min_w) / (max_w - min_w), 0.0, 1.0)


def validate_genome(genome: str) -> bool:
    if len(genome) != GENOME_LENGTH:
        return False
    for locus in GENE_ORDER:
        letters = locus_string(genome, locus)
        if len(letters) != LOCUS_LENGTHS[locus]:
            return False
        if any(letter not in LOCUS_ALPHABETS[locus] for letter in letters):
            return False
    return True


def _random_letter(locus: str) -> str:
    letters = LOCUS_ALPHABETS[locus]
    weights = LOCUS_RANDOM_WEIGHTS[locus]
    return random.choices(letters, weights=weights, k=1)[0]


def make_random_genome() -> str:
    return "".join("".join(_random_letter(locus) for _ in range(LOCUS_LENGTHS[locus])) for locus in GENE_ORDER)


def mutate_allele(locus: str, allele: str) -> str:
    rate = DEFAULT_MUTATION_RATE
    if random.random() >= rate:
        return allele
    letters = list(LOCUS_ALPHABETS[locus])
    if allele in letters:
        letters.remove(allele)
    weights = [LOCUS_RANDOM_WEIGHTS[locus][LOCUS_ALPHABETS[locus].index(ch)] for ch in letters]
    return random.choices(letters, weights=weights, k=1)[0]


def mutate_genome(genome: str, rate: float = DEFAULT_MUTATION_RATE) -> str:
    if rate <= 0.0:
        return genome
    letters = list(genome)
    for locus in GENE_ORDER:
        sl = locus_slice(locus)
        for idx in range(sl.start, sl.stop):
            if random.random() < rate:
                current = letters[idx]
                locus_letters_list = list(LOCUS_ALPHABETS[locus])
                if current in locus_letters_list:
                    locus_letters_list.remove(current)
                weights = [LOCUS_RANDOM_WEIGHTS[locus][LOCUS_ALPHABETS[locus].index(letter)] for letter in locus_letters_list]
                letters[idx] = random.choices(locus_letters_list, weights=weights, k=1)[0]
    mutated = "".join(letters)
    return mutated if validate_genome(mutated) else genome


def crossover(mom_genome: str, dad_genome: str) -> str:
    if len(mom_genome) != len(dad_genome):
        raise ValueError("Parent genomes must be same length")
    child_letters = []
    for locus in GENE_ORDER:
        mom = locus_letters(mom_genome, locus)
        dad = locus_letters(dad_genome, locus)
        cut = random.randint(1, len(mom) - 1)
        child_letters.extend(mom[:cut] + dad[cut:])
    child = "".join(child_letters)
    return child if validate_genome(child) else mom_genome


# ---------------------------
# SPECIES & REGISTRY
# ---------------------------
def generate_species_palette(parent_species=None):
    if parent_species is None:
        hue = random.random()
        sat = 0.55 + random.random() * 0.35
        val = 0.7 + random.random() * 0.2
    else:
        ph, ps, pv = parent_species.hsv
        hue = (ph + random.uniform(-0.08, 0.08)) % 1.0
        sat = clamp(ps + random.uniform(-0.12, 0.12), 0.35, 0.95)
        val = clamp(pv + random.uniform(-0.1, 0.1), 0.55, 0.95)
    rgb = hsv_tuple_to_rgb(hue, sat, val)
    bg = lighten_color(rgb, amount=0.55)
    return rgb, bg, (hue, sat, val)


class Species:
    def __init__(
        self,
        rep_genome: str,
        parent_id: Optional[str] = None,
        color=None,
        background_color=None,
        hsv=None,
        created_tick=0,
    ):
        self.id = "S" + uuid.uuid4().hex[:6]
        self.parent_id = parent_id
        self.representative = rep_genome
        self.members: List[Flower] = []
        self.children: List[str] = []
        self.color = color if color is not None else (200, 200, 200)
        self.background_color = background_color if background_color is not None else lighten_color(self.color)
        self.hsv = hsv if hsv is not None else (0.0, 0.0, 0.8)
        self.created_tick = created_tick
        self.last_seen_tick = created_tick
        self.is_extinct = False
        self.ever_had_members = False
        self.display_center = None
        self.display_radius = None
        self.visible = True
        self.fade = 1.0
        self.name = None

    def add_member(self, flower: "Flower", current_tick: Optional[int] = None):
        self.members.append(flower)
        if current_tick is not None:
            self.ever_had_members = True
            self.is_extinct = False
            self.last_seen_tick = current_tick
            self.fade = 1.0
            self.visible = True


class SpeciesRegistry:
    def __init__(self, threshold=None):
        self.species: List[Species] = []
        self.threshold_override = threshold
        self._species_index: Dict[str, Species] = {}
        self.current_tick = 0
        self._root_counter = 1
        self._child_counters = defaultdict(int)

    def genome_distance(self, g1: str, g2: str) -> float:
        if len(g1) != len(g2):
            raise ValueError("Genome lengths differ")
        total = len(g1)
        diffs = sum(1 for a, b in zip(g1, g2) if a != b)
        return diffs / total

    def find_closest_species(self, genome: str, include_extinct=False):
        best = None
        best_dist = 1.0 + 1e-9
        for species in self.species:
            if species.is_extinct and not include_extinct:
                continue
            dist = self.genome_distance(genome, species.representative)
            if dist < best_dist:
                best = species
                best_dist = dist
        if best is None:
            return None, None
        return best, best_dist

    def _next_species_name(self, parent: Optional[Species]) -> str:
        if parent is None:
            name = f"Lineage-{self._root_counter}"
            self._root_counter += 1
            return name
        self._child_counters[parent.id] += 1
        idx = self._child_counters[parent.id]
        return f"{parent.name}.{idx}" if parent.name else f"{parent.id}.{idx}"

    def register(self, flower: "Flower"):
        parent, distance = self.find_closest_species(flower.genome)
        threshold = self.threshold_override if self.threshold_override is not None else DEFAULT_SPECIATION_THRESHOLD
        if parent is None or (distance is not None and distance >= threshold):
            color, bg, hsv = generate_species_palette(parent)
            species = Species(flower.genome, parent_id=parent.id if parent else None, color=color, background_color=bg, hsv=hsv, created_tick=self.current_tick)
            species.name = self._next_species_name(parent)
            species.add_member(flower, self.current_tick)
            flower.species_id = species.id
            self.species.append(species)
            self._species_index[species.id] = species
            if parent is not None:
                parent.children.append(species.id)
        else:
            parent.add_member(flower, self.current_tick)
            flower.species_id = parent.id

    def reassign_population(self, population: Iterable["Flower"]):
        for species in self.species:
            species.members.clear()
        for flower in population:
            if flower.alive and not flower.is_seed():
                if flower.species_id and flower.species_id in self._species_index:
                    species = self._species_index[flower.species_id]
                    species.add_member(flower, self.current_tick)
                else:
                    self.register(flower)

    def get_species(self, species_id: str) -> Optional[Species]:
        return self._species_index.get(species_id)

    def finalize_tick(self):
        for species in self.species:
            if species.members:
                species.is_extinct = False
                species.last_seen_tick = self.current_tick
                species.fade = 1.0
            else:
                species.is_extinct = True
                species.fade = clamp(species.fade * 0.94, 0.0, 1.0)

    def export_tree_snapshot(self, directory: Path = EXPORT_TREE_SUBDIR):
        directory.mkdir(parents=True, exist_ok=True)
        timestamp = f"{self.current_tick:05d}"
        newick_path = directory / f"tree_{timestamp}.nhx"
        metadata_path = directory / f"tree_{timestamp}.json"
        with newick_path.open("w", encoding="utf-8") as f:
            f.write(self.to_newick())
        data = [{"id": s.id, "parent": s.parent_id, "name": s.name, "created": s.created_tick, "last": s.last_seen_tick} for s in self.species]
        with metadata_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return {"newick": newick_path, "metadata": metadata_path}

    def to_newick(self):
        children = defaultdict(list)
        root_ids = []
        for species in self.species:
            if species.parent_id is None:
                root_ids.append(species.id)
            children[species.parent_id].append(species)

        def build(species: Species):
            ch = children.get(species.id, [])
            if ch:
                return "(" + ",".join(build(child) for child in ch) + ")" + species.name
            return species.name

        return "(" + ",".join(build(self._species_index[rid]) for rid in root_ids) + ");"


# ---------------------------
# FLOWER MODEL
# ---------------------------
class Flower:
    def __init__(
        self,
        genome: Optional[str] = None,
        registry: SpeciesRegistry = None,
        lifespan: Optional[int] = None,
        biome=None,
        position=None,
        life_stage: Optional[str] = None,
        birth_tick: int = 0,
    ):
        self.uid = uuid.uuid4().hex[:8]
        self.genome = genome if genome is not None and validate_genome(genome) else make_random_genome()
        self.traits = self.decode_traits()
        self.species_id: Optional[str] = None
        self.registry_ref = registry
        self.biome = biome
        self.position = position if position is not None else (random.random() * WORLD_WIDTH, random.random() * WORLD_HEIGHT)
        self.birth_tick = birth_tick

        self.lifespan = lifespan if lifespan is not None else random.randint(MIN_LIFESPAN, MAX_LIFESPAN)
        self.age = 0
        self.seed_age = 0
        self.life_stage = life_stage or "seed"
        self.alive = True

        self.max_reserve = float(self.traits.get("energy_storage_capacity", 40.0))
        self.storage_ratio = clamp(self.traits.get("storage_partition", 0.55), 0.1, 0.9)
        self.short_capacity = self.max_reserve * self.storage_ratio
        self.long_capacity = max(0.0, self.max_reserve - self.short_capacity)

        initial_total = self.max_reserve * (0.5 if self.life_stage == "adult" else SEED_INITIAL_RESERVE_FRACTION)
        short_bias = 0.6 if self.life_stage == "adult" else 0.3
        self.short_reserve = min(self.short_capacity, initial_total * short_bias)
        self.long_reserve = min(self.long_capacity, max(0.0, initial_total - self.short_reserve))
        self.repro_energy = 0.0

        self.energy = 0.0
        self.stress = 0.0
        self.pending_seeds: List[Tuple[int, float]] = []
        self.last_pollinated_tick = None

        self.nectar_capacity = float(self.traits.get("nectar_capacity", 6.0))
        self.nectar_refill_cost = float(self.traits.get("nectar_refill_cost", 1.4))
        self.nectar_store = self.nectar_capacity if self.life_stage == "adult" else 0.0

        self.repro_cap = self.max_reserve * 0.65
        self.last_bloom_alignment = 0.0

        self.wind_height_scale = 1.0
        self.salt_stress = 0.0
        self.light_exposure = 1.0

        self.energy_reserve = self.total_reserve()
        if registry is not None and self.alive and not self.is_seed():
            registry.register(self)

    # --------------------- Trait decoding ---------------------
    def decode_traits(self):
        traits = {}

        def score(name: str) -> float:
            return locus_normalized_score(self.genome, name)

        def tier(value: float, high: str, mid: str, low: str) -> str:
            if value >= 0.67:
                return high
            if value >= 0.4:
                return mid
            return low

        height_score = score("H")
        height_cm = 10.0 + height_score * 12.0
        traits["height_cm"] = round(height_cm, 2)
        traits["height"] = int(round(height_cm))

        stem_score = score("S")
        traits["stem_strength"] = tier(stem_score, "reinforced", "thick", "weak")

        leaf_score = score("L")
        traits["leaf_size"] = tier(leaf_score, "large", "medium", "small")

        texture_score = score("T")
        traits["leaf_texture"] = tier(texture_score, "hairy", "semi-hairy", "smooth")

        c1 = score("C1")
        c2 = score("C2")
        c3 = score("C3")
        if c3 >= 0.55 and c1 >= 0.5:
            color = "blue"
        elif c3 >= 0.55 and c2 >= 0.5:
            color = "violet"
        elif c1 >= 0.5 and c2 >= 0.48:
            color = "orange"
        elif c1 >= 0.45:
            color = "red/purple"
        elif c2 >= 0.45:
            color = "yellow"
        else:
            color = "white"
        traits["color"] = color

        size_score = score("F")
        traits["flower_size"] = tier(size_score, "large", "medium", "small")

        openness_score = score("O")
        traits["openness"] = tier(openness_score, "open", "semi-open", "tubular")

        pollen_score = score("P")
        traits["pollen"] = tier(pollen_score, "high", "medium", "low")

        nectar_score = score("N")
        traits["nectar"] = tier(nectar_score, "high", "medium", "low")
        traits["nectar_capacity"] = NECTAR_CAPACITY_MAP.get(traits["nectar"], 6.0)
        traits["nectar_refill_cost"] = NECTAR_REFILL_COST_MAP.get(traits["nectar"], 1.4)

        drought_score = score("D")
        traits["drought_tolerance"] = tier(drought_score, "high", "moderate", "low")

        cold_score = score("C")
        traits["cold_tolerance"] = tier(cold_score, "hardy", "moderate", "sensitive")

        dispersal_score = score("R")
        traits["seed_dispersal_range"] = clamp(0.03 + dispersal_score * 0.09, 0.01, 0.15)

        root_score = score("RT")
        traits["root_depth"] = tier(root_score, "deep", "moderate", "shallow")
        traits["water_uptake_factor"] = clamp(0.7 + root_score * 0.65, 0.5, 1.35)

        storage_score = score("ES") if "ES" in GENE_ORDER else 0.5
        traits["energy_storage_capacity"] = 40.0 + storage_score * 50.0
        traits["storage_partition"] = clamp(0.7 - storage_score * 0.25, 0.1, 0.9)

        photo_score = score("PS")
        traits["photosynthesis_efficiency"] = clamp(0.85 + photo_score * 0.5, 0.6, 1.5)

        dormancy_score = score("DM")
        traits["dormancy_ticks"] = max(1, int(round(3 + dormancy_score * 9)))

        traits["bloom_center"] = (0.12 + photo_score * 0.5) % 1.0
        traits["bloom_window"] = clamp(0.34 - dormancy_score * 0.12, 0.08, 0.5)

        # Derived traits - these were previously hardcoded, now genetic
        # Maintenance cost: larger leaves and flowers cost more to maintain
        leaf_cost = {"small": 0.7, "medium": 1.0, "large": 1.4}[traits["leaf_size"]]
        flower_cost = {"small": 0.8, "medium": 1.0, "large": 1.3}[traits["flower_size"]]
        traits["maintenance_cost"] = 1.5 + leaf_cost * 0.5 + flower_cost * 0.3

        # Reproduction priority: trade-off with storage
        traits["repro_priority"] = clamp(0.25 + (1.0 - storage_score) * 0.3, 0.15, 0.55)

        # Water efficiency: derived from root depth and drought tolerance
        drought_eff = {"low": 0.7, "moderate": 1.0, "high": 1.3}[traits["drought_tolerance"]]
        traits["water_efficiency"] = clamp(0.7 + root_score * 0.4 + drought_eff * 0.15, 0.5, 1.4)

        # Transpiration factor: leaf size and texture affect water loss
        texture_transp = {"smooth": 1.2, "semi-hairy": 1.0, "hairy": 0.8}[traits["leaf_texture"]]
        leaf_transp = {"small": 0.8, "medium": 1.0, "large": 1.2}[traits["leaf_size"]]
        traits["transpiration_factor"] = clamp(texture_transp * leaf_transp, 0.6, 1.4)

        # Seed cost factor: larger flowers produce more expensive seeds
        traits["seed_cost_factor"] = clamp(0.8 + size_score * 0.4, 0.7, 1.3)

        # Orientation factor: height affects light capture
        traits["orientation_factor"] = clamp(0.8 + height_score * 0.4, 0.7, 1.3)

        return traits

    # --------------------- Energy helpers ---------------------
    def total_reserve(self) -> float:
        return self.short_reserve + self.long_reserve

    def sync_energy_reserve(self):
        self.energy_reserve = self.total_reserve()

    def store_in_reserves(self, amount: float) -> float:
        if amount <= 0.0:
            return 0.0
        stored = 0.0
        short_space = self.short_capacity - self.short_reserve
        to_short = min(short_space, amount)
        if to_short > 0.0:
            self.short_reserve += to_short
            amount -= to_short
            stored += to_short
        if amount > 0.0:
            long_space = self.long_capacity - self.long_reserve
            to_long = min(long_space, amount)
            if to_long > 0.0:
                self.long_reserve += to_long
                amount -= to_long
                stored += to_long
        self.sync_energy_reserve()
        return stored

    def draw_from_reserves(self, amount: float, allow_repro: bool = True) -> float:
        if amount <= 0.0:
            return 0.0
        drawn = 0.0
        take = min(self.short_reserve, amount)
        if take > 0.0:
            self.short_reserve -= take
            amount -= take
            drawn += take
        if amount > 0.0:
            take = min(self.long_reserve, amount)
            if take > 0.0:
                self.long_reserve -= take
                amount -= take
                drawn += take
        if allow_repro and amount > 0.0:
            take = min(self.repro_energy, amount)
            if take > 0.0:
                self.repro_energy -= take
                amount -= take
                drawn += take
        self.sync_energy_reserve()
        return drawn

    def provide_nectar(self, requested: float) -> float:
        if not self.alive or self.is_seed():
            return 0.0
        take = clamp(requested, 0.0, self.nectar_store)
        self.nectar_store -= take
        return take

    def refill_nectar(self) -> float:
        if not self.alive or self.is_seed():
            return 0.0
        deficit = self.nectar_capacity - self.nectar_store
        if deficit <= NEAR_ZERO:
            return 0.0
        cost_per_unit = max(self.nectar_refill_cost, NEAR_ZERO)
        available = self.energy + self.total_reserve() + self.repro_energy
        if available <= NEAR_ZERO:
            return 0.0

        max_units = available / cost_per_unit
        units_target = min(deficit, max_units)
        if units_target <= NEAR_ZERO:
            return 0.0

        energy_to_spend = units_target * cost_per_unit
        spent = 0.0

        spend = min(self.energy, energy_to_spend)
        if spend > 0.0:
            self.energy -= spend
            energy_to_spend -= spend
            spent += spend

        if energy_to_spend > 0.0:
            drawn = self.draw_from_reserves(energy_to_spend, allow_repro=False)
            energy_to_spend -= drawn
            spent += drawn

        if energy_to_spend > 0.0 and self.repro_energy > 0.0:
            take = min(self.repro_energy, energy_to_spend)
            self.repro_energy -= take
            energy_to_spend -= take
            spent += take

        if spent <= 0.0:
            return 0.0

        units_made = spent / cost_per_unit
        self.nectar_store = clamp(self.nectar_store + units_made, 0.0, self.nectar_capacity)
        self.sync_energy_reserve()
        return units_made

    def is_seed(self) -> bool:
        return self.life_stage == "seed"

    def germinate(self):
        if not self.alive:
            return
        self.life_stage = "adult"
        self.seed_age = 0
        self.age = 0
        if self.registry_ref is not None:
            self.registry_ref.register(self)

    def die(self):
        self.alive = False
        self.life_stage = "dead"

    def set_position(self, position):
        self.position = position

    def step(self):
        if not self.alive:
            return
        if self.is_seed():
            self.seed_age += 1
            self.draw_from_reserves(SEED_RESPIRATION_LOSS, allow_repro=False)
            total_energy = self.energy + self.total_reserve()
            threshold = GERMINATION_ENERGY_THRESHOLD * 0.5 * self.traits.get("seed_cost_factor", 1.0)
            energy_ok = total_energy >= threshold
            if self.seed_age >= self.traits["dormancy_ticks"] and energy_ok:
                self.germinate()
            elif total_energy <= 0.0 and self.seed_age > self.traits["dormancy_ticks"] * 2:
                self.die()
            return

        self.age += 1
        if self.age >= self.lifespan:
            self.die()

    def available_seed_energy(self) -> float:
        return self.energy + self.total_reserve() + self.repro_energy

    def bloom_alignment(self, season_phase: float) -> float:
        if season_phase is None:
            return 1.0
        center = self.traits["bloom_center"]
        window = max(0.05, self.traits["bloom_window"])
        diff = abs(season_phase - center)
        diff = min(diff, 1.0 - diff)
        half_window = window * 0.5
        if diff >= half_window:
            return 0.0
        alignment = 1.0 - diff / max(half_window, 1e-6)
        return clamp(alignment, 0.0, 1.0)

    def wind_resilience_factor(self) -> float:
        stem = self.traits.get("stem_strength", "thick")
        stem_map = {"weak": 0.6, "thick": 1.0, "reinforced": 1.4}
        leaf = self.traits.get("leaf_size", "medium")
        leaf_map = {"small": 0.9, "medium": 1.0, "large": 1.2}
        return clamp(stem_map.get(stem, 1.0) * leaf_map.get(leaf, 1.0), 0.4, 1.8)

    def shade_resilience(self) -> float:
        leaf_size = self.traits.get("leaf_size", "medium")
        leaf_factor = {"large": 0.85, "medium": 1.0, "small": 1.2}.get(leaf_size, 1.0)
        efficiency = clamp(self.traits.get("photosynthesis_efficiency", 1.0), 0.4, 1.8)
        orientation = clamp(self.traits.get("orientation_factor", 1.0), 0.5, 1.5)
        reserve_factor = clamp(self.traits.get("energy_storage_capacity", 40.0) / 60.0, 0.6, 1.5)
        return clamp(leaf_factor * (0.6 + 0.4 * efficiency) * (0.7 + 0.3 * orientation) * (0.6 + 0.4 * reserve_factor), 0.4, 1.8)

    def salt_resilience_factor(self) -> float:
        drought = self.traits.get("drought_tolerance", "moderate")
        cold = self.traits.get("cold_tolerance", "moderate")
        root = self.traits.get("root_depth", "moderate")
        drought_map = {"low": 0.6, "moderate": 1.0, "high": 1.3}
        cold_map = {"sensitive": 0.85, "moderate": 1.0, "hardy": 1.15}
        root_map = {"shallow": 0.7, "moderate": 1.0, "deep": 1.25}
        return clamp(drought_map.get(drought, 1.0) * cold_map.get(cold, 1.0) * root_map.get(root, 1.0), 0.4, 1.8)

    def energy_tick(self, climate: Dict[str, float], season_phase=None):
        if not self.alive or self.is_seed():
            return

        leaf_factor = {"small": 0.75, "medium": 1.0, "large": 1.35}[self.traits["leaf_size"]]
        orientation_factor = self.traits.get("orientation_factor", 1.0)
        uv_norm = clamp(climate["uv_index"] / 100.0, 0.1, 1.2) * orientation_factor
        water_input = clamp(climate["precipitation"], 0.0, 1.2)
        water_factor = min(1.0, water_input * self.traits["water_uptake_factor"] * self.traits.get("water_efficiency", 1.0))
        if water_input < 0.4:
            water_factor *= self.traits.get("transpiration_factor", 1.0)

        preferred_temp = TEMP_OPTIMA.get(self.traits["cold_tolerance"], 55.0)
        current_temp = clamp(climate["temperature"], 0.0, 100.0)
        temp_delta = abs(current_temp - preferred_temp)
        temp_factor = max(0.0, 1.0 - temp_delta / TEMP_TOLERANCE)

        light_factor = clamp(self.light_exposure, 0.05, 1.0)
        salt_factor = max(0.2, 1.0 - self.salt_stress * 0.75)

        photosynthesis = (
            BASE_PHOTOSYNTHESIS_RATE
            * leaf_factor
            * self.traits["photosynthesis_efficiency"]
            * max(0.0, uv_norm)
            * max(0.0, water_factor)
            * max(0.0, temp_factor)
            * light_factor
            * salt_factor
        )
        net_gain = photosynthesis - self.traits.get("maintenance_cost", 2.0)
        self.energy += net_gain

        alignment = self.bloom_alignment(season_phase)
        self.last_bloom_alignment = alignment

        if self.energy > ENERGY_RESERVE_BUFFER:
            surplus = self.energy - ENERGY_RESERVE_BUFFER
            self.energy = ENERGY_RESERVE_BUFFER
            repro_take = surplus * self.traits.get("repro_priority", 0.35) * alignment
            if repro_take > 0.0:
                self.repro_energy = clamp(self.repro_energy + repro_take, 0.0, self.repro_cap)
            leftover = surplus - repro_take
            stored = self.store_in_reserves(leftover)
            overflow = leftover - stored
            if overflow > 0.0:
                self.energy += overflow

        if self.energy < 0.0:
            needed = -self.energy
            self.energy = 0.0
            drawn = self.draw_from_reserves(needed, allow_repro=True)
            remaining = needed - drawn
            if remaining > ENERGY_STARVATION_TOLERANCE:
                self.die()
                return
            if remaining > 0.0:
                self.stress = clamp(self.stress + remaining * 3.0, 0.0, 100.0)

        drought_level = climate["precipitation"]
        if drought_level < 0.35 and self.traits["drought_tolerance"] == "low":
            loss = (0.35 - drought_level) * 1.2
            self.long_reserve = max(0.0, self.long_reserve - loss * 0.7)
            self.short_reserve = max(0.0, self.short_reserve - loss * 0.3)
        elif drought_level < 0.2 and self.traits["drought_tolerance"] == "moderate":
            loss = (0.2 - drought_level) * 0.8
            self.long_reserve = max(0.0, self.long_reserve - loss * 0.6)
            self.short_reserve = max(0.0, self.short_reserve - loss * 0.2)
        self.sync_energy_reserve()

        stress_delta = 0.0
        if temp_factor < 0.75:
            stress_delta += (0.75 - temp_factor) * 3.0
        if water_factor < 0.75:
            stress_delta += (0.75 - water_factor) * 2.5
        if light_factor < 0.8:
            stress_delta += (0.8 - light_factor) * 3.2
        if self.salt_stress > 0.0:
            stress_delta += self.salt_stress * 3.5
        if self.energy == 0.0 and net_gain < 0.0:
            stress_delta += 1.8

        if stress_delta > 0.0:
            self.stress = clamp(self.stress + stress_delta, 0.0, 100.0)
        else:
            self.stress = max(0.0, self.stress * 0.9 - 0.1)

        if self.nectar_store < self.nectar_capacity:
            self.refill_nectar()

    def reproduce_with(
        self,
        partner,
        registry: SpeciesRegistry = None,
        biome=None,
        position=None,
        lifespan=None,
        birth_tick=None,
    ):
        if not self.alive or not partner.alive:
            return None
        if self.is_seed() or partner.is_seed():
            return None
        if HARD_SPECIES_BARRIER:
            if self.species_id is None or partner.species_id is None:
                pass
            elif self.species_id != partner.species_id:
                return None
        else:
            if registry is not None:
                d = registry.genome_distance(self.genome, partner.genome)
                fertility = max(0.0, 1.0 - d * FERTILITY_PENALTY_PER_DIST)
                if random.random() > fertility:
                    return None

        if self.available_seed_energy() < self.traits.get("seed_cost_factor", 1.0) * SEED_CREATION_COST:
            return None

        child_genome = crossover(self.genome, partner.genome)
        child_genome = mutate_genome(child_genome, DEFAULT_MUTATION_RATE * 2.5)
        child_biome = biome if biome is not None else random.choice([b for b in (self.biome, partner.biome) if b is not None])
        child_position = position if position is not None else child_biome.jitter_point(self.position, spread=self.traits.get("seed_dispersal_range", 0.05))
        child_lifespan = lifespan if lifespan is not None else random.randint(MIN_LIFESPAN, MAX_LIFESPAN)
        child = Flower(
            genome=child_genome,
            registry=registry,
            lifespan=child_lifespan,
            biome=child_biome,
            position=child_position,
            life_stage="seed",
            birth_tick=birth_tick if birth_tick is not None else (registry.current_tick if registry else 0),
        )
        return child

    def __repr__(self):
        status = "alive" if self.alive else "dead"
        return f"<Flower {self.uid} species={self.species_id} {status} age={self.age}/{self.lifespan}>"

    @property
    def display_color(self):
        palette = {
            "blue": (90, 130, 255),
            "violet": (180, 90, 255),
            "red/purple": (220, 80, 160),
            "orange": (245, 165, 80),
            "yellow": (240, 220, 80),
            "white": (240, 240, 240),
        }
        return palette.get(self.traits.get("color"), (200, 200, 200))

    @property
    def display_radius(self):
        if self.life_stage == "seed":
            return 2
        base = 4
        size = self.traits.get("flower_size")
        if size == "large":
            base += 3
        elif size == "medium":
            base += 1
        height = self.traits.get("height", 0)
        if height >= 20:
            base += 2
        elif height >= 15:
            base += 1
        return base

    def genetic_distance_from_species(self, registry: SpeciesRegistry):
        if self.species_id is None:
            return 0.0
        species = registry.get_species(self.species_id)
        if species is None:
            return 0.0
        return registry.genome_distance(self.genome, species.representative)


# ---------------------------
# BIOME / TERRAIN HELPERS
# ---------------------------
class Biome:
    def __init__(self, name, x_range, y_range, color, survival_bias=None):
        self.name = name
        self.x_range = x_range
        self.y_range = y_range
        self.color = color
        self.survival_bias = survival_bias or {}

    def random_point(self):
        x = random.uniform(self.x_range[0] * WORLD_WIDTH, self.x_range[1] * WORLD_WIDTH)
        y = random.uniform(self.y_range[0] * WORLD_HEIGHT, self.y_range[1] * WORLD_HEIGHT)
        return x, y

    def clamp_point(self, point):
        x = clamp(point[0], self.x_range[0] * WORLD_WIDTH, self.x_range[1] * WORLD_WIDTH)
        y = clamp(point[1], self.y_range[0] * WORLD_HEIGHT, self.y_range[1] * WORLD_HEIGHT)
        return x, y

    def jitter_point(self, center, spread=0.05):
        x = random.gauss(center[0], spread * WORLD_WIDTH)
        y = random.gauss(center[1], spread * WORLD_HEIGHT)
        return self.clamp_point((x, y))

    def to_rect(self, width, height):
        x0 = int(self.x_range[0] * width)
        x1 = int(self.x_range[1] * width)
        y0 = int(self.y_range[0] * height)
        y1 = int(self.y_range[1] * height)
        return x0, y0, x1 - x0, y1 - y0

    def survival_chance(self, flower):
        chance = ENVIRONMENTAL_BASE_SURVIVAL
        traits = flower.traits
        for trait_name, modifiers in self.survival_bias.items():
            value = traits.get(trait_name)
            modifier = modifiers.get(value, modifiers.get("*", 1.0))
            chance *= modifier
        return clamp(chance, 0.0, 1.0)


def default_biomes():
    return [
        Biome(
            "Meadow",
            (0.05, 0.45),
            (0.05, 0.95),
            (120, 180, 120),
            survival_bias={},
        ),
        Biome(
            "Coastal",
            (0.45, 0.7),
            (0.1, 0.9),
            (154, 176, 196),
            survival_bias={"salt_tolerance": {"high": 1.2, "*": 0.9}},
        ),
        Biome(
            "Highlands",
            (0.7, 0.95),
            (0.15, 0.85),
            (180, 160, 120),
            survival_bias={"cold_tolerance": {"hardy": 1.2, "moderate": 1.0, "sensitive": 0.6}},
        ),
    ]


class WaterMap:
    def __init__(self, *, seed=None, scale=WATER_NOISE_SCALE, level=WATER_LEVEL, edge_width=WATER_EDGE_WIDTH):
        self.seed = seed if seed is not None else random.randint(0, 1_000_000_000)
        self.scale = max(0.1, float(scale))
        self.level = float(level)
        self.edge_width = max(1e-3, float(edge_width))

    def _hash(self, x: int, y: int) -> float:
        n = x * 374761393 + y * 668265263 + self.seed * 1442695040888963407
        n = (n ^ (n >> 13)) * 1274126177
        n = n ^ (n >> 16)
        return ((n & 0xFFFFFFFF) / 0xFFFFFFFF) * 2.0 - 1.0

    @staticmethod
    def _fade(t: float) -> float:
        return t * t * t * (t * (t * 6 - 15) + 10)

    def _value_noise(self, x: float, y: float) -> float:
        xi = math.floor(x)
        yi = math.floor(y)
        xf = x - xi
        yf = y - yi
        v00 = self._hash(xi, yi)
        v10 = self._hash(xi + 1, yi)
        v01 = self._hash(xi, yi + 1)
        v11 = self._hash(xi + 1, yi + 1)
        u = self._fade(xf)
        v = self._fade(yf)
        return (v00 * (1 - u) + v10 * u) * (1 - v) + (v01 * (1 - u) + v11 * u) * v

    def value_at(self, nx: float, ny: float) -> float:
        x = nx * self.scale
        y = ny * self.scale
        total = 0.0
        amplitude = 1.0
        frequency = 1.0
        norm = 0.0
        for _ in range(4):
            total += amplitude * self._value_noise(x * frequency, y * frequency)
            norm += amplitude
            amplitude *= 0.55
            frequency *= 2.0
        if norm <= 0.0:
            return 0.0
        return clamp(total / norm, -1.0, 1.0)

    def is_water_value(self, value: float) -> bool:
        return value <= self.level

    def is_water(self, nx: float, ny: float) -> bool:
        return self.is_water_value(self.value_at(nx, ny))

    def shoreline_bonus(self, value: float) -> float:
        if value <= self.level:
            return 0.0
        edge_top = self.level + self.edge_width
        return clamp((edge_top - value) / (edge_top - self.level), 0.0, 1.0)

    def water_depth(self, value: float) -> float:
        if value > self.level:
            return 0.0
        return clamp((self.level - value) / (1.0 + self.edge_width), 0.0, 1.0)

    def land_dryness(self, value: float) -> float:
        if value <= self.level:
            return 0.0
        edge_top = self.level + self.edge_width
        if value <= edge_top:
            return 0.0
        return clamp((value - edge_top) / (1.0 - edge_top + 1e-6), 0.0, 1.0)


def _seasonal_cosine(amplitude: float, lat: float, season_phase: float) -> float:
    """Seasonal cosine wave with hemisphere-aware phase shift and latitude scaling."""
    lat = clamp(lat, 0.0, 1.0)
    phase = float(season_phase) % 1.0
    hemisphere_phase = phase if lat >= 0.5 else (phase + 0.5) % 1.0
    polar_factor = abs(lat - 0.5) * 2.0
    amplitude_scale = clamp(0.35 + polar_factor * 0.65, 0.0, 1.0)
    return amplitude * amplitude_scale * math.cos(2.0 * math.pi * hemisphere_phase)


def climate_temperature(lat, season_phase=0.0):
    lat = clamp(lat, 0.0, 1.0)
    polar = abs(lat - 0.5) * 2.0
    equator_temp = 78.0
    polar_temp = 6.0
    base = polar_temp + (equator_temp - polar_temp) * (1.0 - polar ** 1.45)
    desert_belts = 18.0 * math.exp(-((lat - 0.28) / 0.08) ** 2) + 18.0 * math.exp(-((lat - 0.72) / 0.08) ** 2)
    polar_chill = polar ** 2.4 * 32.0
    temp = base + desert_belts - polar_chill
    temp += _seasonal_cosine(16.0, lat, season_phase)
    return clamp(temp, 0.0, 100.0)


def climate_uv_index(lat, season_phase=0.0):
    lat = clamp(lat, 0.0, 1.0)
    polar = abs(lat - 0.5) * 2.0
    equator_uv = 110.0
    polar_uv = 12.0
    base = polar_uv + (equator_uv - polar_uv) * (1.0 - polar ** 1.35)
    uv = base - polar ** 2.2 * 45.0
    uv += _seasonal_cosine(10.0, lat, season_phase)
    return clamp(uv, 5.0, 120.0)


def climate_precipitation(lat, season_phase=0.0):
    lat = clamp(lat, 0.0, 1.0)
    mid_offset = (lat - 0.5) / 0.42
    base = clamp(0.7 - 0.32 * mid_offset ** 2, 0.03, 0.95)
    rain_belts = 0.32 * math.exp(-((lat - 0.35) / 0.1) ** 2) + 0.32 * math.exp(-((lat - 0.65) / 0.1) ** 2)
    polar_dry = 0.35 * (abs(lat - 0.5) * 2.0) ** 1.6
    precip = base + rain_belts - polar_dry
    precip += _seasonal_cosine(0.06, lat, season_phase)
    return clamp(precip, 0.01, 1.0)


def climate_profile(lat, season_phase=0.0):
    temp = climate_temperature(lat, season_phase)
    uv = climate_uv_index(lat, season_phase)
    precip = climate_precipitation(lat, season_phase)
    return {
        "temperature": temp,
        "uv_index": uv,
        "precipitation": precip,
    }




@dataclass
class EvolutionConfig:
    mutation_rate: float = DEFAULT_MUTATION_RATE
    speciation_threshold: float = DEFAULT_SPECIATION_THRESHOLD


EVOLUTION_CONFIG = EvolutionConfig()


def configure_evolution(*, mutation_rate=None, speciation_threshold=None, reproduction_rate=None):
    if mutation_rate is not None:
        EVOLUTION_CONFIG.mutation_rate = max(0.0, float(mutation_rate))
    if speciation_threshold is not None:
        value = max(0.0, min(1.0, float(speciation_threshold)))
        EVOLUTION_CONFIG.speciation_threshold = value


class SeasonClock:
    def __init__(self, year_length=DEFAULT_YEAR_LENGTH, initial_phase=0.0):
        self.year_length = max(4, int(year_length))
        initial_phase = float(initial_phase) % 1.0
        self._tick = int(initial_phase * self.year_length)

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def phase(self) -> float:
        return (self._tick % self.year_length) / self.year_length

    def advance(self, steps: int = 1) -> float:
        if steps:
            self._tick += max(0, int(steps))
        return self.phase

    def label(self) -> str:
        p = self.phase
        for start, end, name in SEASON_PHASES:
            if start <= p < end:
                return name
        return SEASON_PHASES[-1][2]


class World:
    def __init__(
        self,
        initial_population=INITIAL_POP_SIZE,
        target_population=TARGET_POP_SIZE,
        registry: Optional[SpeciesRegistry] = None,
        biomes: Optional[Sequence[Biome]] = None,
        pollinator_species: Optional[Sequence[PollinatorSpecies]] = None,
        sea_level_offset: float = 0.0,
    ):
        self.registry = registry or SpeciesRegistry()
        self.biomes = list(biomes) if biomes is not None else default_biomes()
        self.population: List[Flower] = []
        self.target_population = target_population
        self.tick = 0
        self.history: List[Dict[str, float]] = []
        self.season = SeasonClock()
        self.pollinator_species = list(pollinator_species) if pollinator_species is not None else create_default_pollinator_species()
        self.pollinators: List[Pollinator] = []
        self.sea_level_offset = sea_level_offset
        self.water_map = WaterMap(level=WATER_LEVEL + self.sea_level_offset)
        self.climate_noise = WaterMap(scale=CLIMATE_NOISE_SCALE, level=0.0, edge_width=1.0)

        # Create initial population from a common ancestor (enables divergence)
        seed_genome = make_random_genome()
        for _ in range(initial_population):
            self.spawn_flower(genome=seed_genome, life_stage="adult")

        # Spawn individualistic pollinators
        self.spawn_pollinators()
        self.registry.current_tick = self.tick
        self.registry.finalize_tick()

    # --- spawning helpers ---
    def spawn_flower(self, genome=None, biome=None, position=None, lifespan=None, life_stage=None):
        self.registry.current_tick = self.tick
        biome = biome if biome is not None else random.choice(self.biomes)
        position = self._ensure_land_position(position, biome)
        if life_stage is None:
            life_stage = "adult" if self.tick == 0 else "seed"
        flower = Flower(
            genome=genome,
            registry=self.registry,
            lifespan=lifespan,
            biome=biome,
            position=position,
            life_stage=life_stage,
            birth_tick=self.tick,
        )
        if flower and flower.alive:
            self.population.append(flower)
            return flower
        return None

    def spawn_pollinators(self):
        """Spawn individualistic pollinators across biomes."""
        if not self.pollinator_species:
            return
        for biome in self.biomes:
            for _ in range(POLLINATOR_TARGET_PER_BIOME):
                species = random.choice(self.pollinator_species)
                origin = self._random_land_point(biome)
                pollinator = Pollinator(species=species, biome=biome, position=origin)
                self.pollinators.append(pollinator)

    def create_offspring(self, mom: Flower, dad: Flower):
        child_biome = self.resolve_child_biome(mom, dad)
        child_position = self.resolve_child_position(child_biome, mom, dad)
        child_lifespan = random.randint(MIN_LIFESPAN, MAX_LIFESPAN)
        child = mom.reproduce_with(
            dad,
            registry=self.registry,
            biome=child_biome,
            position=child_position,
            lifespan=child_lifespan,
            birth_tick=self.tick,
        )
        if child and child.alive:
            self.population.append(child)
        return child

    def resolve_child_biome(self, parent_a, parent_b):
        options = [b for b in (parent_a.biome, parent_b.biome) if b is not None]
        if not options:
            return random.choice(self.biomes)
        return random.choice(options)

    def resolve_child_position(self, biome, mom, dad=None):
        base_position = mom.position
        if base_position is None and dad is not None:
            base_position = dad.position
        if base_position is None:
            return self._random_land_point(biome)
        max_range = mom.traits.get("seed_dispersal_range", 0.05)
        distance = random.random() * max_range
        angle = random.uniform(0.0, 2.0 * math.pi)
        offset = (math.cos(angle) * distance * WORLD_WIDTH, math.sin(angle) * distance * WORLD_HEIGHT)
        target = (base_position[0] + offset[0], base_position[1] + offset[1])
        return self._ensure_land_position(target, biome)

    # --- climate ---
    def climate_at(self, position, season_phase):
        if position is None:
            nx = 0.5
            ny = 0.5
        else:
            nx = clamp(position[0] / WORLD_WIDTH, 0.0, 1.0)
            ny = clamp(position[1] / WORLD_HEIGHT, 0.0, 1.0)

        temp = climate_temperature(ny, season_phase)
        uv = climate_uv_index(ny, season_phase)
        precip = climate_precipitation(ny, season_phase)

        polar = abs(ny - 0.5) * 2.0
        temp -= polar ** 2.1 * 18.0
        uv -= polar ** 2.0 * 25.0
        precip -= polar ** 1.4 * 0.2

        noise_a = self.climate_noise.value_at(nx, ny)
        noise_b = self.climate_noise.value_at(nx + 3.37, ny + 5.17)
        temp += noise_a * CLIMATE_TEMP_NOISE
        uv += noise_b * CLIMATE_UV_NOISE
        precip += noise_a * (CLIMATE_PRECIP_NOISE * 0.6) + noise_b * (CLIMATE_PRECIP_NOISE * 0.4)

        if self.water_map.is_water_value(self.water_map.value_at(nx, ny)):
            temp -= 6.0
            uv -= 8.0
            precip += 0.1

        return {
            "temperature": clamp(temp, 0.0, 100.0),
            "uv_index": clamp(uv, 5.0, 120.0),
            "precipitation": clamp(precip, 0.01, 1.0),
        }

    # --- terrain helpers ---
    def _random_land_point(self, biome, attempts: int = 16):
        candidate = None
        for _ in range(max(1, attempts)):
            candidate = biome.random_point()
            if not self._is_water(candidate):
                return candidate
        return candidate if candidate is not None else biome.random_point()

    def _ensure_land_position(self, position, biome, attempts: int = 10):
        if position is None:
            return self._random_land_point(biome)
        if not self._is_water(position):
            return position
        spread = 0.03
        candidate = position
        for _ in range(max(1, attempts)):
            candidate = biome.jitter_point(candidate, spread=spread)
            spread *= 1.45
            if not self._is_water(candidate):
                return candidate
        return self._random_land_point(biome)

    def _normalize(self, pos: Tuple[float, float]) -> Tuple[float, float]:
        return clamp(pos[0] / WORLD_WIDTH, 0.0, 1.0), clamp(pos[1] / WORLD_HEIGHT, 0.0, 1.0)

    def _water_value(self, pos: Tuple[float, float]) -> float:
        nx, ny = self._normalize(pos)
        return self.water_map.value_at(nx, ny)

    def _is_water(self, pos: Tuple[float, float]) -> bool:
        return self.water_map.is_water_value(self._water_value(pos))

    # --- population maintenance ---
    def _spawn_from_survivors(self):
        """Spawn a new flower from surviving population instead of random genome.

        This preserves evolved traits and allows natural selection to accumulate.
        """
        adults = [f for f in self.population if f.alive and not f.is_seed()]

        if len(adults) >= 2:
            # Sexual reproduction from two random survivors
            mom, dad = random.sample(adults, 2)
            child_genome = crossover(mom.genome, dad.genome)
            child_genome = mutate_genome(child_genome, DEFAULT_MUTATION_RATE * 2.5)
        elif len(adults) == 1:
            # Asexual reproduction with mutation from sole survivor
            parent = adults[0]
            child_genome = mutate_genome(parent.genome, DEFAULT_MUTATION_RATE * 3.0)
        else:
            # No survivors - fall back to random genome (fresh start)
            child_genome = make_random_genome()

        biome = random.choice(self.biomes)
        position = self._random_land_point(biome)

        return self.spawn_flower(
            genome=child_genome,
            biome=biome,
            position=position,
            life_stage="seed",
        )

    def _maintain_pollinator_population(self):
        """Ensure minimum pollinator population through reproduction of survivors."""
        if not self.pollinator_species:
            return

        # Count pollinators per biome
        biome_counts = {biome: 0 for biome in self.biomes}
        biome_pollinators = {biome: [] for biome in self.biomes}
        for p in self.pollinators:
            if p.alive and p.biome in biome_counts:
                biome_counts[p.biome] += 1
                biome_pollinators[p.biome].append(p)

        # Spawn new pollinators in biomes below minimum
        for biome in self.biomes:
            count = biome_counts[biome]
            if count < POLLINATOR_MIN_POPULATION:
                needed = POLLINATOR_MIN_POPULATION - count
                existing = biome_pollinators[biome]

                for _ in range(needed):
                    if existing:
                        # Reproduce from existing pollinator (with mutation)
                        parent = random.choice(existing)
                        child_genome = mutate_pollinator_genome(parent.genome, rate=0.15)
                        child = Pollinator(
                            species=parent.species,
                            biome=biome,
                            position=self._random_land_point(biome),
                            genome=child_genome,
                            parent=parent,
                        )
                    else:
                        # No survivors - spawn new random pollinator
                        species = random.choice(self.pollinator_species)
                        child = Pollinator(
                            species=species,
                            biome=biome,
                            position=self._random_land_point(biome),
                        )
                    self.pollinators.append(child)

    # --- ecological computations ---
    def update_light_exposure(self):
        adults = [f for f in self.population if f.alive and not f.is_seed() and f.position is not None]
        if not adults:
            return
        for flower in adults:
            flower.light_exposure = 1.0
        sorted_adults = sorted(adults, key=lambda f: f.traits.get("height", 0), reverse=True)
        for idx, taller in enumerate(sorted_adults):
            radius = taller.display_radius * 6
            tx, ty = taller.position
            taller_height = taller.traits.get("height", 0) * taller.wind_height_scale
            shade_strength = taller.wind_resilience_factor()
            for other in sorted_adults[idx + 1 :]:
                if other is taller or not other.alive:
                    continue
                ox, oy = other.position
                dist = math.hypot(tx - ox, ty - oy)
                if dist >= radius:
                    continue
                other_height = other.traits.get("height", 0) * other.wind_height_scale
                if other_height >= taller_height:
                    continue
                height_diff = max(0.0, taller_height - other_height)
                overlap = clamp(1.0 - dist / max(radius, 1e-6), 0.0, 1.0)
                penalty = shade_strength * overlap * clamp(height_diff / max(1.0, taller_height), 0.05, 1.0)
                other.light_exposure = max(0.05, other.light_exposure - penalty / other.shade_resilience())

    def apply_coastal_effects(self):
        for flower in self.population:
            if not isinstance(flower, Flower) or not flower.alive or flower.position is None:
                continue
            value = self._water_value(flower.position)
            if self.water_map.is_water_value(value):
                flower.wind_height_scale = 0.1
                flower.salt_stress = 1.0
                continue
            shoreline = self.water_map.shoreline_bonus(value)
            wind_res = flower.wind_resilience_factor()
            salt_res = flower.salt_resilience_factor()
            wind_penalty = shoreline * max(0.0, 1.2 - wind_res)
            salt_penalty = shoreline * max(0.0, 1.1 - salt_res)
            flower.wind_height_scale = clamp(1.0 - wind_penalty, 0.25, 1.05)
            flower.salt_stress = clamp(salt_penalty, 0.0, 1.0)

    # --- main loop ---
    def step(self):
        self.tick += 1
        births: List[Flower] = []
        deaths: List[Flower] = []
        pollination_events = []
        season_phase = self.season.advance()
        season_label = self.season.label()

        for flower in list(self.population):
            was_alive = flower.alive
            flower.step()
            if was_alive and not flower.alive:
                deaths.append(flower)

        self.apply_coastal_effects()
        self.update_light_exposure()

        for flower in list(self.population):
            if not flower.alive:
                continue
            climate = self.climate_at(flower.position, season_phase)
            before_stage = flower.life_stage
            flower.energy_tick(climate, season_phase=season_phase)
            if not flower.alive:
                deaths.append(flower)
                continue
            if before_stage == "seed" and flower.life_stage != "seed" and self.registry is not None:
                self.registry.register(flower)

        for flower in list(self.population):
            if not flower.alive:
                continue
            biome = flower.biome if flower.biome is not None else random.choice(self.biomes)
            if flower.position is None:
                flower.position = self._random_land_point(biome)
            water_value = self._water_value(flower.position)
            if self.water_map.is_water_value(water_value):
                flower.die()
                deaths.append(flower)
                continue
            chance = biome.survival_chance(flower)
            shoreline = self.water_map.shoreline_bonus(water_value)
            if shoreline > 0.0:
                chance = clamp(chance * (1.0 + WATER_SURVIVAL_BONUS * shoreline), 0.0, 1.0)
            if random.random() > chance:
                flower.die()
                deaths.append(flower)

        self.population = [f for f in self.population if f.alive]

        active_pollinators: List[Pollinator] = []
        for pollinator in self.pollinators:
            if getattr(pollinator, "alive", True):
                pollinator.metabolize()
                if getattr(pollinator, "alive", True):
                    pollinator.move()
                    active_pollinators.append(pollinator)
        self.pollinators = active_pollinators

        living_flowers = [f for f in self.population if f.alive and not f.is_seed()]

        if self.pollinators and living_flowers:
            for pollinator in list(self.pollinators):
                if not getattr(pollinator, "alive", True):
                    continue
                for _ in range(POLLINATOR_VISITS_PER_STEP):
                    visit = pollinator.visit(living_flowers)
                    if not visit:
                        continue
                    mom, dad = visit["pair"]
                    success = False
                    child = None
                    success_chance = visit["success_chance"]
                    if random.random() <= success_chance:
                        child = self.create_offspring(mom, dad)
                        if child:
                            births.append(child)
                            success = True
                    pollination_events.append({"pollinator": pollinator, "pair": visit["pair"], "success": success, "child": child})

        # Pollinator reproduction - individualistic
        if self.pollinators:
            new_pollinators = []
            for pollinator in list(self.pollinators):
                if getattr(pollinator, "alive", True) and pollinator.ready_to_reproduce():
                    offspring = pollinator.reproduce()
                    new_pollinators.extend(offspring)
            if new_pollinators:
                self.pollinators.extend(new_pollinators)

        # Maintain minimum pollinator population per biome
        self._maintain_pollinator_population()

        # Population maintenance - prefer offspring of survivors over random genomes
        while len(self.population) < self.target_population:
            spawned = self._spawn_from_survivors()
            if spawned:
                births.append(spawned)
            else:
                break

        self.registry.current_tick = self.tick
        self.registry.reassign_population(self.population)
        self.registry.finalize_tick()

        state = {
            "tick": self.tick,
            "population": list(self.population),
            "births": births,
            "deaths": deaths,
            "species": list(self.registry.species),
            "species_count": len(self.registry.species),
            "pollination_events": pollination_events,
            "pollinator_count": len(self.pollinators),
            "pollinators": list(self.pollinators),
            "season_phase": season_phase,
            "season_label": season_label,
            "population_metrics": self.population_metrics(),
        }

        self.history.append(
            {
                "tick": self.tick,
                "population_size": len(self.population),
                "species_count": len(self.registry.species),
                "pollination_events": len(pollination_events),
                "births": len(births),
                "deaths": len(deaths),
            }
        )
        if len(self.history) > 500:
            self.history.pop(0)

        return state

    def population_metrics(self):
        adults = [f for f in self.population if getattr(f, "alive", False) and not f.is_seed()]
        seeds = sum(1 for f in self.population if getattr(f, "alive", False) and f.is_seed())
        adult_count = len(adults)
        if adult_count:
            avg_energy = sum(f.energy for f in adults) / adult_count
            avg_reserve = sum(f.energy_reserve for f in adults) / adult_count
            avg_stress = sum(getattr(f, "stress", 0.0) for f in adults) / adult_count
        else:
            avg_energy = 0.0
            avg_reserve = 0.0
            avg_stress = 0.0
        return {
            "adult_count": adult_count,
            "seed_count": seeds,
            "avg_energy": avg_energy,
            "avg_reserve": avg_reserve,
            "avg_stress": avg_stress,
        }

    def current_state(self):
        return {
            "tick": self.tick,
            "population": list(self.population),
            "species": list(self.registry.species),
            "species_count": len(self.registry.species),
            "pollinators": list(self.pollinators),
            "births": [],
            "deaths": [],
            "pollination_events": [],
            "pollinator_count": len(self.pollinators),
            "season_phase": self.season.phase,
            "season_label": self.season.label(),
            "population_metrics": self.population_metrics(),
        }

    def species_layout(self, width, height):
        return compute_species_layout(self.registry.species, width, height, current_tick=self.tick)


def compute_species_depths(species_list):
    index = {s.id: s for s in species_list}
    depths = {}

    def helper(species):
        if species.id in depths:
            return depths[species.id]
        if species.parent_id is None or species.parent_id not in index:
            depth = 0
        else:
            depth = helper(index[species.parent_id]) + 1
        depths[species.id] = depth
        return depth

    for species in species_list:
        helper(species)

    return depths


def compute_species_layout(species_list, width, height, current_tick=None):
    if not species_list:
        return {}

    depths = compute_species_depths(species_list)
    max_depth = max(depths.values()) if depths else 0
    min_dimension = min(width, height)
    radial_gap = clamp((min_dimension / 2 - SPECIES_BASE_RADIUS) / max(1, max_depth + 1), 60, min_dimension / 2 - SPECIES_BASE_RADIUS)
    center = (width / 2, height / 2)
    layout = {}

    roots = [s for s in species_list if depths.get(s.id, 0) == 0]
    if not roots:
        roots = [species_list[0]]

    root_count = len(roots)
    for idx, species in enumerate(roots):
        angle = (2 * math.pi * idx / root_count) if root_count > 1 else 0.0
        ring_radius = radial_gap
        radius = SPECIES_BASE_RADIUS + min(18, len(species.members) * 0.9)
        x = center[0] + math.cos(angle) * ring_radius
        y = center[1] + math.sin(angle) * ring_radius
        x = clamp(x, radius, width - radius)
        y = clamp(y, radius, height - radius)
        layout[species.id] = {"center": (x, y), "radius": radius, "angle": angle, "depth": 0, "species": species}

    sibling_counts = defaultdict(int)
    for species in species_list:
        sibling_counts[species.parent_id] += 1

    sibling_offsets = defaultdict(int)

    ordered = sorted(species_list, key=lambda s: depths.get(s.id, 0))
    order_index = {species.id: idx for idx, species in enumerate(ordered)}
    for species in ordered:
        depth_val = depths.get(species.id, 0)
        if depth_val == 0:
            continue
        parent_entry = layout.get(species.parent_id)
        base_angle = parent_entry["angle"] if parent_entry else (
            2 * math.pi * order_index.get(species.id, 0) / max(1, len(ordered))
        )
        count = max(1, sibling_counts.get(species.parent_id, 1))
        offset_index = sibling_offsets[species.parent_id]
        sibling_offsets[species.parent_id] += 1
        spread = clamp(math.pi / max(2, count), 0.18, 0.9)
        offset = (offset_index - (count - 1) / 2) * spread
        angle = base_angle + offset
        ring_radius = radial_gap * (depth_val + 1)
        radius = SPECIES_BASE_RADIUS + min(18, len(species.members) * 0.9)
        x = center[0] + math.cos(angle) * ring_radius
        y = center[1] + math.sin(angle) * ring_radius
        x = clamp(x, radius, width - radius)
        y = clamp(y, radius, height - radius)
        layout[species.id] = {"center": (x, y), "radius": radius, "angle": angle, "depth": depth_val, "species": species}

    return layout


def hashed_angle(identifier):
    rng = random.Random(identifier)
    return rng.random() * 2 * math.pi


def member_display_position(flower, layout_entry, registry: SpeciesRegistry):
    center_x, center_y = layout_entry["center"]
    cluster_radius = layout_entry["radius"]
    dist = flower.genetic_distance_from_species(registry)
    base_offset = min(cluster_radius * 0.2, 8)
    offset_mag = base_offset + dist * cluster_radius * 0.85
    offset_mag = min(offset_mag, cluster_radius - 4)
    angle = hashed_angle(flower.uid)
    age_factor = 0.8 + 0.4 * (flower.age / max(1, flower.lifespan))
    offset_mag *= age_factor
    offset_mag = min(offset_mag, cluster_radius - 3)
    x = center_x + math.cos(angle) * offset_mag
    y = center_y + math.sin(angle) * offset_mag
    return x, y, offset_mag


def compute_species_connections(layout):
    connections = []
    for species_id, entry in layout.items():
        species = entry["species"]
        if species.parent_id and species.parent_id in layout:
            parent_center = layout[species.parent_id]["center"]
            connections.append((parent_center, entry["center"], species.color))
    return connections


def compute_phylogeny_render(layout):
    connections = compute_species_connections(layout)
    return {
        "normal_connections": connections,
        "condensed_segments": [],
        "suppressed_species": set(),
    }


def demo_evolution(steps=GENERATIONS, log_interval=5):
    world = World(initial_population=INITIAL_POP_SIZE, target_population=TARGET_POP_SIZE)
    print(
        f"Initial state → tick={world.tick} population={len(world.population)} "
        f"species={len(world.registry.species)} pollinators={len(world.pollinators)}"
    )

    for _ in range(steps):
        state = world.step()
        if (
            state["tick"] == 1
            or state["tick"] == steps
            or state["tick"] % log_interval == 0
        ):
            print(
                f"Tick {state['tick']}: population={len(state['population'])} "
                f"species={state['species_count']} births={len(state['births'])} "
                f"deaths={len(state['deaths'])} pollination_events={len(state['pollination_events'])}"
            )

    print("\nFinal species snapshot:")
    for species in world.registry.species:
        print(
            f"  {species.id} parent={species.parent_id} members={len(species.members)} "
            f"rep={species.representative}"
        )

    return world


if __name__ == "__main__":  # pragma: no cover
    demo_evolution()
