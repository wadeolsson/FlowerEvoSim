"""
Metabolic processes for plants.

All the physics-driven resource transformations:
- Photosynthesis
- Nutrient uptake
- Growth
- Maintenance/respiration
- Stress responses
"""
from __future__ import annotations
from typing import List, TYPE_CHECKING
import math

from .resources import Resources
from .plant import Plant, LifeStage

if TYPE_CHECKING:
    from .soil import SoilGrid, SoilCell
    from .weather import Weather


# === PHYSICAL CONSTANTS ===

# Photosynthesis
BASE_PHOTOSYNTHESIS_RATE = 15.0  # Base sugar production per unit light × leaf area
WATER_PER_CO2 = 0.0005  # Water consumed per CO2 fixed (relative units)
CO2_AMBIENT = 400.0  # Ambient CO2 ppm

# Respiration
BASE_RESPIRATION_RATE = 0.001  # Fraction of biomass respired per tick
Q10 = 2.0  # Respiration doubles per 10°C
REFERENCE_TEMP = 20.0  # Reference temperature for Q10

# Growth costs (resources per unit biomass growth)
GROWTH_COSTS = {
    'root': Resources(sugars=0.3, nitrogen=0.03, phosphorus=0.02, water=0.2),
    'stem': Resources(sugars=0.4, nitrogen=0.02, phosphorus=0.01, water=0.1),
    'leaf': Resources(sugars=0.2, nitrogen=0.05, phosphorus=0.02, water=0.1),
    'flower': Resources(sugars=0.15, nitrogen=0.04, phosphorus=0.03, water=0.05),
}

MAX_GROWTH_PER_TICK = {
    'root': 0.05,
    'stem': 0.04,
    'leaf': 0.06,
    'flower': 0.03,
}

# Uptake
MICHAELIS_CONSTANTS = {
    'nitrogen': 0.5,
    'phosphorus': 0.1,
    'potassium': 0.3,
}
ACTIVE_TRANSPORT_COST = 0.05  # Sugar per unit mineral uptake
ROOT_HYDRAULIC_CONDUCTANCE = 0.1

# Stress
STRESS_RECOVERY_RATE = 0.1
LETHAL_SUGAR_DEBT = 10.0
DEBT_RECOVERY_RATE = 0.5


def photosynthesize(plant: Plant, light_available: float, weather: 'Weather') -> float:
    """
    Perform photosynthesis: light + CO2 + water → sugars

    Returns sugar produced.
    """
    if plant.stage in (LifeStage.SEED, LifeStage.DEAD):
        return 0.0

    # 1. Light captured by leaves
    leaf_area = plant.current_leaf_area
    if leaf_area <= 0:
        return 0.0

    # Leaf angle affects light capture
    angle_rad = math.radians(plant.traits.leaf_angle)
    angle_efficiency = math.cos(angle_rad) * 0.8 + 0.2  # Some diffuse light always captured

    light_captured = light_available * leaf_area * angle_efficiency

    # 2. Stomata aperture (regulated by water status)
    stomata_opening = calculate_stomata_opening(plant)

    # 3. CO2 uptake (limited by stomata and density)
    co2_factor = weather.co2_concentration / CO2_AMBIENT
    co2_uptake = stomata_opening * plant.traits.stomata_density * co2_factor * leaf_area * 0.01

    # 4. Water requirement
    water_available = plant.reserves.water * 0.3  # Max 30% of water per tick
    water_efficiency = plant.traits.water_use_efficiency
    water_needed = co2_uptake * WATER_PER_CO2 / water_efficiency
    water_used = min(water_available, water_needed)

    # 5. Limiting factor determines rate
    if water_needed > 0:
        water_limitation = water_used / water_needed
    else:
        water_limitation = 1.0

    potential_rate = min(
        light_captured * BASE_PHOTOSYNTHESIS_RATE,
        co2_uptake * 10.0,  # CO2 to sugar conversion
    ) * water_limitation

    # 6. Temperature effect
    temp_factor = temperature_response(
        weather.temperature,
        plant.traits.cold_tolerance,
        plant.traits.heat_tolerance
    )

    # 7. Apply efficiency genes
    sugar_produced = (
        potential_rate *
        temp_factor *
        plant.traits.photosynthesis_efficiency
    )

    # 8. Apply resource changes
    plant.reserves.water -= water_used

    # Transpiration loss (side effect of open stomata)
    vpd = weather.get_vapor_pressure_deficit()
    transpiration = (
        stomata_opening *
        leaf_area *
        plant.traits.stomata_density *
        vpd *
        0.001
    )
    plant.reserves.water -= transpiration

    # Add sugar to reserves
    overflow = plant.reserves.add_sugars(sugar_produced)

    # Track light stress
    if light_available < 0.3:
        plant.light_stress = min(1.0, plant.light_stress + 0.05)
    else:
        plant.light_stress = max(0.0, plant.light_stress - STRESS_RECOVERY_RATE)

    return sugar_produced


