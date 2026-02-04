"""
Plant reproduction system.

Handles nectar/pollen production, pollination, and seed creation.
"""
from __future__ import annotations
from typing import List, Optional, Tuple, TYPE_CHECKING
import random
import math

from .plant import Plant, Flower, Seed, LifeStage
from .genome import PlantGenome
from .resources import Resources

if TYPE_CHECKING:
    pass


# === CONSTANTS ===

# Nectar
NECTAR_BASE_PRODUCTION = 0.5  # Base nectar per tick (increased for pollinator sustainability)

# Pollen
POLLEN_BASE_PRODUCTION = 5  # Base pollen grains per tick
POLLEN_NITROGEN_COST = 0.002
POLLEN_PHOSPHORUS_COST = 0.001
POLLEN_SUGAR_COST = 0.005

# Seeds
SEED_SUGAR_COST = 3.0
SEED_NITROGEN_COST = 0.3
SEED_PHOSPHORUS_COST = 0.2
SEED_ENERGY_GIFT = 4.0  # Energy given to seed for germination (reduced to not favor heavy seeds too much)

# Dispersal
SEED_DISPERSAL_RADIUS = 2.0  # meters


def produce_nectar(plant: Plant):
    """
    Produce nectar in open flowers.
    Nectar costs sugar + water, optionally nitrogen for amino acids.

    Flowers continue producing nectar for a period after pollination
    to ensure adequate fertilization and attract more pollinators.
    """
    if plant.stage != LifeStage.FLOWERING:
        return

    for flower in plant.flowers:
        if not flower.open:
            continue
        # Continue producing nectar for 15 ticks after pollination
        # (helps ensure all ovules are fertilized)
        if flower.pollinated and flower.age > 20:
            continue  # Stop producing well after pollination

        # Space available
        space = flower.nectar_capacity - flower.nectar_volume
        if space <= 0.01:
            continue

        # Production rate (genetic)
        # nectar_investment gene controls mutualism honesty (0=cheater, 1=honest)
        max_production = (
            plant.traits.nectar_gland_size *
            plant.traits.nectar_refill_rate *
            plant.traits.nectar_investment *  # Cheater reduction!
            NECTAR_BASE_PRODUCTION
        )

        target = min(max_production, space)

        # Resource costs
        sugar_fraction = plant.traits.nectar_sugar_fraction
        aa_fraction = plant.traits.nectar_amino_acid_fraction

        sugar_needed = target * sugar_fraction
        water_needed = target * (1 - sugar_fraction - aa_fraction * 0.5)
        nitrogen_needed = target * aa_fraction

        # Check affordability
        can_sugar = plant.reserves.sugars / sugar_needed if sugar_needed > 0 else float('inf')
        can_water = plant.reserves.water / water_needed if water_needed > 0 else float('inf')
        can_nitrogen = plant.reserves.nitrogen / nitrogen_needed if nitrogen_needed > 0 else float('inf')

        affordable = min(1.0, can_sugar, can_water, can_nitrogen)
        production = target * affordable

        if production > 0.001:
            # Produce nectar
            flower.nectar_volume += production
            flower.nectar_sugar_content = sugar_fraction
            flower.nectar_amino_acids = aa_fraction * affordable

            # Pay costs
            plant.reserves.sugars -= production * sugar_fraction
            plant.reserves.water -= production * (1 - sugar_fraction - aa_fraction * 0.5)
            plant.reserves.draw_mineral('nitrogen', production * aa_fraction)


