# Plant Metabolism System - Implementation Plan

## Overview

A physics-driven plant metabolism system where emergent behaviors arise from realistic resource flows, not hardcoded rules. Plants uptake resources from the environment, store them in reserves, and spend them on growth, maintenance, and reproduction.

**Core Philosophy**: Every trait is mutable. Behaviors emerge from physics, not prescriptions.

---

## Part 1: Resource System

### 1.1 Resource Types

```python
class Resources:
    """All resources a plant can hold/use"""
    water: float = 0.0          # H2O - transport, turgor, photosynthesis
    sugars: float = 0.0         # C6H12O6 - energy currency, carbon skeletons
    nitrogen: float = 0.0       # N - amino acids, proteins, chlorophyll
    phosphorus: float = 0.0     # P - ATP, DNA, cell membranes
    potassium: float = 0.0      # K - ion balance, stomata function
```

### 1.2 Reserve Pool System

Plants have reserves that act as buffers between intake and expenditure:

```python
class PlantReserves:
    """Multi-pool reserve system"""
    # Current amounts
    water: float
    sugars: float
    nitrogen: float
    phosphorus: float
    potassium: float

    # Capacities (determined by genes + current biomass)
    water_capacity: float
    sugar_capacity: float
    mineral_capacity: float  # Shared N/P/K capacity

    # Special pools
    reproductive_reserve: float  # Dedicated seed-building pool
```

**Key Mechanic**: Reserves have capacity limits. Excess is wasted or triggers feedback (e.g., stop uptake).

### 1.3 Soil System

```python
class SoilCell:
    """A patch of soil with resources"""
    water: float              # Refills with rain, drains over time
    water_capacity: float     # Soil type determines this

    nitrogen: float           # Slow refill (decomposition, fixation)
    phosphorus: float         # Very slow refill (geological)
    potassium: float          # Medium refill (mineral weathering)

    # Soil properties (fixed per cell)
    drainage_rate: float      # How fast water leaves
    organic_matter: float     # Affects nutrient retention
    pH: float                 # Affects nutrient availability

    # Depletion tracking
    root_zones: List[RootZone]  # Plants drawing from this cell
```

**Soil Grid**: World divided into cells. Plants' root systems overlap cells. Dense planting = resource competition.

---

## Part 2: Plant Genome

### 2.1 Gene Structure

Every gene is a float (0.0-1.0) that gets decoded into a trait value with range and effect:

```python
@dataclass
class Gene:
    value: float              # 0.0-1.0, heritable

    # Decoding parameters (fixed per gene type)
    min_trait: float          # Minimum phenotype value
    max_trait: float          # Maximum phenotype value

    @property
    def trait(self) -> float:
        return self.min_trait + self.value * (self.max_trait - self.min_trait)
```

### 2.2 Structural Genes

These control physical structures:

#### Root Genes
| Gene | Range | Units | Effect |
|------|-------|-------|--------|
| `root_depth` | 0.1 - 1.0 | meters | Access to water table, deeper soil layers |
| `root_spread` | 0.1 - 0.8 | meters | Lateral foraging radius |
| `root_density` | 0.2 - 1.0 | relative | Fine root mass, uptake surface area |
| `root_hair_length` | 0.5 - 2.0 | mm | Absorption efficiency per root |

**Derived**: `root_surface_area = root_spread² × root_density × root_hair_length`
**Cost**: Root biomass = `root_depth × root_spread × root_density × ROOT_MASS_FACTOR`

#### Stem Genes
| Gene | Range | Units | Effect |
|------|-------|-------|--------|
| `stem_height` | 0.05 - 1.5 | meters | Light access, shading others |
| `stem_thickness` | 0.002 - 0.03 | meters | Structural support, vascular capacity |
| `internode_length` | 0.02 - 0.15 | meters | Spacing between leaf nodes |
| `branch_angle` | 15 - 85 | degrees | Crown shape, light interception |

**Derived**: `vascular_capacity = π × (stem_thickness/2)² × CONDUCTANCE`
**Constraint**: `stem_thickness >= stem_height² × BUCKLING_FACTOR` (or stem breaks)

#### Leaf Genes
| Gene | Range | Units | Effect |
|------|-------|-------|--------|
| `leaf_length` | 0.01 - 0.2 | meters | Light capture dimension |
| `leaf_width` | 0.005 - 0.15 | meters | Light capture dimension |
| `leaf_thickness` | 0.1 - 0.5 | mm | Mesophyll depth, photosynthetic capacity |
| `stomata_density` | 50 - 400 | per mm² | Gas exchange rate |
| `leaf_angle` | 0 - 80 | degrees | Light interception angle |
| `leaves_per_node` | 1 - 5 | count | Leaves at each stem node |

