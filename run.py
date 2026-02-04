#!/usr/bin/env python3
"""
Run the Flower Evolution Simulator.

Usage:
    python run.py              # Run with visualization (requires pygame)
    python run.py --headless   # Run without visualization
    python run.py --climate tropical  # Run with specific climate
    python run.py --headless --diverse --ticks 10000 --snapshot  # Diverse species run

Diverse Mode:
    --diverse creates 6 distinct starting species:
    - 2 trees: tall conifer-like and spreading broadleaf
    - 2 grasses: lawn-like spreading and tall ornamental clumping
    - 2 herbs/shrubs: bushy shrub and tall wildflower
"""

import argparse
import sys


def create_diverse_species():
    """
    Create 6 distinct starting species:
    - 2 trees (very different forms)
    - 2 grasses
    - 2 herbaceous plants/shrubs

    Returns list of PlantGenome objects.
    """
    from src.genome import PlantGenome, GENE_DEFINITIONS
    import random

    species = []

    # === TREE 1: Tall Conifer-like ===
    tree1 = PlantGenome.default()
    tree1.genes['stem_height'] = 3.5  # Very tall
    tree1.genes['root_depth'] = 2.5
    tree1.genes['root_spread'] = 2.0
    tree1.genes['total_leaf_area'] = 8.0
    tree1.genes['leaf_length'] = 0.02  # Needle-like
    tree1.genes['leaf_width'] = 0.003
    tree1.genes['branching_angle'] = 0.4  # Narrow
    tree1.genes['branch_density'] = 0.7
    tree1.genes['trunk_split_probability'] = 0.2
    tree1.genes['apical_dominance'] = 0.8  # Strong central leader
    tree1.genes['crown_base_height'] = 0.6
    tree1.genes['leaf_retention'] = 0.9  # Evergreen
    tree1.genes['pigment_red'] = 0.2
    tree1.genes['pigment_blue'] = 0.3
    tree1.genes['pigment_green'] = 0.8
    species.append(tree1)

    # === TREE 2: Broadleaf Spreading ===
    tree2 = PlantGenome.default()
    tree2.genes['stem_height'] = 2.0  # Shorter, wider
    tree2.genes['root_depth'] = 1.8
    tree2.genes['root_spread'] = 3.5  # Wide spreading
    tree2.genes['total_leaf_area'] = 12.0
    tree2.genes['leaf_length'] = 0.12  # Large broad leaves
    tree2.genes['leaf_width'] = 0.08
    tree2.genes['branching_angle'] = 0.8  # Wide spreading
    tree2.genes['branch_density'] = 0.9
    tree2.genes['trunk_split_probability'] = 0.7  # Multi-trunk
    tree2.genes['apical_dominance'] = 0.2  # Weak, bushy
    tree2.genes['crown_base_height'] = 0.3  # Low branches
    tree2.genes['crown_width_ratio'] = 1.8
    tree2.genes['leaf_retention'] = 0.4  # Deciduous
    tree2.genes['pigment_red'] = 0.7
    tree2.genes['pigment_blue'] = 0.2
    tree2.genes['pigment_green'] = 0.5
    species.append(tree2)

    # === GRASS 1: Lawn-like spreading ===
    grass1 = PlantGenome.default()
    grass1.genes['stem_height'] = 0.08  # Very short
    grass1.genes['root_depth'] = 0.15
    grass1.genes['root_spread'] = 0.4
    grass1.genes['total_leaf_area'] = 0.05
    grass1.genes['grass_clumping'] = 0.1  # Spreading
    grass1.genes['stolon_length'] = 0.6
    grass1.genes['stolon_frequency'] = 0.8
    grass1.genes['clump_diameter'] = 0.08
    grass1.genes['tiller_density'] = 45.0
    grass1.genes['blade_length'] = 0.06
    grass1.genes['blade_width'] = 0.003
    grass1.genes['blade_stiffness'] = 0.3
    grass1.genes['blade_arch'] = 0.2
    grass1.genes['inflorescence_size'] = 0.03
    grass1.genes['pigment_red'] = 0.15
    grass1.genes['pigment_blue'] = 0.2
    grass1.genes['pigment_green'] = 0.9
    species.append(grass1)

    # === GRASS 2: Tall clumping ornamental ===
    grass2 = PlantGenome.default()
    grass2.genes['stem_height'] = 0.18  # Taller
    grass2.genes['root_depth'] = 0.4
    grass2.genes['root_spread'] = 0.3
    grass2.genes['total_leaf_area'] = 0.15
    grass2.genes['grass_clumping'] = 0.9  # Tight clumps
    grass2.genes['stolon_length'] = 0.1
    grass2.genes['stolon_frequency'] = 0.1
    grass2.genes['clump_diameter'] = 0.35  # Big clumps
    grass2.genes['tiller_density'] = 30.0
    grass2.genes['blade_length'] = 0.8  # Long flowing blades
    grass2.genes['blade_width'] = 0.006
    grass2.genes['blade_stiffness'] = 0.2  # Soft, flowing
    grass2.genes['blade_arch'] = 0.8  # Arching
    grass2.genes['culm_height_ratio'] = 2.0
    grass2.genes['culm_frequency'] = 0.7
    grass2.genes['inflorescence_size'] = 0.2
    grass2.genes['inflorescence_openness'] = 0.9  # Airy panicle
    grass2.genes['pigment_red'] = 0.6
    grass2.genes['pigment_blue'] = 0.3
    grass2.genes['pigment_green'] = 0.7
    species.append(grass2)

    # === HERB/SHRUB 1: Low bushy shrub ===
    shrub1 = PlantGenome.default()
    shrub1.genes['stem_height'] = 0.6  # Mid-height
    shrub1.genes['root_depth'] = 0.8
    shrub1.genes['root_spread'] = 1.2
    shrub1.genes['total_leaf_area'] = 2.5
    shrub1.genes['leaf_length'] = 0.05
    shrub1.genes['leaf_width'] = 0.03
    shrub1.genes['branching_angle'] = 0.6
    shrub1.genes['branch_density'] = 0.8
    shrub1.genes['flower_display_area'] = 0.008
    shrub1.genes['petal_size'] = 0.015
    shrub1.genes['nectar_gland_size'] = 0.6
    shrub1.genes['pigment_red'] = 0.9
    shrub1.genes['pigment_blue'] = 0.7
    shrub1.genes['pigment_green'] = 0.2
    species.append(shrub1)

    # === HERB/SHRUB 2: Tall herbaceous wildflower ===
    herb1 = PlantGenome.default()
    herb1.genes['stem_height'] = 0.4  # Medium tall
    herb1.genes['root_depth'] = 0.5
    herb1.genes['root_spread'] = 0.4
    herb1.genes['total_leaf_area'] = 0.8
    herb1.genes['leaf_length'] = 0.08
    herb1.genes['leaf_width'] = 0.04
    herb1.genes['branching_angle'] = 0.3
    herb1.genes['branch_density'] = 0.4
    herb1.genes['flower_display_area'] = 0.012
    herb1.genes['petal_size'] = 0.025
    herb1.genes['nectar_gland_size'] = 0.8
    herb1.genes['pigment_red'] = 0.3
    herb1.genes['pigment_blue'] = 0.9
    herb1.genes['pigment_green'] = 0.4
    species.append(herb1)

    return species


