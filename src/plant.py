"""
Plant entity with organs, reserves, and state tracking.

Plants grow from seeds, develop organs, and reproduce.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, TYPE_CHECKING
from enum import Enum
import random
import math

from .genome import PlantGenome, DecodedTraits
from .resources import Resources, PlantReserves

if TYPE_CHECKING:
    from .soil import SoilGrid


class LifeStage(Enum):
    SEED = "seed"
    SEEDLING = "seedling"
    VEGETATIVE = "vegetative"
    FLOWERING = "flowering"
    SENESCENT = "senescent"
    DEAD = "dead"


@dataclass
class Flower:
    """A single flower on a plant."""
    # State
    open: bool = False
    age: int = 0
    pollinated: bool = False
    seeds_produced: bool = False

    # Resources
    nectar_volume: float = 0.0
    nectar_capacity: float = 1.0
    nectar_sugar_content: float = 0.3
    nectar_amino_acids: float = 0.0

    pollen_count: int = 0
    pollen_capacity: int = 100

    # Pollination tracking
    pollen_received: int = 0
    pollen_source: Optional[PlantGenome] = None

    def is_attractive(self) -> bool:
        """Check if flower can attract pollinators."""
        return self.open and not self.pollinated and self.nectar_volume > 0

    def get_reward_quality(self) -> float:
        """Calculate how rewarding this flower is."""
        if self.nectar_volume <= 0:
            return 0.0

        # Base reward is nectar amount
        base = self.nectar_volume

        # Amino acids make it much more attractive
        aa_bonus = 1.0 + self.nectar_amino_acids * 5.0

        return base * aa_bonus


@dataclass
class Seed:
    """A seed waiting to germinate or disperse."""
    genome: PlantGenome
    energy: float  # Starting energy for germination
    age: int = 0
    dormant: bool = True
    position: Optional[Tuple[float, float]] = None

    def can_germinate(self, temperature: float, water_available: float, light_available: float = 1.0) -> bool:
        """
        Check if conditions are right for germination.
        Uses genetic traits for dormancy and temperature requirements.
        """
        # Decode traits from genome for germination parameters
        traits = DecodedTraits.from_genome(self.genome)

        # Genetic dormancy period
        min_dormancy = int(traits.seed_dormancy)
        if self.age < min_dormancy:
            return False

        # Need minimum energy (reduced - seeds don't need much to sprout)
        if self.energy < 1.0:
            return False

        # Genetic temperature requirements
        temp_min = traits.germination_temp_min
        temp_max = traits.germination_temp_max
        if temperature < temp_min or temperature > temp_max:
            return False

        # Water requirement
        if water_available < 0.4:
            return False

        # Light requirement (some seeds need light, some are dark germinators)
        light_req = traits.germination_light_req
        if light_available < light_req:
            return False

        # Random element - not all seeds germinate even in good conditions
        # Gives variation in emergence timing
        if random.random() > 0.5:  # 50% chance per tick when conditions met
            return False

        return True


@dataclass
class Plant:
    """
    A complete plant with genome, organs, and reserves.
    """
    # Identity
    id: int
    genome: PlantGenome
    position: Tuple[float, float]

    # Decoded traits (cached)
    traits: DecodedTraits = field(default_factory=DecodedTraits)

    # Life state
    stage: LifeStage = LifeStage.SEEDLING
    age: int = 0
    alive: bool = True

    # Resource reserves
    reserves: PlantReserves = field(default_factory=PlantReserves)

    # Organ sizes (grow over time toward genetic potential)
    root_biomass: float = 0.1
    stem_biomass: float = 0.1
    leaf_biomass: float = 0.1
    flower_biomass: float = 0.0

    # Current dimensions (derived from biomass + genes)
    current_height: float = 0.05
    current_root_depth: float = 0.05
    current_root_spread: float = 0.05
    current_leaf_area: float = 0.01

    # Flowers (develop during flowering stage)
    flowers: List[Flower] = field(default_factory=list)
    max_flowers: int = 7  # Moderate amount

    # Seeds produced
    seeds: List[Seed] = field(default_factory=list)

    # Stress tracking
    water_stress: float = 0.0
    nutrient_stress: float = 0.0
    light_stress: float = 0.0
    temperature_stress: float = 0.0

    # Death tracking
    death_cause: Optional[str] = None

    # Performance caching
    _cached_root_zone: Optional[Tuple[float, float, float]] = None
    _root_zone_dirty: bool = True

    def __post_init__(self):
        # Decode traits from genome
        self.traits = DecodedTraits.from_genome(self.genome)

        # Initialize reserves based on genes
        self._init_reserves()

    def _init_reserves(self):
        """Initialize reserve capacities based on initial biomass."""
        total_biomass = self.get_total_biomass()
        self.reserves.update_capacities(total_biomass, {
            'energy_storage_capacity': 1.0  # Could be gene-based
        })

    @staticmethod
    def from_seed(seed: Seed, plant_id: int) -> Plant:
        """Create a new plant from a germinating seed."""
        plant = Plant(
            id=plant_id,
            genome=seed.genome,
            position=seed.position or (0, 0),
            stage=LifeStage.SEEDLING,
            age=0,
        )

        # Transfer seed energy to reserves
        plant.reserves.sugars = seed.energy * 0.8

        # Seeds germinate in moist soil - start with good water
        plant.reserves.water = plant.reserves.water_capacity * 0.7

        # Seeds contain stored nutrients for initial growth
        plant.reserves.nitrogen = plant.reserves.mineral_capacity * 0.3
        plant.reserves.phosphorus = plant.reserves.mineral_capacity * 0.2
        plant.reserves.potassium = plant.reserves.mineral_capacity * 0.15

        return plant

    @staticmethod
    def create_random(plant_id: int, position: Tuple[float, float]) -> Plant:
        """Create a plant with random genome."""
        return Plant(
            id=plant_id,
            genome=PlantGenome.random(),
            position=position,
        )

    @staticmethod
    def create_default(plant_id: int, position: Tuple[float, float]) -> Plant:
        """Create a plant with default genome."""
        plant = Plant(
            id=plant_id,
            genome=PlantGenome.default(),
            position=position,
        )
        # Give starting resources (fill to capacity)
        plant.reserves.sugars = plant.reserves.sugar_capacity
        plant.reserves.water = plant.reserves.water_capacity
        plant.reserves.nitrogen = plant.reserves.mineral_capacity * 0.8
        plant.reserves.phosphorus = plant.reserves.mineral_capacity * 0.5
        plant.reserves.potassium = plant.reserves.mineral_capacity * 0.4
        return plant

    def get_total_biomass(self) -> float:
        """Calculate total plant biomass."""
        return (self.root_biomass + self.stem_biomass +
                self.leaf_biomass + self.flower_biomass)

    def get_canopy_radius(self) -> float:
        """Calculate canopy radius for shading calculations."""
        # Approximate: based on leaf area and height
        if self.current_leaf_area <= 0:
            return 0.0
        return math.sqrt(self.current_leaf_area / math.pi) * 1.5

    def get_root_zone(self) -> Tuple[float, float, float]:
        """Get root zone as (center_x, center_y, radius) - cached for performance."""
        if self._root_zone_dirty or self._cached_root_zone is None:
            self._cached_root_zone = (self.position[0], self.position[1], self.current_root_spread)
            self._root_zone_dirty = False
        return self._cached_root_zone

    def update_dimensions(self):
        """Update physical dimensions based on biomass and genes."""
        # Height grows with stem biomass up to genetic max
        max_height = self.traits.stem_height
        self.current_height = max_height * (1 - math.exp(-self.stem_biomass * 2))

        # Root depth grows with root biomass
        max_depth = self.traits.root_depth
        self.current_root_depth = max_depth * (1 - math.exp(-self.root_biomass * 2))

        # Root spread
        max_spread = self.traits.root_spread
        self.current_root_spread = max_spread * (1 - math.exp(-self.root_biomass * 1.5))

        # Leaf area
        max_leaf_area = self.traits.total_leaf_area
        self.current_leaf_area = max_leaf_area * (1 - math.exp(-self.leaf_biomass * 3))

        # Update reserve capacities
        self.reserves.update_capacities(self.get_total_biomass(), {})

        # Mark cached values as dirty
        self._root_zone_dirty = True

    def can_flower(self) -> bool:
        """Check if plant can start flowering."""
        if self.stage not in (LifeStage.VEGETATIVE, LifeStage.FLOWERING):
            return False

        # Need sufficient reserves (excluding reproductive which is output, not input)
        fill_levels = self.reserves.get_fill_levels()
        # Only check input reserves: water, sugars, nitrogen, phosphorus, potassium
        input_reserves = ['water', 'sugars', 'nitrogen', 'phosphorus', 'potassium']
        avg_fill = sum(fill_levels[k] for k in input_reserves) / len(input_reserves)

        return avg_fill >= self.traits.reproduction_threshold

    def create_flower(self) -> Optional[Flower]:
        """Create a new flower if possible."""
        if len(self.flowers) >= self.max_flowers:
            return None

        flower = Flower(
            open=False,
            nectar_capacity=self.traits.nectar_gland_size * 2.0,
            pollen_capacity=int(self.traits.anther_size * 100),
        )
        self.flowers.append(flower)
        self.stage = LifeStage.FLOWERING
        return flower

    def update_flowers(self):
        """Age flowers and handle lifecycle."""
        for flower in self.flowers:
            flower.age += 1

            # Open after a few ticks
            if not flower.open and flower.age >= 3:
                flower.open = True

            # Wilt after being pollinated or too old
            if flower.age > 50 or (flower.pollinated and flower.age > 20):
                if not flower.seeds_produced and flower.pollinated:
                    # Time to make seeds
                    pass  # Handled in reproduction.py

    def receive_pollen(self, flower_idx: int, pollen_genome: PlantGenome, amount: int = 1):
        """Receive pollen on a flower."""
        if flower_idx >= len(self.flowers):
            return

        flower = self.flowers[flower_idx]
        if flower.pollinated:
            return  # Already pollinated

        flower.pollen_received += amount
        if flower.pollen_source is None:
            flower.pollen_source = pollen_genome

        # Pollination success
        if flower.pollen_received >= 5:  # Need minimum pollen
            flower.pollinated = True

    def get_light_at_height(self, world_light: float, nearby_plants: List['Plant']) -> float:
        """
        Calculate light available considering shading from taller plants.

        Uses Beer-Lambert law for light extinction through canopy.
        Stronger competition: dense canopies can block nearly all light.
        """
        shade_factor = 1.0

        # Maximum distance to check for shading (optimization)
        max_shade_dist = 2.0  # meters - only nearby plants can shade us

        for other in nearby_plants:
            if other.id == self.id:
                continue
            if not other.alive:
                continue
            if other.current_height <= self.current_height:
                continue  # Only taller plants shade us

            # Quick distance check first (optimization)
            dx = self.position[0] - other.position[0]
            dy = self.position[1] - other.position[1]
            dist_sq = dx*dx + dy*dy

            if dist_sq > max_shade_dist * max_shade_dist:
                continue

            dist = math.sqrt(dist_sq)

            canopy_radius = other.get_canopy_radius()
            if canopy_radius <= 0 or dist > canopy_radius * 1.5:
                continue

            # Height difference affects shading (taller = more shade)
            height_diff = other.current_height - self.current_height
            height_factor = min(1.0, height_diff / 0.5)  # Full shade if 0.5m+ taller

            # Calculate overlap (how much of our canopy is under theirs)
            if dist < canopy_radius:
                overlap = 1.0 - (dist / canopy_radius) ** 2  # Quadratic falloff
            else:
                # Partial overlap at edges
                overlap = max(0, 1.0 - ((dist - canopy_radius) / (canopy_radius * 0.5)))

            # Leaf area index (LAI) - denser leaves = more shade
            if canopy_radius > 0:
                lai = other.current_leaf_area / (math.pi * canopy_radius**2)
            else:
                lai = 0

            # Beer-Lambert extinction: I = I0 * e^(-k * LAI)
            # k = extinction coefficient (0.5-0.8 typical for plants)
            extinction_coef = 0.7
            light_transmission = math.exp(-extinction_coef * lai * 3.0)  # Amplify LAI effect

            # Combine factors
            shade = overlap * height_factor * (1.0 - light_transmission)
            shade_factor *= (1.0 - shade)

        # NO minimum light floor - plants CAN die in deep shade
        # This creates real competition for light
        return world_light * shade_factor

    def check_death(self) -> Optional[str]:
        """Check if plant should die. Returns death cause or None."""
        # Already dead
        if not self.alive:
            return self.death_cause

        # Starvation
        if self.reserves.sugar_debt > 10.0:
            return "starvation"

        # Desiccation
        if self.reserves.wilting_ticks > 5:
            return "desiccation"

        # Severe nutrient deficiency
        if self.reserves.nitrogen_deficiency_ticks > 20:
            return "nutrient_deficiency"

        # Old age (simplified)
        max_age = 500 + random.randint(-50, 50)
        if self.age > max_age:
            return "senescence"

        return None

    def die(self, cause: str):
        """Kill the plant."""
        self.alive = False
        self.death_cause = cause
        self.stage = LifeStage.DEAD

    def get_status(self) -> dict:
        """Get current status for display/debugging."""
        return {
            'id': self.id,
            'stage': self.stage.value,
            'age': self.age,
            'alive': self.alive,
            'position': self.position,
            'height': self.current_height,
            'biomass': self.get_total_biomass(),
            'reserves': self.reserves.get_fill_levels(),
            'flowers': len(self.flowers),
            'seeds': len(self.seeds),
            'stress': {
                'water': self.water_stress,
                'nutrient': self.nutrient_stress,
                'light': self.light_stress,
            }
        }

    def get_attractiveness(self) -> float:
        """Calculate how attractive this plant is to pollinators."""
        if not self.flowers:
            return 0.0

        total = 0.0
        for flower in self.flowers:
            if flower.is_attractive():
                # Color visibility (larger display = more visible)
                display = self.traits.flower_display_area

                # Nectar reward
                reward = flower.get_reward_quality()

                total += display * 10 + reward

        return total