**Derived**:
- `leaf_area = leaf_length × leaf_width × SHAPE_FACTOR`
- `total_leaf_area = leaf_area × leaves_per_node × node_count`
- `node_count = stem_height / internode_length`

#### Flower Genes
| Gene | Range | Units | Effect |
|------|-------|-------|--------|
| `petal_size` | 0.005 - 0.05 | meters | Visual display area |
| `petal_count` | 3 - 12 | count | Signal complexity |
| `tube_depth` | 0.001 - 0.03 | meters | Nectar accessibility |
| `nectar_gland_size` | 0.1 - 1.0 | relative | Max nectar production rate |
| `anther_size` | 0.1 - 1.0 | relative | Pollen production capacity |
| `ovule_count` | 1 - 20 | count | Max seeds per pollination |
| `pigment_uv` | 0.0 - 1.0 | reflectance | UV light reflection |
| `pigment_blue` | 0.0 - 1.0 | reflectance | Blue light reflection |
| `pigment_green` | 0.0 - 1.0 | reflectance | Green light reflection |
| `pigment_red` | 0.0 - 1.0 | reflectance | Red light reflection |

### 2.3 Regulation Genes

These control how/when plants allocate resources:

#### Resource Uptake Regulation
| Gene | Range | Effect |
|------|-------|--------|
| `water_uptake_rate` | 0.2 - 1.0 | Max fraction of available water to absorb per tick |
| `nitrogen_uptake_rate` | 0.1 - 0.8 | Max N uptake (costs energy!) |
| `phosphorus_uptake_rate` | 0.1 - 0.8 | Max P uptake |
| `potassium_uptake_rate` | 0.1 - 0.8 | Max K uptake |

#### Reserve Management
| Gene | Range | Effect |
|------|-------|--------|
| `water_reserve_target` | 0.3 - 0.9 | Target fill level for water reserve |
| `sugar_reserve_target` | 0.3 - 0.9 | Target fill level for sugar reserve |
| `mineral_reserve_target` | 0.3 - 0.9 | Target fill level for minerals |
| `repro_reserve_fraction` | 0.1 - 0.5 | Fraction of surplus to reproduction pool |

#### Growth Priorities
| Gene | Range | Effect |
|------|-------|--------|
| `root_growth_priority` | 0.0 - 1.0 | Allocation weight to roots |
| `stem_growth_priority` | 0.0 - 1.0 | Allocation weight to stems |
| `leaf_growth_priority` | 0.0 - 1.0 | Allocation weight to leaves |
| `flower_growth_priority` | 0.0 - 1.0 | Allocation weight to flowers |

(Normalized at runtime: `actual_priority = priority / sum(all_priorities)`)

#### Stress Responses
| Gene | Range | Effect |
|------|-------|--------|
| `drought_stomata_threshold` | 0.1 - 0.5 | Water reserve level to close stomata |
| `starvation_growth_threshold` | 0.1 - 0.4 | Sugar level to stop growth |
| `reproduction_threshold` | 0.4 - 0.8 | Reserve level to allow flowering |
| `wilting_point` | 0.05 - 0.2 | Water level for turgor loss |

#### Nectar/Pollen Strategy
| Gene | Range | Effect |
|------|-------|--------|
| `nectar_sugar_fraction` | 0.1 - 0.4 | How much nectar is sugar vs water |
| `nectar_amino_acid_fraction` | 0.0 - 0.15 | Nitrogen investment in nectar |
| `nectar_refill_rate` | 0.1 - 1.0 | Fraction of max to refill per tick |
| `pollen_production_rate` | 0.1 - 1.0 | Rate of pollen creation |

### 2.4 Physiological Genes

These affect metabolic efficiency:

| Gene | Range | Effect |
|------|-------|--------|
| `photosynthesis_efficiency` | 0.7 - 1.3 | Multiplier on base photosynthesis |
| `respiration_rate` | 0.8 - 1.2 | Maintenance cost multiplier |
| `water_use_efficiency` | 0.7 - 1.3 | Water needed per CO2 fixed |
| `nitrogen_use_efficiency` | 0.7 - 1.3 | N needed per protein built |
| `cold_tolerance` | -10 - 40 | Optimal temperature (°C) |
| `heat_tolerance` | 20 - 50 | Max functional temperature (°C) |
| `drought_tolerance` | 0.5 - 1.5 | Survival at low water |
| `salt_tolerance` | 0.0 - 1.0 | Function in saline conditions |

