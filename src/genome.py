"""
Plant genome system.

Every gene is mutable. Genes encode to traits via min/max ranges.
50 genes across 6 categories: roots, stems, leaves, flowers, regulation, physiology.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Tuple, Optional
import random
import math


# Gene definitions: (min_value, max_value, default_gene_value)
# Gene values are 0-1, decoded to trait values in min-max range
GENE_DEFINITIONS: Dict[str, Tuple[float, float, float]] = {
    # === ROOT GENES ===
    'root_depth': (0.1, 1.0, 0.5),           # meters
    'root_spread': (0.1, 0.8, 0.5),          # meters
    'root_density': (0.2, 1.0, 0.5),         # relative
    'root_hair_length': (0.5, 2.0, 0.5),     # mm

    # === STEM GENES ===
    'stem_height': (0.05, 1.5, 0.3),         # meters
    'stem_thickness': (0.002, 0.03, 0.4),    # meters
    'internode_length': (0.02, 0.15, 0.5),   # meters
    'branch_angle': (15.0, 85.0, 0.5),       # degrees from stem
    'branch_probability': (0.0, 1.0, 0.3),   # chance of branch at each node
    'branch_length_ratio': (0.3, 0.8, 0.5),  # branch length as fraction of remaining stem
    'branches_per_node': (1.0, 3.0, 0.3),    # max branches at a node (floored to int)

    # === LEAF GENES ===
    'leaf_length': (0.01, 0.2, 0.4),         # meters
    'leaf_width': (0.005, 0.15, 0.4),        # meters
    'leaf_thickness': (0.1, 0.5, 0.5),       # mm
    'stomata_density': (50.0, 400.0, 0.5),   # per mm²
    'leaf_angle': (0.0, 80.0, 0.3),          # degrees from horizontal
    'leaves_per_node': (1.0, 5.0, 0.3),      # count (floored to int)

    # === FLOWER GENES ===
    'petal_size': (0.005, 0.05, 0.5),        # meters
    'petal_count': (3.0, 12.0, 0.4),         # count (floored to int)
    'tube_depth': (0.001, 0.03, 0.3),        # meters
    'nectar_gland_size': (0.1, 1.0, 0.5),    # relative
    'anther_size': (0.1, 1.0, 0.5),          # relative
    'ovule_count': (1.0, 20.0, 0.4),         # count (floored to int)
    'pigment_uv': (0.0, 1.0, 0.5),           # reflectance
    'pigment_blue': (0.0, 1.0, 0.5),         # reflectance
    'pigment_green': (0.0, 1.0, 0.3),        # reflectance
    'pigment_red': (0.0, 1.0, 0.5),          # reflectance
    'flowers_on_branches': (0.0, 1.0, 0.3),  # probability of flowers on branches vs terminal only

    # === SEED/GERMINATION GENES ===
    'seed_dormancy': (5.0, 80.0, 0.2),       # minimum ticks before germination (reduced range)
    'germination_temp_min': (5.0, 15.0, 0.5),  # minimum temperature for germination (°C)
    'germination_temp_max': (25.0, 40.0, 0.5), # maximum temperature for germination (°C)
    'germination_light_req': (0.0, 0.3, 0.1),  # minimum light needed (0=dark germinator) - REDUCED
    'seedling_shade_tolerance': (0.02, 0.25, 0.3),  # minimum light for seedling survival - REDUCED

    # === SEED DISPERSAL GENES ===
    'seed_mass': (0.1, 5.0, 0.4),            # grams (affects fall speed)
    'seed_adhesion': (0.0, 1.0, 0.3),        # stickiness to pollinators (0=none, 1=very sticky)
    'seed_wing_ratio': (0.0, 0.8, 0.2),      # wing area relative to mass (wind dispersal)

    # === SEED POD VISUAL GENES ===
    'pod_size': (0.002, 0.02, 0.5),          # meters
    'pod_color_r': (0.3, 1.0, 0.4),          # red component (brown to bright)
    'pod_color_g': (0.2, 0.8, 0.5),          # green component
    'pod_color_b': (0.1, 0.6, 0.3),          # blue component

    # === TREE ARCHITECTURE GENES ===
    # Trunk characteristics
    'trunk_split_probability': (0.0, 0.8, 0.3),  # 0=single trunk (conifer), 0.8=multi-trunk (shrub)
    'trunk_split_height': (0.2, 0.8, 0.5),       # where splits occur (fraction of height)
    'trunk_split_angle': (15.0, 60.0, 0.4),      # degrees (narrow=columnar, wide=spreading)
    'trunk_taper': (0.1, 0.9, 0.5),              # 0.1=cylinder, 0.9=sharp taper

    # Branching architecture
    'branch_recursion_depth': (1.0, 4.0, 0.4),   # sub-branch levels (1-4, floored to int)
    'branch_density': (0.3, 1.0, 0.5),           # sparse to dense branching
    'branch_droop': (-0.3, 0.5, 0.5),            # -=upward (spruce), +=downward (willow)
    'apical_dominance': (0.0, 1.0, 0.5),         # 1=strong central leader, 0=rounded crown

    # Crown shape
    'crown_width_ratio': (0.3, 2.0, 0.5),        # narrow=columnar, wide=spreading
    'crown_base_height': (0.3, 0.8, 0.5),        # where crown starts (fraction of total height)

    # Leaf form
    'leaf_clustering': (0.0, 1.0, 0.5),          # 0=spread evenly, 1=clustered at tips
    'leaf_retention': (0.3, 1.0, 0.7),           # deciduous to evergreen

    # === GRASS ARCHITECTURE GENES ===
    # Growth form and spreading
    'grass_clumping': (0.0, 1.0, 0.5),           # 0=spreading (rhizomatous), 1=tight clumping
    'stolon_length': (0.0, 0.8, 0.3),            # runner spread distance (meters)
    'stolon_frequency': (0.0, 1.0, 0.3),         # how many runners produced
    'clump_diameter': (0.05, 0.5, 0.2),          # size of bunch (meters)
    'tiller_density': (5.0, 60.0, 0.5),          # shoots per clump (count)

    # Blade characteristics
    'blade_length': (0.03, 1.2, 0.3),            # grass blade length (meters)
    'blade_width': (0.001, 0.015, 0.3),          # grass blade width (meters)
    'blade_stiffness': (0.0, 1.0, 0.5),          # 0=limp/weeping, 1=stiff/upright
    'blade_arch': (0.0, 1.0, 0.4),               # 0=upright, 1=strongly arching/fountaining

    # Flowering culms (seed stalks)
    'culm_height_ratio': (1.0, 2.5, 0.5),        # culm height as multiple of blade length
    'culm_frequency': (0.1, 0.9, 0.5),           # fraction of tillers that flower
    'inflorescence_size': (0.02, 0.3, 0.4),      # size of seed head (meters)
    'inflorescence_openness': (0.0, 1.0, 0.5),   # 0=tight spike, 1=open airy panicle

    # === REGULATION GENES ===
    # Uptake rates
    'water_uptake_rate': (0.2, 1.0, 0.6),    # max fraction per tick
    'nitrogen_uptake_rate': (0.1, 0.8, 0.5),
    'phosphorus_uptake_rate': (0.1, 0.8, 0.5),
    'potassium_uptake_rate': (0.1, 0.8, 0.5),

    # Reserve targets
    'water_reserve_target': (0.3, 0.9, 0.6), # target fill level
    'sugar_reserve_target': (0.3, 0.9, 0.5),
    'mineral_reserve_target': (0.3, 0.9, 0.5),
    'repro_reserve_fraction': (0.1, 0.5, 0.3), # fraction to reproduction

    # Growth priorities (normalized at runtime)
    'root_growth_priority': (0.0, 1.0, 0.4),
    'stem_growth_priority': (0.0, 1.0, 0.3),
    'leaf_growth_priority': (0.0, 1.0, 0.5),
    'flower_growth_priority': (0.0, 1.0, 0.3),

    # Stress response thresholds
    'drought_stomata_threshold': (0.1, 0.5, 0.4),  # water level to close stomata
    'starvation_growth_threshold': (0.1, 0.4, 0.3), # sugar level to stop growth
    'reproduction_threshold': (0.3, 0.65, 0.4),     # reserves to allow flowering (sustainable balance)
    'wilting_point': (0.05, 0.2, 0.5),              # critical water level

    # Nectar/pollen strategy
    'nectar_sugar_fraction': (0.1, 0.4, 0.5),      # sugar concentration
    'nectar_amino_acid_fraction': (0.0, 0.15, 0.3), # nitrogen investment
    'nectar_refill_rate': (0.1, 1.0, 0.5),         # refill speed
    'nectar_investment': (0.0, 1.0, 0.7),          # willingness to produce nectar (0=cheater, 1=honest)
    'pollen_production_rate': (0.1, 1.0, 0.5),     # production speed

    # === PHYSIOLOGY GENES ===
    'photosynthesis_efficiency': (0.7, 1.3, 0.5),  # multiplier
    'respiration_rate': (0.8, 1.2, 0.5),           # multiplier
    'water_use_efficiency': (0.7, 1.3, 0.5),       # water per CO2
    'nitrogen_use_efficiency': (0.7, 1.3, 0.5),    # N per protein
    'cold_tolerance': (-10.0, 40.0, 0.5),          # optimal temp °C
    'heat_tolerance': (20.0, 50.0, 0.5),           # max temp °C
    'drought_tolerance': (0.5, 1.5, 0.5),          # survival multiplier
    'salt_tolerance': (0.0, 1.0, 0.3),             # salinity resistance
}


@dataclass
class PlantGenome:
    """
    Complete plant genome with 50 genes.
    Each gene is a float 0-1, decoded to trait values via GENE_DEFINITIONS.
    """
    genes: Dict[str, float] = field(default_factory=dict)

    def __post_init__(self):
        # Initialize any missing genes to defaults
        for gene_name, (_, _, default) in GENE_DEFINITIONS.items():
            if gene_name not in self.genes:
                self.genes[gene_name] = default

    def get_gene(self, name: str) -> float:
        """Get raw gene value (0-1)."""
        return self.genes.get(name, GENE_DEFINITIONS[name][2])

    def get_trait(self, name: str) -> float:
        """Decode gene to trait value using min/max range."""
        gene_value = self.get_gene(name)
        min_val, max_val, _ = GENE_DEFINITIONS[name]
        return min_val + gene_value * (max_val - min_val)

    def get_trait_int(self, name: str) -> int:
        """Get trait as integer (for counts)."""
        return int(self.get_trait(name))

    def mutate(self, mutation_rate: float = 0.08, mutation_strength: float = 0.06) -> PlantGenome:
        """
        Create a mutated copy of this genome.

        Balanced mutation rates allow both species cohesion and speciation.

        Args:
            mutation_rate: Probability each gene mutates (0.08 for speciation balance)
            mutation_strength: Standard deviation of mutation (0.06)
        """
        new_genes = {}

        for gene_name, gene_value in self.genes.items():
            if random.random() < mutation_rate:
                # Apply gaussian mutation
                delta = random.gauss(0, mutation_strength)
                new_value = gene_value + delta
                # Clamp to 0-1
                new_value = max(0.0, min(1.0, new_value))
                new_genes[gene_name] = new_value
            else:
                new_genes[gene_name] = gene_value

        return PlantGenome(genes=new_genes)

    @staticmethod
    def crossover(parent1: PlantGenome, parent2: PlantGenome) -> PlantGenome:
        """
        Create offspring genome by crossing two parents.
        Uses uniform crossover with some blending.
        """
        new_genes = {}

        for gene_name in GENE_DEFINITIONS:
            g1 = parent1.get_gene(gene_name)
            g2 = parent2.get_gene(gene_name)

            # 40% chance each parent, 20% chance blend
            r = random.random()
            if r < 0.4:
                new_genes[gene_name] = g1
            elif r < 0.8:
                new_genes[gene_name] = g2
            else:
                # Blend with random weight
                w = random.random()
                new_genes[gene_name] = g1 * w + g2 * (1 - w)

        return PlantGenome(genes=new_genes)

    @staticmethod
    def random() -> PlantGenome:
        """Create a completely random genome."""
        genes = {
            name: random.random()
            for name in GENE_DEFINITIONS
        }
        return PlantGenome(genes=genes)

    @staticmethod
    def default() -> PlantGenome:
        """Create genome with all default values."""
        genes = {
            name: default
            for name, (_, _, default) in GENE_DEFINITIONS.items()
        }
        return PlantGenome(genes=genes)

    def genetic_distance(self, other: PlantGenome) -> float:
        """
        Calculate genetic distance to another genome (0-1).

        Weights visible traits (colors, sizes, shapes) higher than invisible metabolic traits.
        This creates tighter species where members look similar.
        """
        # Define trait categories with weights
        visual_traits = {
            # Colors (most important for species recognition)
            'pigment_uv', 'pigment_blue', 'pigment_green', 'pigment_red',
            'pod_color_r', 'pod_color_g', 'pod_color_b',
            # Sizes and shapes (visible morphology)
            'petal_size', 'petal_count', 'tube_depth', 'flower_display_area',
            'leaf_length', 'leaf_width', 'stem_height', 'stem_thickness',
            'pod_size', 'seed_mass',
        }

        metabolic_traits = {
            # Internal processes (not directly visible)
            'photosynthesis_efficiency', 'respiration_rate', 'water_use_efficiency',
            'nitrogen_use_efficiency', 'water_uptake_rate', 'nitrogen_uptake_rate',
            'phosphorus_uptake_rate', 'potassium_uptake_rate',
        }

        total_diff = 0.0
        total_weight = 0.0

        for gene_name in GENE_DEFINITIONS:
            g1 = self.get_gene(gene_name)
            g2 = other.get_gene(gene_name)
            diff = abs(g1 - g2)

            # Apply weights
            if gene_name in visual_traits:
                weight = 2.0  # Visual traits count double
            elif gene_name in metabolic_traits:
                weight = 0.5  # Metabolic traits count half
            else:
                weight = 1.0  # Normal weight

            total_diff += diff * weight
            total_weight += weight

        return total_diff / total_weight if total_weight > 0 else 0.0

    def copy(self) -> PlantGenome:
        """Create an exact copy."""
        return PlantGenome(genes=dict(self.genes))


@dataclass
class DecodedTraits:
    """
    All traits decoded from genome, plus derived values.
    Computed once and cached for performance.
    """
    # Raw trait values (direct from genes)
    root_depth: float = 0.0
    root_spread: float = 0.0
    root_density: float = 0.0
    root_hair_length: float = 0.0

    stem_height: float = 0.0
    stem_thickness: float = 0.0
    internode_length: float = 0.0
    branch_angle: float = 0.0
    branch_probability: float = 0.0
    branch_length_ratio: float = 0.0
    branches_per_node: int = 1

    leaf_length: float = 0.0
    leaf_width: float = 0.0
    leaf_thickness: float = 0.0
    stomata_density: float = 0.0
    leaf_angle: float = 0.0
    leaves_per_node: int = 1

    petal_size: float = 0.0
    petal_count: int = 5
    tube_depth: float = 0.0
    nectar_gland_size: float = 0.0
    anther_size: float = 0.0
    ovule_count: int = 1
    pigment_uv: float = 0.0
    pigment_blue: float = 0.0
    pigment_green: float = 0.0
    pigment_red: float = 0.0
    flowers_on_branches: float = 0.0

    # Seed/germination traits
    seed_dormancy: float = 0.0
    germination_temp_min: float = 0.0
    germination_temp_max: float = 0.0
    germination_light_req: float = 0.0
    seedling_shade_tolerance: float = 0.0

    # Seed dispersal traits
    seed_mass: float = 0.0
    seed_adhesion: float = 0.0
    seed_wing_ratio: float = 0.0

    # Seed pod visual traits
    pod_size: float = 0.0
    pod_color_r: float = 0.0
    pod_color_g: float = 0.0
    pod_color_b: float = 0.0

    # Tree architecture traits
    trunk_split_probability: float = 0.0
    trunk_split_height: float = 0.0
    trunk_split_angle: float = 0.0
    trunk_taper: float = 0.0
    branch_recursion_depth: float = 0.0
    branch_density: float = 0.0
    branch_droop: float = 0.0
    apical_dominance: float = 0.0
    crown_width_ratio: float = 0.0
    crown_base_height: float = 0.0
    leaf_clustering: float = 0.0
    leaf_retention: float = 0.0

    # Grass architecture traits
    grass_clumping: float = 0.0
    stolon_length: float = 0.0
    stolon_frequency: float = 0.0
    clump_diameter: float = 0.0
    tiller_density: float = 0.0
    blade_length: float = 0.0
    blade_width: float = 0.0
    blade_stiffness: float = 0.0
    blade_arch: float = 0.0
    culm_height_ratio: float = 0.0
    culm_frequency: float = 0.0
    inflorescence_size: float = 0.0
    inflorescence_openness: float = 0.0

    water_uptake_rate: float = 0.0
    nitrogen_uptake_rate: float = 0.0
    phosphorus_uptake_rate: float = 0.0
    potassium_uptake_rate: float = 0.0
    water_reserve_target: float = 0.0
    sugar_reserve_target: float = 0.0
    mineral_reserve_target: float = 0.0
    repro_reserve_fraction: float = 0.0
    root_growth_priority: float = 0.0
    stem_growth_priority: float = 0.0
    leaf_growth_priority: float = 0.0
    flower_growth_priority: float = 0.0
    drought_stomata_threshold: float = 0.0
    starvation_growth_threshold: float = 0.0
    reproduction_threshold: float = 0.0
    wilting_point: float = 0.0
    nectar_sugar_fraction: float = 0.0
    nectar_amino_acid_fraction: float = 0.0
    nectar_refill_rate: float = 0.0
    nectar_investment: float = 0.0
    pollen_production_rate: float = 0.0

    photosynthesis_efficiency: float = 0.0
    respiration_rate: float = 0.0
    water_use_efficiency: float = 0.0
    nitrogen_use_efficiency: float = 0.0
    cold_tolerance: float = 0.0
    heat_tolerance: float = 0.0
    drought_tolerance: float = 0.0
    salt_tolerance: float = 0.0

    # === DERIVED VALUES ===
    root_surface_area: float = 0.0
    leaf_area: float = 0.0
    node_count: int = 1
    total_leaf_area: float = 0.0
    flower_display_area: float = 0.0
    vascular_capacity: float = 0.0

    @staticmethod
    def from_genome(genome: PlantGenome) -> DecodedTraits:
        """Decode all traits from a genome."""
        traits = DecodedTraits()

        # Decode all genes
        for gene_name in GENE_DEFINITIONS:
            if gene_name in ('petal_count', 'ovule_count', 'leaves_per_node', 'branches_per_node'):
                value = genome.get_trait_int(gene_name)
            else:
                value = genome.get_trait(gene_name)
            setattr(traits, gene_name, value)

        # Calculate derived values
        traits._calculate_derived()

        return traits

    def _calculate_derived(self):
        """Calculate derived trait values."""
        # Root surface area
        # Approximate: spread² gives area, density and hair length increase surface
        self.root_surface_area = (
            math.pi * self.root_spread ** 2 *
            self.root_density *
            self.root_hair_length * 0.1
        )

        # Single leaf area (ellipse approximation)
        self.leaf_area = math.pi * (self.leaf_length / 2) * (self.leaf_width / 2)

        # Number of nodes on stem
        if self.internode_length > 0:
            self.node_count = max(1, int(self.stem_height / self.internode_length))
        else:
            self.node_count = 1

        # Total leaf area
        self.total_leaf_area = self.leaf_area * self.leaves_per_node * self.node_count

        # Flower display area
        self.flower_display_area = math.pi * (self.petal_size ** 2) * self.petal_count

        # Vascular capacity (water transport limit)
        # Based on pipe flow: capacity ~ radius²
        radius = self.stem_thickness / 2
        self.vascular_capacity = math.pi * radius ** 2 * 1000  # Arbitrary scale

    def get_normalized_growth_priorities(self) -> Dict[str, float]:
        """Get growth priorities normalized to sum to 1."""
        total = (self.root_growth_priority + self.stem_growth_priority +
                 self.leaf_growth_priority + self.flower_growth_priority)

        if total <= 0:
            return {'root': 0.25, 'stem': 0.25, 'leaf': 0.25, 'flower': 0.25}

        return {
            'root': self.root_growth_priority / total,
            'stem': self.stem_growth_priority / total,
            'leaf': self.leaf_growth_priority / total,
            'flower': self.flower_growth_priority / total,
        }

    def get_color_rgb(self) -> Tuple[int, int, int]:
        """Convert pigment genes to approximate RGB color."""
        # Simplified: use blue, green, red directly
        # In reality, plant pigments are more complex
        r = int(self.pigment_red * 255)
        g = int(self.pigment_green * 255)
        b = int(self.pigment_blue * 255)

        # Ensure minimum brightness
        if r + g + b < 100:
            r = max(r, 50)
            g = max(g, 50)
            b = max(b, 50)

        return (r, g, b)

    def get_color_with_uv(self) -> Tuple[float, float, float, float]:
        """Get full color including UV channel."""
        return (self.pigment_uv, self.pigment_blue, self.pigment_green, self.pigment_red)
