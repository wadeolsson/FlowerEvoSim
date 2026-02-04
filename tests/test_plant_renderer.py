#!/usr/bin/env python3
"""
Plant Renderer Test Harness

A standalone window for developing and testing the plant renderer.
Adjust gene sliders and see the plant update in real-time.

Usage:
    python tests/test_plant_renderer.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
import math
import random
from dataclasses import dataclass
from typing import Dict, Tuple, List

# Import genome for gene definitions
from src.genome import GENE_DEFINITIONS, PlantGenome, DecodedTraits
from src.plant import LifeStage


# =============================================================================
# CONFIGURATION
# =============================================================================

WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 900
PLANT_VIEW_WIDTH = 800
SLIDER_PANEL_WIDTH = 600

BACKGROUND = (30, 35, 40)
PLANT_BG = (20, 50, 30)  # Dark green for plant area
SLIDER_BG = (40, 45, 50)

# Plant rendering scale (pixels per meter)
RENDER_SCALE = 400


# =============================================================================
# SLIDER UI
# =============================================================================

@dataclass
class Slider:
    """A UI slider for adjusting a gene value."""
    name: str
    x: int
    y: int
    width: int
    height: int
    min_val: float
    max_val: float
    value: float
    dragging: bool = False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font):
        # Track background
        track_rect = pygame.Rect(self.x, self.y + self.height // 2 - 2, self.width, 4)
        pygame.draw.rect(surface, (80, 85, 90), track_rect)

        # Filled portion
        fill_width = int((self.value - self.min_val) / (self.max_val - self.min_val) * self.width)
        fill_rect = pygame.Rect(self.x, self.y + self.height // 2 - 2, fill_width, 4)
        pygame.draw.rect(surface, (100, 180, 100), fill_rect)

        # Handle
        handle_x = self.x + fill_width
        handle_rect = pygame.Rect(handle_x - 6, self.y + self.height // 2 - 8, 12, 16)
        color = (150, 200, 150) if self.dragging else (120, 160, 120)
        pygame.draw.rect(surface, color, handle_rect, border_radius=3)

        # Label
        label = font.render(self.name, True, (180, 180, 180))
        surface.blit(label, (self.x, self.y - 2))

        # Value
        val_text = f"{self.value:.3f}" if self.max_val <= 1 else f"{self.value:.2f}"
        val_label = font.render(val_text, True, (150, 200, 150))
        surface.blit(val_label, (self.x + self.width + 10, self.y + self.height // 2 - 8))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle mouse events. Returns True if value changed."""
        if event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos
            if self.x <= mx <= self.x + self.width and self.y <= my <= self.y + self.height:
                self.dragging = True
                return self._update_value(mx)

        elif event.type == pygame.MOUSEBUTTONUP:
            self.dragging = False

        elif event.type == pygame.MOUSEMOTION and self.dragging:
            return self._update_value(event.pos[0])

        return False

    def _update_value(self, mx: int) -> bool:
        old_value = self.value
        ratio = (mx - self.x) / self.width
        ratio = max(0, min(1, ratio))
        self.value = self.min_val + ratio * (self.max_val - self.min_val)
        return self.value != old_value


# =============================================================================
# PLANT RENDERER (THE MAIN EVENT)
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
    # Draw central vein
    pygame.draw.line(surface, vein_color, (attach_x, attach_y), (tip_x, tip_y), 1)