---

## Part 3: Metabolic Processes

### 3.1 Photosynthesis

The core energy input. Rate limited by the least available factor.

```python
def photosynthesize(plant, environment):
    """
    6 CO2 + 6 H2O + light → C6H12O6 + 6 O2
    """
    # 1. Light capture
    light_intercepted = calculate_light_interception(plant, environment)

    # 2. Stomata aperture (plant decision based on genes + state)
    stomata_opening = calculate_stomata_opening(plant)

    # 3. CO2 availability (limited by stomata)
    co2_uptake = (environment.co2_concentration *
                  stomata_opening *
                  plant.total_leaf_area *
                  plant.traits.stomata_density)

    # 4. Water availability (from reserves)
    water_available = plant.reserves.water * MAX_WATER_DRAW_RATE
    water_needed = co2_uptake * WATER_PER_CO2 / plant.traits.water_use_efficiency
    water_used = min(water_available, water_needed)

    # 5. Rate-limiting step
    potential_rate = min(
        light_intercepted * LIGHT_TO_SUGAR,
        co2_uptake * CO2_TO_SUGAR,
        water_used * plant.traits.water_use_efficiency * WATER_TO_SUGAR
    )

    # 6. Temperature effect
    temp_factor = temperature_response(
        environment.temperature,
        plant.traits.cold_tolerance,
        plant.traits.heat_tolerance
    )

    # 7. Final sugar production
    sugar_produced = (potential_rate *
                      temp_factor *
                      plant.traits.photosynthesis_efficiency)

    # 8. Apply costs and gains
    plant.reserves.water -= water_used
    plant.reserves.sugars += sugar_produced

    # 9. Transpiration loss (side effect of open stomata)
    transpiration = calculate_transpiration(plant, stomata_opening, environment)
    plant.reserves.water -= transpiration

    return sugar_produced
```

#### Light Interception with Shading

```python
def calculate_light_interception(plant, environment):
    """
    Taller plants shade shorter ones.
    Leaf area and angle determine capture efficiency.
    """
    base_light = environment.light_intensity

    # Shading from other plants
    shade_factor = 1.0
    for other in environment.get_plants_near(plant.position, SHADE_RADIUS):
        if other.height > plant.height:
            overlap = calculate_canopy_overlap(plant, other)
            shade_factor *= (1.0 - overlap * other.canopy_density)

    available_light = base_light * shade_factor

    # Leaf interception
    angle_efficiency = cos(radians(plant.traits.leaf_angle))  # Direct light
    diffuse_capture = 0.3  # Diffuse light captured regardless of angle

    capture_efficiency = angle_efficiency * 0.7 + diffuse_capture

    intercepted = available_light * plant.total_leaf_area * capture_efficiency

    return intercepted
```

#### Stomata Control

```python
def calculate_stomata_opening(plant):
    """
    Stomata balance CO2 uptake against water loss.
    Genes set thresholds; current state determines opening.
    """
    water_status = plant.reserves.water / plant.reserves.water_capacity

    # Close stomata when water is low (genetic threshold)
    if water_status < plant.traits.drought_stomata_threshold:
        # Partial closure proportional to deficit
        closure = 1.0 - (water_status / plant.traits.drought_stomata_threshold)
        return max(0.1, 1.0 - closure * 0.9)  # Never fully close

    # Midday depression (optional - when VPD is high)
    # ...

    return 1.0  # Fully open
```

### 3.2 Nutrient Uptake

```python
def uptake_nutrients(plant, soil):
    """
    Roots absorb water and minerals from soil.
    Water: passive (follows gradient)
    Minerals: active transport (costs energy)
    """
    root_zone = plant.get_root_zone()
    soil_cells = soil.get_cells_in_zone(root_zone)

    # Water uptake (passive, driven by water potential gradient)
    plant_water_potential = calculate_water_potential(plant)

    total_water_uptake = 0
    for cell in soil_cells:
        gradient = cell.water_potential - plant_water_potential
        if gradient > 0:  # Water flows toward lower potential
            uptake = (gradient *
                      plant.root_surface_area_in(cell) *
                      ROOT_HYDRAULIC_CONDUCTANCE *
                      plant.traits.water_uptake_rate)
            uptake = min(uptake, cell.water * MAX_EXTRACTION_RATE)
            cell.water -= uptake
            total_water_uptake += uptake

    # Clamp to capacity
    space_available = plant.reserves.water_capacity - plant.reserves.water
    actual_water = min(total_water_uptake, space_available)
    plant.reserves.water += actual_water

    # Mineral uptake (active transport - costs ATP/sugars)
    for mineral in ['nitrogen', 'phosphorus', 'potassium']:
        uptake_rate = getattr(plant.traits, f'{mineral}_uptake_rate')

        total_mineral_uptake = 0
        for cell in soil_cells:
            soil_concentration = getattr(cell, mineral)

            # Michaelis-Menten kinetics
            vmax = uptake_rate * plant.root_surface_area_in(cell)
            km = MICHAELIS_CONSTANTS[mineral]
            uptake = (vmax * soil_concentration) / (km + soil_concentration)

            # Cost energy for active transport
            energy_cost = uptake * ACTIVE_TRANSPORT_COST
            if plant.reserves.sugars >= energy_cost:
                plant.reserves.sugars -= energy_cost
                setattr(cell, mineral, getattr(cell, mineral) - uptake)
                total_mineral_uptake += uptake

        # Add to reserves (clamped to capacity)
        current = getattr(plant.reserves, mineral)
        space = plant.reserves.mineral_capacity - current
        actual = min(total_mineral_uptake, space)
        setattr(plant.reserves, mineral, current + actual)
```

