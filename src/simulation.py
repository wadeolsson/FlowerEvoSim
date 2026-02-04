"""
Flower Evolution Simulator - Core Simulation
Physics-driven plant-pollinator coevolution with realistic metabolism.
"""

import random
import math
import colorsys
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict

from .resources import Resources, PlantReserves
from .soil import SoilGrid, SoilCell
from .weather import Weather, Climate, CLIMATES
from .genome import PlantGenome, DecodedTraits, GENE_DEFINITIONS
from .plant import Plant, Flower, Seed, LifeStage
from .metabolism import run_metabolism_tick
from .reproduction import (
    run_reproduction_tick, get_flower_for_pollinator,
    pollinator_visit, germinate_seed
)


# =============================================================================
# CONFIGURATION
# =============================================================================

# World (in meters for physical accuracy)
WORLD_WIDTH = 60.0   # meters - expanded for more spatial structure
WORLD_HEIGHT = 15.0  # meters
SOIL_CELL_SIZE = 0.5 # meters per soil cell

# Display scaling (pixels per meter)
DISPLAY_SCALE = 50

# Population
INITIAL_PLANTS = 30
INITIAL_POLLINATORS = 18
MAX_PLANTS = 500  # Increased for 3x larger world (60m vs 20m)
MAX_POLLINATORS = 300

# Genetics
MUTATION_RATE = 0.1
MUTATION_STRENGTH = 0.08

# Pollinator settings (pollinators live ~1/3 as long as plants, move faster)
POLLINATOR_LIFESPAN = 300  # Shorter lived than plants
POLLINATOR_SPEED = 0.25  # meters per tick (faster foraging)
POLLINATOR_VISION = 5.0  # meters
POLLINATOR_ENERGY_COST = 0.10  # Moderate metabolism
POLLINATOR_REPRODUCE_THRESHOLD = 35.0  # Reproduce faster

# Speciation
SPECIATION_THRESHOLD = 0.08  # Lower threshold = easier speciation (typical diversity ~0.06-0.10)


# =============================================================================
# POLLINATOR GENOME & ENTITY
# =============================================================================

@dataclass
class PollinatorGenome:
    """Pollinator preferences and physiology."""
    # Vision system (what wavelengths can it see)
    uv_sensitivity: float = 0.8     # UV vision (most insects have this)
    blue_sensitivity: float = 0.7
    green_sensitivity: float = 0.6
    red_sensitivity: float = 0.2    # Most insects can't see red well

    # Vision cone parameters
    vision_range: float = 0.6       # How far can see (0-1, scaled to meters)
    vision_cone_width: float = 0.5  # Width of vision cone (0=narrow, 1=wide, radians)
    turn_rate: float = 0.5          # How fast can turn (0-1)

    # Preferences
    preferred_reward: float = 0.5   # Nectar preference
    size_preference: float = 0.5    # Preferred flower size

    # Physiology
    body_size: float = 0.5          # Affects energy needs and flight
    tongue_length: float = 0.5      # Access to deep flowers
    speed: float = 0.5
    efficiency: float = 0.5         # Energy extraction efficiency

    # Learning/memory (simplified)
    learning_rate: float = 0.5      # How fast it learns flower quality

    def copy(self) -> "PollinatorGenome":
        return PollinatorGenome(
            uv_sensitivity=self.uv_sensitivity,
            blue_sensitivity=self.blue_sensitivity,
            green_sensitivity=self.green_sensitivity,
            red_sensitivity=self.red_sensitivity,
            vision_range=self.vision_range,
            vision_cone_width=self.vision_cone_width,
            turn_rate=self.turn_rate,
            preferred_reward=self.preferred_reward,
            size_preference=self.size_preference,
            body_size=self.body_size,
            tongue_length=self.tongue_length,
            speed=self.speed,
            efficiency=self.efficiency,
            learning_rate=self.learning_rate,
        )

    def mutate(self) -> "PollinatorGenome":
        new = self.copy()
        for attr in ['uv_sensitivity', 'blue_sensitivity', 'green_sensitivity',
                     'red_sensitivity', 'vision_range', 'vision_cone_width', 'turn_rate',
                     'preferred_reward', 'size_preference',
                     'body_size', 'tongue_length', 'speed', 'efficiency', 'learning_rate']:
            if random.random() < MUTATION_RATE:
                current = getattr(new, attr)
                delta = random.gauss(0, MUTATION_STRENGTH)
                setattr(new, attr, max(0.05, min(1.0, current + delta)))
        return new

    def can_see_flower(self, plant: Plant) -> float:
        """Calculate how visible a flower is to this pollinator."""
        if not plant.flowers:
            return 0.0

        # Get flower color
        color = plant.traits.get_color_with_uv()
        uv, blue, green, red = color

        # Dot product of vision × color (how well colors match what we see)
        visibility = (
            self.uv_sensitivity * uv +
            self.blue_sensitivity * blue +
            self.green_sensitivity * green +
            self.red_sensitivity * red
        )

        # Size affects visibility
        size_factor = plant.traits.flower_display_area * 100

        return visibility * size_factor

    def can_access_flower(self, plant: Plant) -> bool:
        """Check if pollinator can physically access the flower (tongue length vs tube depth)."""
        tube_depth = plant.traits.tube_depth
        tongue = self.tongue_length * 0.03  # Max 3cm tongue

        return tongue >= tube_depth * 0.8  # Need 80% of tube depth

    def attraction_to(self, plant: Plant) -> float:
        """
        Overall attraction to a plant.
        Strong color preference creates reproductive isolation between flower types.
        """
        if not plant.flowers:
            return 0.0

        # Can we see it?
        visibility = self.can_see_flower(plant)
        if visibility <= 0:
            return 0.0

        # Can we access it?
        if not self.can_access_flower(plant):
            return visibility * 0.1  # Might try anyway

        # What's the expected reward?
        reward = plant.get_attractiveness()

        # Strong preference for flowers that match pollinator vision
        # This drives speciation as pollinators specialize on different colors
        return visibility * 0.6 + reward * 0.4  # Increased visibility weight (was 0.3/0.7)