def calculate_stomata_opening(plant: Plant) -> float:
    """
    Calculate stomata aperture based on water status.
    Genes control the threshold for closure.
    """
    water_capacity = plant.reserves.water_capacity
    if water_capacity <= 0:
        return 0.1

    water_status = plant.reserves.water / water_capacity
    threshold = plant.traits.drought_stomata_threshold

    if water_status < threshold:
        # Partial closure proportional to deficit
        closure = 1.0 - (water_status / threshold)
        return max(0.1, 1.0 - closure * 0.9)

    return 1.0


def temperature_response(temp: float, cold_opt: float, heat_max: float) -> float:
    """
    Calculate temperature effect on metabolism.
    Optimal around cold_tolerance, decreases toward extremes.
    """
    # Simple peaked response
    optimal = cold_opt
    width = (heat_max - cold_opt) / 2

    if temp < optimal - width:
        # Too cold
        return max(0.0, 1.0 - (optimal - width - temp) / 10.0)
    elif temp > heat_max:
        # Too hot
        return max(0.0, 1.0 - (temp - heat_max) / 10.0)
    elif temp < optimal:
        # Below optimal but acceptable
        return 0.8 + 0.2 * (temp - (optimal - width)) / width
    else:
        # Above optimal, declining
        return 1.0 - 0.3 * (temp - optimal) / (heat_max - optimal)


def uptake_water(plant: Plant, soil_cells: List[tuple], root_competition: float = 1.0) -> float:
    """
    Uptake water from soil via roots.
    Passive process driven by water potential gradient.

    soil_cells: List of (SoilCell, overlap_fraction)
    root_competition: Competition factor (0-1) - lower means more competition
    """
    if plant.stage in (LifeStage.SEED, LifeStage.DEAD):
        return 0.0

    root_surface = plant.traits.root_surface_area * (plant.root_biomass / 1.0)
    if root_surface <= 0:
        return 0.0

    # Plant water potential (more negative when dry)
    plant_water_status = plant.reserves.water / plant.reserves.water_capacity
    plant_water_potential = -1.5 * (1.0 - plant_water_status) ** 2

    total_uptake = 0.0

    for cell, overlap in soil_cells:
        # Water flows from high to low potential
        soil_potential = cell.get_water_potential()
        gradient = soil_potential - plant_water_potential

        if gradient <= 0:
            continue  # No flow or reverse flow

        # Uptake rate based on gradient and root area in this cell
        root_area_in_cell = root_surface * overlap
        uptake_rate = plant.traits.water_uptake_rate

        potential_uptake = (
            gradient *
            root_area_in_cell *
            ROOT_HYDRAULIC_CONDUCTANCE *
            uptake_rate *
            root_competition  # Competition penalty
        )

        # Extract from soil (limited by soil availability)
        actual = cell.extract_water(potential_uptake, max_fraction=0.3)
        total_uptake += actual

    # Add to plant reserves
    overflow = plant.reserves.add_water(total_uptake)

    # Update water stress
    water_status = plant.reserves.water / plant.reserves.water_capacity
    if water_status < plant.traits.wilting_point:
        plant.water_stress = min(1.0, plant.water_stress + 0.1)
        plant.reserves.wilting_ticks += 1
    elif water_status < plant.traits.drought_stomata_threshold:
        plant.water_stress = min(1.0, plant.water_stress + 0.02)
        plant.reserves.wilting_ticks = 0
    else:
        plant.water_stress = max(0.0, plant.water_stress - STRESS_RECOVERY_RATE)
        plant.reserves.wilting_ticks = 0

    return total_uptake