### 3.3 Growth

```python
def grow(plant):
    """
    Allocate resources to build new biomass.
    Growth requires all resource types.
    Priorities from genes determine allocation.
    """
    # Check if growth is allowed (reserves above threshold)
    sugar_status = plant.reserves.sugars / plant.reserves.sugar_capacity
    if sugar_status < plant.traits.starvation_growth_threshold:
        return  # Too starved to grow

    # Calculate available resources for growth
    available = Resources(
        sugars=plant.reserves.sugars * GROWTH_SUGAR_FRACTION,
        nitrogen=plant.reserves.nitrogen * GROWTH_MINERAL_FRACTION,
        phosphorus=plant.reserves.phosphorus * GROWTH_MINERAL_FRACTION,
        water=plant.reserves.water * GROWTH_WATER_FRACTION,
    )

    # Normalize growth priorities
    priorities = normalize_priorities(
        plant.traits.root_growth_priority,
        plant.traits.stem_growth_priority,
        plant.traits.leaf_growth_priority,
        plant.traits.flower_growth_priority,
    )

    # Growth is limited by scarcest resource
    for organ, priority in priorities.items():
        if priority <= 0:
            continue

        organ_share = Resources(
            sugars=available.sugars * priority,
            nitrogen=available.nitrogen * priority,
            phosphorus=available.phosphorus * priority,
            water=available.water * priority,
        )

        cost_per_unit = GROWTH_COSTS[organ]

        # How many units can we build?
        limiting_factor = min(
            organ_share.sugars / cost_per_unit.sugars,
            organ_share.nitrogen / cost_per_unit.nitrogen,
            organ_share.phosphorus / cost_per_unit.phosphorus,
        )

        growth_amount = min(limiting_factor, MAX_GROWTH_PER_TICK[organ])

        # Apply growth
        if growth_amount > 0:
            grow_organ(plant, organ, growth_amount)

            # Deduct resources
            plant.reserves.sugars -= cost_per_unit.sugars * growth_amount
            plant.reserves.nitrogen -= cost_per_unit.nitrogen * growth_amount
            plant.reserves.phosphorus -= cost_per_unit.phosphorus * growth_amount
```

### 3.4 Maintenance (Respiration)

```python
def maintenance(plant, environment):
    """
    Living tissue has ongoing costs.
    Bigger plants cost more to maintain.
    Temperature affects respiration rate.
    """
    # Base respiration (all living cells respire)
    base_cost = plant.total_biomass * BASE_RESPIRATION_RATE

    # Temperature effect (Q10 relationship)
    q10_factor = Q10 ** ((environment.temperature - REFERENCE_TEMP) / 10)

    # Individual efficiency
    respiration_cost = base_cost * q10_factor * plant.traits.respiration_rate

    # Deduct from sugar reserves
    plant.reserves.sugars -= respiration_cost

    # Protein turnover (nitrogen cost)
    protein_turnover = plant.total_biomass * PROTEIN_TURNOVER_RATE
    plant.reserves.nitrogen -= protein_turnover

    # Membrane maintenance (phosphorus cost)
    membrane_cost = plant.total_biomass * MEMBRANE_MAINTENANCE_RATE
    plant.reserves.phosphorus -= membrane_cost

    # Water loss from general metabolism
    metabolic_water_loss = respiration_cost * WATER_PER_RESPIRATION
    plant.reserves.water -= metabolic_water_loss
```

### 3.5 Nectar Production