@dataclass
class Pollinator:
    """A pollinator entity."""
    id: int
    genome: PollinatorGenome
    x: float
    y: float
    energy: float = 80.0
    age: int = 0
    alive: bool = True

    # Direction and vision
    facing_angle: float = 0.0  # Radians, 0 = right, π/2 = up, etc.

    # Pollen carrying
    carrying_pollen: Optional[PlantGenome] = None
    pollen_source_id: Optional[int] = None

    # Seed carrying (for dispersal)
    carrying_seeds: List[Seed] = field(default_factory=list)

    # Behavior
    target_plant: Optional[Plant] = None
    last_reward: float = 0.0

    # Memory (flower quality learning)
    flower_memories: Dict[int, float] = field(default_factory=dict)

    @property
    def speed(self) -> float:
        # Smaller pollinators are faster
        size_factor = 1.5 - self.genome.body_size * 0.5
        return POLLINATOR_SPEED * (0.5 + self.genome.speed) * size_factor

    @property
    def metabolic_cost(self) -> float:
        # Larger pollinators need more energy
        return POLLINATOR_ENERGY_COST * (0.7 + self.genome.body_size * 0.6)

    @property
    def vision_range_meters(self) -> float:
        """Actual vision range in meters based on genes."""
        # Scale from gene value (0-1) to 2-8 meters
        return 2.0 + self.genome.vision_range * 6.0

    def is_in_vision_cone(self, px: float, py: float) -> bool:
        """Check if a point is within the pollinator's vision cone."""
        # Vector to plant
        dx = px - self.x
        dy = py - self.y
        dist = math.sqrt(dx*dx + dy*dy)

        # Out of range?
        if dist > self.vision_range_meters:
            return False

        # Angle to plant
        angle_to_plant = math.atan2(dy, dx)

        # Angle difference from facing direction
        angle_diff = abs(angle_to_plant - self.facing_angle)
        # Normalize to [-π, π]
        while angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        angle_diff = abs(angle_diff)

        # Vision cone half-width (radians)
        # Gene value 0-1 maps to π/6 (30°) to π (180°)
        half_cone = math.pi / 6 + self.genome.vision_cone_width * (5 * math.pi / 6)

        return angle_diff <= half_cone

    def tick(self, plants: List[Plant]) -> Optional["Pollinator"]:
        """Advance one tick."""
        if not self.alive:
            return None

        self.age += 1
        self.energy -= self.metabolic_cost

        # Death
        if self.age >= POLLINATOR_LIFESPAN or self.energy <= 0:
            self.alive = False
            return None

        # Find target if none
        if self.target_plant is None or not self.target_plant.alive:
            self.target_plant = self._find_target(plants)

        # Move toward target or wander
        if self.target_plant:
            self._move_toward(self.target_plant.position[0], self.target_plant.position[1])

            # Check if reached
            dx = self.x - self.target_plant.position[0]
            dy = self.y - self.target_plant.position[1]
            dist = math.sqrt(dx*dx + dy*dy)

            if dist < 0.1:  # 10cm
                self._visit_plant(self.target_plant)
                self.target_plant = None
        else:
            self._wander()

        # Reproduction
        if self.energy >= POLLINATOR_REPRODUCE_THRESHOLD:
            return self._reproduce()

        return None

    def _find_target(self, plants: List[Plant]) -> Optional[Plant]:
        """Find best plant to visit using vision cone."""
        candidates = []

        for plant in plants:
            if not plant.alive or not plant.flowers:
                continue

            px, py = plant.position
            dx = px - self.x
            dy = py - self.y
            dist = math.sqrt(dx*dx + dy*dy)

            # Check if in vision cone
            if not self.is_in_vision_cone(px, py):
                continue

            # Calculate attraction
            attraction = self.genome.attraction_to(plant)

            # Memory modifier - learned good vs bad flowers
            if plant.id in self.flower_memories:
                memory = self.flower_memories[plant.id]
                if memory < 0:
                    # Negative memory → avoid cheaters!
                    attraction *= max(0.1, 0.5 + memory)  # Strong penalty
                else:
                    # Positive memory → prefer honest plants
                    attraction *= (0.5 + memory * 1.5)  # Strong bonus

            # Distance penalty
            score = attraction * (1 - dist / self.vision_range_meters * 0.5)

            if score > 0.01:  # Very low scores count as rejection
                candidates.append((plant, score))

        if not candidates:
            return None

        # Weighted random
        total = sum(s for _, s in candidates)
        if total <= 0:
            return random.choice(candidates)[0]

        r = random.random() * total
        cumsum = 0
        for plant, score in candidates:
            cumsum += score
            if cumsum >= r:
                return plant
        return candidates[-1][0]

    def _move_toward(self, tx: float, ty: float):
        """Move toward target with turning behavior."""
        dx = tx - self.x
        dy = ty - self.y
        dist = math.sqrt(dx*dx + dy*dy)
        if dist > 0:
            # Desired angle to target
            target_angle = math.atan2(dy, dx)

            # Turn toward target (limited by turn rate)
            angle_diff = target_angle - self.facing_angle
            # Normalize to [-π, π]
            while angle_diff > math.pi:
                angle_diff -= 2 * math.pi
            while angle_diff < -math.pi:
                angle_diff += 2 * math.pi

            # Max turn per tick based on gene
            max_turn = (0.1 + self.genome.turn_rate * 0.4)  # 0.1 to 0.5 radians
            turn = max(-max_turn, min(max_turn, angle_diff))
            self.facing_angle += turn

            # Move in facing direction
            move_dist = min(self.speed, dist)
            self.x += math.cos(self.facing_angle) * move_dist
            self.y += math.sin(self.facing_angle) * move_dist

    def _wander(self):
        """Random movement with gradual turning."""
        # Random turn
        max_turn = 0.3  # radians
        turn = random.uniform(-max_turn, max_turn)
        self.facing_angle += turn

        # Move in facing direction
        self.x += math.cos(self.facing_angle) * self.speed * 0.5
        self.y += math.sin(self.facing_angle) * self.speed * 0.5

        # Clamp
        self.x = max(0.5, min(WORLD_WIDTH - 0.5, self.x))
        self.y = max(0.5, min(WORLD_HEIGHT - 0.5, self.y))

    def _visit_plant(self, plant: Plant):
        """Visit a plant - collect nectar, transfer pollen, and potentially pick up/drop seeds."""
        # Drop any carried seeds here (seed dispersal!)
        if self.carrying_seeds:
            for seed in self.carrying_seeds:
                # Seeds drop at plant position with small random offset
                offset_x = random.uniform(-0.2, 0.2)
                offset_y = random.uniform(-0.2, 0.2)
                seed.position = (plant.position[0] + offset_x, plant.position[1] + offset_y)
            self.carrying_seeds.clear()

        # Find an attractive flower
        flower_info = get_flower_for_pollinator(plant)
        if flower_info is None:
            return

        flower_idx, flower = flower_info

        # Visit the flower
        result = pollinator_visit(plant, flower_idx, self.carrying_pollen)

        # Collect nectar (energy gain)
        # Nectar is very energy-dense for insects
        nectar = result['nectar_collected']
        energy_gain = nectar * 50.0 * self.genome.efficiency

        # Amino acids bonus
        aa_bonus = flower.nectar_amino_acids * 10.0
        energy_gain += aa_bonus

        self.energy += energy_gain
        self.energy = min(self.energy, 100.0)

        # Update memory - strong learning from cheaters vs honest plants
        # High nectar → positive memory, low/no nectar → strong negative memory
        if nectar > 0.3:
            # Good experience - remember this plant!
            memory_value = min(1.0, nectar * 2.5)
        elif nectar < 0.1:
            # Cheater plant! - strong negative memory
            memory_value = -0.5
        else:
            # Mediocre reward
            memory_value = nectar * 1.5

        # Update with learning rate
        old_memory = self.flower_memories.get(plant.id, 0.0)
        new_memory = old_memory * (1 - self.genome.learning_rate) + memory_value * self.genome.learning_rate
        self.flower_memories[plant.id] = max(-1.0, min(1.0, new_memory))
        self.last_reward = nectar

        # Pick up pollen
        if result['pollen_taken'] > 0:
            self.carrying_pollen = plant.genome
            self.pollen_source_id = plant.id

        # Pick up seeds (if plant has mature seeds with adhesion)
        if plant.seeds:
            for seed in list(plant.seeds):  # Copy list since we might remove
                # Check seed adhesion trait
                seed_traits = DecodedTraits.from_genome(seed.genome)
                adhesion_chance = seed_traits.seed_adhesion

                # Random chance based on adhesion gene
                if random.random() < adhesion_chance:
                    # Seed sticks to pollinator!
                    self.carrying_seeds.append(seed)
                    plant.seeds.remove(seed)

                    # Limit to carrying 3 seeds max
                    if len(self.carrying_seeds) >= 3:
                        break

    def _reproduce(self) -> "Pollinator":
        """Create offspring."""
        self.energy -= POLLINATOR_REPRODUCE_THRESHOLD * 0.6

        child_genome = self.genome.mutate()

        angle = random.uniform(0, 2 * math.pi)
        child = Pollinator(
            id=-1,  # Will be assigned by world
            genome=child_genome,
            x=self.x + math.cos(angle) * 0.3,
            y=self.y + math.sin(angle) * 0.3,
            energy=30.0,
            facing_angle=random.uniform(0, 2 * math.pi),  # Random initial direction
        )
        return child

    def drop_seeds(self) -> List[Seed]:
        """Drop all carried seeds (called when pollinator dies)."""
        seeds = self.carrying_seeds.copy()
        # Set seed positions to where pollinator died
        for seed in seeds:
            seed.position = (self.x, self.y)
        self.carrying_seeds.clear()
        return seeds


