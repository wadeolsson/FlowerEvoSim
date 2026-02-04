"""
Flower Evolution Simulator - Side Profile Visualizer
Shows the world in 2D side view with genetically-rendered plants.
"""

import pygame
import math
import colorsys
import random
from typing import List, Tuple, Optional

from .simulation import World, WORLD_WIDTH, WORLD_HEIGHT, DISPLAY_SCALE
from .plant import Plant, LifeStage
from .genome import DecodedTraits

# =============================================================================
# DISPLAY SETTINGS
# =============================================================================

WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 900

# Main view dimensions
VIEW_WIDTH = 1000
VIEW_HEIGHT = 850

# Info panel
PANEL_WIDTH = WINDOW_WIDTH - VIEW_WIDTH
PANEL_HEIGHT = WINDOW_HEIGHT

# Ground position (where soil meets air)
GROUND_Y = 650
SKY_HEIGHT = GROUND_Y
SOIL_HEIGHT = VIEW_HEIGHT - GROUND_Y

# Plant rendering scale (pixels per meter for plants)
PLANT_SCALE = 300

# Camera/viewport
CAMERA_SPEED = 20
MIN_ZOOM = 0.5
MAX_ZOOM = 2.0

# Colors
SKY_COLOR_DAY = (135, 180, 220)
SKY_COLOR_NIGHT = (20, 25, 40)
GROUND_COLOR = (120, 95, 70)  # Lighter brown for better root visibility
GRASS_TOP_COLOR = (60, 120, 50)
SOIL_DARK = (90, 75, 55)  # Lighter
SOIL_WET = (70, 60, 45)   # Lighter

BACKGROUND = (20, 22, 28)
TEXT_COLOR = (220, 220, 230)
GRID_COLOR = (40, 42, 50)

FPS = 30


# =============================================================================
# PLANT RENDERER (adapted from test harness)
# =============================================================================

def draw_leaf(surface: pygame.Surface, attach_x: int, attach_y: int,
              angle: float, length: int, width: int,
              leaf_color: Tuple[int, int, int], vein_color: Tuple[int, int, int]):
    """Draw a single leaf at the given position and angle."""
    if length < 3:
        return

    # Calculate tip position
    tip_x = attach_x + int(math.cos(angle) * length)
    tip_y = attach_y + int(math.sin(angle) * length)

    # Perpendicular for width
    perp_angle = angle + math.pi / 2
    half_width = width / 2

    # Midpoint (widest part of leaf)
    mid_x = attach_x + int(math.cos(angle) * length * 0.4)
    mid_y = attach_y + int(math.sin(angle) * length * 0.4)

    # Leaf shape points
    leaf_points = [
        (attach_x, attach_y),
        (mid_x + int(math.cos(perp_angle) * half_width),
         mid_y + int(math.sin(perp_angle) * half_width)),
        (tip_x, tip_y),
        (mid_x - int(math.cos(perp_angle) * half_width),
         mid_y - int(math.sin(perp_angle) * half_width)),
    ]

    pygame.draw.polygon(surface, leaf_color, leaf_points)
    pygame.draw.line(surface, vein_color, (attach_x, attach_y), (tip_x, tip_y), 1)