```python
def produce_nectar(plant):
    """
    Nectar is a costly investment to attract pollinators.
    Sugar + water baseline, amino acids for premium quality.
    """
    if not plant.has_flowers:
        return

    for flower in plant.flowers:
        # Space available
        space = flower.nectar_capacity - flower.nectar_volume
        if space <= 0:
            continue

        # Production rate (genetic + gland size)
        max_production = (plant.traits.nectar_gland_size *
                          plant.traits.nectar_refill_rate *
                          NECTAR_BASE_RATE)

        target_production = min(max_production, space)

        # Resource requirements
        sugar_needed = target_production * plant.traits.nectar_sugar_fraction
        water_needed = target_production * (1 - plant.traits.nectar_sugar_fraction)
        nitrogen_needed = target_production * plant.traits.nectar_amino_acid_fraction

        # Check availability
        can_produce = min(
            target_production,
            plant.reserves.sugars / plant.traits.nectar_sugar_fraction if sugar_needed > 0 else float('inf'),
            plant.reserves.water / (1 - plant.traits.nectar_sugar_fraction) if water_needed > 0 else float('inf'),
            plant.reserves.nitrogen / plant.traits.nectar_amino_acid_fraction if nitrogen_needed > 0 else float('inf'),
        )

        if can_produce > 0:
            # Produce nectar
            flower.nectar_volume += can_produce
            flower.nectar_sugar_content = plant.traits.nectar_sugar_fraction
            flower.nectar_amino_acids = plant.traits.nectar_amino_acid_fraction

            # Deduct resources
            plant.reserves.sugars -= can_produce * plant.traits.nectar_sugar_fraction
            plant.reserves.water -= can_produce * (1 - plant.traits.nectar_sugar_fraction)
            plant.reserves.nitrogen -= can_produce * plant.traits.nectar_amino_acid_fraction
```

### 3.6 Pollen Production

```python
def produce_pollen(plant):
    """
    Pollen carries genetic material.
    Costs nitrogen (proteins) and phosphorus (DNA).
    """
    if not plant.has_flowers:
        return

    for flower in plant.flowers:
        if flower.pollen_count >= flower.pollen_capacity:
            continue

        # Production rate
        max_production = (plant.traits.anther_size *
                          plant.traits.pollen_production_rate *
                          POLLEN_BASE_RATE)

        space = flower.pollen_capacity - flower.pollen_count
        target = min(max_production, space)

        # Pollen is protein + DNA heavy
        nitrogen_cost = target * POLLEN_NITROGEN_COST
        phosphorus_cost = target * POLLEN_PHOSPHORUS_COST
        sugar_cost = target * POLLEN_SUGAR_COST

        # Check availability
        can_produce = min(
            target,
            plant.reserves.nitrogen / POLLEN_NITROGEN_COST,
            plant.reserves.phosphorus / POLLEN_PHOSPHORUS_COST,
            plant.reserves.sugars / POLLEN_SUGAR_COST,
        )

        if can_produce > 0:
            flower.pollen_count += int(can_produce)
            plant.reserves.nitrogen -= can_produce * POLLEN_NITROGEN_COST
            plant.reserves.phosphorus -= can_produce * POLLEN_PHOSPHORUS_COST
            plant.reserves.sugars -= can_produce * POLLEN_SUGAR_COST
```

### 3.7 Seed Production

```python
def produce_seeds(plant):
    """
    After pollination, create seeds.
    Seeds are expensive - packed with reserves for germination.
    """
    for flower in plant.flowers:
        if not flower.pollinated:
            continue
        if flower.seeds_produced:
            continue

        # Seed count based on ovules and pollen received
        potential_seeds = min(flower.ovule_count, flower.pollen_received)

        # Each seed has a fixed cost
        cost_per_seed = Resources(
            sugars=SEED_SUGAR_COST,
            nitrogen=SEED_NITROGEN_COST,
            phosphorus=SEED_PHOSPHORUS_COST,
        )

        # Draw from reproductive reserve first, then general reserves
        available_sugars = plant.reserves.reproductive_reserve + plant.reserves.sugars
        available_n = plant.reserves.nitrogen
        available_p = plant.reserves.phosphorus

        max_seeds = min(
            potential_seeds,
            available_sugars / SEED_SUGAR_COST,
            available_n / SEED_NITROGEN_COST,
            available_p / SEED_PHOSPHORUS_COST,
        )

        seeds_to_make = int(max_seeds)

        if seeds_to_make > 0:
            # Create seeds
            for _ in range(seeds_to_make):
                seed = create_seed(plant, flower.pollen_source)
                plant.seeds.append(seed)

            # Deduct costs (repro reserve first)
            total_sugar_cost = seeds_to_make * SEED_SUGAR_COST
            from_repro = min(total_sugar_cost, plant.reserves.reproductive_reserve)
            from_general = total_sugar_cost - from_repro
            plant.reserves.reproductive_reserve -= from_repro
            plant.reserves.sugars -= from_general

            plant.reserves.nitrogen -= seeds_to_make * SEED_NITROGEN_COST
            plant.reserves.phosphorus -= seeds_to_make * SEED_PHOSPHORUS_COST

            flower.seeds_produced = True
```

