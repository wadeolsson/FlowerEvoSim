import colorsys
import math
import random
import uuid
from collections import defaultdict

from pollinators import Pollinator, PollinatorSpecies, create_default_pollinator_species

# ---------------------------
# CONFIG
# ---------------------------
MUTATION_RATE = 0.01    # per allele
SPECIATION_THRESHOLD = 0.20  # percent difference (0..1) to count as different species
HARD_SPECIES_BARRIER = True  # if True: only same species may mate. If False: hybrids allowed with fertility penalty
FERTILITY_PENALTY_PER_DIST = 0.5  # multiplies fertility for distance 1.0 (only used if HARD_SPECIES_BARRIER=False)
INITIAL_POP_SIZE = 30
TARGET_POP_SIZE = 40
GENERATIONS = 20
MIN_LIFESPAN = 5
MAX_LIFESPAN = 15
WORLD_WIDTH = 1200
WORLD_HEIGHT = 600
SPECIES_BASE_RADIUS = 48
SPECIES_RADIUS_STEP = 54
SPECIES_MEMBER_SPREAD = 42
POLLINATORS_PER_BIOME = 3
POLLINATOR_VISITS_PER_STEP = 1
ENVIRONMENTAL_BASE_SURVIVAL = 0.97
GENE_ORDER = ["H", "S", "L", "T", "C1", "C2", "C3", "F", "O", "P", "N", "D", "C"]
ALLELES = {
    "H": ["H", "h"],   # Height
    "S": ["S", "s"],   # Stem strength
    "L": ["L", "l"],   # Leaf size
    "T": ["T", "t"],   # Leaf texture
    "C1": ["C", "c"],  # Anthocyanin (red/purple)
    "C2": ["Y", "y"],  # Carotenoid (yellow)
    "C3": ["B", "b"],  # Blue modifier
    "F": ["F", "f"],   # Flower size
    "O": ["O", "o"],   # Openness
    "P": ["P", "p"],   # Pollen
    "N": ["N", "n"],   # Nectar
    "D": ["D", "d"],   # Drought tolerance
    "C": ["W", "w"],   # Cold tolerance (W=Winter-hardy)
}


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

# ---------------------------
# GENOME / TRAIT HELPERS
# ---------------------------
def make_random_genome():
    """Return genome string with 2 alleles per locus in GENE_ORDER."""
    genome = ""
    for locus in GENE_ORDER:
        genome += random.choice(ALLELES[locus])
        genome += random.choice(ALLELES[locus])
    return genome

def mutate_allele(locus, allele):
    """Return allele flipped to alternate with probability MUTATION_RATE."""
    if random.random() < MUTATION_RATE:
        options = ALLELES[locus]
        # pick different allele (handles two-allele loci)
        alt = random.choice([a for a in options if a != allele])
        return alt
    return allele

def crossover(mom_genome, dad_genome):
    """Pick one allele from each parent per locus, maybe mutate, sort pair."""
    if len(mom_genome) != len(dad_genome):
        raise ValueError("Parent genomes must be same length")
    child = ""
    for i, locus in enumerate(GENE_ORDER):
        mom_pair = mom_genome[2*i:2*i+2]
        dad_pair = dad_genome[2*i:2*i+2]
        a1 = random.choice(mom_pair)
        a2 = random.choice(dad_pair)
        a1 = mutate_allele(locus, a1)
        a2 = mutate_allele(locus, a2)
        child += "".join(sorted([a1, a2]))  # deterministic order for readability
    return child

# ---------------------------
# SPECIES REGISTRY
# ---------------------------
class Species:
    def __init__(self, rep_genome, parent_id=None, color=None, background_color=None, hsv=None):
        self.id = "S" + uuid.uuid4().hex[:6]  # short unique id
        self.parent_id = parent_id
        self.representative = rep_genome  # genome used as representative
        self.members = []  # store Flower objects (or references)
        self.children = []  # child species ids
        self.color = color if color is not None else (200, 200, 200)
        self.background_color = background_color if background_color is not None else lighten_color(self.color)
        self.hsv = hsv if hsv is not None else (0.0, 0.0, 0.8)

    def add_member(self, flower):
        self.members.append(flower)