def draw_flower_at(surface: pygame.Surface, traits: DecodedTraits,
                   x: int, y: int, scale: float, size_factor: float = 1.0):
    """Draw a single flower at the given position."""
    petal_size_px = max(4, int(traits.petal_size * scale * 0.5 * size_factor))
    petal_count = traits.petal_count
    flower_color = traits.get_color_rgb()

    # Draw petals
    for i in range(petal_count):
        angle = (2 * math.pi * i) / petal_count - math.pi / 2
        petal_dist = petal_size_px * 0.5
        petal_x = x + int(math.cos(angle) * petal_dist)
        petal_y = y + int(math.sin(angle) * petal_dist)

        # Petal as rotated ellipse
        petal_points = []
        for t in range(8):
            theta = 2 * math.pi * t / 8
            ex = petal_size_px / 2 * math.cos(theta)
            ey = petal_size_px / 3 * math.sin(theta)
            rx = ex * math.cos(angle) - ey * math.sin(angle)
            ry = ex * math.sin(angle) + ey * math.cos(angle)
            petal_points.append((petal_x + rx, petal_y + ry))

        pygame.draw.polygon(surface, flower_color, petal_points)

    # Flower center/anther
    center_size = max(2, petal_size_px // 4)
    pygame.draw.circle(surface, (255, 220, 80), (x, y), center_size)


def draw_seed_pod(surface: pygame.Surface, traits: DecodedTraits,
                  x: int, y: int, scale: float, size_factor: float = 1.0):
    """Draw a seed pod at the given position."""
    pod_size_px = max(3, int(traits.pod_size * scale * 8 * size_factor))  # Reduced scaling (was 50)

    # Pod color from genes
    pod_color = (
        int(traits.pod_color_r * 255),
        int(traits.pod_color_g * 255),
        int(traits.pod_color_b * 255),
    )

    # Draw pod as ellipse
    pod_width = pod_size_px
    pod_height = int(pod_size_px * 1.5)  # Slightly elongated

    # Create ellipse surface
    pod_rect = pygame.Rect(x - pod_width // 2, y - pod_height // 2, pod_width, pod_height)
    pygame.draw.ellipse(surface, pod_color, pod_rect)

    # Darker outline
    outline_color = tuple(max(0, c - 40) for c in pod_color)
    pygame.draw.ellipse(surface, outline_color, pod_rect, 1)

    # Stem attachment point (small line)
    stem_color = (60, 50, 30)
    pygame.draw.line(surface, stem_color, (x, y - pod_height // 2), (x, y - pod_height // 2 - 3), 1)


def draw_branch_with_leaves(surface: pygame.Surface, traits: DecodedTraits,
                            start_x: int, start_y: int, angle: float,
                            length: int, thickness: int, scale: float, depth: int = 0,
                            flowering: bool = False, rng: random.Random = None):
    """Draw a branch with its leaves. Can recurse for sub-branches."""
    if length < 5 or depth > 2:
        return

    # Branch endpoint
    end_x = start_x + int(math.cos(angle) * length)
    end_y = start_y + int(math.sin(angle) * length)

    # Draw branch
    branch_color = (50, 100, 40) if depth == 0 else (60, 110, 50)
    pygame.draw.line(surface, branch_color, (start_x, start_y), (end_x, end_y), max(1, thickness))

    # Leaf parameters
    leaf_length_px = max(6, int(traits.leaf_length * scale * 0.8))
    leaf_width_px = max(3, int(traits.leaf_width * scale * 0.6))
    leaf_color = (70, 140, 50)
    vein_color = (50, 100, 35)

    # Draw leaves along this branch
    leaves_per_node = max(1, traits.leaves_per_node)
    internode_px = max(10, int(traits.internode_length * scale * 0.3))
    num_nodes = max(1, length // internode_px)

    for node_idx in range(1, num_nodes + 1):
        t = node_idx / (num_nodes + 1)
        node_x = start_x + int(math.cos(angle) * length * t)
        node_y = start_y + int(math.sin(angle) * length * t)

        for leaf_idx in range(leaves_per_node):
            if leaves_per_node == 1:
                side = 1 if (node_idx + depth) % 2 == 0 else -1
                leaf_angle = angle + side * (math.pi / 2 - math.radians(traits.leaf_angle) * 0.5)
            elif leaves_per_node == 2:
                side = 1 if leaf_idx == 0 else -1
                leaf_angle = angle + side * (math.pi / 2 - math.radians(traits.leaf_angle) * 0.3)
            else:
                offset_angle = (2 * math.pi * leaf_idx) / leaves_per_node
                leaf_angle = angle + offset_angle

            leaf_scale = 1.0 - depth * 0.3
            draw_leaf(surface, node_x, node_y, leaf_angle,
                     int(leaf_length_px * leaf_scale), int(leaf_width_px * leaf_scale),
                     leaf_color, vein_color)

    # Draw flower at branch tip if flowering and flowers_on_branches gene allows
    if flowering and traits.flowers_on_branches > 0.3:
        if rng is None or rng.random() < traits.flowers_on_branches:
            draw_flower_at(surface, traits, end_x, end_y, scale, size_factor=0.7)


def draw_tree_branch(surface: pygame.Surface, traits: DecodedTraits,
                     start_x: int, start_y: int, angle: float,
                     length: int, thickness: int, scale: float,
                     depth: int, max_depth: int, rng: random.Random,
                     flowering: bool = False):
    """
    Recursively draw a tree branch with sub-branches and leaves.

    Args:
        depth: Current recursion level (0 = trunk)
        max_depth: Maximum recursion depth from branch_recursion_depth trait
    """
    if length < 3 or depth > max_depth:
        return

    # Apply branch droop (negative = upward sweep, positive = downward droop)
    if depth > 0:
        angle += traits.branch_droop * 0.3

    # Calculate endpoint
    end_x = start_x + int(math.cos(angle) * length)
    end_y = start_y + int(math.sin(angle) * length)

    # Trunk/branch color (darker for trunk, lighter for twigs)
    if depth == 0:
        bark_color = (60, 50, 40)  # Trunk
    elif depth == 1:
        bark_color = (70, 60, 50)  # Primary branches
    else:
        bark_color = (80, 70, 60)  # Twigs

    # Draw branch with taper
    if thickness > 2:
        # Draw as polygon for taper
        taper = traits.trunk_taper if depth == 0 else 0.5
        end_thickness = max(1, int(thickness * (1.0 - taper)))

        points = [
            (start_x - thickness // 2, start_y),
            (start_x + thickness // 2, start_y),
            (end_x + end_thickness // 2, end_y),
            (end_x - end_thickness // 2, end_y),
        ]
        pygame.draw.polygon(surface, bark_color, points)
    else:
        # Thin twigs as lines
        pygame.draw.line(surface, bark_color, (start_x, start_y), (end_x, end_y), max(1, thickness))

    # Add leaves if we're at outer branches
    if depth >= max_depth - 1:
        leaf_color = (70, 140, 50)
        leaf_count = int(traits.branch_density * 12 * traits.leaf_retention)  # Increased from 8

        # Leaf clustering: 0=spread evenly along branch, 1=clustered at tip
        if traits.leaf_clustering > 0.7:
            # Clustered at tips (deciduous broadleaf style)
            cluster_start = 0.7
        else:
            # Spread along branch (conifer/evergreen style)
            cluster_start = 0.3

        for i in range(leaf_count):
            t = cluster_start + (1.0 - cluster_start) * (i / max(1, leaf_count - 1))
            leaf_x = start_x + int((end_x - start_x) * t)
            leaf_y = start_y + int((end_y - start_y) * t)

            # Leaf size based on depth and actual leaf dimensions
            leaf_length_px = max(3, int(traits.leaf_length * scale * 0.6 * (2 - depth * 0.3)))
            leaf_width_px = max(2, int(traits.leaf_width * scale * 0.5 * (2 - depth * 0.3)))

            # Draw elliptical leaf (not circle)
            if leaf_length_px > 3 and leaf_width_px > 2:
                leaf_rect = pygame.Rect(
                    leaf_x - leaf_width_px // 2,
                    leaf_y - leaf_length_px // 2,
                    leaf_width_px,
                    leaf_length_px
                )
                pygame.draw.ellipse(surface, leaf_color, leaf_rect)
            else:
                # Fallback to circle for very small leaves
                pygame.draw.circle(surface, leaf_color, (leaf_x, leaf_y), max(2, leaf_length_px))

    # Add flowers if flowering and at tips
    if flowering and depth >= max_depth - 1 and traits.flowers_on_branches > 0.3:
        if rng.random() < traits.flowers_on_branches * 0.5:
            draw_flower_at(surface, traits, end_x, end_y, scale, size_factor=0.6)

    # Recurse for sub-branches
    if depth < max_depth:
        # Number of sub-branches based on density and apical dominance
        if depth == 0:
            # Trunk splits or continues with multiple main branches
            num_branches = 2 + int(traits.branch_density * 3)  # 2-5 main branches
            if rng.random() < traits.trunk_split_probability:
                num_branches += 1  # Extra branch if trunk splits
        else:
            # Regular branching - more branches at each level
            num_branches = 2 + int(traits.branch_density * 4)  # 2-6 branches per node

        for i in range(num_branches):
            # Calculate sub-branch angle
            if depth == 0 and num_branches > 1:
                # Trunk split
                split_angle = math.radians(traits.trunk_split_angle)
                branch_angle = angle + (split_angle if i == 0 else -split_angle)
            else:
                # Regular branch
                # Apical dominance: high = narrow angles (columnar), low = wide angles (spreading)
                angle_spread = math.radians(30 + (1.0 - traits.apical_dominance) * 40)
                if num_branches == 1:
                    branch_angle = angle  # Continue straight
                else:
                    offset = (i - (num_branches - 1) / 2) * angle_spread / num_branches
                    branch_angle = angle + offset

            # Calculate sub-branch length (shorter as we recurse)
            if depth == 0 and num_branches > 1:
                # Trunk split - branches similar length
                branch_length = int(length * 0.7)
            else:
                # Regular branching - use branch_length_ratio
                branch_length = int(length * traits.branch_length_ratio * 0.8)

            # Calculate sub-branch thickness
            branch_thickness = max(1, int(thickness * 0.6))

            # Recurse
            draw_tree_branch(surface, traits, end_x, end_y, branch_angle,
                           branch_length, branch_thickness, scale,
                           depth + 1, max_depth, rng, flowering)


def render_tree(surface: pygame.Surface, plant: Plant, ground_x: int, ground_y: int,
                scale: float = PLANT_SCALE, show_roots: bool = True):
    """
    Render a tree-form plant using tree architecture genes.

    Uses trunk splitting, recursive branching, crown shaping, and leaf clustering
    to create diverse tree forms from conifers to broadleafs.
    """
    traits = plant.traits
    stage = plant.stage
    rng = random.Random(plant.id)

    # Growth factor
    growth = min(1.0, plant.get_total_biomass() / 3.0)

    # === ROOTS (same as regular plants) ===
    if show_roots:
        root_depth_px = int(traits.root_depth * scale * 0.4 * growth)
        root_spread_px = int(traits.root_spread * scale * 0.6 * growth)

        if root_spread_px > 3:
            root_color = (50, 35, 20)
            num_roots = int(3 + traits.root_density * 5)

            for i in range(num_roots):
                angle = math.pi / 2 + (i - num_roots / 2) * 0.3
                end_x = ground_x + int(math.cos(angle) * root_spread_px)
                end_y = ground_y + int(math.sin(angle) * root_depth_px)
                thickness = max(1, int(traits.root_density * 3))
                pygame.draw.line(surface, root_color, (ground_x, ground_y), (end_x, end_y), thickness)

    # === TRUNK AND CROWN ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING, LifeStage.SENESCENT):
        # Tree height
        tree_height_px = int(traits.stem_height * scale * 0.5 * growth)
        trunk_thickness_px = max(3, int(traits.stem_thickness * scale * 2.0))

        # Crown parameters
        crown_base_y = ground_y - int(tree_height_px * traits.crown_base_height)
        crown_height = tree_height_px - int(tree_height_px * traits.crown_base_height)

        # Recursion depth for branches
        max_depth = int(traits.branch_recursion_depth)

        # Draw trunk to crown base
        trunk_color = (60, 50, 40)
        trunk_top_thickness = max(2, int(trunk_thickness_px * (1.0 - traits.trunk_taper)))

        if tree_height_px > 5:
            trunk_points = [
                (ground_x - trunk_thickness_px // 2, ground_y),
                (ground_x + trunk_thickness_px // 2, ground_y),
                (ground_x + trunk_top_thickness // 2, crown_base_y),
                (ground_x - trunk_top_thickness // 2, crown_base_y),
            ]
            pygame.draw.polygon(surface, trunk_color, trunk_points)

        # Draw crown branches
        is_flowering = stage == LifeStage.FLOWERING and plant.flowers

        # Start branch recursion from crown base
        initial_angle = -math.pi / 2  # Upward

        draw_tree_branch(surface, traits, ground_x, crown_base_y, initial_angle,
                        crown_height, trunk_top_thickness, scale,
                        depth=0, max_depth=max_depth, rng=rng, flowering=is_flowering)


def render_grass(surface: pygame.Surface, plant: Plant, ground_x: int, ground_y: int,
                 scale: float = PLANT_SCALE, show_roots: bool = True):
    """
    Render a grass-form plant using grass architecture genes.
    """
    traits = plant.traits
    stage = plant.stage
    rng = random.Random(plant.id)

    # Growth factor
    growth = min(1.0, plant.get_total_biomass() / 0.5)

    # === ROOTS (fibrous) ===
    if show_roots:
        root_depth_px = int(traits.root_depth * scale * 0.3 * growth)
        root_spread_px = int(traits.clump_diameter * scale * 0.4 * growth)

        if root_spread_px > 2:
            root_color = (60, 50, 30)
            num_roots = int(3 + traits.root_density * 4)

            for i in range(num_roots):
                angle = math.pi / 2 + (i - num_roots / 2) * 0.5
                end_x = ground_x + int(math.cos(angle) * root_spread_px)
                end_y = ground_y + int(math.sin(angle) * root_depth_px)
                pygame.draw.line(surface, root_color, (ground_x, ground_y), (end_x, end_y), 1)

    # === STOLONS/RUNNERS ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING):
        if traits.grass_clumping < 0.5:  # Spreading grass
            num_stolons = int(traits.stolon_frequency * 4 * growth)
            stolon_color = (80, 100, 60)

            for i in range(num_stolons):
                angle = rng.uniform(0, 2 * math.pi)
                length = int(traits.stolon_length * scale * 0.5 * growth)
                if length > 5:
                    end_x = ground_x + int(math.cos(angle) * length)
                    end_y = ground_y
                    pygame.draw.line(surface, stolon_color, (ground_x, ground_y), (end_x, end_y), 2)
                    pygame.draw.circle(surface, (70, 90, 50), (end_x, end_y), 2)

    # === GRASS BLADES ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING, LifeStage.SENESCENT):
        blade_length_px = int(traits.blade_length * scale * 0.6 * growth)
        blade_width_px = max(1, int(traits.blade_width * scale * 3))

        num_tillers = int(traits.tiller_density * 0.3 * growth)
        clump_radius_px = int(traits.clump_diameter * scale * 0.3 * growth)

        # Yellow-green grass color (more yellow than regular plants)
        blade_color = (100, 160, 60)

        for i in range(num_tillers):
            # Position within clump
            if traits.grass_clumping > 0.7:
                blade_base_x = ground_x + rng.randint(-clump_radius_px // 3, clump_radius_px // 3)
            else:
                blade_base_x = ground_x + rng.randint(-clump_radius_px, clump_radius_px)

            # Draw blade as curve
            segments = 6
            prev_x = blade_base_x
            prev_y = ground_y

            for seg in range(1, segments + 1):
                t = seg / segments
                seg_height = blade_length_px * t

                # Apply arch
                arch_factor = traits.blade_arch * t * t
                horizontal_offset = arch_factor * blade_length_px * 0.4

                arch_direction = 1 if (i % 2 == 0) else -1
                seg_x = blade_base_x + int(horizontal_offset * arch_direction)
                seg_y = ground_y - int(seg_height)

                # Natural wave
                seg_x += int(math.sin(t * math.pi) * blade_length_px * 0.03)

                pygame.draw.line(surface, blade_color, (prev_x, prev_y), (seg_x, seg_y), blade_width_px)
                prev_x = seg_x
                prev_y = seg_y

    # === FLOWERING CULMS ===
    if stage == LifeStage.FLOWERING and plant.flowers:
        num_flowering = max(1, int(num_tillers * traits.culm_frequency * 0.5))
        culm_height_px = int(blade_length_px * traits.culm_height_ratio)
        culm_color = (90, 110, 60)

        for i in range(num_flowering):
            culm_base_x = ground_x + rng.randint(-clump_radius_px, clump_radius_px)
            culm_top_y = ground_y - culm_height_px

            pygame.draw.line(surface, culm_color, (culm_base_x, ground_y), (culm_base_x, culm_top_y), 2)

            # Inflorescence
            inflorescence_size_px = int(traits.inflorescence_size * scale * 0.6)

            if traits.inflorescence_openness > 0.6:
                # Airy panicle
                seed_color = traits.get_color_rgb()
                num_branches = 8

                for b in range(num_branches):
                    branch_angle = rng.uniform(-math.pi / 3, -2 * math.pi / 3)
                    branch_length = rng.randint(inflorescence_size_px // 2, inflorescence_size_px)

                    end_x = culm_base_x + int(math.cos(branch_angle) * branch_length)
                    end_y = culm_top_y + int(math.sin(branch_angle) * branch_length)

                    pygame.draw.line(surface, seed_color, (culm_base_x, culm_top_y), (end_x, end_y), 1)
                    pygame.draw.circle(surface, seed_color, (end_x, end_y), 2)
            else:
                # Tight spike
                seed_color = (200, 180, 100)
                spike_width = max(2, inflorescence_size_px // 3)

                spike_rect = pygame.Rect(
                    culm_base_x - spike_width // 2,
                    culm_top_y - inflorescence_size_px,
                    spike_width,
                    inflorescence_size_px
                )
                pygame.draw.ellipse(surface, seed_color, spike_rect)


def render_plant(surface: pygame.Surface, plant: Plant, ground_x: int, ground_y: int,
                 scale: float = PLANT_SCALE, show_roots: bool = True):
    """
    Render a plant based on its genetic traits in side profile.

    Automatically chooses between grass, herbaceous plant, and tree rendering based on height.

    Args:
        surface: Pygame surface to draw on
        plant: The plant to render
        ground_x: X position on screen (ground level)
        ground_y: Y position on screen (ground level)
        scale: Rendering scale (pixels per meter)
        show_roots: Whether to draw roots (underground view)
    """
    # Choose rendering mode based on height
    # Grasses: stem_height < 0.2m
    # Herbaceous: 0.2m - 0.8m
    # Trees: stem_height > 0.8m
    if plant.traits.stem_height < 0.2:
        render_grass(surface, plant, ground_x, ground_y, scale, show_roots)
        return
    elif plant.traits.stem_height > 0.8:
        render_tree(surface, plant, ground_x, ground_y, scale, show_roots)
        return
    traits = plant.traits
    stage = plant.stage

    # Use plant ID as seed for deterministic randomness in branch placement
    rng = random.Random(plant.id)

    # Growth factor based on plant's actual biomass vs potential
    growth = min(1.0, plant.get_total_biomass() / 2.0)  # Normalize around expected max

    # === ROOTS (underground) ===
    if show_roots:
        root_depth_px = int(traits.root_depth * scale * 0.3 * growth)
        root_spread_px = int(traits.root_spread * scale * 0.5 * growth)

        if root_spread_px > 3:
            root_color = (50, 35, 20)  # Darker brown for contrast
            num_roots = int(2 + traits.root_density * 4)

            for i in range(num_roots):
                angle = math.pi / 2 + (i - num_roots / 2) * 0.4
                end_x = ground_x + int(math.cos(angle) * root_spread_px)
                end_y = ground_y + int(math.sin(angle) * root_depth_px)
                thickness = max(1, int(traits.root_density * 2))
                pygame.draw.line(surface, root_color, (ground_x, ground_y), (end_x, end_y), thickness)

                # Root hairs
                hair_len = int(traits.root_hair_length * 10 * growth)
                if hair_len > 2:
                    hair_color = (40, 28, 15)  # Even darker for hairs
                    num_hairs = 3 + int(traits.root_density * 3)
                    for h in range(num_hairs):
                        t = (h + 1) / (num_hairs + 1)
                        hair_x = int(ground_x + (end_x - ground_x) * t)
                        hair_y = int(ground_y + (end_y - ground_y) * t)
                        hair_angle = angle + rng.uniform(-0.8, 0.8)
                        hx = hair_x + int(math.cos(hair_angle) * hair_len)
                        hy = hair_y + int(math.sin(hair_angle) * hair_len)
                        pygame.draw.line(surface, hair_color, (hair_x, hair_y), (hx, hy), 1)

    # === STEM ===
    stem_height_px = int(traits.stem_height * scale * 0.4 * growth)
    stem_thickness_px = max(1, int(traits.stem_thickness * scale * 1.2))
    internode_px = max(8, int(traits.internode_length * scale * 0.3))

    stem_top_y = ground_y - stem_height_px
    stem_color = (50, 100, 40)

    # Calculate nodes on main stem
    node_count = max(1, stem_height_px // internode_px) if internode_px > 0 else 1

    # Draw main stem as tapered shape
    if stem_height_px > 3:
        points = [
            (ground_x - stem_thickness_px // 2, ground_y),
            (ground_x + stem_thickness_px // 2, ground_y),
            (ground_x + max(1, stem_thickness_px // 3), stem_top_y),
            (ground_x - max(1, stem_thickness_px // 3), stem_top_y),
        ]
        pygame.draw.polygon(surface, stem_color, points)

        # Node markers
        for i in range(1, node_count + 1):
            node_y = ground_y - int(i * internode_px)
            if node_y < stem_top_y:
                break
            pygame.draw.line(surface, (40, 80, 35),
                           (ground_x - stem_thickness_px // 2 - 1, node_y),
                           (ground_x + stem_thickness_px // 2 + 1, node_y), 1)

    # === BRANCHES AND LEAVES ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING, LifeStage.SENESCENT):
        leaf_length_px = max(8, int(traits.leaf_length * scale * 0.9))
        leaf_width_px = max(4, int(traits.leaf_width * scale * 0.7))
        leaf_angle_rad = math.radians(traits.leaf_angle)
        leaves_per_node = max(1, traits.leaves_per_node)

        leaf_color = (70, 140, 50)
        vein_color = (50, 100, 35)

        branch_angle_rad = math.radians(traits.branch_angle)
        branch_prob = traits.branch_probability
        branch_length_ratio = traits.branch_length_ratio
        branches_per_node = max(1, traits.branches_per_node)

        # Determine which nodes have branches
        branch_nodes = []
        for i in range(1, node_count + 1):
            if rng.random() < branch_prob:
                branch_nodes.append(i)

        # Draw leaves and branches at each node
        for node_idx in range(1, node_count + 1):
            node_y = ground_y - int(node_idx * internode_px)
            if node_y < stem_top_y - 5:
                break

            has_branch = node_idx in branch_nodes

            if has_branch and stage != LifeStage.SEEDLING:
                remaining_height = node_y - stem_top_y
                branch_length = int(remaining_height * branch_length_ratio * 0.4 + leaf_length_px * 1.5)
                branch_thickness = max(1, stem_thickness_px // 2)

                for b in range(branches_per_node):
                    if branches_per_node == 1:
                        side = 1 if node_idx % 2 == 0 else -1
                    else:
                        side = 1 if b % 2 == 0 else -1

                    branch_dir = -math.pi / 2 + side * branch_angle_rad
                    # Pass flowering state and rng for flowers on branches
                    is_flowering = stage == LifeStage.FLOWERING and plant.flowers
                    draw_branch_with_leaves(surface, traits, ground_x, node_y,
                                           branch_dir, branch_length, branch_thickness, scale,
                                           depth=1, flowering=is_flowering, rng=rng)
            else:
                for leaf_idx in range(leaves_per_node):
                    if leaves_per_node == 1:
                        side = 1 if node_idx % 2 == 0 else -1
                        leaf_dir = side * (math.pi / 2 - leaf_angle_rad * 0.3)
                    elif leaves_per_node == 2:
                        side = 1 if leaf_idx == 0 else -1
                        leaf_dir = side * (math.pi / 2 - leaf_angle_rad * 0.3)
                    else:
                        base_angle = (2 * math.pi * leaf_idx) / leaves_per_node
                        rotation = (node_idx * 0.3) % (2 * math.pi)
                        leaf_dir = base_angle + rotation

                    final_angle = -math.pi / 2 + leaf_dir
                    draw_leaf(surface, ground_x, node_y, final_angle,
                             leaf_length_px, leaf_width_px, leaf_color, vein_color)

    # === FLOWERS ===
    if stage == LifeStage.FLOWERING and plant.flowers:
        petal_size_px = max(5, int(traits.petal_size * scale * 0.6))
        petal_count = traits.petal_count
        tube_depth_px = int(traits.tube_depth * scale * 0.3)

        flower_color = traits.get_color_rgb()

        flower_x = ground_x
        flower_y = stem_top_y - 6

        # Draw petals
        for i in range(petal_count):
            angle = (2 * math.pi * i) / petal_count - math.pi / 2
            petal_dist = petal_size_px * 0.6
            petal_x = flower_x + int(math.cos(angle) * petal_dist)
            petal_y = flower_y + int(math.sin(angle) * petal_dist)

            # Petal as rotated ellipse
            petal_points = []
            for t in range(10):
                theta = 2 * math.pi * t / 10
                ex = petal_size_px / 2 * math.cos(theta)
                ey = petal_size_px / 3 * math.sin(theta)
                rx = ex * math.cos(angle) - ey * math.sin(angle)
                ry = ex * math.sin(angle) + ey * math.cos(angle)
                petal_points.append((petal_x + rx, petal_y + ry))

            pygame.draw.polygon(surface, flower_color, petal_points)

        # Flower center
        center_size = max(3, petal_size_px // 3)
        if tube_depth_px > 4:
            pygame.draw.circle(surface, (40, 40, 30), (flower_x, flower_y), center_size + 2)

        # Anther
        anther_size = max(2, int(traits.anther_size * center_size))
        pygame.draw.circle(surface, (255, 220, 80), (flower_x, flower_y), anther_size)

        # UV marking indicator
        if traits.pigment_uv > 0.6:
            uv_color = (min(255, flower_color[0] + 30),
                       flower_color[1],
                       min(255, flower_color[2] + 50))
            pygame.draw.circle(surface, uv_color, (flower_x, flower_y), center_size, 2)

        # Nectar indicator (glow if has nectar)
        if plant.flowers and plant.flowers[0].nectar_volume > 0.3:
            pygame.draw.circle(surface, (255, 255, 200), (flower_x, flower_y), petal_size_px + 2, 1)

    # === SEED PODS ===
    # Draw seed pods if plant has produced seeds
    if plant.seeds and len(plant.seeds) > 0:
        # Position pods near the top of stem or on branches
        num_pods = min(len(plant.seeds), 5)  # Draw up to 5 pods
        for i in range(num_pods):
            # Position pods around the upper stem
            pod_offset_x = rng.randint(-stem_thickness_px * 2, stem_thickness_px * 2)
            pod_offset_y = rng.randint(-internode_px, 0)
            pod_x = ground_x + pod_offset_x
            pod_y = stem_top_y + pod_offset_y
            draw_seed_pod(surface, traits, pod_x, pod_y, scale, size_factor=1.0)

    # === SEEDLING ===
    elif stage == LifeStage.SEEDLING:
        cot_color = (100, 160, 70)
        pygame.draw.ellipse(surface, cot_color, (ground_x - 8, ground_y - 10, 7, 4))
        pygame.draw.ellipse(surface, cot_color, (ground_x + 1, ground_y - 10, 7, 4))
        pygame.draw.line(surface, stem_color, (ground_x, ground_y), (ground_x, ground_y - 8), 2)


# =============================================================================
# POLLINATOR RENDERER
# =============================================================================

def render_pollinator(surface: pygame.Surface, pollinator, screen_x: int, screen_y: int):
    """Render a pollinator in side view."""
    genome = pollinator.genome

    # Size based on body size gene
    size = 4 + int(genome.body_size * 5)

    # Color based on vision sensitivity
    r = int(genome.red_sensitivity * 150)
    g = int(genome.green_sensitivity * 200)
    b = int(genome.blue_sensitivity * 255)
    color = (max(50, r), max(50, g), max(80, b))

    # Body (ellipse, slightly tilted for flying look)
    body_rect = pygame.Rect(screen_x - size, screen_y - size // 2, size * 2, size)
    pygame.draw.ellipse(surface, color, body_rect)

    # Wings (above body, flapping)
    wing_color = (200, 200, 220, 180)
    wing_offset = (pygame.time.get_ticks() // 50) % 4  # Simple animation
    wing_y = screen_y - size - 2 + wing_offset
    pygame.draw.ellipse(surface, wing_color, (screen_x - size - 3, wing_y, 5, size - 2))
    pygame.draw.ellipse(surface, wing_color, (screen_x + size - 2, wing_y, 5, size - 2))

    # Eye
    pygame.draw.circle(surface, (30, 30, 30), (screen_x + size - 2, screen_y - 1), 2)

    # Pollen indicator
    if pollinator.carrying_pollen is not None:
        pygame.draw.circle(surface, (255, 220, 50), (screen_x, screen_y + size // 2), 3)


# =============================================================================
# BACKGROUND AND ENVIRONMENT
# =============================================================================

def draw_sky(surface: pygame.Surface, light_intensity: float):
    """Draw sky gradient based on time of day."""
    # Interpolate between day and night colors
    t = light_intensity

    sky_r = int(SKY_COLOR_NIGHT[0] + (SKY_COLOR_DAY[0] - SKY_COLOR_NIGHT[0]) * t)
    sky_g = int(SKY_COLOR_NIGHT[1] + (SKY_COLOR_DAY[1] - SKY_COLOR_NIGHT[1]) * t)
    sky_b = int(SKY_COLOR_NIGHT[2] + (SKY_COLOR_DAY[2] - SKY_COLOR_NIGHT[2]) * t)

    # Simple gradient
    for y in range(0, SKY_HEIGHT, 10):
        factor = 1.0 - (y / SKY_HEIGHT) * 0.3
        color = (int(sky_r * factor), int(sky_g * factor), int(sky_b * factor))
        pygame.draw.rect(surface, color, (0, y, VIEW_WIDTH, 10))


def draw_ground_and_soil(surface: pygame.Surface, world: World, camera_x: float, show_soil: bool):
    """Draw the ground surface and underground soil."""
    # Grass strip at ground level
    pygame.draw.rect(surface, GRASS_TOP_COLOR, (0, GROUND_Y - 5, VIEW_WIDTH, 10))

    if show_soil:
        # Detailed soil view showing resources
        soil = world.soil
        cell_px = soil.cell_size * DISPLAY_SCALE

        # Only draw visible cells
        start_cell = max(0, int(camera_x / soil.cell_size))
        end_cell = min(soil.width, start_cell + int(VIEW_WIDTH / cell_px) + 2)

        for cx in range(start_cell, end_cell):
            screen_x = int((cx * soil.cell_size - camera_x) * DISPLAY_SCALE)

            for cy in range(soil.height):
                cell = soil.cells[cy][cx]

                # Map soil row to screen
                soil_row_height = SOIL_HEIGHT / soil.height
                screen_y = GROUND_Y + int(cy * soil_row_height)

                # Color based on water and nutrients
                water_level = cell.water / cell.water_capacity
                nutrient_level = (cell.nitrogen + cell.phosphorus + cell.potassium) / 30.0
                nutrient_level = min(1.0, nutrient_level)

                r = int(50 + 30 * (1 - water_level))
                g = int(40 + 30 * nutrient_level)
                b = int(30 + 20 * water_level)

                pygame.draw.rect(surface, (r, g, b),
                               (screen_x, screen_y, int(cell_px) + 1, int(soil_row_height) + 1))
    else:
        # Simple soil gradient - lighter for root visibility
        for y_offset in range(0, SOIL_HEIGHT, 20):
            depth_factor = y_offset / SOIL_HEIGHT
            r = int(GROUND_COLOR[0] - 10 * depth_factor)  # Less darkening
            g = int(GROUND_COLOR[1] - 8 * depth_factor)
            b = int(GROUND_COLOR[2] - 5 * depth_factor)
            pygame.draw.rect(surface, (r, g, b), (0, GROUND_Y + y_offset, VIEW_WIDTH, 20))


def draw_weather_effects(surface: pygame.Surface, weather):
    """Draw rain and other weather effects."""
    if weather.rainfall > 0:
        for _ in range(int(weather.rainfall * 15)):
            rx = random.randint(0, VIEW_WIDTH)
            ry = random.randint(0, GROUND_Y)
            pygame.draw.line(surface, (100, 150, 200), (rx, ry), (rx - 2, ry + 10), 1)


# =============================================================================
# MAIN VIEW DRAWING
# =============================================================================

def draw_main_view(surface: pygame.Surface, world: World, camera_x: float,
                   zoom: float, show_soil: bool, show_roots: bool):
    """Draw the main side-profile view."""
    # Sky
    draw_sky(surface, world.weather.light_intensity)

    # Ground and soil
    draw_ground_and_soil(surface, world, camera_x, show_soil)

    # Calculate visible world bounds
    visible_start = camera_x
    visible_end = camera_x + (VIEW_WIDTH / (DISPLAY_SCALE * zoom))

    # Sort plants by X position for proper layering (back to front)
    visible_plants = [p for p in world.plants if p.alive and
                     visible_start - 1 < p.position[0] < visible_end + 1]
    visible_plants.sort(key=lambda p: p.position[0])

    # Render scale
    render_scale = PLANT_SCALE * zoom

    # Draw plants
    for plant in visible_plants:
        # Convert world position to screen position
        screen_x = int((plant.position[0] - camera_x) * DISPLAY_SCALE * zoom)

        render_plant(surface, plant, screen_x, GROUND_Y, render_scale, show_roots)

    # Draw seeds on ground
    for seed in world.seeds:
        if seed.position:
            sx, sy = seed.position
            if visible_start < sx < visible_end:
                screen_x = int((sx - camera_x) * DISPLAY_SCALE * zoom)
                pygame.draw.circle(surface, (100, 70, 40), (screen_x, GROUND_Y - 2), 2)

    # Draw pollinators
    for pollinator in world.pollinators:
        if not pollinator.alive:
            continue
        if visible_start - 1 < pollinator.x < visible_end + 1:
            screen_x = int((pollinator.x - camera_x) * DISPLAY_SCALE * zoom)
            # Y position: flying in air, height based on plant heights they visit
            screen_y = GROUND_Y - 50 - int(pollinator.y / WORLD_HEIGHT * 100)
            screen_y = max(50, min(GROUND_Y - 20, screen_y))
            render_pollinator(surface, pollinator, screen_x, screen_y)

    # Weather effects
    draw_weather_effects(surface, world.weather)

    # Underground divider line
    pygame.draw.line(surface, (40, 60, 35), (0, GROUND_Y), (VIEW_WIDTH, GROUND_Y), 3)


# =============================================================================
# PHYLOGENETIC TREE
# =============================================================================

def draw_phylogenetic_tree(surface: pygame.Surface, world: World, x: int, y: int, width: int, height: int):
    """Draw a phylogenetic tree showing species relationships and history."""
    # Background
    pygame.draw.rect(surface, (25, 25, 30), (x, y, width, height))
    pygame.draw.rect(surface, GRID_COLOR, (x, y, width, height), 2)

    font = pygame.font.SysFont("consolas", 10)
    title_font = pygame.font.SysFont("consolas", 14, bold=True)

    # Title
    title = title_font.render("PHYLOGENETIC TREE", True, TEXT_COLOR)
    surface.blit(title, (x + 10, y + 5))

    # Get phylogeny data
    phylogeny = world.species_tracker.get_phylogeny()
    if not phylogeny:
        return

    # Calculate tree layout
    current_tick = world.tick
    time_span = max(current_tick, 500)  # Minimum span for visibility

    # Build tree structure
    children_map = {}  # parent_id -> list of children
    for sp_id, parent_id, birth, death, total in phylogeny:
        if parent_id is not None:
            if parent_id not in children_map:
                children_map[parent_id] = []
            children_map[parent_id].append(sp_id)

    # Find root species (no parent)
    roots = [sp_id for sp_id, parent_id, _, _, _ in phylogeny if parent_id is None]

    # Assign vertical positions (y-coordinates) - depth-first layout
    y_positions = {}
    next_y = [0]  # Mutable counter

    def assign_y_position(sp_id, depth=0):
        y_positions[sp_id] = next_y[0]
        next_y[0] += 1

        # Recurse to children
        if sp_id in children_map:
            for child_id in sorted(children_map[sp_id]):
                assign_y_position(child_id, depth + 1)

    for root in roots:
        assign_y_position(root)

    # Drawing parameters
    tree_x_start = x + 15
    tree_width = width - 30
    tree_y_start = y + 35
    tree_height = height - 45

    num_species = len(y_positions)
    if num_species == 0:
        return

    y_spacing = min(20, tree_height / max(1, num_species))

    # Draw species
    species_dict = {s.id: s for s in world.species_tracker.species.values()}

    for sp_id, parent_id, birth, death, total in phylogeny:
        if sp_id not in y_positions:
            continue

        species = species_dict[sp_id]

        # Time-based x positions
        birth_x = tree_x_start + (birth / time_span) * tree_width
        death_x = tree_x_start + ((death if death else current_tick) / time_span) * tree_width
        species_y = tree_y_start + y_positions[sp_id] * y_spacing

        # Draw species line (lifespan)
        line_color = species.color if species.member_count > 0 else tuple(c // 2 for c in species.color)
        thickness = 3 if species.member_count > 0 else 1
        pygame.draw.line(surface, line_color, (birth_x, species_y), (death_x, species_y), thickness)

        # Draw connection to parent
        if parent_id is not None and parent_id in y_positions:
            parent_y = tree_y_start + y_positions[parent_id] * y_spacing
            parent_species = species_dict[parent_id]
            parent_x = tree_x_start + (birth / time_span) * tree_width

            # Vertical line down from parent
            pygame.draw.line(surface, GRID_COLOR, (parent_x, parent_y), (parent_x, species_y), 1)
            # Horizontal line to child
            pygame.draw.line(surface, GRID_COLOR, (parent_x, species_y), (birth_x, species_y), 1)

        # Label species ID (only if space)
        if y_spacing > 12:
            label = font.render(f"S{sp_id}", True, TEXT_COLOR)
            surface.blit(label, (int(birth_x) + 2, int(species_y) - 6))

    # Time axis labels
    axis_y = y + height - 10
    for tick_marker in [0, time_span // 4, time_span // 2, 3 * time_span // 4, time_span]:
        marker_x = tree_x_start + (tick_marker / time_span) * tree_width
        pygame.draw.line(surface, GRID_COLOR, (marker_x, axis_y - 3), (marker_x, axis_y), 1)
        label = font.render(f"{tick_marker}", True, (120, 120, 130))
        surface.blit(label, (int(marker_x) - 15, axis_y + 2))


# =============================================================================
# INFO PANEL
# =============================================================================

def draw_info_panel(surface: pygame.Surface, world: World, offset_x: int):
    """Draw the information panel on the right side."""
    # Background
    pygame.draw.rect(surface, (28, 28, 35), (offset_x, 0, PANEL_WIDTH, PANEL_HEIGHT))
    pygame.draw.line(surface, GRID_COLOR, (offset_x, 0), (offset_x, PANEL_HEIGHT), 2)

    font = pygame.font.SysFont("consolas", 12)
    title_font = pygame.font.SysFont("consolas", 16, bold=True)

    y = 15

    # Title
    title = title_font.render("FLOWER EVOLUTION", True, TEXT_COLOR)
    surface.blit(title, (offset_x + 15, y))
    y += 30

    # Stats
    state = world.get_state()
    stats = [
        f"Tick: {state['tick']}",
        f"Day: {world.weather.day}  {world.weather.season.capitalize()}",
        f"",
        f"Plants: {len(world.plants)}",
        f"Seeds: {len(world.seeds)}",
        f"Pollinators: {len(world.pollinators)}",
        f"Species: {state['species_count']}",
        f"",
        f"Births: {state['births']}",
        f"Deaths: {state['deaths']}",
        f"Germinations: {state['germinations']}",
    ]

    for line in stats:
        if line:
            text = font.render(line, True, TEXT_COLOR)
            surface.blit(text, (offset_x + 15, y))
        y += 16

    y += 10

    # Weather info
    pygame.draw.line(surface, GRID_COLOR, (offset_x + 10, y), (offset_x + PANEL_WIDTH - 10, y), 1)
    y += 10

    weather_title = title_font.render("ENVIRONMENT", True, TEXT_COLOR)
    surface.blit(weather_title, (offset_x + 15, y))
    y += 25

    weather = world.weather
    soil_avg = world.soil.get_average_resources()

    weather_lines = [
        f"Temp: {weather.temperature:.1f}C",
        f"Light: {weather.light_intensity:.0%}",
        f"Rain: {weather.rainfall:.1f}mm",
        f"",
        f"Soil Water: {soil_avg['water']:.0f}",
        f"Nitrogen: {soil_avg['nitrogen']:.1f}",
        f"Phosphorus: {soil_avg['phosphorus']:.1f}",
    ]

    for line in weather_lines:
        if line:
            text = font.render(line, True, (150, 150, 160))
            surface.blit(text, (offset_x + 15, y))
        y += 16

    y += 15

    # Species list
    pygame.draw.line(surface, GRID_COLOR, (offset_x + 10, y), (offset_x + PANEL_WIDTH - 10, y), 1)
    y += 10

    species_title = title_font.render("SPECIES", True, TEXT_COLOR)
    surface.blit(species_title, (offset_x + 15, y))
    y += 25

    # Show living species
    species_dict = world.species_tracker.species
    living_species = sorted([s for s in species_dict.values() if s.member_count > 0],
                           key=lambda s: -s.member_count)[:10]

    for species in living_species:
        # Color circle
        pygame.draw.circle(surface, species.color, (offset_x + 25, y + 6), 6)

        # Text
        text = font.render(f"S{species.id}: {species.member_count}", True, TEXT_COLOR)
        surface.blit(text, (offset_x + 40, y))
        y += 18

    y += 15

    # Flower color distribution
    pygame.draw.line(surface, GRID_COLOR, (offset_x + 10, y), (offset_x + PANEL_WIDTH - 10, y), 1)
    y += 10

    color_title = title_font.render("FLOWER COLORS", True, TEXT_COLOR)
    surface.blit(color_title, (offset_x + 15, y))
    y += 25

    # Collect flower colors
    colors = []
    for plant in world.plants:
        if plant.alive and plant.stage == LifeStage.FLOWERING:
            colors.append(plant.traits.get_color_rgb())

    if colors:
        # Color bar histogram by hue
        bar_x = offset_x + 15
        bar_width = PANEL_WIDTH - 30
        bar_height = 20

        num_buckets = 16
        buckets = [[] for _ in range(num_buckets)]

        for r, g, b in colors:
            h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
            bucket = int(h * num_buckets) % num_buckets
            buckets[bucket].append((r, g, b))

        max_count = max(len(b) for b in buckets) if buckets else 1
        bucket_width = bar_width / num_buckets

        for i, bucket in enumerate(buckets):
            if not bucket:
                continue

            avg_r = sum(c[0] for c in bucket) // len(bucket)
            avg_g = sum(c[1] for c in bucket) // len(bucket)
            avg_b = sum(c[2] for c in bucket) // len(bucket)

            height = int((len(bucket) / max_count) * bar_height) if max_count > 0 else 0
            rect = pygame.Rect(
                bar_x + i * bucket_width,
                y + bar_height - height,
                max(1, int(bucket_width)),
                height
            )
            pygame.draw.rect(surface, (avg_r, avg_g, avg_b), rect)
    else:
        text = font.render("(no flowers)", True, (100, 100, 100))
        surface.blit(text, (offset_x + 15, y))


def draw_controls(surface: pygame.Surface):
    """Draw control hints at bottom."""
    font = pygame.font.SysFont("consolas", 11)

    controls = [
        "SPACE: pause | R: reset | +/-: speed",
        "Arrow keys: pan | Z/X: zoom | S: soil | U: roots | T: tree",
        "C: cycle climate | Q: quit"
    ]

    y = WINDOW_HEIGHT - 50
    for line in controls:
        text = font.render(line, True, (120, 120, 130))
        surface.blit(text, (VIEW_WIDTH + 15, y))
        y += 14


# =============================================================================
# MAIN LOOP
# =============================================================================

def run():
    """Main visualization loop."""
    pygame.init()
    pygame.display.set_caption("Flower Evolution Simulator - Side Profile")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    climate_options = ['temperate', 'tropical', 'arid', 'mediterranean', 'alpine']
    climate_idx = 0

    world = World(climate_options[climate_idx])

    # View state
    camera_x = 0.0  # World units
    zoom = 1.0
    paused = False
    speed = 1
    show_soil = False
    show_roots = True
    show_phylogeny = True  # Show phylogenetic tree by default
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_q, pygame.K_ESCAPE):
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    world = World(climate_options[climate_idx])
                    camera_x = 0.0
                elif event.key == pygame.K_c:
                    climate_idx = (climate_idx + 1) % len(climate_options)
                    world = World(climate_options[climate_idx])
                    camera_x = 0.0
                elif event.key == pygame.K_s:
                    show_soil = not show_soil
                elif event.key == pygame.K_u:
                    show_roots = not show_roots
                elif event.key == pygame.K_t:
                    show_phylogeny = not show_phylogeny
                elif event.key == pygame.K_LEFT:
                    camera_x = max(0, camera_x - 1.0)
                elif event.key == pygame.K_RIGHT:
                    camera_x = min(WORLD_WIDTH - VIEW_WIDTH / (DISPLAY_SCALE * zoom), camera_x + 1.0)
                elif event.key == pygame.K_z:
                    zoom = min(MAX_ZOOM, zoom + 0.1)
                elif event.key == pygame.K_x:
                    zoom = max(MIN_ZOOM, zoom - 0.1)
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS):
                    speed = min(10, speed + 1)
                elif event.key == pygame.K_MINUS:
                    speed = max(1, speed - 1)

        # Continuous key handling for smooth scrolling
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            camera_x = max(0, camera_x - 0.2)
        if keys[pygame.K_RIGHT]:
            camera_x = min(WORLD_WIDTH - VIEW_WIDTH / (DISPLAY_SCALE * zoom), camera_x + 0.2)

        if not paused:
            for _ in range(speed):
                world.step()

        # Draw
        screen.fill(BACKGROUND)

        # Create view surface
        view_surface = pygame.Surface((VIEW_WIDTH, VIEW_HEIGHT))
        draw_main_view(view_surface, world, camera_x, zoom, show_soil, show_roots)
        screen.blit(view_surface, (0, 0))

        # Info panel
        draw_info_panel(screen, world, VIEW_WIDTH)

        # Phylogenetic tree overlay (bottom of screen)
        if show_phylogeny:
            tree_height = 200
            tree_y = WINDOW_HEIGHT - tree_height
            draw_phylogenetic_tree(screen, world, 0, tree_y, VIEW_WIDTH, tree_height)

        draw_controls(screen)

        # Pause indicator
        if paused:
            font = pygame.font.SysFont("consolas", 24)
            text = font.render("PAUSED", True, (255, 200, 100))
            screen.blit(text, (VIEW_WIDTH // 2 - text.get_width() // 2, 20))

        # Speed indicator
        if speed > 1:
            font = pygame.font.SysFont("consolas", 14)
            text = font.render(f"Speed: {speed}x", True, (200, 200, 100))
            screen.blit(text, (10, 10))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


def render_world_to_surface(surface: pygame.Surface, world: World, width: int, height: int):
    """
    Render the entire world to a surface for saving as an image.

    Args:
        surface: Pygame surface to render to
        world: The world to render
        width: Width of the surface
        height: Height of the surface
    """
    # Initialize pygame if needed
    if not pygame.get_init():
        pygame.init()

    # Sky background
    surface.fill((135, 206, 235))

    # Calculate ground position
    ground_y = int(height * 0.75)

    # Underground
    underground_rect = pygame.Rect(0, ground_y, width, height - ground_y)
    pygame.draw.rect(surface, (60, 45, 30), underground_rect)

    # Calculate camera to show all plants
    if world.plants:
        min_x = min(p.position[0] for p in world.plants if p.alive)
        max_x = max(p.position[0] for p in world.plants if p.alive)
        camera_x = (min_x + max_x) / 2
        world_span = max_x - min_x + 5  # Add padding
    else:
        camera_x = WORLD_WIDTH / 2
        world_span = WORLD_WIDTH

    # Calculate zoom to fit all plants
    zoom = min(1.0, (width / (world_span * DISPLAY_SCALE)) * 0.9)
    render_scale = PLANT_SCALE * zoom

    # Draw all plants
    for plant in world.plants:
        if not plant.alive:
            continue

        # Convert world position to screen position
        screen_x = int(width / 2 + (plant.position[0] - camera_x) * DISPLAY_SCALE * zoom)

        render_plant(surface, plant, screen_x, ground_y, render_scale, show_roots=True)

    # Draw ground line
    pygame.draw.line(surface, (40, 60, 35), (0, ground_y), (width, ground_y), 3)

    # Add info text
    font = pygame.font.SysFont("consolas", 20, bold=True)
    info_texts = [
        f"Tick: {world.tick}",
        f"Plants: {len([p for p in world.plants if p.alive])}",
        f"Species: {len([s for s in world.species_tracker.species.values() if s.member_count > 0])}",
        f"Pollinators: {len([p for p in world.pollinators if p.alive])}",
    ]

    y = 20
    for text in info_texts:
        label = font.render(text, True, (40, 40, 50))
        # Add white background for readability
        bg_rect = label.get_rect()
        bg_rect.topleft = (20, y)
        bg_rect.inflate_ip(10, 4)
        pygame.draw.rect(surface, (255, 255, 255, 200), bg_rect)
        surface.blit(label, (20, y))
        y += 30


if __name__ == "__main__":
    run()