def produce_pollen(plant: Plant):
    """
    Produce pollen in open flowers.
    Pollen costs nitrogen + phosphorus + sugar.
    """
    if plant.stage != LifeStage.FLOWERING:
        return

    for flower in plant.flowers:
        if not flower.open:
            continue

        # Space available
        space = flower.pollen_capacity - flower.pollen_count
        if space <= 0:
            continue

        # Production rate
        max_production = (
            plant.traits.anther_size *
            plant.traits.pollen_production_rate *
            POLLEN_BASE_PRODUCTION
        )

        target = min(max_production, space)

        # Costs per grain
        sugar_cost = target * POLLEN_SUGAR_COST
        nitrogen_cost = target * POLLEN_NITROGEN_COST
        phosphorus_cost = target * POLLEN_PHOSPHORUS_COST

        # Check affordability
        can_sugar = plant.reserves.sugars / sugar_cost if sugar_cost > 0 else float('inf')
        can_nitrogen = plant.reserves.nitrogen / nitrogen_cost if nitrogen_cost > 0 else float('inf')
        can_phosphorus = plant.reserves.phosphorus / phosphorus_cost if phosphorus_cost > 0 else float('inf')

        affordable = min(1.0, can_sugar, can_nitrogen, can_phosphorus)
        production = int(target * affordable)

        if production > 0:
            # Produce pollen
            flower.pollen_count += production

            # Pay costs
            plant.reserves.sugars -= production * POLLEN_SUGAR_COST
            plant.reserves.draw_mineral('nitrogen', production * POLLEN_NITROGEN_COST)
            plant.reserves.draw_mineral('phosphorus', production * POLLEN_PHOSPHORUS_COST)


def produce_seeds(plant: Plant) -> List[Seed]:
    """
    Create seeds in pollinated flowers.
    Seeds are expensive - packed with reserves.

    Returns list of new seeds.
    """
    new_seeds = []

    for flower in plant.flowers:
        if not flower.pollinated:
            continue
        if flower.seeds_produced:
            continue
        if flower.pollen_source is None:
            continue

        # How many seeds can we make?
        potential = min(plant.traits.ovule_count, flower.pollen_received)

        # Cost per seed
        cost = Resources(
            sugars=SEED_SUGAR_COST,
            nitrogen=SEED_NITROGEN_COST,
            phosphorus=SEED_PHOSPHORUS_COST,
        )

        # Available resources (repro reserve first, then general)
        available_sugar = plant.reserves.reproductive_reserve + plant.reserves.sugars
        available_n = plant.reserves.nitrogen
        available_p = plant.reserves.phosphorus

        max_seeds = min(
            potential,
            int(available_sugar / SEED_SUGAR_COST),
            int(available_n / SEED_NITROGEN_COST),
            int(available_p / SEED_PHOSPHORUS_COST),
        )

        if max_seeds <= 0:
            continue

        # Create seeds
        for _ in range(max_seeds):
            # Create offspring genome
            offspring_genome = PlantGenome.crossover(
                plant.genome,
                flower.pollen_source
            )
            # Apply mutation
            offspring_genome = offspring_genome.mutate(
                mutation_rate=0.1,
                mutation_strength=0.05
            )

            # Dispersal position - use genetic traits for spatial structure
            # Heavy seeds fall close, light winged seeds go far
            from .genome import DecodedTraits
            seed_traits = DecodedTraits.from_genome(offspring_genome)

            # Wind dispersal calculation
            # Heavy seeds (5g) fall close (~0.5m), light seeds (0.1g) can go far (~3m)
            # Mass effect: heavier = falls faster = less horizontal distance
            mass_penalty = seed_traits.seed_mass / 5.0  # 0.1g->0.02, 5g->1.0
            mass_dispersal = 3.0 * (1.0 - mass_penalty * 0.8)  # 0.6m to 2.9m base

            # Wings allow gliding - strong effect!
            # wing_ratio 0-0.8 -> 1x-4x multiplier
            wing_multiplier = 1.0 + seed_traits.seed_wing_ratio * 4.0

            # Combined: heavy wingless seeds ~0.6m, light winged seeds ~11m
            max_dispersal = mass_dispersal * wing_multiplier
            max_dispersal = min(max_dispersal, 12.0)  # Cap at 12 meters
            max_dispersal = max(0.5, max_dispersal)  # Minimum 0.5m

            angle = random.uniform(0, 2 * math.pi)
            # Use exponential distribution - most seeds fall close, some go far
            distance = -max_dispersal * 0.4 * math.log(random.random())
            distance = min(distance, max_dispersal)
            seed_x = plant.position[0] + distance * math.cos(angle)
            seed_y = plant.position[1] + distance * math.sin(angle)

            seed = Seed(
                genome=offspring_genome,
                energy=SEED_ENERGY_GIFT,
                position=(seed_x, seed_y),
            )
            new_seeds.append(seed)
            plant.seeds.append(seed)

        # Pay costs
        total_sugar = max_seeds * SEED_SUGAR_COST
        from_repro = min(total_sugar, plant.reserves.reproductive_reserve)
        from_general = total_sugar - from_repro

        plant.reserves.reproductive_reserve -= from_repro
        plant.reserves.sugars -= from_general
        plant.reserves.draw_mineral('nitrogen', max_seeds * SEED_NITROGEN_COST)
        plant.reserves.draw_mineral('phosphorus', max_seeds * SEED_PHOSPHORUS_COST)

        flower.seeds_produced = True

    return new_seeds


