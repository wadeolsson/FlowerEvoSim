# Flower Evolution Simulator

A visual simulation of plant-pollinator coevolution. Watch flowers evolve different colors, shapes, and nectar levels as they adapt to pollinator preferences, while pollinators evolve preferences for the most rewarding flowers.

## Project Structure

```
FlowerEvoSim/
├── src/             # New simplified simulation
├── legacy/          # Previous complex version (reference)
├── tests/
└── CLAUDE.md
```

## Design Goals (New Version)

1. **Visible evolution** - See trait frequencies shift over generations
2. **Clear causation** - Understand WHY traits are changing
3. **Emergent speciation** - Watch one species diverge into many
4. **Pollinator coevolution** - Flowers and insects adapt to each other

## Core Mechanics (Simplified)

### Flowers
- **Genome**: Simple traits that directly affect fitness
  - Color (affects pollinator attraction)
  - Nectar amount (energy cost vs pollinator reward)
  - Flower size/shape (accessibility to pollinators)
- **Reproduction**: Via pollination only (no asexual backup)
- **Death**: Fixed lifespan + environmental selection

### Pollinators
- **Preferences**: Color preference, nectar preference
- **Behavior**: Visit flowers, prefer matches, transfer pollen
- **Evolution**: Preferences that match common flowers = more food = more offspring

### Selection Pressures
- Pollinators prefer certain colors → those flowers get pollinated more
- High nectar = more attractive but costly to produce
- Different biomes favor different traits

## Running

```bash
cd src
python3 visualizer.py
```

## Legacy Version

The `legacy/` folder contains a more complex version with:
- 18-locus genome system
- Detailed energy/photosynthesis model
- Seasonal climate cycles
- Species registry with phylogenetic tracking

Reference it for ideas, but the new version prioritizes clarity over realism.