class SpeciesRegistry:
    def __init__(self, threshold=SPECIATION_THRESHOLD):
        self.species = []  # list of Species objects
        self.threshold = threshold
        self._species_index = {}

    def genome_distance(self, g1, g2):
        """Compute percent allele differences between two genomes (0..1)."""
        if len(g1) != len(g2):
            raise ValueError("Genome lengths differ")
        total = len(g1)  # allele count
        diffs = sum(1 for a, b in zip(g1, g2) if a != b)
        return diffs / total

    def find_closest_species(self, genome):
        """Return (species_obj, distance) for the closest representative or (None, None)."""
        if not self.species:
            return None, None
        best = None
        best_d = 1.0 + 1e-9
        for s in self.species:
            d = self.genome_distance(genome, s.representative)
            if d < best_d:
                best_d = d
                best = s
        return best, best_d

    def register(self, flower):
        """Assign a species to the flower (possibly creating a new species).
           The flower object will have attribute .species_id set.
        """
        g = flower.genome
        if not self.species:
            # create first species
            rgb, bg, hsv = generate_species_palette(parent_species=None)
            s = Species(rep_genome=g, parent_id=None, color=rgb, background_color=bg, hsv=hsv)
            s.add_member(flower)
            self.species.append(s)
            self._species_index[s.id] = s
            flower.species_id = s.id
            return s.id

        best, d = self.find_closest_species(g)
        if d is None:
            # fallback to create species
            rgb, bg, hsv = generate_species_palette(parent_species=None)
            s = Species(rep_genome=g, parent_id=None, color=rgb, background_color=bg, hsv=hsv)
            s.add_member(flower)
            self.species.append(s)
            self._species_index[s.id] = s
            flower.species_id = s.id
            return s.id

        if d <= self.threshold:
            # belongs to existing species
            best.add_member(flower)
            flower.species_id = best.id
            # (Optional) update representative to be a consensus/average later
            return best.id
        else:
            # make new species with parent = best.id
            rgb, bg, hsv = generate_species_palette(parent_species=best)
            s_new = Species(rep_genome=g, parent_id=best.id, color=rgb, background_color=bg, hsv=hsv)
            s_new.add_member(flower)
            self.species.append(s_new)
            self._species_index[s_new.id] = s_new
            # register lineage
            best.children.append(s_new.id)
            flower.species_id = s_new.id
            return s_new.id

    # convenience helper to produce a 2D list of species and their members' genomes
    def species_matrix(self):
        """Return list-of-lists: [species_id, parent_id, representative, [member_genomes...]]"""
        matrix = []
        for s in self.species:
            member_genomes = [m.genome for m in s.members]
            matrix.append([s.id, s.parent_id, s.representative, member_genomes])
        return matrix

    def reset_memberships(self):
        for s in self.species:
            s.members = []

    def reassign_population(self, flowers):
        self.reset_memberships()
        for flower in flowers:
            # ensure alive flowers only
            if flower.alive:
                self.register(flower)

    def get_species(self, species_id):
        return self._species_index.get(species_id)