### 3.8 Death Conditions

```python
def check_death(plant):
    """
    Plants die when critical reserves are depleted.
    """
    # Starvation - no sugar for respiration
    if plant.reserves.sugars <= 0:
        plant.sugar_debt += abs(plant.reserves.sugars)
        plant.reserves.sugars = 0

        if plant.sugar_debt > LETHAL_SUGAR_DEBT:
            return "starvation"
    else:
        plant.sugar_debt = max(0, plant.sugar_debt - DEBT_RECOVERY_RATE)

    # Desiccation - critical water loss
    if plant.reserves.water <= plant.reserves.water_capacity * plant.traits.wilting_point:
        plant.wilting_time += 1

        if plant.wilting_time > LETHAL_WILTING_DURATION:
            return "desiccation"
    else:
        plant.wilting_time = 0

    # Nutrient deficiency (slower death)
    if plant.reserves.nitrogen <= 0:
        plant.nitrogen_deficiency += 1
        if plant.nitrogen_deficiency > LETHAL_DEFICIENCY_DURATION:
            return "nitrogen_deficiency"

    # Age (optional - some plants are perennial)
    if plant.age > plant.max_lifespan:
        return "senescence"

    return None  # Alive
```

---

## Part 4: Environment System

### 4.1 Soil Grid

```python
class SoilGrid:
    """2D grid of soil cells"""
    def __init__(self, width, height, cell_size):
        self.width = width
        self.height = height
        self.cell_size = cell_size
        self.cells = [[SoilCell() for _ in range(width)] for _ in range(height)]

    def update(self, weather):
        """Update all soil cells based on weather"""
        for row in self.cells:
            for cell in row:
                # Rain adds water
                cell.water += weather.rainfall * cell.infiltration_rate
                cell.water = min(cell.water, cell.water_capacity)

                # Evaporation removes water
                evap = weather.evaporation_rate * (1 - cell.cover)
                cell.water = max(0, cell.water - evap)

                # Drainage
                if cell.water > cell.field_capacity:
                    excess = cell.water - cell.field_capacity
                    cell.water -= excess * cell.drainage_rate

                # Slow nutrient regeneration (decomposition, fixation)
                cell.nitrogen += cell.organic_matter * DECOMPOSITION_N_RATE
                cell.phosphorus += GEOLOGICAL_P_RATE
                cell.potassium += WEATHERING_K_RATE
```

### 4.2 Light Environment

```python
class LightEnvironment:
    """Manages light levels including shading"""

    def calculate_light_at(self, position, height, plants):
        """
        Calculate light available at a given position and height.
        Accounts for shading from taller plants.
        """
        base_light = self.current_light_intensity

        # Find all plants that could shade this position
        shade_factor = 1.0
        for plant in plants:
            if plant.position == position:
                continue

            distance = calculate_distance(position, plant.position)
            if distance > plant.canopy_radius:
                continue

            # Only taller plants cast shade
            if plant.height <= height:
                continue

            # Calculate shade based on canopy overlap
            canopy_density = plant.total_leaf_area / (pi * plant.canopy_radius**2)
            overlap = calculate_overlap(position, plant.position, plant.canopy_radius)

            shade_factor *= (1.0 - overlap * canopy_density * LEAF_LIGHT_EXTINCTION)

        return base_light * shade_factor
```

### 4.3 Weather System

```python
class Weather:
    """Simple weather simulation"""
    def __init__(self):
        self.temperature = 20.0  # Celsius
        self.rainfall = 0.0     # mm per tick
        self.humidity = 0.5     # 0-1
        self.light_intensity = 1.0  # 0-1 (1 = full sun)
        self.co2_concentration = 400  # ppm

    def update(self, tick):
        """Update weather based on time/season"""
        # Daily cycle
        hour = tick % 24
        self.light_intensity = max(0, sin(pi * hour / 12 - pi/2)) if 6 <= hour <= 18 else 0

        # Temperature follows light with lag
        self.temperature = 15 + 10 * sin(pi * (hour - 3) / 12 - pi/2)

        # Random rain events
        if random.random() < RAIN_PROBABILITY:
            self.rainfall = random.uniform(1, 20)
        else:
            self.rainfall = 0
```