# =============================================================================
# SPECIES TRACKING
# =============================================================================

@dataclass
class Species:
    id: int
    representative_genome: PlantGenome
    color: Tuple[int, int, int]
    parent_id: Optional[int] = None
    created_tick: int = 0
    member_count: int = 0
    total_ever: int = 0
    extinct_tick: Optional[int] = None  # When species went extinct (None if still alive)


class SpeciesTracker:
    """Tracks species and phylogeny."""

    def __init__(self):
        self.species: Dict[int, Species] = {}
        self.next_id = 1
        self.current_tick = 0

    def assign_species(self, plant: Plant) -> int:
        """Assign a plant to a species."""
        if not self.species:
            return self._create_species(plant.genome, None)

        # Find closest
        best_species = None
        best_distance = float('inf')

        for species in self.species.values():
            dist = plant.genome.genetic_distance(species.representative_genome)
            if dist < best_distance:
                best_distance = dist
                best_species = species

        if best_distance > SPECIATION_THRESHOLD:
            parent_id = best_species.id if best_species else None
            return self._create_species(plant.genome, parent_id)

        return best_species.id

    def _create_species(self, genome: PlantGenome, parent_id: Optional[int]) -> int:
        species_id = self.next_id
        self.next_id += 1

        # Golden ratio color spread
        hue = (species_id * 0.618033988749895) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.7, 0.9)
        color = (int(r * 255), int(g * 255), int(b * 255))

        species = Species(
            id=species_id,
            representative_genome=genome.copy(),
            color=color,
            parent_id=parent_id,
            created_tick=self.current_tick,
        )
        self.species[species_id] = species
        return species_id

    def update_counts(self, plants: List[Plant]):
        """Update member counts and track extinctions."""
        for species in self.species.values():
            species.member_count = 0

        for plant in plants:
            if plant.alive and hasattr(plant, 'species_id') and plant.species_id in self.species:
                self.species[plant.species_id].member_count += 1
                self.species[plant.species_id].total_ever += 1

        # Mark extinctions
        for species in self.species.values():
            if species.member_count == 0 and species.extinct_tick is None:
                species.extinct_tick = self.current_tick

    def get_phylogeny(self) -> List[Tuple[int, Optional[int], int, Optional[int], int]]:
        """
        Get phylogenetic tree data.
        Returns list of (species_id, parent_id, birth_tick, death_tick, total_members).
        """
        tree = []
        for species in self.species.values():
            tree.append((
                species.id,
                species.parent_id,
                species.created_tick,
                species.extinct_tick,
                species.total_ever
            ))
        return tree

    def get_living_species_count(self) -> int:
        """Count currently living species."""
        return sum(1 for s in self.species.values() if s.member_count > 0)