# ---------------------------
# FLOWER CLASS
# ---------------------------
class Flower:
    def __init__(
        self,
        genome=None,
        registry: SpeciesRegistry = None,
        lifespan=None,
        biome=None,
        position=None,
    ):
        self.uid = uuid.uuid4().hex[:8]
        self.genome = genome if genome is not None else make_random_genome()
        self.traits = self.decode_traits()
        self.species_id = None
        self.age = 0
        self.lifespan = lifespan if lifespan is not None else random.randint(MIN_LIFESPAN, MAX_LIFESPAN)
        self.alive = True
        self.biome = biome
        self.position = position if position is not None else (random.random(), random.random())
        # Register with provided registry (if any)
        if registry is not None:
            registry.register(self)

    def decode_traits(self):
        """Return phenotype dictionary based on genome."""
        traits = {}
        def locus(name):
            i = GENE_ORDER.index(name)
            return self.genome[2*i:2*i+2]

        # Height (simple dominance)
        h = locus("H")
        traits["height"] = 15 if "H" in h else 5

        # Stem
        s = locus("S")
        traits["stem_strength"] = "thick" if "S" in s else "weak"

        # Leaf size
        l = locus("L")
        traits["leaf_size"] = "large" if "L" in l else "small"

        # Leaf texture
        t = locus("T")
        traits["leaf_texture"] = "hairy" if "T" in t else "smooth"

        # Color (combinational)
        c1, c2, c3 = locus("C1"), locus("C2"), locus("C3")
        if "C" in c1 and "B" in c3:
            traits["color"] = "blue"
        elif "C" in c1:
            traits["color"] = "red/purple"
        elif "Y" in c2:
            traits["color"] = "yellow"
        else:
            traits["color"] = "white"

        # Flower size
        f = locus("F")
        traits["flower_size"] = "large" if "F" in f else "small"

        # Openness
        o = locus("O")
        traits["openness"] = "open" if "O" in o else "tubular"

        # Pollen & nectar
        p = locus("P"); n = locus("N")
        traits["pollen"] = "high" if "P" in p else "low"
        traits["nectar"] = "high" if "N" in n else "low"

        # Tolerances
        d = locus("D"); c = locus("C")
        traits["drought_tolerance"] = "high" if "D" in d else "low"
        traits["cold_tolerance"] = "hardy" if "W" in c else "sensitive"

        return traits

    def step(self):
        if not self.alive:
            return
        self.age += 1
        if self.age >= self.lifespan:
            self.die()

    def die(self):
        self.alive = False

    def set_position(self, position):
        self.position = position

    def reproduce_with(
        self,
        partner,
        registry: SpeciesRegistry = None,
        biome=None,
        position=None,
        lifespan=None,
    ):
        """Generate offspring flower -> will be registered if registry passed."""
        if not self.alive or not partner.alive:
            return None
        # Optionally enforce species barrier or compute fertility penalty
        if HARD_SPECIES_BARRIER:
            if self.species_id is None or partner.species_id is None:
                # if either isn't registered, allow crossing but warn in logs (or you can treat as allowed)
                pass
            elif self.species_id != partner.species_id:
                # disallow mating by returning None
                return None
        else:
            # Soft barrier: allow mating but reduce chance of producing offspring based on distance
            if registry is not None:
                d = registry.genome_distance(self.genome, partner.genome)
                fertility = max(0.0, 1.0 - d * FERTILITY_PENALTY_PER_DIST)
                # chance to produce offspring
                if random.random() > fertility:
                    return None

        child_genome = crossover(self.genome, partner.genome)
        child = Flower(
            genome=child_genome,
            registry=registry,
            lifespan=lifespan,
            biome=biome,
            position=position,
        )
        return child

    def __repr__(self):
        status = "alive" if self.alive else "dead"
        return (
            f"<Flower species={self.species_id} age={self.age}/{self.lifespan} "
            f"state={status} genome={self.genome} traits={self.traits}>"
        )

    @property
    def display_color(self):
        palette = {
            "blue": (90, 130, 255),
            "red/purple": (220, 80, 160),
            "yellow": (240, 220, 80),
            "white": (240, 240, 240),
        }
        return palette.get(self.traits.get("color"), (200, 200, 200))

    @property
    def display_radius(self):
        base = 4
        if self.traits.get("flower_size") == "large":
            base += 3
        if self.traits.get("height", 0) >= 15:
            base += 1
        return base

    def genetic_distance_from_species(self, registry: SpeciesRegistry):
        if self.species_id is None:
            return 0.0
        species = registry.get_species(self.species_id)
        if species is None:
            return 0.0
        return registry.genome_distance(self.genome, species.representative)


class Biome:
    def __init__(self, name, x_range, y_range, color, survival_bias=None):
        self.name = name
        self.x_range = x_range
        self.y_range = y_range
        self.color = color
        self.survival_bias = survival_bias or {}

    def random_point(self):
        x = random.uniform(self.x_range[0], self.x_range[1])
        y = random.uniform(self.y_range[0], self.y_range[1])
        return x, y

    def clamp_point(self, point):
        x = clamp(point[0], self.x_range[0], self.x_range[1])
        y = clamp(point[1], self.y_range[0], self.y_range[1])
        return x, y

    def jitter_point(self, center, spread=0.05):
        x = random.gauss(center[0], spread)
        y = random.gauss(center[1], spread)
        return self.clamp_point((x, y))

    def to_rect(self, width, height):
        x0 = int(self.x_range[0] * width)
        x1 = int(self.x_range[1] * width)
        y0 = int(self.y_range[0] * height)
        y1 = int(self.y_range[1] * height)
        return x0, y0, x1 - x0, y1 - y0

    def survival_chance(self, flower):
        chance = ENVIRONMENTAL_BASE_SURVIVAL
        traits = getattr(flower, "traits", {})
        for trait_name, modifiers in self.survival_bias.items():
            value = traits.get(trait_name)
            modifier = modifiers.get(value, modifiers.get("*", 1.0))
            chance *= modifier
        return clamp(chance, 0.0, 1.0)


