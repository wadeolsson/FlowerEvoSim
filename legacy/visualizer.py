"""Pygame visualization for the flower evolution simulator."""

from __future__ import annotations

from typing import Dict

import FlowerGenetics as fg
import pygame


WINDOW_WIDTH = fg.WORLD_WIDTH
WINDOW_HEIGHT = fg.WORLD_HEIGHT
ECO_PANEL_WIDTH = int(WINDOW_WIDTH * 0.55)
GENETIC_PANEL_WIDTH = WINDOW_WIDTH - ECO_PANEL_WIDTH
BACKGROUND_COLOR = (18, 20, 26)
ECO_BACKGROUND = (26, 32, 26)
GENETIC_BACKGROUND = (24, 24, 32)
PANEL_BORDER = (40, 42, 50)
TEXT_COLOR = (230, 232, 240)
FPS = 30
BIRTH_GLOW_FRAMES = 22


def ensure_pygame():
    if pygame is None:
        raise SystemExit(
            "pygame is not installed. Install it with `pip install pygame` to run the visualizer."
        )


def run():
    ensure_pygame()
    pygame.init()
    pygame.display.set_caption("Flower Evolution Simulator")
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 16)
    small_font = pygame.font.SysFont("consolas", 12)

    world = fg.World(initial_population=fg.INITIAL_POP_SIZE, target_population=fg.TARGET_POP_SIZE)
    state = world.current_state()
    state.setdefault("births", [])
    state.setdefault("deaths", [])
    state.setdefault("pollination_events", [])
    state.setdefault("pollinator_count", len(world.pollinators))

    paused = False
    running = True
    birth_glow: Dict[str, int] = {}
    toggles = {"connections": True, "pollinators": True}

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_n and paused:
                    state = world.step()
                    state.setdefault("births", [])
                    state.setdefault("deaths", [])
                    state.setdefault("pollination_events", [])
                    state.setdefault("pollinator_count", len(world.pollinators))
                elif event.key == pygame.K_r:
                    world = fg.World(
                        initial_population=fg.INITIAL_POP_SIZE,
                        target_population=fg.TARGET_POP_SIZE,
                    )
                    state = world.current_state()
                    state.setdefault("births", [])
                    state.setdefault("deaths", [])
                    state.setdefault("pollination_events", [])
                    state.setdefault("pollinator_count", len(world.pollinators))
                    birth_glow.clear()
                elif event.key == pygame.K_c:
                    toggles["connections"] = not toggles["connections"]
                elif event.key == pygame.K_p:
                    toggles["pollinators"] = not toggles["pollinators"]

        if not paused:
            state = world.step()
            state.setdefault("births", [])
            state.setdefault("deaths", [])
            state.setdefault("pollination_events", [])
            state.setdefault("pollinator_count", len(world.pollinators))

        for flower in state["births"]:
            birth_glow[flower.uid] = BIRTH_GLOW_FRAMES
        birth_glow = {uid: ttl - 1 for uid, ttl in birth_glow.items() if ttl > 1}

        draw_frame(screen, world, state, paused, birth_glow, font, small_font, toggles)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


def draw_frame(screen, world, state, paused, birth_glow, font, small_font, toggles):
    screen.fill(BACKGROUND_COLOR)
    eco_rect = pygame.Rect(0, 0, ECO_PANEL_WIDTH, WINDOW_HEIGHT)
    gene_rect = pygame.Rect(ECO_PANEL_WIDTH, 0, GENETIC_PANEL_WIDTH, WINDOW_HEIGHT)

    draw_ecology_panel(screen, eco_rect, world, state, birth_glow, toggles)
    draw_genetic_panel(screen, gene_rect, world, state, birth_glow, toggles)
    draw_overlay(screen, state, paused, font, small_font, toggles)


