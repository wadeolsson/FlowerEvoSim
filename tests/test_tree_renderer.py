#!/usr/bin/env python3
"""
Tree Renderer Test Harness

A standalone window for developing and testing the tree renderer.
Adjust tree architecture gene sliders and see the tree update in real-time.

Usage:
    python tests/test_tree_renderer.py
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
TREE_VIEW_WIDTH = 800
SLIDER_PANEL_WIDTH = 600

BACKGROUND = (30, 35, 40)
TREE_BG = (135, 206, 235)  # Sky blue for tree area
SLIDER_BG = (40, 45, 50)

# Tree rendering scale (pixels per meter)
RENDER_SCALE = 250


# =============================================================================
# SLIDER UI (same as plant renderer)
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
# TREE RENDERER (simplified version from visualizer.py)
# =============================================================================

def draw_tree_branch(surface: pygame.Surface, traits: DecodedTraits,
                     start_x: int, start_y: int, angle: float,
                     length: int, thickness: int, scale: float,
                     depth: int, max_depth: int, rng: random.Random,
                     flowering: bool = False):
    """
    Recursively draw a tree branch with sub-branches and leaves.
    """
    if length < 3 or depth > max_depth:
        return

    # Apply branch droop
    if depth > 0:
        angle += traits.branch_droop * 0.3

    # Calculate endpoint
    end_x = start_x + int(math.cos(angle) * length)
    end_y = start_y + int(math.sin(angle) * length)

    # Trunk/branch color
    if depth == 0:
        bark_color = (60, 50, 40)  # Trunk
    elif depth == 1:
        bark_color = (70, 60, 50)  # Primary branches
    else:
        bark_color = (80, 70, 60)  # Twigs

    # Draw branch with taper
    if thickness > 2:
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
        pygame.draw.line(surface, bark_color, (start_x, start_y), (end_x, end_y), max(1, thickness))

    # Add leaves if at outer branches
    if depth >= max_depth - 1:
        leaf_color = (70, 140, 50)
        leaf_count = int(traits.branch_density * 12 * traits.leaf_retention)  # Increased from 8

        # Leaf clustering
        if traits.leaf_clustering > 0.7:
            cluster_start = 0.7
        else:
            cluster_start = 0.3

        for i in range(leaf_count):
            t = cluster_start + (1.0 - cluster_start) * (i / max(1, leaf_count - 1))
            leaf_x = start_x + int((end_x - start_x) * t)
            leaf_y = start_y + int((end_y - start_y) * t)

            # Leaf size based on actual leaf dimensions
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
                pygame.draw.circle(surface, leaf_color, (leaf_x, leaf_y), max(2, leaf_length_px))

    # Add flowers if flowering
    if flowering and depth >= max_depth - 1:
        if rng.random() < 0.3:
            flower_color = traits.get_color_rgb()
            pygame.draw.circle(surface, flower_color, (end_x, end_y), 4)

    # Recurse for sub-branches
    if depth < max_depth:
        # Number of sub-branches
        if depth == 0:
            # Trunk with multiple main branches
            num_branches = 2 + int(traits.branch_density * 3)  # 2-5 main branches
            if rng.random() < traits.trunk_split_probability:
                num_branches += 1  # Extra branch if trunk splits
        else:
            # Regular branching - more branches per node
            num_branches = 2 + int(traits.branch_density * 4)  # 2-6 branches per node

        for i in range(num_branches):
            # Calculate sub-branch angle
            if depth == 0 and num_branches > 1:
                # Trunk split
                split_angle = math.radians(traits.trunk_split_angle)
                branch_angle = angle + (split_angle if i == 0 else -split_angle)
            else:
                # Regular branch
                angle_spread = math.radians(30 + (1.0 - traits.apical_dominance) * 40)
                if num_branches == 1:
                    branch_angle = angle
                else:
                    offset = (i - (num_branches - 1) / 2) * angle_spread / num_branches
                    branch_angle = angle + offset

            # Calculate sub-branch length
            if depth == 0 and num_branches > 1:
                branch_length = int(length * 0.7)
            else:
                branch_length = int(length * traits.branch_length_ratio * 0.8)

            # Calculate sub-branch thickness
            branch_thickness = max(1, int(thickness * 0.6))

            # Recurse
            draw_tree_branch(surface, traits, end_x, end_y, branch_angle,
                           branch_length, branch_thickness, scale,
                           depth + 1, max_depth, rng, flowering)


def render_tree(surface: pygame.Surface, traits: DecodedTraits, stage: LifeStage,
                center_x: int, ground_y: int, scale: float = RENDER_SCALE,
                seed: int = 42):
    """
    Render a tree based on tree architecture genes.
    """
    rng = random.Random(seed)

    # === ROOTS ===
    root_depth_px = int(traits.root_depth * scale * 0.4)
    root_spread_px = int(traits.root_spread * scale * 0.6)

    if root_spread_px > 3:
        root_color = (50, 35, 20)
        num_roots = int(3 + traits.root_density * 5)

        for i in range(num_roots):
            angle = math.pi / 2 + (i - num_roots / 2) * 0.3
            end_x = center_x + int(math.cos(angle) * root_spread_px)
            end_y = ground_y + int(math.sin(angle) * root_depth_px)
            thickness = max(1, int(traits.root_density * 3))
            pygame.draw.line(surface, root_color, (center_x, ground_y), (end_x, end_y), thickness)

    # === TRUNK AND CROWN ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING):
        # Tree height
        tree_height_px = int(traits.stem_height * scale * 0.5)
        trunk_thickness_px = max(3, int(traits.stem_thickness * scale * 2.0))

        # Crown parameters
        crown_base_y = ground_y - int(tree_height_px * traits.crown_base_height)
        crown_height = tree_height_px - int(tree_height_px * traits.crown_base_height)

        # Recursion depth
        max_depth = int(traits.branch_recursion_depth)

        # Draw trunk to crown base
        trunk_color = (60, 50, 40)
        trunk_top_thickness = max(2, int(trunk_thickness_px * (1.0 - traits.trunk_taper)))

        if tree_height_px > 5:
            trunk_points = [
                (center_x - trunk_thickness_px // 2, ground_y),
                (center_x + trunk_thickness_px // 2, ground_y),
                (center_x + trunk_top_thickness // 2, crown_base_y),
                (center_x - trunk_top_thickness // 2, crown_base_y),
            ]
            pygame.draw.polygon(surface, trunk_color, trunk_points)

        # Draw crown branches
        is_flowering = stage == LifeStage.FLOWERING
        initial_angle = -math.pi / 2  # Upward

        draw_tree_branch(surface, traits, center_x, crown_base_y, initial_angle,
                        crown_height, trunk_top_thickness, scale,
                        depth=0, max_depth=max_depth, rng=rng, flowering=is_flowering)


# =============================================================================
# MAIN APPLICATION
# =============================================================================

class TreeRendererTest:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Tree Renderer Test - Adjust tree genes with sliders")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 11)
        self.title_font = pygame.font.SysFont("consolas", 14, bold=True)
        self.section_font = pygame.font.SysFont("consolas", 12, bold=True)

        # Current genome - start with tree preset
        self.genome = PlantGenome.default()
        self._apply_tree_preset()
        self.traits = DecodedTraits.from_genome(self.genome)
        self.stage = LifeStage.FLOWERING

        # Random seed for deterministic branch placement
        self.tree_seed = 42

        # Current preset
        self.current_preset = "Default Tree"

        # Create sliders for tree architecture genes
        self.sliders: Dict[str, Slider] = {}
        self.slider_sections: List[Tuple[str, int]] = []
        self._create_sliders()

        # Scroll offset
        self.scroll_offset = 0

    def _apply_tree_preset(self):
        """Set genome to tree-like values."""
        self.genome.genes['stem_height'] = 0.9  # 1.3m tall (triggers tree rendering)
        self.genome.genes['stem_thickness'] = 0.6
        self.genome.genes['leaf_length'] = 0.3
        self.genome.genes['leaf_width'] = 0.3

    def _create_sliders(self):
        """Create sliders for tree architecture genes."""

        gene_groups = [
            ('BASIC FORM', [
                'stem_height',
                'stem_thickness',
            ]),
            ('TRUNK ARCHITECTURE', [
                'trunk_split_probability',
                'trunk_split_height',
                'trunk_split_angle',
                'trunk_taper',
            ]),
            ('BRANCHING', [
                'branch_recursion_depth',
                'branch_density',
                'branch_droop',
                'apical_dominance',
                'branch_angle',
                'branch_length_ratio',
            ]),
            ('CROWN SHAPE', [
                'crown_width_ratio',
                'crown_base_height',
            ]),
            ('FOLIAGE', [
                'leaf_length',
                'leaf_width',
                'leaf_clustering',
                'leaf_retention',
            ]),
            ('ROOTS', [
                'root_depth',
                'root_spread',
                'root_density',
            ]),
            ('FLOWERS', [
                'petal_size',
                'petal_count',
                'pigment_red',
                'pigment_green',
                'pigment_blue',
            ]),
        ]

        x_base = TREE_VIEW_WIDTH + 20
        y = 60
        slider_width = 180
        slider_height = 20

        for group_name, genes in gene_groups:
            self.slider_sections.append((group_name, y))
            y += 18

            for gene_name in genes:
                if gene_name not in GENE_DEFINITIONS:
                    continue

                min_val, max_val, default = GENE_DEFINITIONS[gene_name]

                display_name = gene_name.replace('_', ' ').title()
                if len(display_name) > 18:
                    display_name = display_name[:16] + '..'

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

            y += 8

    def _load_preset(self, preset_name: str):
        """Load a tree architecture preset."""
        self.current_preset = preset_name

        if preset_name == "Conifer (Pine)":
            self.genome.genes['stem_height'] = 0.9
            self.genome.genes['trunk_split_probability'] = 0.1
            self.genome.genes['apical_dominance'] = 0.9
            self.genome.genes['branch_recursion_depth'] = 0.6
            self.genome.genes['branch_density'] = 0.8
            self.genome.genes['branch_droop'] = 0.0
            self.genome.genes['crown_width_ratio'] = 0.2
            self.genome.genes['crown_base_height'] = 0.4
            self.genome.genes['leaf_clustering'] = 0.2
            self.genome.genes['leaf_retention'] = 1.0

        elif preset_name == "Oak (Broadleaf)":
            self.genome.genes['stem_height'] = 0.85
            self.genome.genes['trunk_split_probability'] = 0.3
            self.genome.genes['apical_dominance'] = 0.3
            self.genome.genes['branch_recursion_depth'] = 0.8
            self.genome.genes['branch_density'] = 0.6
            self.genome.genes['branch_droop'] = 0.1
            self.genome.genes['crown_width_ratio'] = 1.2
            self.genome.genes['crown_base_height'] = 0.6
            self.genome.genes['leaf_clustering'] = 0.8
            self.genome.genes['leaf_retention'] = 0.4

        elif preset_name == "Mesquite (Shrub)":
            self.genome.genes['stem_height'] = 0.7
            self.genome.genes['trunk_split_probability'] = 0.8
            self.genome.genes['trunk_split_angle'] = 1.0
            self.genome.genes['apical_dominance'] = 0.1
            self.genome.genes['branch_recursion_depth'] = 0.5
            self.genome.genes['branch_density'] = 0.9
            self.genome.genes['branch_droop'] = 0.3
            self.genome.genes['crown_width_ratio'] = 1.5
            self.genome.genes['crown_base_height'] = 0.3
            self.genome.genes['leaf_clustering'] = 0.5
            self.genome.genes['leaf_retention'] = 0.6

        elif preset_name == "Willow (Weeping)":
            self.genome.genes['stem_height'] = 0.9
            self.genome.genes['trunk_split_probability'] = 0.2
            self.genome.genes['apical_dominance'] = 0.4
            self.genome.genes['branch_recursion_depth'] = 1.0
            self.genome.genes['branch_density'] = 0.7
            self.genome.genes['branch_droop'] = 0.9
            self.genome.genes['crown_width_ratio'] = 1.4
            self.genome.genes['crown_base_height'] = 0.7
            self.genome.genes['leaf_clustering'] = 0.6
            self.genome.genes['leaf_retention'] = 0.5

        elif preset_name == "Poplar (Columnar)":
            self.genome.genes['stem_height'] = 1.0
            self.genome.genes['trunk_split_probability'] = 0.0
            self.genome.genes['apical_dominance'] = 1.0
            self.genome.genes['branch_recursion_depth'] = 0.3
            self.genome.genes['branch_density'] = 0.5
            self.genome.genes['branch_droop'] = -0.2
            self.genome.genes['crown_width_ratio'] = 0.1
            self.genome.genes['crown_base_height'] = 0.5
            self.genome.genes['leaf_clustering'] = 0.7
            self.genome.genes['leaf_retention'] = 0.4

        self._update_sliders_from_genome()

    def run(self):
        running = True

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_2:
                        self.stage = LifeStage.VEGETATIVE
                    elif event.key == pygame.K_3:
                        self.stage = LifeStage.FLOWERING
                    elif event.key == pygame.K_r:
                        self.genome = PlantGenome.random()
                        self._apply_tree_preset()  # Ensure it's tall enough
                        self._update_sliders_from_genome()
                        self.tree_seed = random.randint(0, 10000)
                        self.current_preset = "Random"
                    elif event.key == pygame.K_n:
                        self.tree_seed = random.randint(0, 10000)
                    elif event.key == pygame.K_1:
                        self._load_preset("Conifer (Pine)")
                    elif event.key == pygame.K_4:
                        self._load_preset("Oak (Broadleaf)")
                    elif event.key == pygame.K_5:
                        self._load_preset("Mesquite (Shrub)")
                    elif event.key == pygame.K_6:
                        self._load_preset("Willow (Weeping)")
                    elif event.key == pygame.K_7:
                        self._load_preset("Poplar (Columnar)")
                elif event.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    if mx > TREE_VIEW_WIDTH:
                        self.scroll_offset -= event.y * 30
                        self.scroll_offset = max(0, min(600, self.scroll_offset))

                # Handle slider events
                for gene_name, slider in self.sliders.items():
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
        self.current_preset = "Custom"

    def _update_sliders_from_genome(self):
        """Update sliders when genome changes."""
        for gene_name, slider in self.sliders.items():
            slider.value = self.genome.get_trait(gene_name)
        self.traits = DecodedTraits.from_genome(self.genome)

    def _draw(self):
        # Clear
        self.screen.fill(BACKGROUND)

        # Tree view area (sky)
        tree_rect = pygame.Rect(0, 0, TREE_VIEW_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, TREE_BG, tree_rect)

        # Ground line
        ground_y = WINDOW_HEIGHT - 180
        pygame.draw.line(self.screen, (60, 80, 50), (0, ground_y), (TREE_VIEW_WIDTH, ground_y), 3)

        # Underground
        underground_rect = pygame.Rect(0, ground_y, TREE_VIEW_WIDTH, WINDOW_HEIGHT - ground_y)
        pygame.draw.rect(self.screen, (40, 35, 30), underground_rect)

        # Render the tree
        render_tree(
            self.screen,
            self.traits,
            self.stage,
            center_x=TREE_VIEW_WIDTH // 2,
            ground_y=ground_y,
            scale=RENDER_SCALE,
            seed=self.tree_seed
        )

        # Slider panel background
        panel_rect = pygame.Rect(TREE_VIEW_WIDTH, 0, SLIDER_PANEL_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, SLIDER_BG, panel_rect)

        # Title
        title = self.title_font.render("TREE ARCHITECTURE EDITOR", True, (200, 200, 200))
        self.screen.blit(title, (TREE_VIEW_WIDTH + 20, 15))

        # Preset indicator
        preset_text = self.font.render(f"Preset: {self.current_preset} | Seed: {self.tree_seed}", True, (150, 200, 150))
        self.screen.blit(preset_text, (TREE_VIEW_WIDTH + 20, 38))

        # Draw section headers and sliders with scroll
        for section_name, section_y in self.slider_sections:
            draw_y = section_y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 150:
                header = self.section_font.render(f"── {section_name} ──", True, (140, 180, 140))
                self.screen.blit(header, (TREE_VIEW_WIDTH + 20, draw_y))

        for slider in self.sliders.values():
            draw_y = slider.y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 150:
                original_y = slider.y
                slider.y = draw_y
                slider.draw(self.screen, self.font)
                slider.y = original_y

        # Controls help (fixed at bottom)
        help_bg = pygame.Rect(TREE_VIEW_WIDTH, WINDOW_HEIGHT - 145, SLIDER_PANEL_WIDTH, 145)
        pygame.draw.rect(self.screen, (35, 40, 45), help_bg)

        help_y = WINDOW_HEIGHT - 140
        help_texts = [
            "PRESETS:",
            "1: Conifer  4: Oak  5: Mesquite",
            "6: Willow   7: Poplar",
            "",
            "2/3: Vegetative/Flowering stage",
            "R: Randomize | N: New branch seed",
            "Scroll: Pan sliders | ESC: Quit"
        ]
        for i, text in enumerate(help_texts):
            help_label = self.font.render(text, True, (120, 120, 130))
            self.screen.blit(help_label, (TREE_VIEW_WIDTH + 20, help_y + i * 16))

        # Tree info on view
        info_y = 20
        info_texts = [
            f"Height: {self.traits.stem_height:.2f}m",
            f"Recursion depth: {int(self.traits.branch_recursion_depth)}",
            f"Apical dominance: {self.traits.apical_dominance:.2f}",
            f"Branch droop: {self.traits.branch_droop:.2f}",
        ]
        for i, text in enumerate(info_texts):
            label = self.font.render(text, True, (40, 40, 50))
            self.screen.blit(label, (10, info_y + i * 16))


if __name__ == "__main__":
    app = TreeRendererTest()
    app.run()