# =============================================================================
# WORLD
# =============================================================================

class World:
    """The simulation world with physics-based metabolism."""

    def __init__(self, climate_name: str = 'temperate'):
        # Environment
        climate = CLIMATES.get(climate_name, CLIMATES['temperate'])
        self.weather = climate.create_weather()

        # Soil grid
        soil_width = int(WORLD_WIDTH / SOIL_CELL_SIZE)
        soil_height = int(WORLD_HEIGHT / SOIL_CELL_SIZE)
        self.soil = SoilGrid(width=soil_width, height=soil_height, cell_size=SOIL_CELL_SIZE)

        # Entities
        self.plants: List[Plant] = []
        self.pollinators: List[Pollinator] = []
        self.seeds: List[Seed] = []

        # Tracking
        self.species_tracker = SpeciesTracker()
        self.tick = 200 * 24 + 12  # Start in late spring (day ~200), noon
        self.next_plant_id = 1
        self.next_pollinator_id = 1

        # Statistics
        self.births = 0
        self.deaths = 0
        self.germinations = 0

        # Performance optimization - cached values
        self._cached_root_competition = {}
        self._root_competition_dirty = True

        self._initialize()

    def _initialize(self):
        """Create initial population."""
        # Create founding plants
        for _ in range(INITIAL_PLANTS):
            x = random.uniform(1.0, WORLD_WIDTH - 1.0)
            y = random.uniform(1.0, WORLD_HEIGHT - 1.0)

            plant = Plant.create_default(self.next_plant_id, (x, y))
            # Add some initial variation
            plant.genome = plant.genome.mutate(mutation_rate=0.3, mutation_strength=0.15)
            plant.traits = DecodedTraits.from_genome(plant.genome)

            plant.species_id = self.species_tracker.assign_species(plant)
            self.plants.append(plant)
            self.next_plant_id += 1

        # Create initial pollinators
        for _ in range(INITIAL_POLLINATORS):
            x = random.uniform(1.0, WORLD_WIDTH - 1.0)
            y = random.uniform(1.0, WORLD_HEIGHT - 1.0)

            genome = PollinatorGenome(
                uv_sensitivity=random.uniform(0.6, 1.0),
                blue_sensitivity=random.uniform(0.5, 0.9),
                green_sensitivity=random.uniform(0.4, 0.8),
                red_sensitivity=random.uniform(0.1, 0.4),
                vision_range=random.uniform(0.4, 0.8),
                vision_cone_width=random.uniform(0.3, 0.7),
                turn_rate=random.uniform(0.3, 0.7),
                preferred_reward=random.uniform(0.3, 0.7),
                size_preference=random.uniform(0.3, 0.7),
                body_size=random.uniform(0.3, 0.7),
                tongue_length=random.uniform(0.3, 0.7),
                speed=random.uniform(0.4, 0.7),
                efficiency=random.uniform(0.4, 0.7),
                learning_rate=random.uniform(0.3, 0.7),
            )

            pollinator = Pollinator(
                id=self.next_pollinator_id,
                genome=genome,
                x=x,
                y=y,
                facing_angle=random.uniform(0, 2 * math.pi),
            )
            self.pollinators.append(pollinator)
            self.next_pollinator_id += 1

    def step(self) -> dict:
        """Advance simulation by one tick."""
        self.tick += 1
        self.species_tracker.current_tick = self.tick
        self.births = 0
        self.deaths = 0
        self.germinations = 0

        # Update weather
        self.weather.update(self.tick)

        # Update soil (less frequently for performance)
        if self.tick % 3 == 0:
            self.soil.update(self.weather)

        # Get light level
        light = self.weather.light_intensity

        # Calculate root competition less frequently for performance
        # Only recalculate every 5 ticks (plants don't move, so competition is stable)
        if self.tick % 5 == 0 or self._root_competition_dirty:
            self._cached_root_competition = self._calculate_root_competition()
            self._root_competition_dirty = False

        root_competition_map = self._cached_root_competition

        # Update plants
        for plant in self.plants:
            if not plant.alive:
                continue

            # Get soil cells in root zone
            root_x, root_y, root_radius = plant.get_root_zone()
            soil_cells = self.soil.get_cells_in_radius(root_x, root_y, root_radius)

            # Calculate light (with shading)
            plant_light = plant.get_light_at_height(light, self.plants)

            # Get root competition factor for this plant
            root_competition = root_competition_map.get(plant.id, 1.0)

            # Run metabolism with competition
            result = run_metabolism_tick(plant, soil_cells, plant_light, self.weather, root_competition)

            if result['death']:
                self.deaths += 1
                # Return nutrients to soil
                self._return_to_soil(plant)

            # Seedling shade death - seedlings need minimum light based on genes
            # But only check after they've had some time to establish
            if plant.alive and plant.stage == LifeStage.SEEDLING and plant.age > 10:
                min_light = plant.traits.seedling_shade_tolerance
                if plant_light < min_light:
                    plant.light_stress += 0.12  # Moderate accumulation
                    if plant.light_stress > 1.0:  # Die if too stressed
                        plant.die("shade_death")
                        self.deaths += 1
                        self._return_to_soil(plant)
                else:
                    # Recover from stress if light improves
                    plant.light_stress = max(0.0, plant.light_stress - 0.04)

            # Run reproduction
            if plant.alive:
                repro_result = run_reproduction_tick(plant)

                # Collect seeds
                for seed in plant.seeds:
                    if seed not in self.seeds:
                        self.seeds.append(seed)

        # Remove dead plants
        old_plant_count = len(self.plants)
        self.plants = [p for p in self.plants if p.alive]
        if len(self.plants) != old_plant_count:
            self._root_competition_dirty = True

        # Germinate seeds
        new_plants = []
        remaining_seeds = []

        for seed in self.seeds:
            if len(self.plants) + len(new_plants) >= MAX_PLANTS:
                remaining_seeds.append(seed)
                continue

            # Get soil water at seed position
            if seed.position:
                cell = self.soil.get_cell_at(seed.position[0], seed.position[1])
                water = cell.water / cell.water_capacity if cell else 0.5

                # Calculate light at seed position (ground level)
                # Create a temporary "seed plant" to calculate shading
                seed_light = light
                for plant in self.plants:
                    if not plant.alive:
                        continue
                    dx = seed.position[0] - plant.position[0]
                    dy = seed.position[1] - plant.position[1]
                    dist = math.sqrt(dx*dx + dy*dy)
                    canopy_r = plant.get_canopy_radius()
                    if canopy_r > 0 and dist < canopy_r:
                        # Seed is under this plant's canopy
                        shade = (1.0 - dist/canopy_r) * min(1.0, plant.current_leaf_area * 2)
                        seed_light *= (1.0 - shade * 0.8)
            else:
                water = 0.5
                seed_light = light

            # Try germination with light requirement
            new_plant = germinate_seed(seed, self.weather.temperature, water, self.next_plant_id, seed_light)

            if new_plant:
                new_plant.species_id = self.species_tracker.assign_species(new_plant)
                new_plants.append(new_plant)
                self.next_plant_id += 1
                self.germinations += 1
                self.births += 1
            else:
                # Seed ages and may die
                seed.age += 1
                seed.energy -= 0.02  # Seed respiration - REDUCED (seeds are dormant, low metabolism)
                # Seeds can persist longer (genetic dormancy can be long)
                max_seed_age = 300  # Allow longer seed bank
                if seed.energy > 0 and seed.age < max_seed_age:
                    remaining_seeds.append(seed)

        self.plants.extend(new_plants)
        if new_plants:
            self._root_competition_dirty = True
        self.seeds = remaining_seeds

        # Plant rescue - REDUCED: only rescue when truly extinct
        # (Simulates seeds blowing in from surrounding areas)
        # Much less aggressive - let populations crash and potentially recover from seeds
        if len(self.plants) == 0 and len(self.seeds) == 0:
            # Complete extinction - add a single immigrant
            x = random.uniform(1.0, WORLD_WIDTH - 1.0)
            y = random.uniform(1.0, WORLD_HEIGHT - 1.0)
            immigrant = Plant.create_default(self.next_plant_id, (x, y))
            immigrant.genome = immigrant.genome.mutate(mutation_rate=0.3, mutation_strength=0.15)
            immigrant.traits = DecodedTraits.from_genome(immigrant.genome)
            immigrant.species_id = self.species_tracker.assign_species(immigrant)
            self.plants.append(immigrant)
            self.next_plant_id += 1

        # Update pollinators
        new_pollinators = []
        for pollinator in self.pollinators:
            offspring = pollinator.tick(self.plants)
            if offspring and len(self.pollinators) + len(new_pollinators) < MAX_POLLINATORS:
                offspring.id = self.next_pollinator_id
                self.next_pollinator_id += 1
                new_pollinators.append(offspring)

            # If pollinator died, drop any carried seeds
            if not pollinator.alive:
                dropped_seeds = pollinator.drop_seeds()
                self.seeds.extend(dropped_seeds)

        self.pollinators.extend(new_pollinators)
        self.pollinators = [p for p in self.pollinators if p.alive]

        # Pollinator rescue - ensure minimum viable population
        # (Simulates new pollinators arriving from surrounding areas)
        if len(self.pollinators) < 3 and len(self.plants) > 0:
            x = random.uniform(1.0, WORLD_WIDTH - 1.0)
            y = random.uniform(1.0, WORLD_HEIGHT - 1.0)
            genome = PollinatorGenome()
            immigrant = Pollinator(
                id=self.next_pollinator_id,
                genome=genome.mutate(),
                x=x,
                y=y,
                energy=60.0,
                facing_angle=random.uniform(0, 2 * math.pi),
            )
            self.pollinators.append(immigrant)
            self.next_pollinator_id += 1

        # Update species counts
        self.species_tracker.update_counts(self.plants)

        return self.get_state()

    def _calculate_root_competition(self) -> dict:
        """
        Calculate root competition factor for each plant.

        Plants with overlapping root zones compete - the more overlap,
        the lower the competition factor (less resources each gets).

        Returns dict of plant_id -> competition_factor (0-1)
        """
        competition = {}

        for plant in self.plants:
            if not plant.alive:
                continue

            root_x, root_y, root_radius = plant.get_root_zone()
            if root_radius <= 0:
                competition[plant.id] = 1.0
                continue

            # Count total root biomass in this plant's root zone
            total_root_biomass = plant.root_biomass
            competitor_count = 0

            for other in self.plants:
                if other.id == plant.id or not other.alive:
                    continue

                ox, oy, other_radius = other.get_root_zone()

                # Check overlap
                dx = root_x - ox
                dy = root_y - oy
                dist = math.sqrt(dx*dx + dy*dy)

                # Roots overlap if distance < sum of radii
                if dist < root_radius + other_radius:
                    # Calculate overlap fraction
                    overlap = 1.0 - dist / (root_radius + other_radius)
                    total_root_biomass += other.root_biomass * overlap
                    competitor_count += 1

            # Competition factor: your share of root biomass in the zone
            # More competitors = lower factor
            if total_root_biomass > 0 and competitor_count > 0:
                # Your fraction of the total
                my_fraction = plant.root_biomass / total_root_biomass
                # But also penalize crowding directly
                crowding_penalty = 1.0 / (1.0 + competitor_count * 0.3)
                competition[plant.id] = my_fraction * crowding_penalty
            else:
                competition[plant.id] = 1.0

        return competition

    def _return_to_soil(self, plant: Plant):
        """Return dead plant's nutrients to soil."""
        cell = self.soil.get_cell_at(plant.position[0], plant.position[1])
        if cell:
            cell.add_dead_matter(plant.reserves.as_resources())

    def get_state(self) -> dict:
        """Get current simulation state."""
        return {
            "tick": self.tick,
            "plants": self.plants,
            "pollinators": self.pollinators,
            "seeds": self.seeds,
            "species": self.species_tracker.species,
            "species_count": len([s for s in self.species_tracker.species.values() if s.member_count > 0]),
            "births": self.births,
            "deaths": self.deaths,
            "germinations": self.germinations,
            "weather": {
                "temperature": self.weather.temperature,
                "light": self.weather.light_intensity,
                "rainfall": self.weather.rainfall,
                "season": self.weather.season,
            },
            "soil_avg": self.soil.get_average_resources(),
        }

    def get_plant_at(self, x: float, y: float, radius: float = 0.2) -> Optional[Plant]:
        """Find plant at position."""
        for plant in self.plants:
            dx = plant.position[0] - x
            dy = plant.position[1] - y
            if math.sqrt(dx*dx + dy*dy) < radius:
                return plant
        return None