def run_headless(climate: str, ticks: int, save_snapshot: bool = False, diverse: bool = False):
    """Run simulation without visualization."""
    from src.simulation import World
    from src.plant import Plant
    from src.genome import DecodedTraits
    import random

    print(f"Starting headless simulation with {climate} climate...")
    world = World(climate)

    # Replace default population with diverse species if requested
    if diverse:
        print("Creating diverse starting population...")
        print("  - 2 tree species (conifer-like and broadleaf)")
        print("  - 2 grass species (lawn and ornamental)")
        print("  - 2 herb/shrub species (bushy and wildflower)")

        species_genomes = create_diverse_species()
        world.plants.clear()  # Remove default plants

        # Create 5 plants of each species, distributed across the world
        for species_idx, genome in enumerate(species_genomes):
            for i in range(5):
                x = random.uniform(2.0, world.soil.width * world.soil.cell_size - 2.0)
                y = random.uniform(2.0, world.soil.height * world.soil.cell_size - 2.0)

                plant = Plant.create_default(world.next_plant_id, (x, y))
                plant.genome = genome.copy()
                plant.traits = DecodedTraits.from_genome(plant.genome)
                plant.species_id = world.species_tracker.assign_species(plant)

                world.plants.append(plant)
                world.next_plant_id += 1

        print(f"Created {len(world.plants)} plants from {len(species_genomes)} species")
        print(f"Species IDs: {sorted(set(p.species_id for p in world.plants))}\n")

    for tick in range(ticks):
        state = world.step()

        if tick % 100 == 0:
            print(f"Tick {tick}: {len(world.plants)} plants, "
                  f"{len(world.pollinators)} pollinators, "
                  f"{state['species_count']} species, "
                  f"{len(world.seeds)} seeds")

    print(f"\nFinal state after {ticks} ticks:")
    print(f"  Plants: {len(world.plants)}")
    print(f"  Pollinators: {len(world.pollinators)}")
    print(f"  Species: {state['species_count']}")
    print(f"  Seeds: {len(world.seeds)}")

    # Save snapshot if requested
    if save_snapshot:
        try:
            import pygame
            from src.visualizer import render_world_to_surface
            import os
            from datetime import datetime

            print("\nGenerating snapshot...")

            # Create output directory if it doesn't exist
            os.makedirs("outputs", exist_ok=True)

            # Create a surface to render to
            width = 2000
            height = 1000
            surface = pygame.Surface((width, height))

            # Render the world
            render_world_to_surface(surface, world, width, height)

            # Save to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/snapshot_tick{ticks}_{timestamp}.png"
            pygame.image.save(surface, filename)

            print(f"Snapshot saved to {filename}")
        except Exception as e:
            print(f"Failed to save snapshot: {e}")


def run_visual(climate: str):
    """Run simulation with pygame visualization."""
    try:
        import pygame
    except ImportError:
        print("Error: pygame is required for visualization.")
        print("Install it with: pip install pygame")
        sys.exit(1)

    from src.visualizer import run
    run()


def main():
    parser = argparse.ArgumentParser(description="Flower Evolution Simulator")
    parser.add_argument("--headless", action="store_true",
                       help="Run without visualization")
    parser.add_argument("--climate", type=str, default="temperate",
                       choices=["temperate", "tropical", "arid", "mediterranean", "alpine"],
                       help="Climate type (default: temperate)")
    parser.add_argument("--ticks", type=int, default=1000,
                       help="Number of ticks for headless mode (default: 1000)")
    parser.add_argument("--snapshot", action="store_true",
                       help="Save a snapshot image at the end (headless mode only)")
    parser.add_argument("--diverse", action="store_true",
                       help="Start with 6 diverse species (2 trees, 2 grasses, 2 herbs/shrubs)")

    args = parser.parse_args()

    if args.headless:
        run_headless(args.climate, args.ticks, args.snapshot, args.diverse)
    else:
        run_visual(args.climate)


if __name__ == "__main__":
    main()