def default_biomes():
    return [
        Biome("Meadow", (0.0, 0.33), (0.05, 0.95), (110, 170, 110), survival_bias={}),
        Biome(
            "Desert",
            (0.33, 0.66),
            (0.1, 0.9),
            (194, 176, 120),
            survival_bias={
                "drought_tolerance": {"high": 1.05, "low": 0.45, "*": 0.8},
                "leaf_size": {"small": 1.0, "large": 0.7, "*": 0.9},
            },
        ),
        Biome(
            "Tundra",
            (0.66, 0.99),
            (0.08, 0.92),
            (160, 190, 210),
            survival_bias={
                "cold_tolerance": {"hardy": 1.05, "sensitive": 0.5, "*": 0.85},
                "flower_size": {"large": 0.85, "small": 1.05, "*": 1.0},
            },
        ),
    ]


class World:
    def __init__(
        self,
        initial_population=INITIAL_POP_SIZE,
        target_population=TARGET_POP_SIZE,
        registry=None,
        biomes=None,
        pollinator_species=None,
    ):
        self.registry = registry or SpeciesRegistry(threshold=SPECIATION_THRESHOLD)
        self.biomes = biomes if biomes is not None else default_biomes()
        self.population = []
        self.target_population = target_population
        self.tick = 0
        self.history = []
        self.pollinator_species = pollinator_species or create_default_pollinator_species()
        self.pollinators: list[Pollinator] = []

        for _ in range(initial_population):
            self.spawn_flower()

        self.spawn_pollinators()

    def spawn_flower(self, genome=None, biome=None, position=None, lifespan=None):
        biome = biome if biome is not None else random.choice(self.biomes)
        position = position if position is not None else biome.random_point()
        flower = Flower(
            genome=genome,
            registry=self.registry,
            lifespan=lifespan,
            biome=biome,
            position=position,
        )
        self.population.append(flower)
        return flower

    def spawn_pollinators(self):
        if not self.pollinator_species:
            return
        for biome in self.biomes:
            for _ in range(POLLINATORS_PER_BIOME):
                species = random.choice(self.pollinator_species)
                pollinator = Pollinator(species=species, biome=biome)
                self.pollinators.append(pollinator)

    def create_offspring(self, mom: Flower, dad: Flower):
        child_biome = self.resolve_child_biome(mom, dad)
        child_position = self.resolve_child_position(child_biome, mom.position, dad.position)
        child_lifespan = random.randint(MIN_LIFESPAN, MAX_LIFESPAN)
        child = mom.reproduce_with(
            dad,
            registry=self.registry,
            biome=child_biome,
            position=child_position,
            lifespan=child_lifespan,
        )
        if child:
            self.population.append(child)
        return child

    def resolve_child_biome(self, parent_a, parent_b):
        options = [b for b in (parent_a.biome, parent_b.biome) if b is not None]
        if not options:
            return random.choice(self.biomes)
        return random.choice(options)

    def resolve_child_position(self, biome, pos_a, pos_b):
        if pos_a is None or pos_b is None:
            return biome.random_point()
        center = ((pos_a[0] + pos_b[0]) / 2, (pos_a[1] + pos_b[1]) / 2)
        return biome.jitter_point(center, spread=0.04)

    def step(self):
        self.tick += 1
        births = []
        deaths = []
        pollination_events = []

        # Aging pass
        for flower in list(self.population):
            was_alive = flower.alive
            flower.step()
            if was_alive and not flower.alive:
                deaths.append(flower)

        # Environmental pressure
        for flower in list(self.population):
            if not flower.alive:
                continue
            biome = flower.biome if flower.biome is not None else random.choice(self.biomes)
            if random.random() > biome.survival_chance(flower):
                flower.die()
                deaths.append(flower)

        self.population = [f for f in self.population if f.alive]

        # Update pollinator positions
        for pollinator in self.pollinators:
            pollinator.move()

        living_flowers = [f for f in self.population if f.alive]

        if self.pollinators and living_flowers:
            for pollinator in self.pollinators:
                for _ in range(POLLINATOR_VISITS_PER_STEP):
                    visit = pollinator.visit(living_flowers)
                    if not visit:
                        continue
                    mom, dad = visit["pair"]
                    success = False
                    child = None
                    if random.random() <= visit["success_chance"]:
                        child = self.create_offspring(mom, dad)
                        if child:
                            births.append(child)
                            success = True
                    pollination_events.append(
                        {
                            "pollinator": pollinator,
                            "pair": visit["pair"],
                            "success": success,
                            "child": child,
                        }
                    )
        else:
            random.shuffle(living_flowers)
            for idx in range(0, len(living_flowers) - 1, 2):
                mom = living_flowers[idx]
                dad = living_flowers[idx + 1]
                child = self.create_offspring(mom, dad)
                if child:
                    births.append(child)

        while len(self.population) < self.target_population:
            births.append(self.spawn_flower())

        self.registry.reassign_population(self.population)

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
        }

    def species_layout(self, width, height):
        return compute_species_layout(self.registry.species, width, height)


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