def draw_branch_with_leaves(surface: pygame.Surface, traits: DecodedTraits,
                            start_x: int, start_y: int, angle: float,
                            length: int, thickness: int, depth: int = 0):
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
    leaf_length_px = max(8, int(traits.leaf_length * RENDER_SCALE * 0.8))
    leaf_width_px = max(4, int(traits.leaf_width * RENDER_SCALE * 0.6))
    leaf_color = (70, 140, 50)
    vein_color = (50, 100, 35)

    # Draw leaves along this branch
    leaves_per_node = max(1, traits.leaves_per_node)
    internode_px = max(15, int(traits.internode_length * RENDER_SCALE * 0.3))
    num_nodes = max(1, length // internode_px)

    for node_idx in range(1, num_nodes + 1):
        # Position along branch
        t = node_idx / (num_nodes + 1)
        node_x = start_x + int(math.cos(angle) * length * t)
        node_y = start_y + int(math.sin(angle) * length * t)

        # Draw leaves at this node
        for leaf_idx in range(leaves_per_node):
            if leaves_per_node == 1:
                # Alternate sides
                side = 1 if (node_idx + depth) % 2 == 0 else -1
                leaf_angle = angle + side * (math.pi / 2 - math.radians(traits.leaf_angle) * 0.5)
            elif leaves_per_node == 2:
                # Opposite
                side = 1 if leaf_idx == 0 else -1
                leaf_angle = angle + side * (math.pi / 2 - math.radians(traits.leaf_angle) * 0.3)
            else:
                # Whorled
                offset_angle = (2 * math.pi * leaf_idx) / leaves_per_node
                leaf_angle = angle + offset_angle

            # Scale leaves down for sub-branches
            scale = 1.0 - depth * 0.3
            draw_leaf(surface, node_x, node_y, leaf_angle,
                     int(leaf_length_px * scale), int(leaf_width_px * scale),
                     leaf_color, vein_color)


def render_plant(surface: pygame.Surface, traits: DecodedTraits, stage: LifeStage,
                 center_x: int, ground_y: int, scale: float = RENDER_SCALE,
                 seed: int = 42):
    """
    Render a plant based on its genetic traits.

    Uses seed for deterministic randomness in branch placement.
    """
    rng = random.Random(seed)

    # === ROOTS (underground, shown faintly) ===
    root_depth_px = int(traits.root_depth * scale * 0.4)
    root_spread_px = int(traits.root_spread * scale * 0.6)

    if root_spread_px > 5:
        root_color = (80, 60, 40)
        num_roots = int(3 + traits.root_density * 5)

        for i in range(num_roots):
            # Spread roots downward in a fan
            angle = math.pi / 2 + (i - num_roots / 2) * 0.4

            # Main root line
            end_x = center_x + int(math.cos(angle) * root_spread_px)
            end_y = ground_y + int(math.sin(angle) * root_depth_px)
            thickness = max(1, int(traits.root_density * 3))
            pygame.draw.line(surface, root_color, (center_x, ground_y), (end_x, end_y), thickness)

            # Root hairs - MUCH more visible now
            hair_len = int(traits.root_hair_length * 15)  # Increased from *3
            if hair_len > 3:
                # Draw multiple hairs along each root
                num_hairs = 5 + int(traits.root_density * 5)
                for h in range(num_hairs):
                    # Position along root
                    t = (h + 1) / (num_hairs + 1)
                    hair_x = int(center_x + (end_x - center_x) * t)
                    hair_y = int(ground_y + (end_y - ground_y) * t)

                    # Random angle offset from root direction
                    hair_angle = angle + rng.uniform(-0.8, 0.8)
                    hx = hair_x + int(math.cos(hair_angle) * hair_len)
                    hy = hair_y + int(math.sin(hair_angle) * hair_len)
                    pygame.draw.line(surface, (60, 45, 30), (hair_x, hair_y), (hx, hy), 1)

    # === STEM ===
    stem_height_px = int(traits.stem_height * scale * 0.5)
    # Fixed: reduced multiplier from 8 to 1.5
    stem_thickness_px = max(2, int(traits.stem_thickness * scale * 1.5))
    internode_px = max(12, int(traits.internode_length * scale * 0.4))

    stem_top_y = ground_y - stem_height_px
    stem_color = (50, 100, 40)

    # Calculate nodes on main stem
    node_count = max(1, stem_height_px // internode_px) if internode_px > 0 else 1

    # Draw main stem as tapered shape
    if stem_height_px > 5:
        points = [
            (center_x - stem_thickness_px // 2, ground_y),
            (center_x + stem_thickness_px // 2, ground_y),
            (center_x + max(1, stem_thickness_px // 3), stem_top_y),
            (center_x - max(1, stem_thickness_px // 3), stem_top_y),
        ]
        pygame.draw.polygon(surface, stem_color, points)

        # Draw node markers
        for i in range(1, node_count + 1):
            node_y = ground_y - int(i * internode_px)
            if node_y < stem_top_y:
                break
            pygame.draw.line(surface, (40, 80, 35),
                           (center_x - stem_thickness_px // 2 - 1, node_y),
                           (center_x + stem_thickness_px // 2 + 1, node_y), 2)

    # === BRANCHES AND LEAVES ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING, LifeStage.SENESCENT):
        leaf_length_px = max(10, int(traits.leaf_length * scale * 1.2))  # Increased from 0.4
        leaf_width_px = max(5, int(traits.leaf_width * scale * 0.9))     # Increased from 0.4
        leaf_angle_rad = math.radians(traits.leaf_angle)
        leaves_per_node = max(1, traits.leaves_per_node)

        leaf_color = (70, 140, 50)
        vein_color = (50, 100, 35)

        branch_angle_rad = math.radians(traits.branch_angle)
        branch_prob = traits.branch_probability
        branch_length_ratio = traits.branch_length_ratio
        branches_per_node = max(1, traits.branches_per_node)

        # Track which nodes have branches (for deterministic placement)
        branch_nodes = []
        for i in range(1, node_count + 1):
            if rng.random() < branch_prob:
                branch_nodes.append(i)

        # Draw leaves and branches at each node - NO CAP on nodes
        for node_idx in range(1, node_count + 1):
            node_y = ground_y - int(node_idx * internode_px)
            if node_y < stem_top_y - 5:
                break

            # Check if this node has branches
            has_branch = node_idx in branch_nodes

            if has_branch and stage != LifeStage.SEEDLING:
                # Draw branches at this node
                remaining_height = node_y - stem_top_y
                branch_length = int(remaining_height * branch_length_ratio * 0.5 + leaf_length_px * 2)
                branch_thickness = max(1, stem_thickness_px // 2)

                for b in range(branches_per_node):
                    if branches_per_node == 1:
                        # Alternate sides
                        side = 1 if node_idx % 2 == 0 else -1
                    else:
                        # Distribute around stem
                        side = 1 if b % 2 == 0 else -1

                    # Branch goes up and out
                    branch_dir = -math.pi / 2 + side * branch_angle_rad

                    draw_branch_with_leaves(surface, traits, center_x, node_y,
                                           branch_dir, branch_length, branch_thickness, depth=1)
            else:
                # No branch - draw leaves directly on main stem
                for leaf_idx in range(leaves_per_node):
                    if leaves_per_node == 1:
                        # Single leaf - alternate left/right per node
                        side = 1 if node_idx % 2 == 0 else -1
                        leaf_dir = side * (math.pi / 2 - leaf_angle_rad * 0.3)
                    elif leaves_per_node == 2:
                        # Opposite arrangement
                        side = 1 if leaf_idx == 0 else -1
                        leaf_dir = side * (math.pi / 2 - leaf_angle_rad * 0.3)
                    else:
                        # Whorled/spiral arrangement
                        base_angle = (2 * math.pi * leaf_idx) / leaves_per_node
                        # Offset each node's whorl slightly for spiral effect
                        rotation = (node_idx * 0.3) % (2 * math.pi)
                        leaf_dir = base_angle + rotation

                    # Leaves point somewhat upward
                    final_angle = -math.pi / 2 + leaf_dir

                    draw_leaf(surface, center_x, node_y, final_angle,
                             leaf_length_px, leaf_width_px, leaf_color, vein_color)

    # === FLOWERS ===
    if stage == LifeStage.FLOWERING:
        petal_size_px = max(6, int(traits.petal_size * scale * 0.8))
        petal_count = traits.petal_count
        tube_depth_px = int(traits.tube_depth * scale * 0.4)

        flower_color = traits.get_color_rgb()

        flower_x = center_x
        flower_y = stem_top_y - 8

        # Draw petals
        for i in range(petal_count):
            angle = (2 * math.pi * i) / petal_count - math.pi / 2

            petal_dist = petal_size_px * 0.7
            petal_x = flower_x + int(math.cos(angle) * petal_dist)
            petal_y = flower_y + int(math.sin(angle) * petal_dist)

            # Petal as rotated ellipse
            petal_points = []
            for t in range(12):
                theta = 2 * math.pi * t / 12
                ex = petal_size_px / 2 * math.cos(theta)
                ey = petal_size_px / 3 * math.sin(theta)
                rx = ex * math.cos(angle) - ey * math.sin(angle)
                ry = ex * math.sin(angle) + ey * math.cos(angle)
                petal_points.append((petal_x + rx, petal_y + ry))

            pygame.draw.polygon(surface, flower_color, petal_points)

        # Flower center
        center_size = max(4, petal_size_px // 3)
        if tube_depth_px > 5:
            pygame.draw.circle(surface, (40, 40, 30), (flower_x, flower_y), center_size + 2)

        # Anther
        anther_size = max(2, int(traits.anther_size * center_size))
        pygame.draw.circle(surface, (255, 220, 80), (flower_x, flower_y), anther_size)

        # UV marking
        if traits.pigment_uv > 0.6:
            uv_color = (min(255, flower_color[0] + 30),
                       flower_color[1],
                       min(255, flower_color[2] + 50))
            pygame.draw.circle(surface, uv_color, (flower_x, flower_y), center_size, 2)

    # === SEEDLING ===
    elif stage == LifeStage.SEEDLING:
        cot_color = (100, 160, 70)
        pygame.draw.ellipse(surface, cot_color, (center_x - 10, ground_y - 12, 9, 5))
        pygame.draw.ellipse(surface, cot_color, (center_x + 1, ground_y - 12, 9, 5))
        pygame.draw.line(surface, stem_color, (center_x, ground_y), (center_x, ground_y - 10), 2)


# =============================================================================
# MAIN APPLICATION
# =============================================================================

class PlantRendererTest:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Plant Renderer Test - Adjust genes with sliders")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 11)
        self.title_font = pygame.font.SysFont("consolas", 14, bold=True)
        self.section_font = pygame.font.SysFont("consolas", 12, bold=True)

        # Current genome
        self.genome = PlantGenome.default()
        self.traits = DecodedTraits.from_genome(self.genome)
        self.stage = LifeStage.FLOWERING

        # Random seed for deterministic branch placement
        self.plant_seed = 42

        # Create sliders for key visual genes
        self.sliders: Dict[str, Slider] = {}
        self.slider_sections: List[Tuple[str, int]] = []  # (name, y_position)
        self._create_sliders()

        # Scroll offset for slider panel
        self.scroll_offset = 0

    def _create_sliders(self):
        """Create sliders for genes that affect visuals."""

        # Genes grouped by category
        gene_groups = [
            ('STEM', [
                'stem_height',
                'stem_thickness',
                'internode_length',
            ]),
            ('BRANCHES', [
                'branch_angle',
                'branch_probability',
                'branch_length_ratio',
                'branches_per_node',
            ]),
            ('LEAVES', [
                'leaf_length',
                'leaf_width',
                'leaf_angle',
                'leaves_per_node',
            ]),
            ('ROOTS', [
                'root_depth',
                'root_spread',
                'root_density',
                'root_hair_length',
            ]),
            ('FLOWER', [
                'petal_size',
                'petal_count',
                'tube_depth',
                'anther_size',
            ]),
            ('COLOR', [
                'pigment_red',
                'pigment_green',
                'pigment_blue',
                'pigment_uv',
            ]),
        ]

        x_base = PLANT_VIEW_WIDTH + 20
        y = 60
        slider_width = 180
        slider_height = 20

        for group_name, genes in gene_groups:
            # Store section header position
            self.slider_sections.append((group_name, y))
            y += 18

            for gene_name in genes:
                if gene_name not in GENE_DEFINITIONS:
                    continue

                min_val, max_val, default = GENE_DEFINITIONS[gene_name]

                # Format display name
                display_name = gene_name.replace('_', ' ').title()
                if len(display_name) > 18:
                    display_name = display_name[:18]

                self.sliders[gene_name] = Slider(
                    name=display_name,
                    x=x_base,
                    y=y,
                    width=slider_width,
                    height=slider_height,
                    min_val=min_val,
                    max_val=max_val,
                    value=self.genome.get_trait(gene_name)
                )
                y += 26

            y += 8  # Gap between sections

    def run(self):
        running = True

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_1:
                        self.stage = LifeStage.SEEDLING
                    elif event.key == pygame.K_2:
                        self.stage = LifeStage.VEGETATIVE
                    elif event.key == pygame.K_3:
                        self.stage = LifeStage.FLOWERING
                    elif event.key == pygame.K_r:
                        self.genome = PlantGenome.random()
                        self._update_sliders_from_genome()
                        self.plant_seed = random.randint(0, 10000)
                    elif event.key == pygame.K_d:
                        self.genome = PlantGenome.default()
                        self._update_sliders_from_genome()
                    elif event.key == pygame.K_n:
                        # New random seed (re-rolls branch positions)
                        self.plant_seed = random.randint(0, 10000)
                elif event.type == pygame.MOUSEWHEEL:
                    # Scroll slider panel
                    mx, my = pygame.mouse.get_pos()
                    if mx > PLANT_VIEW_WIDTH:
                        self.scroll_offset -= event.y * 30
                        self.scroll_offset = max(0, min(400, self.scroll_offset))

                # Handle slider events
                for gene_name, slider in self.sliders.items():
                    # Adjust slider y for scroll
                    original_y = slider.y
                    slider.y = original_y - self.scroll_offset
                    if slider.handle_event(event):
                        self._update_genome_from_sliders()
                    slider.y = original_y

            self._draw()
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()

    def _update_genome_from_sliders(self):
        """Update genome when sliders change."""
        for gene_name, slider in self.sliders.items():
            min_val, max_val, _ = GENE_DEFINITIONS[gene_name]
            gene_val = (slider.value - min_val) / (max_val - min_val)
            self.genome.genes[gene_name] = gene_val

        self.traits = DecodedTraits.from_genome(self.genome)

    def _update_sliders_from_genome(self):
        """Update sliders when genome changes."""
        for gene_name, slider in self.sliders.items():
            slider.value = self.genome.get_trait(gene_name)
        self.traits = DecodedTraits.from_genome(self.genome)

    def _draw(self):
        # Clear
        self.screen.fill(BACKGROUND)

        # Plant view area
        plant_rect = pygame.Rect(0, 0, PLANT_VIEW_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, PLANT_BG, plant_rect)

        # Ground line
        ground_y = WINDOW_HEIGHT - 180
        pygame.draw.line(self.screen, (60, 80, 50), (0, ground_y), (PLANT_VIEW_WIDTH, ground_y), 3)

        # Underground
        underground_rect = pygame.Rect(0, ground_y, PLANT_VIEW_WIDTH, WINDOW_HEIGHT - ground_y)
        pygame.draw.rect(self.screen, (40, 35, 30), underground_rect)

        # Render the plant
        render_plant(
            self.screen,
            self.traits,
            self.stage,
            center_x=PLANT_VIEW_WIDTH // 2,
            ground_y=ground_y,
            scale=RENDER_SCALE,
            seed=self.plant_seed
        )

        # Slider panel background
        panel_rect = pygame.Rect(PLANT_VIEW_WIDTH, 0, SLIDER_PANEL_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, SLIDER_BG, panel_rect)

        # Title
        title = self.title_font.render("PLANT GENE EDITOR", True, (200, 200, 200))
        self.screen.blit(title, (PLANT_VIEW_WIDTH + 20, 15))

        # Stage indicator
        stage_text = self.font.render(f"Stage: {self.stage.value.upper()} | Seed: {self.plant_seed}", True, (150, 200, 150))
        self.screen.blit(stage_text, (PLANT_VIEW_WIDTH + 20, 38))

        # Draw section headers and sliders with scroll
        for section_name, section_y in self.slider_sections:
            draw_y = section_y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 100:
                header = self.section_font.render(f"── {section_name} ──", True, (140, 180, 140))
                self.screen.blit(header, (PLANT_VIEW_WIDTH + 20, draw_y))

        for slider in self.sliders.values():
            draw_y = slider.y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 100:
                # Temporarily adjust y for drawing
                original_y = slider.y
                slider.y = draw_y
                slider.draw(self.screen, self.font)
                slider.y = original_y

        # Controls help (fixed at bottom)
        help_bg = pygame.Rect(PLANT_VIEW_WIDTH, WINDOW_HEIGHT - 95, SLIDER_PANEL_WIDTH, 95)
        pygame.draw.rect(self.screen, (35, 40, 45), help_bg)

        help_y = WINDOW_HEIGHT - 90
        help_texts = [
            "1/2/3: Stage (seedling/vegetative/flowering)",
            "R: Randomize all | D: Reset to default",
            "N: New branch seed | Scroll: Pan sliders",
            "ESC: Quit"
        ]
        for i, text in enumerate(help_texts):
            help_label = self.font.render(text, True, (120, 120, 130))
            self.screen.blit(help_label, (PLANT_VIEW_WIDTH + 20, help_y + i * 16))

        # Derived values on plant view
        derived_y = 20
        derived_texts = [
            f"Nodes: {self.traits.node_count}",
            f"Leaf area: {self.traits.total_leaf_area:.4f} m²",
            f"Display: {self.traits.flower_display_area:.4f} m²",
        ]
        for i, text in enumerate(derived_texts):
            label = self.font.render(text, True, (140, 160, 140))
            self.screen.blit(label, (10, derived_y + i * 16))


if __name__ == "__main__":
    app = PlantRendererTest()
    app.run()
