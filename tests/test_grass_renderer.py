#!/usr/bin/env python3
"""
Grass Renderer Test Harness

A standalone window for developing and testing the grass renderer.
Adjust grass architecture gene sliders and see the grass update in real-time.

Usage:
    python tests/test_grass_renderer.py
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
GRASS_VIEW_WIDTH = 800
SLIDER_PANEL_WIDTH = 600

BACKGROUND = (30, 35, 40)
GRASS_BG = (135, 206, 235)  # Sky blue
SLIDER_BG = (40, 45, 50)

# Grass rendering scale (pixels per meter)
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
        track_rect = pygame.Rect(self.x, self.y + self.height // 2 - 2, self.width, 4)
        pygame.draw.rect(surface, (80, 85, 90), track_rect)

        fill_width = int((self.value - self.min_val) / (self.max_val - self.min_val) * self.width)
        fill_rect = pygame.Rect(self.x, self.y + self.height // 2 - 2, fill_width, 4)
        pygame.draw.rect(surface, (100, 180, 100), fill_rect)

        handle_x = self.x + fill_width
        handle_rect = pygame.Rect(handle_x - 6, self.y + self.height // 2 - 8, 12, 16)
        color = (150, 200, 150) if self.dragging else (120, 160, 120)
        pygame.draw.rect(surface, color, handle_rect, border_radius=3)

        label = font.render(self.name, True, (180, 180, 180))
        surface.blit(label, (self.x, self.y - 2))

        val_text = f"{self.value:.3f}" if self.max_val <= 1 else f"{self.value:.1f}"
        val_label = font.render(val_text, True, (150, 200, 150))
        surface.blit(val_label, (self.x + self.width + 10, self.y + self.height // 2 - 8))

    def handle_event(self, event: pygame.event.Event) -> bool:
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
# GRASS RENDERER
# =============================================================================

def render_grass(surface: pygame.Surface, traits: DecodedTraits, stage: LifeStage,
                 center_x: int, ground_y: int, scale: float = RENDER_SCALE,
                 seed: int = 42):
    """
    Render a grass plant based on grass architecture genes.
    """
    rng = random.Random(seed)

    # === ROOTS (simple for grasses - fibrous) ===
    root_depth_px = int(traits.root_depth * scale * 0.3)
    root_spread_px = int(traits.clump_diameter * scale * 0.4)

    if root_spread_px > 2:
        root_color = (60, 50, 30)
        num_roots = int(3 + traits.root_density * 4)

        for i in range(num_roots):
            angle = math.pi / 2 + (i - num_roots / 2) * 0.5
            end_x = center_x + int(math.cos(angle) * root_spread_px)
            end_y = ground_y + int(math.sin(angle) * root_depth_px)
            pygame.draw.line(surface, root_color, (center_x, ground_y), (end_x, end_y), 1)

    # === STOLONS/RUNNERS (if spreading grass) ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING):
        if traits.grass_clumping < 0.5:  # Spreading grass
            num_stolons = int(traits.stolon_frequency * 6)
            stolon_color = (80, 100, 60)

            for i in range(num_stolons):
                angle = random.uniform(0, 2 * math.pi)
                length = int(traits.stolon_length * scale * 0.7)
                end_x = center_x + int(math.cos(angle) * length)
                end_y = ground_y

                # Draw runner
                pygame.draw.line(surface, stolon_color, (center_x, ground_y), (end_x, end_y), 2)

                # Small node at end
                pygame.draw.circle(surface, (70, 90, 50), (end_x, end_y), 3)

    # === GRASS BLADES (tillers) ===
    if stage in (LifeStage.VEGETATIVE, LifeStage.FLOWERING, LifeStage.SENESCENT):
        blade_length_px = int(traits.blade_length * scale * 0.8)
        blade_width_px = max(1, int(traits.blade_width * scale * 4))

        # Number of tillers/blades
        num_tillers = int(traits.tiller_density * 0.4)  # Scale for visibility
        clump_radius_px = int(traits.clump_diameter * scale * 0.4)

        # Yellow-green grass color (more yellow than regular plants)
        blade_color = (100, 160, 60)

        for i in range(num_tillers):
            # Position within clump
            if traits.grass_clumping > 0.7:
                # Tight clumping - all from center
                blade_base_x = center_x + rng.randint(-clump_radius_px // 3, clump_radius_px // 3)
            else:
                # Looser clump
                blade_base_x = center_x + rng.randint(-clump_radius_px, clump_radius_px)

            # Blade angle based on stiffness
            base_angle = -math.pi / 2  # Upward

            # Stiffness affects initial angle
            if traits.blade_stiffness < 0.3:
                # Limp - starts more horizontal
                base_angle += rng.uniform(-0.5, 0.5)
            elif traits.blade_stiffness > 0.7:
                # Stiff - stays vertical
                base_angle += rng.uniform(-0.2, 0.2)
            else:
                # Medium
                base_angle += rng.uniform(-0.4, 0.4)

            # Draw blade as curve (using multiple segments)
            segments = 8
            prev_x = blade_base_x
            prev_y = ground_y

            for seg in range(1, segments + 1):
                t = seg / segments

                # Height along blade
                seg_height = blade_length_px * t

                # Apply arch (blades curve outward/fountain)
                arch_factor = traits.blade_arch * t * t  # Quadratic curve
                horizontal_offset = arch_factor * blade_length_px * 0.5

                # Direction of arch varies per blade
                arch_direction = 1 if (i % 2 == 0) else -1

                seg_x = blade_base_x + int(horizontal_offset * arch_direction)
                seg_y = ground_y - int(seg_height)

                # Add some natural wave/variation
                seg_x += int(math.sin(t * math.pi) * blade_length_px * 0.05)

                # Draw segment
                pygame.draw.line(surface, blade_color, (prev_x, prev_y), (seg_x, seg_y), blade_width_px)

                prev_x = seg_x
                prev_y = seg_y

    # === FLOWERING CULMS (seed stalks) ===
    if stage == LifeStage.FLOWERING:
        num_flowering = int(num_tillers * traits.culm_frequency)

        culm_height_px = int(blade_length_px * traits.culm_height_ratio)
        culm_color = (90, 110, 60)

        for i in range(num_flowering):
            # Position
            culm_base_x = center_x + rng.randint(-clump_radius_px, clump_radius_px)

            # Draw culm (straight stalk)
            culm_top_y = ground_y - culm_height_px
            pygame.draw.line(surface, culm_color, (culm_base_x, ground_y), (culm_base_x, culm_top_y), 2)

            # Draw inflorescence (seed head)
            inflorescence_size_px = int(traits.inflorescence_size * scale * 0.8)

            if traits.inflorescence_openness > 0.6:
                # Open airy panicle (like muhly grass)
                seed_color = (180, 120, 180)  # Pinkish
                num_branches = 12

                for b in range(num_branches):
                    branch_angle = rng.uniform(-math.pi / 3, -2 * math.pi / 3)
                    branch_length = rng.randint(inflorescence_size_px // 2, inflorescence_size_px)

                    end_x = culm_base_x + int(math.cos(branch_angle) * branch_length)
                    end_y = culm_top_y + int(math.sin(branch_angle) * branch_length)

                    pygame.draw.line(surface, seed_color, (culm_base_x, culm_top_y), (end_x, end_y), 1)
                    pygame.draw.circle(surface, seed_color, (end_x, end_y), 2)
            else:
                # Tight spike (like blue grama "eyelash")
                seed_color = (200, 180, 100)  # Tan/wheat
                spike_width = max(3, inflorescence_size_px // 3)

                spike_rect = pygame.Rect(
                    culm_base_x - spike_width // 2,
                    culm_top_y - inflorescence_size_px,
                    spike_width,
                    inflorescence_size_px
                )
                pygame.draw.ellipse(surface, seed_color, spike_rect)


# =============================================================================
# MAIN APPLICATION
# =============================================================================

class GrassRendererTest:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Grass Renderer Test - Adjust grass genes with sliders")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 11)
        self.title_font = pygame.font.SysFont("consolas", 14, bold=True)
        self.section_font = pygame.font.SysFont("consolas", 12, bold=True)

        # Current genome - start with grass preset
        self.genome = PlantGenome.default()
        self._apply_grass_preset()
        self.traits = DecodedTraits.from_genome(self.genome)
        self.stage = LifeStage.FLOWERING

        # Random seed
        self.grass_seed = 42

        # Current preset
        self.current_preset = "Default Grass"

        # Create sliders
        self.sliders: Dict[str, Slider] = {}
        self.slider_sections: List[Tuple[str, int]] = []
        self._create_sliders()

        # Scroll offset
        self.scroll_offset = 0

    def _apply_grass_preset(self):
        """Set genome to grass-like values."""
        self.genome.genes['stem_height'] = 0.1  # Short (triggers grass rendering < 0.2m)
        self.genome.genes['blade_length'] = 0.5
        self.genome.genes['blade_width'] = 0.3

    def _create_sliders(self):
        """Create sliders for grass architecture genes."""

        gene_groups = [
            ('GROWTH FORM', [
                'grass_clumping',
                'stolon_length',
                'stolon_frequency',
                'clump_diameter',
                'tiller_density',
            ]),
            ('BLADE CHARACTERISTICS', [
                'blade_length',
                'blade_width',
                'blade_stiffness',
                'blade_arch',
            ]),
            ('FLOWERING CULMS', [
                'culm_height_ratio',
                'culm_frequency',
                'inflorescence_size',
                'inflorescence_openness',
            ]),
            ('ROOTS', [
                'root_depth',
                'root_spread',
                'root_density',
            ]),
        ]

        x_base = GRASS_VIEW_WIDTH + 20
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
        """Load a grass architecture preset."""
        self.current_preset = preset_name

        if preset_name == "Lawn Grass (Kentucky Blue)":
            self.genome.genes['grass_clumping'] = 0.2  # Spreading
            self.genome.genes['stolon_length'] = 0.6
            self.genome.genes['stolon_frequency'] = 0.7
            self.genome.genes['clump_diameter'] = 0.1
            self.genome.genes['tiller_density'] = 0.9
            self.genome.genes['blade_length'] = 0.2
            self.genome.genes['blade_width'] = 0.2
            self.genome.genes['blade_stiffness'] = 0.7
            self.genome.genes['blade_arch'] = 0.1
            self.genome.genes['culm_frequency'] = 0.1  # Rarely flowers (mowed)

        elif preset_name == "Blue Grama (Bouteloua)":
            self.genome.genes['grass_clumping'] = 0.9  # Tight clumps
            self.genome.genes['stolon_length'] = 0.0
            self.genome.genes['stolon_frequency'] = 0.0
            self.genome.genes['clump_diameter'] = 0.3
            self.genome.genes['tiller_density'] = 0.6
            self.genome.genes['blade_length'] = 0.2
            self.genome.genes['blade_width'] = 0.15
            self.genome.genes['blade_stiffness'] = 0.6
            self.genome.genes['blade_arch'] = 0.3
            self.genome.genes['culm_frequency'] = 0.7
            self.genome.genes['culm_height_ratio'] = 0.4
            self.genome.genes['inflorescence_openness'] = 0.2  # Tight "eyelash"

        elif preset_name == "Muhly Grass (Muhlenbergia)":
            self.genome.genes['grass_clumping'] = 1.0  # Very tight clump
            self.genome.genes['stolon_length'] = 0.0
            self.genome.genes['stolon_frequency'] = 0.0
            self.genome.genes['clump_diameter'] = 0.6
            self.genome.genes['tiller_density'] = 0.9
            self.genome.genes['blade_length'] = 0.7
            self.genome.genes['blade_width'] = 0.05
            self.genome.genes['blade_stiffness'] = 0.4
            self.genome.genes['blade_arch'] = 0.8  # Fountaining
            self.genome.genes['culm_frequency'] = 0.8
            self.genome.genes['culm_height_ratio'] = 0.6
            self.genome.genes['inflorescence_openness'] = 0.9  # Airy cloud

        elif preset_name == "Buffalo Grass":
            self.genome.genes['grass_clumping'] = 0.1  # Very spreading
            self.genome.genes['stolon_length'] = 1.0
            self.genome.genes['stolon_frequency'] = 0.9
            self.genome.genes['clump_diameter'] = 0.8
            self.genome.genes['tiller_density'] = 0.7
            self.genome.genes['blade_length'] = 0.15
            self.genome.genes['blade_width'] = 0.25
            self.genome.genes['blade_stiffness'] = 0.3
            self.genome.genes['blade_arch'] = 0.2
            self.genome.genes['culm_frequency'] = 0.4

        elif preset_name == "Tall Fescue":
            self.genome.genes['grass_clumping'] = 0.9  # Clumping
            self.genome.genes['stolon_length'] = 0.0
            self.genome.genes['stolon_frequency'] = 0.0
            self.genome.genes['clump_diameter'] = 0.8
            self.genome.genes['tiller_density'] = 0.5
            self.genome.genes['blade_length'] = 0.5
            self.genome.genes['blade_width'] = 0.8  # Coarse wide blades
            self.genome.genes['blade_stiffness'] = 0.9
            self.genome.genes['blade_arch'] = 0.2
            self.genome.genes['culm_frequency'] = 0.6
            self.genome.genes['culm_height_ratio'] = 0.8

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
                        self._apply_grass_preset()
                        self._update_sliders_from_genome()
                        self.grass_seed = random.randint(0, 10000)
                        self.current_preset = "Random"
                    elif event.key == pygame.K_n:
                        self.grass_seed = random.randint(0, 10000)
                    elif event.key == pygame.K_1:
                        self._load_preset("Lawn Grass (Kentucky Blue)")
                    elif event.key == pygame.K_4:
                        self._load_preset("Blue Grama (Bouteloua)")
                    elif event.key == pygame.K_5:
                        self._load_preset("Muhly Grass (Muhlenbergia)")
                    elif event.key == pygame.K_6:
                        self._load_preset("Buffalo Grass")
                    elif event.key == pygame.K_7:
                        self._load_preset("Tall Fescue")
                elif event.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    if mx > GRASS_VIEW_WIDTH:
                        self.scroll_offset -= event.y * 30
                        self.scroll_offset = max(0, min(400, self.scroll_offset))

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

        # Grass view area (sky)
        grass_rect = pygame.Rect(0, 0, GRASS_VIEW_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, GRASS_BG, grass_rect)

        # Ground line
        ground_y = WINDOW_HEIGHT - 180
        pygame.draw.line(self.screen, (60, 80, 50), (0, ground_y), (GRASS_VIEW_WIDTH, ground_y), 3)

        # Underground
        underground_rect = pygame.Rect(0, ground_y, GRASS_VIEW_WIDTH, WINDOW_HEIGHT - ground_y)
        pygame.draw.rect(self.screen, (40, 35, 30), underground_rect)

        # Render the grass
        render_grass(
            self.screen,
            self.traits,
            self.stage,
            center_x=GRASS_VIEW_WIDTH // 2,
            ground_y=ground_y,
            scale=RENDER_SCALE,
            seed=self.grass_seed
        )

        # Slider panel background
        panel_rect = pygame.Rect(GRASS_VIEW_WIDTH, 0, SLIDER_PANEL_WIDTH, WINDOW_HEIGHT)
        pygame.draw.rect(self.screen, SLIDER_BG, panel_rect)

        # Title
        title = self.title_font.render("GRASS ARCHITECTURE EDITOR", True, (200, 200, 200))
        self.screen.blit(title, (GRASS_VIEW_WIDTH + 20, 15))

        # Preset indicator
        preset_text = self.font.render(f"Preset: {self.current_preset} | Seed: {self.grass_seed}", True, (150, 200, 150))
        self.screen.blit(preset_text, (GRASS_VIEW_WIDTH + 20, 38))

        # Draw section headers and sliders with scroll
        for section_name, section_y in self.slider_sections:
            draw_y = section_y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 150:
                header = self.section_font.render(f"── {section_name} ──", True, (140, 180, 140))
                self.screen.blit(header, (GRASS_VIEW_WIDTH + 20, draw_y))

        for slider in self.sliders.values():
            draw_y = slider.y - self.scroll_offset
            if 50 < draw_y < WINDOW_HEIGHT - 150:
                original_y = slider.y
                slider.y = draw_y
                slider.draw(self.screen, self.font)
                slider.y = original_y

        # Controls help (fixed at bottom)
        help_bg = pygame.Rect(GRASS_VIEW_WIDTH, WINDOW_HEIGHT - 145, SLIDER_PANEL_WIDTH, 145)
        pygame.draw.rect(self.screen, (35, 40, 45), help_bg)

        help_y = WINDOW_HEIGHT - 140
        help_texts = [
            "PRESETS:",
            "1: Lawn  4: Blue Grama  5: Muhly",
            "6: Buffalo   7: Fescue",
            "",
            "2/3: Vegetative/Flowering stage",
            "R: Randomize | N: New seed",
            "Scroll: Pan sliders | ESC: Quit"
        ]
        for i, text in enumerate(help_texts):
            help_label = self.font.render(text, True, (120, 120, 130))
            self.screen.blit(help_label, (GRASS_VIEW_WIDTH + 20, help_y + i * 16))

        # Grass info on view
        info_y = 20
        info_texts = [
            f"Blade length: {self.traits.blade_length:.2f}m",
            f"Clumping: {self.traits.grass_clumping:.2f}",
            f"Tiller density: {self.traits.tiller_density:.0f}",
            f"Arch: {self.traits.blade_arch:.2f}",
        ]
        for i, text in enumerate(info_texts):
            label = self.font.render(text, True, (40, 40, 50))
            self.screen.blit(label, (10, info_y + i * 16))


if __name__ == "__main__":
    app = GrassRendererTest()
    app.run()