def uptake_nutrients(plant: Plant, soil_cells: List[tuple], root_competition: float = 1.0) -> dict:
    """
    Uptake minerals (N, P, K) from soil via active transport.
    Costs energy (sugars) for transport.

    root_competition: Competition factor (0-1) - lower means more competition
    Returns dict of amounts uptaken.
    """
    if plant.stage in (LifeStage.SEED, LifeStage.DEAD):
        return {'nitrogen': 0, 'phosphorus': 0, 'potassium': 0}

    root_surface = plant.traits.root_surface_area * (plant.root_biomass / 1.0)
    if root_surface <= 0:
        return {'nitrogen': 0, 'phosphorus': 0, 'potassium': 0}

    uptake_totals = {'nitrogen': 0.0, 'phosphorus': 0.0, 'potassium': 0.0}

    for mineral in ['nitrogen', 'phosphorus', 'potassium']:
        uptake_rate = getattr(plant.traits, f'{mineral}_uptake_rate')
        km = MICHAELIS_CONSTANTS[mineral]

        for cell, overlap in soil_cells:
            # Get available concentration
            soil_conc = cell.get_nutrient_availability(mineral)
            if soil_conc <= 0:
                continue

            # Michaelis-Menten kinetics with competition
            root_area_in_cell = root_surface * overlap
            vmax = uptake_rate * root_area_in_cell * root_competition  # Competition penalty

            potential_uptake = (vmax * soil_conc) / (km + soil_conc)

            # Check energy cost
            energy_cost = potential_uptake * ACTIVE_TRANSPORT_COST
            if plant.reserves.sugars < energy_cost:
                # Can't afford full uptake
                affordable = plant.reserves.sugars / ACTIVE_TRANSPORT_COST
                potential_uptake = min(potential_uptake, affordable)
                energy_cost = potential_uptake * ACTIVE_TRANSPORT_COST

            if potential_uptake <= 0:
                continue

            # Extract from soil
            actual = cell.extract_nutrient(mineral, potential_uptake, max_fraction=0.2)

            # Pay energy cost
            plant.reserves.sugars -= actual * ACTIVE_TRANSPORT_COST

            # Add to plant
            plant.reserves.add_mineral(mineral, actual)

            uptake_totals[mineral] += actual

    # Update nutrient stress
    n_status = plant.reserves.nitrogen / plant.reserves.mineral_capacity
    if n_status < 0.1:
        plant.nutrient_stress = min(1.0, plant.nutrient_stress + 0.05)
        plant.reserves.nitrogen_deficiency_ticks += 1
    else:
        plant.nutrient_stress = max(0.0, plant.nutrient_stress - STRESS_RECOVERY_RATE)
        plant.reserves.nitrogen_deficiency_ticks = 0

    return uptake_totals