---

## Part 5: Implementation Phases

### Phase 1: Core Resource System
**Files to create/modify:**
- `src/resources.py` - Resource and Reserves classes
- `src/soil.py` - SoilCell and SoilGrid classes
- `src/weather.py` - Weather system

**Deliverables:**
- Resources can be created, stored, transferred
- Soil grid holds and releases resources
- Weather affects soil water

### Phase 2: Plant Genome
**Files to create/modify:**
- `src/genome.py` - Gene, Genome classes with all traits
- `src/traits.py` - Trait decoding and derived calculations

**Deliverables:**
- Complete genome with all genes defined
- Trait derivation from genes
- Mutation and crossover functions

### Phase 3: Plant Structure
**Files to create/modify:**
- `src/plant.py` - Plant class with organs and reserves

**Deliverables:**
- Plants have roots, stems, leaves, flowers
- Organs have size/mass derived from genes
- Reserve pools with capacities

### Phase 4: Metabolic Processes
**Files to create/modify:**
- `src/metabolism.py` - All metabolic functions

**Deliverables:**
- Photosynthesis with light/CO2/water limitation
- Nutrient uptake with Michaelis-Menten kinetics
- Growth allocation system
- Maintenance respiration
- Death conditions

### Phase 5: Reproduction
**Files to create/modify:**
- `src/reproduction.py` - Nectar, pollen, seed production

**Deliverables:**
- Flowers produce nectar (costs resources)
- Pollen production and transfer
- Seed creation and dispersal

### Phase 6: Integration & Shading
**Files to create/modify:**
- `src/simulation.py` - Main simulation loop
- `src/environment.py` - Light/shading calculations

**Deliverables:**
- Complete plant lifecycle
- Shading competition
- Resource competition through soil

### Phase 7: Visualization
**Files to create/modify:**
- `src/visualizer.py` - Updated visualization

**Deliverables:**
- Show plant structures (height, leaf area)
- Show resource levels
- Show soil resource depletion

---

## Part 6: Constants and Tuning

```python
# Physical constants
WATER_PER_CO2 = 6.0           # Water molecules per CO2 in photosynthesis
CO2_TO_SUGAR = 0.027          # grams sugar per ppm CO2 absorbed
LIGHT_TO_SUGAR = 0.001        # grams sugar per unit light intercepted

# Growth costs (grams per unit growth)
GROWTH_COSTS = {
    'root': Resources(sugars=1.0, nitrogen=0.1, phosphorus=0.05),
    'stem': Resources(sugars=1.5, nitrogen=0.05, phosphorus=0.02),
    'leaf': Resources(sugars=0.8, nitrogen=0.2, phosphorus=0.08),
    'flower': Resources(sugars=0.5, nitrogen=0.15, phosphorus=0.1),
}

# Respiration
BASE_RESPIRATION_RATE = 0.02  # Fraction of biomass per tick
Q10 = 2.0                      # Respiration doubles per 10°C
REFERENCE_TEMP = 20.0          # °C

# Uptake kinetics
MICHAELIS_CONSTANTS = {
    'nitrogen': 0.5,
    'phosphorus': 0.1,
    'potassium': 0.3,
}
ACTIVE_TRANSPORT_COST = 0.1   # Sugar per unit mineral

# Nectar
NECTAR_BASE_RATE = 1.0        # Base production per tick

# Pollen
POLLEN_NITROGEN_COST = 0.01
POLLEN_PHOSPHORUS_COST = 0.005
POLLEN_SUGAR_COST = 0.02

# Seeds
SEED_SUGAR_COST = 5.0
SEED_NITROGEN_COST = 0.5
SEED_PHOSPHORUS_COST = 0.3

# Death thresholds
LETHAL_SUGAR_DEBT = 10.0
LETHAL_WILTING_DURATION = 5   # ticks
LETHAL_DEFICIENCY_DURATION = 20

# Competition
SHADE_RADIUS = 0.5            # meters
LEAF_LIGHT_EXTINCTION = 0.7   # Light absorbed per unit LAI
```

---

## Part 7: Expected Emergent Behaviors

With this system, we should see:

1. **Resource competition** - Plants deplete local soil → spacing emerges
2. **Height competition** - Taller plants shade shorter → arms race or niche differentiation
3. **Root/shoot trade-offs** - Investment in roots vs leaves depends on limiting resource
4. **Nectar economics** - High-nectar flowers attract more pollinators but cost more
5. **Honest signaling** - Pigment costs correlate with nectar (same metabolic pool)
6. **Drought strategies** - Deep roots OR small leaves OR early stomata closure
7. **Nutrient strategies** - High uptake genes win in rich soil; efficient genes win in poor soil
8. **Life history trade-offs** - Fast growth + early reproduction vs slow growth + large reserves

---

## Part 8: Testing Strategy

### Unit Tests
- Resource arithmetic (addition, subtraction, clamping)
- Gene decoding (value → trait)
- Individual metabolic functions (photosynthesis, uptake, etc.)

### Integration Tests
- Plant survives with adequate resources
- Plant dies without water/sugar
- Growth occurs when resources available
- Seeds created after pollination

### Emergent Behavior Tests
- Run simulation 1000 generations
- Verify trait distributions shift based on environment
- Verify competition creates spatial patterns
- Verify resource-limited environments favor efficient genotypes

---

## Appendix: Gene Summary Table

| Category | Gene | Min | Max | Unit |
|----------|------|-----|-----|------|
| **Roots** | root_depth | 0.1 | 1.0 | m |
| | root_spread | 0.1 | 0.8 | m |
| | root_density | 0.2 | 1.0 | relative |
| | root_hair_length | 0.5 | 2.0 | mm |
| **Stems** | stem_height | 0.05 | 1.5 | m |
| | stem_thickness | 0.002 | 0.03 | m |
| | internode_length | 0.02 | 0.15 | m |
| | branch_angle | 15 | 85 | degrees |
| **Leaves** | leaf_length | 0.01 | 0.2 | m |
| | leaf_width | 0.005 | 0.15 | m |
| | leaf_thickness | 0.1 | 0.5 | mm |
| | stomata_density | 50 | 400 | per mm² |
| | leaf_angle | 0 | 80 | degrees |
| | leaves_per_node | 1 | 5 | count |
| **Flowers** | petal_size | 0.005 | 0.05 | m |
| | petal_count | 3 | 12 | count |
| | tube_depth | 0.001 | 0.03 | m |
| | nectar_gland_size | 0.1 | 1.0 | relative |
| | anther_size | 0.1 | 1.0 | relative |
| | ovule_count | 1 | 20 | count |
| | pigment_uv | 0.0 | 1.0 | reflectance |
| | pigment_blue | 0.0 | 1.0 | reflectance |
| | pigment_green | 0.0 | 1.0 | reflectance |
| | pigment_red | 0.0 | 1.0 | reflectance |
| **Regulation** | water_uptake_rate | 0.2 | 1.0 | fraction |
| | nitrogen_uptake_rate | 0.1 | 0.8 | fraction |
| | phosphorus_uptake_rate | 0.1 | 0.8 | fraction |
| | potassium_uptake_rate | 0.1 | 0.8 | fraction |
| | water_reserve_target | 0.3 | 0.9 | fraction |
| | sugar_reserve_target | 0.3 | 0.9 | fraction |
| | mineral_reserve_target | 0.3 | 0.9 | fraction |
| | repro_reserve_fraction | 0.1 | 0.5 | fraction |
| | root_growth_priority | 0.0 | 1.0 | weight |
| | stem_growth_priority | 0.0 | 1.0 | weight |
| | leaf_growth_priority | 0.0 | 1.0 | weight |
| | flower_growth_priority | 0.0 | 1.0 | weight |
| | drought_stomata_threshold | 0.1 | 0.5 | fraction |
| | starvation_growth_threshold | 0.1 | 0.4 | fraction |
| | reproduction_threshold | 0.4 | 0.8 | fraction |
| | wilting_point | 0.05 | 0.2 | fraction |
| | nectar_sugar_fraction | 0.1 | 0.4 | fraction |
| | nectar_amino_acid_fraction | 0.0 | 0.15 | fraction |
| | nectar_refill_rate | 0.1 | 1.0 | fraction |
| | pollen_production_rate | 0.1 | 1.0 | fraction |
| **Physiology** | photosynthesis_efficiency | 0.7 | 1.3 | multiplier |
| | respiration_rate | 0.8 | 1.2 | multiplier |
| | water_use_efficiency | 0.7 | 1.3 | multiplier |
| | nitrogen_use_efficiency | 0.7 | 1.3 | multiplier |
| | cold_tolerance | -10 | 40 | °C |
| | heat_tolerance | 20 | 50 | °C |
| | drought_tolerance | 0.5 | 1.5 | multiplier |
| | salt_tolerance | 0.0 | 1.0 | relative |

**Total: 50 genes**

---

*End of Plan*