def run_reproduction_tick(plant: Plant) -> dict:
    """
    Run all reproduction processes for one tick.
    """
    result = {
        'nectar_produced': False,
        'pollen_produced': False,
        'seeds_created': 0,
    }

    if not plant.alive or plant.stage != LifeStage.FLOWERING:
        return result

    # Produce nectar and pollen
    produce_nectar(plant)
    result['nectar_produced'] = True

    produce_pollen(plant)
    result['pollen_produced'] = True

    # Create seeds if pollinated
    new_seeds = produce_seeds(plant)
    result['seeds_created'] = len(new_seeds)

    return result


def get_flower_for_pollinator(plant: Plant) -> Optional[Tuple[int, Flower]]:
    """
    Get an attractive flower for a pollinator to visit.
    Returns (flower_index, flower) or None.
    """
    attractive = []

    for i, flower in enumerate(plant.flowers):
        if flower.is_attractive():
            attractive.append((i, flower))

    if not attractive:
        return None

    # Weight by reward quality
    weights = [f.get_reward_quality() for _, f in attractive]
    total = sum(weights)

    if total <= 0:
        return random.choice(attractive)

    # Weighted random choice
    r = random.uniform(0, total)
    cumsum = 0
    for (idx, flower), weight in zip(attractive, weights):
        cumsum += weight
        if r <= cumsum:
            return (idx, flower)

    return attractive[-1]


def pollinator_visit(plant: Plant, flower_idx: int, pollen_carried: Optional[PlantGenome]) -> dict:
    """
    Handle a pollinator visiting a flower.

    Returns info about the visit (nectar collected, pollen taken, pollen deposited).
    """
    result = {
        'nectar_collected': 0.0,
        'pollen_taken': 0,
        'pollen_deposited': False,
    }

    if flower_idx >= len(plant.flowers):
        return result

    flower = plant.flowers[flower_idx]

    # Collect nectar
    nectar = flower.nectar_volume
    flower.nectar_volume = 0
    result['nectar_collected'] = nectar

    # Take pollen
    pollen_to_take = min(flower.pollen_count, 20)  # Max pollen load
    flower.pollen_count -= pollen_to_take
    result['pollen_taken'] = pollen_to_take

    # Deposit pollen (if carrying)
    if pollen_carried is not None and not flower.pollinated:
        flower.pollen_received += 10  # Assume some sticks
        if flower.pollen_source is None:
            flower.pollen_source = pollen_carried
        if flower.pollen_received >= 5:
            flower.pollinated = True
        result['pollen_deposited'] = True

    return result


def germinate_seed(seed: Seed, temperature: float, water: float, plant_id: int, light: float = 1.0) -> Optional[Plant]:
    """
    Attempt to germinate a seed.
    Returns new Plant if successful, None otherwise.

    light: Light availability at seed position (0-1) - affects light-requiring seeds
    """
    seed.age += 1

    if not seed.can_germinate(temperature, water, light):
        return None

    # Germination succeeds
    seed.dormant = False

    plant = Plant.from_seed(seed, plant_id)
    return plant