def grow(plant: Plant) -> dict:
    """
    Allocate resources to grow organs.
    Growth requires multiple resource types.

    Returns dict of growth amounts by organ.
    """
    if plant.stage in (LifeStage.SEED, LifeStage.DEAD):
        return {}

    # Check if growth is allowed (reserves above threshold)
    # Seedlings use seed reserves - exempt from threshold!
    if plant.stage != LifeStage.SEEDLING:
        sugar_status = plant.reserves.sugars / plant.reserves.sugar_capacity
        if sugar_status < plant.traits.starvation_growth_threshold:
            return {}

    # Available resources for growth (fraction of reserves)
    growth_fraction = 0.2
    available = Resources(
        sugars=plant.reserves.sugars * growth_fraction,
        nitrogen=plant.reserves.nitrogen * growth_fraction,
        phosphorus=plant.reserves.phosphorus * growth_fraction,
        water=plant.reserves.water * growth_fraction * 0.5,
    )

    # Get normalized priorities
    priorities = plant.traits.get_normalized_growth_priorities()

    growth_amounts = {}

    for organ, priority in priorities.items():
        if priority <= 0:
            continue

        # Skip flowers if not ready
        if organ == 'flower' and not plant.can_flower():
            continue

        # Allocate resources proportionally
        organ_resources = Resources(
            sugars=available.sugars * priority,
            nitrogen=available.nitrogen * priority,
            phosphorus=available.phosphorus * priority,
            water=available.water * priority,
        )

        # Get cost per unit growth
        cost = GROWTH_COSTS[organ]

        # How many units can we grow?
        limiting_factor = organ_resources.min_ratio(cost)
        max_growth = MAX_GROWTH_PER_TICK[organ]
        growth_amount = min(limiting_factor, max_growth)

        if growth_amount <= 0.001:
            continue

        # Apply growth
        if organ == 'root':
            plant.root_biomass += growth_amount
        elif organ == 'stem':
            plant.stem_biomass += growth_amount
        elif organ == 'leaf':
            plant.leaf_biomass += growth_amount
        elif organ == 'flower':
            plant.flower_biomass += growth_amount
            # Possibly create a new flower (moderate threshold)
            if plant.flower_biomass > 0.3 and len(plant.flowers) < plant.max_flowers:
                plant.create_flower()

        # Deduct resources
        actual_cost = cost * growth_amount
        plant.reserves.sugars -= actual_cost.sugars
        plant.reserves.draw_mineral('nitrogen', actual_cost.nitrogen)
        plant.reserves.draw_mineral('phosphorus', actual_cost.phosphorus)
        plant.reserves.water -= actual_cost.water

        growth_amounts[organ] = growth_amount

    # Update physical dimensions
    plant.update_dimensions()

    # Allocate to reproductive reserve (always do this when plant has surplus)
    # Plants build reproductive reserves before flowering, not after
    if plant.stage == LifeStage.VEGETATIVE:
        repro_fraction = plant.traits.repro_reserve_fraction
        # Only allocate if sugars are reasonably full
        sugar_fill = plant.reserves.sugars / plant.reserves.sugar_capacity if plant.reserves.sugar_capacity > 0 else 0
        if sugar_fill > 0.3:
            sugar_surplus = plant.reserves.sugars * 0.1  # 10% of current sugars
            to_repro = sugar_surplus * repro_fraction
            plant.reserves.sugars -= to_repro
            plant.reserves.add_to_reproductive(to_repro)

    return growth_amounts