# =============================================================================
# LEGACY COMPATIBILITY (for old visualizer)
# =============================================================================

# These allow the old visualizer to work with minimal changes

@dataclass
class LegacyFlower:
    """Wrapper to make Plant compatible with old visualizer."""
    plant: Plant

    @property
    def genome(self):
        return self

    @property
    def x(self):
        return self.plant.position[0] * DISPLAY_SCALE

    @property
    def y(self):
        return self.plant.position[1] * DISPLAY_SCALE

    @property
    def alive(self):
        return self.plant.alive

    @property
    def species_id(self):
        return getattr(self.plant, 'species_id', 0)

    @property
    def display_radius(self):
        return int(4 + self.plant.traits.petal_size * 100)

    @property
    def hue(self):
        return (self.plant.traits.pigment_red + self.plant.traits.pigment_blue * 0.6) % 1.0

    @property
    def saturation(self):
        return 0.7

    @property
    def size(self):
        return self.plant.traits.petal_size * 10

    @property
    def nectar(self):
        if self.plant.flowers:
            return self.plant.flowers[0].nectar_volume
        return 0

    def rgb(self):
        return self.plant.traits.get_color_rgb()


def wrap_for_legacy(world: World) -> dict:
    """Wrap world state for legacy visualizer compatibility."""
    state = world.get_state()
    state['flowers'] = [LegacyFlower(p) for p in world.plants]
    return state