def draw_ecology_panel(screen, rect, world, state, birth_glow, toggles):
    pygame.draw.rect(screen, ECO_BACKGROUND, rect)
    pygame.draw.rect(screen, PANEL_BORDER, rect, 1)

    for biome in world.biomes:
        bx, by, bw, bh = biome.to_rect(rect.width, rect.height)
        biome_rect = pygame.Rect(rect.left + bx, rect.top + by, bw, bh)
        pygame.draw.rect(screen, biome.color, biome_rect)
        pygame.draw.rect(screen, PANEL_BORDER, biome_rect, 1)

    birth_ids = set(birth_glow.keys())

    for flower in state["population"]:
        fx = rect.left + int(flower.position[0] * rect.width)
        fy = rect.top + int(flower.position[1] * rect.height)
        radius = max(2, int(flower.display_radius))
        pygame.draw.circle(screen, flower.display_color, (fx, fy), radius)
        pygame.draw.circle(screen, PANEL_BORDER, (fx, fy), radius, 1)
        if flower.uid in birth_ids:
            pygame.draw.circle(screen, (255, 255, 255), (fx, fy), radius + 2, 1)

    if toggles.get("pollinators", True):
        for pollinator in world.pollinators:
            px = rect.left + int(pollinator.position[0] * rect.width)
            py = rect.top + int(pollinator.position[1] * rect.height)
            size = 6
            color = pollinator.species.display_color
            pygame.draw.circle(screen, color, (px, py), size, 2)
            pygame.draw.circle(screen, color, (px, py), 2)


def draw_genetic_panel(screen, rect, world, state, birth_glow, toggles):
    pygame.draw.rect(screen, GENETIC_BACKGROUND, rect)
    pygame.draw.rect(screen, PANEL_BORDER, rect, 1)

    layout = world.species_layout(rect.width, rect.height)
    if toggles.get("connections", True):
        connections = fg.compute_species_connections(layout)
        for parent_center, child_center, color in connections:
            start = (rect.left + int(parent_center[0]), rect.top + int(parent_center[1]))
            end = (rect.left + int(child_center[0]), rect.top + int(child_center[1]))
            pygame.draw.line(screen, color, start, end, 2)

    for entry in layout.values():
        species = entry["species"]
        center = (
            rect.left + int(entry["center"][0]),
            rect.top + int(entry["center"][1]),
        )
        radius = max(6, int(entry["radius"]))
        pygame.draw.circle(screen, species.background_color, center, radius)
        pygame.draw.circle(screen, species.color, center, radius, 2)
        pygame.draw.circle(screen, species.color, center, 4)

    birth_ids = set(birth_glow.keys())

    for flower in state["population"]:
        entry = layout.get(flower.species_id)
        if entry is None:
            continue
        mx, my, _ = fg.member_display_position(flower, entry, world.registry)
        pos = (rect.left + int(mx), rect.top + int(my))
        radius = max(2, int(flower.display_radius * 0.85))
        pygame.draw.circle(screen, flower.display_color, pos, radius)
        if flower.uid in birth_ids:
            pygame.draw.circle(screen, (255, 255, 255), pos, radius + 2, 1)


def draw_overlay(screen, state, paused, font, small_font, toggles):
    tick = state.get("tick", 0)
    population = len(state.get("population", []))
    species_count = state.get("species_count", len(state.get("species", [])))
    births = len(state.get("births", []))
    deaths = len(state.get("deaths", []))
    pollinators = state.get("pollinator_count", 0)
    events = state.get("pollination_events", [])
    successful_events = sum(1 for evt in events if evt.get("success"))

    lines = [
        f"Tick: {tick}",
        f"Population: {population}",
        f"Species: {species_count}",
        f"Births: {births}  Deaths: {deaths}",
        f"Pollinators: {pollinators}  Events: {len(events)} ({successful_events} successful)",
        f"State: {'Paused' if paused else 'Running'}",
    ]

    y = 8
    for line in lines:
        text_surface = font.render(line, True, TEXT_COLOR)
        screen.blit(text_surface, (10, y))
        y += text_surface.get_height() + 2

    instruction_parts = [
        "SPACE pause/resume",
        "N step",
        "R reset",
        "C toggle links",
        "P toggle pollinators",
        "Q/Esc quit",
    ]
    instructions = "  ".join(instruction_parts)
    instr_surface = small_font.render(instructions, True, TEXT_COLOR)
    screen.blit(instr_surface, (10, WINDOW_HEIGHT - instr_surface.get_height() - 8))


if __name__ == "__main__":  # pragma: no cover - manual execution entry
    run()