def maintenance(plant: Plant, weather: 'Weather') -> float:
    """
    Pay maintenance costs (respiration).
    Living tissue costs energy.

    Returns total respiration cost.
    """
    if plant.stage == LifeStage.DEAD:
        return 0.0

    if plant.stage == LifeStage.SEED:
        # Seeds have minimal respiration
        seed_respiration = 0.01
        plant.reserves.sugars -= seed_respiration
        return seed_respiration

    # Base respiration scales with biomass
    total_biomass = plant.get_total_biomass()
    base_cost = total_biomass * BASE_RESPIRATION_RATE

    # Temperature effect (Q10)
    temp_factor = Q10 ** ((weather.temperature - REFERENCE_TEMP) / 10)
    temp_factor = max(0.5, min(3.0, temp_factor))  # Clamp extremes

    # Apply individual respiration rate gene
    respiration_cost = base_cost * temp_factor * plant.traits.respiration_rate

    # Temperature stress
    if weather.temperature < plant.traits.cold_tolerance - 10:
        plant.temperature_stress = min(1.0, plant.temperature_stress + 0.1)
    elif weather.temperature > plant.traits.heat_tolerance:
        plant.temperature_stress = min(1.0, plant.temperature_stress + 0.1)
    else:
        plant.temperature_stress = max(0.0, plant.temperature_stress - STRESS_RECOVERY_RATE)

    # Deduct from sugars
    actual_drawn = plant.reserves.draw_sugars(respiration_cost)

    # Track sugar debt if we can't pay
    if actual_drawn < respiration_cost:
        debt = respiration_cost - actual_drawn
        plant.reserves.sugar_debt += debt
    else:
        # Recover from debt slowly
        plant.reserves.sugar_debt = max(0, plant.reserves.sugar_debt - DEBT_RECOVERY_RATE)

    # Small nitrogen cost (protein turnover)
    protein_turnover = total_biomass * 0.005
    plant.reserves.draw_mineral('nitrogen', protein_turnover)

    # Small phosphorus cost (membrane maintenance)
    membrane_cost = total_biomass * 0.002
    plant.reserves.draw_mineral('phosphorus', membrane_cost)

    return respiration_cost


def update_life_stage(plant: Plant):
    """Update plant life stage based on current state."""
    if plant.stage == LifeStage.DEAD:
        return

    if plant.stage == LifeStage.SEED:
        # Handled separately (germination)
        return

    if plant.stage == LifeStage.SEEDLING:
        # Transition to vegetative when established
        if plant.get_total_biomass() > 0.5:
            plant.stage = LifeStage.VEGETATIVE

    elif plant.stage == LifeStage.VEGETATIVE:
        # Transition to flowering when ready
        if plant.can_flower() and plant.age > 50:
            plant.stage = LifeStage.FLOWERING

    elif plant.stage == LifeStage.FLOWERING:
        # Check for senescence
        if plant.age > 400:
            plant.stage = LifeStage.SENESCENT

    elif plant.stage == LifeStage.SENESCENT:
        # Decline until death
        # Accelerated resource loss
        plant.reserves.sugars *= 0.95
        plant.reserves.water *= 0.95


def run_metabolism_tick(plant: Plant, soil_cells: List[tuple],
                        light: float, weather: 'Weather',
                        root_competition: float = 1.0) -> dict:
    """
    Run all metabolic processes for one tick.

    root_competition: Factor for root competition (0-1, lower = more competition)
    Returns summary of what happened.
    """
    result = {
        'photosynthesis': 0.0,
        'water_uptake': 0.0,
        'nutrient_uptake': {},
        'growth': {},
        'respiration': 0.0,
        'death': None,
    }

    if not plant.alive:
        return result

    plant.age += 1

    # 1. Photosynthesis (daytime)
    if light > 0:
        result['photosynthesis'] = photosynthesize(plant, light, weather)

    # 2. Water uptake (with root competition)
    result['water_uptake'] = uptake_water(plant, soil_cells, root_competition)

    # 3. Nutrient uptake (with root competition)
    result['nutrient_uptake'] = uptake_nutrients(plant, soil_cells, root_competition)

    # 4. Growth
    result['growth'] = grow(plant)

    # 5. Maintenance respiration
    result['respiration'] = maintenance(plant, weather)

    # 6. Update life stage
    update_life_stage(plant)

    # 7. Update flowers
    plant.update_flowers()

    # 8. Check death
    death_cause = plant.check_death()
    if death_cause:
        plant.die(death_cause)
        result['death'] = death_cause

    return result