def compute_species_layout(species_list, width, height):
    if not species_list:
        return {}

    depths = compute_species_depths(species_list)
    max_depth = max(depths.values()) if depths else 0
    min_dimension = min(width, height)
    radial_gap = clamp(
        (min_dimension / 2 - SPECIES_BASE_RADIUS) / max(1, max_depth + 1),
        60,
        min_dimension / 2 - SPECIES_BASE_RADIUS,
    )
    center = (width / 2, height / 2)
    layout = {}

    root_species = [s for s in species_list if depths.get(s.id, 0) == 0]
    if not root_species:
        root_species = [species_list[0]]

    root_count = len(root_species)
    for idx, species in enumerate(root_species):
        angle = (2 * math.pi * idx / root_count) if root_count > 1 else 0.0
        ring_radius = radial_gap
        radius = SPECIES_BASE_RADIUS + min(18, len(species.members) * 0.9)
        x = center[0] + math.cos(angle) * ring_radius
        y = center[1] + math.sin(angle) * ring_radius
        x = clamp(x, radius, width - radius)
        y = clamp(y, radius, height - radius)
        layout[species.id] = {
            "center": (x, y),
            "radius": radius,
            "angle": angle,
            "depth": 0,
            "species": species,
        }

    sibling_counts = defaultdict(int)
    for species in species_list:
        sibling_counts[species.parent_id] += 1

    sibling_offsets = defaultdict(int)

    ordered_species = sorted(species_list, key=lambda s: depths.get(s.id, 0))
    order_index = {species.id: idx for idx, species in enumerate(ordered_species)}
    for species in ordered_species:
        depth = depths.get(species.id, 0)
        if depth == 0:
            continue

        parent_entry = layout.get(species.parent_id)
        base_angle = parent_entry["angle"] if parent_entry else (
            2 * math.pi * order_index.get(species.id, 0) / max(1, len(ordered_species))
        )
        count = max(1, sibling_counts.get(species.parent_id, 1))
        offset_index = sibling_offsets[species.parent_id]
        sibling_offsets[species.parent_id] += 1
        spread = clamp(math.pi / max(2, count), 0.18, 0.9)
        offset = (offset_index - (count - 1) / 2) * spread
        angle = base_angle + offset

        ring_radius = radial_gap * (depth + 1)
        radius = SPECIES_BASE_RADIUS + min(18, len(species.members) * 0.9)
        x = center[0] + math.cos(angle) * ring_radius
        y = center[1] + math.sin(angle) * ring_radius
        x = clamp(x, radius, width - radius)
        y = clamp(y, radius, height - radius)

        layout[species.id] = {
            "center": (x, y),
            "radius": radius,
            "angle": angle,
            "depth": depth,
            "species": species,
        }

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

# ---------------------------
# SIMPLE POPULATION / EVOLUTION LOOP (Demo)
# ---------------------------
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

if __name__ == "__main__":
    demo_evolution()
