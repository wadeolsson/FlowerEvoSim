# FlowerEvoSim

A physics-driven simulation of plant–pollinator coevolution. Plants carry a
94-gene genome, photosynthesise against real light, water and temperature
limits, compete for soil nutrients on a spatial gradient, and **can only
reproduce by being pollinated** — there is no asexual fallback. Pollinators
forage on an energy budget with genetically determined vision and tongue
length. Both sides evolve.

![Six coexisting species at tick 2,500, holding separate spatial patches](docs/hero-diverse-2500.jpg)

*Six species, 191 plants, 120 pollinators. The patches are not placed — they
are founding lineages held apart by pollinator site fidelity, which is one of
the three mechanisms below.*

```bash
uv sync                                     # or: pip install pygame

python run.py                               # visual simulation
python run.py --headless --ticks 2000       # headless
python run.py --headless --diverse          # start from 6 distinct lineages
python -m src.metrics --ticks 2000 --out outputs/run.csv
python -m unittest discover -s tests -t .
```

---

## What the simulation is actually for

The goal was never a pretty garden. It was four claims, each of which had to be
measurable:

1. **Visible evolution** — trait frequencies shift measurably over generations
2. **Clear causation** — you can say *why* a given trait is changing
3. **Emergent speciation** — one lineage diverges into several
4. **Pollinator coevolution** — flowers and insects adapt to each other

Goals 2–4 hold. **Goal 1 holds on the median but not reliably on any single
run**, and saying so is the point of the next section.

## Measuring it, and why a single run is worthless

`src/metrics.py` is the scoreboard. It reports diversity, speciation and
whether the population is cap-limited, and compares equilibrium against a
drift-only baseline rather than first-versus-last — diversity always falls from
its founding value, because founding variance is unearned and selection prunes
it. Where it *settles* is the figure that means anything.

**Medians over 12 seeds at 1,500 ticks:**

| | single founding genotype | 6 lineages + site fidelity |
|---|---|---|
| median diversity | 0.041 | **0.068** |
| median living species | 1 | **4** |
| median plant population | 59 | 60 |
| runs collapsing to <15 plants | 2/12 | 2/12 |

About +67 % diversity and 1 → 4 coexisting species, at no extra risk of
collapse. The population size is unchanged — the gain is in *what* lives there,
not how much.

The variance behind those medians is enormous: across 12 seeds the committed
configuration produced final plant counts from 1 to 500 and living species from
1 to 106. Roughly 2 runs in 12 collapse to near-extinction, at the same rate as
the single-genotype baseline, so that is a property of the model — a small
world with hard boom-bust coupling — and not something founding diversity
introduced.

**This cost me a conclusion.** An earlier 3-seed sample made
`FOUNDER_SPREAD = 0.20` look clearly best. Sweeping 12 seeds showed it *doubled*
the collapse rate while returning *lower* median diversity. Three seeds were
enough to be confidently wrong. Nothing in this project gets concluded from a
single run any more.

## What maintains genetic variation

Three mechanisms, and all three are load-bearing — removing any one roughly
halves equilibrium diversity.

**1. Founding lineages.** The population starts as `FOUNDER_LINEAGES` displaced
genomes seeded as spatial clusters, not one genotype plus noise. Without
standing variation there is nothing for selection to sort, and at these
population sizes drift strips variation faster than mutation supplies it.

The subtlety: genes in `PlantGenome.HOMEOSTATIC_GENES` — tolerances,
efficiencies, stress thresholds — are displaced only *weakly*. Their viable
windows are narrow, and spreading them as hard as the morphology genes produces
founders that cannot metabolise at all, which collapses the run before
selection gets a turn.

**2. Pollinator site fidelity.** Pollinators forage within a home range and
their offspring settle near the parent's patch. World-spanning foragers
homogenise pollen faster than the soil gradient can separate anything; adding
home ranges took living species from 1 to 16 under otherwise identical
conditions. It is the single largest effect in the model, and it is the reason
the patches in the image above stay distinct.

**3. A pollinator ceiling matched to the flowers.** `MAX_POLLINATORS = 120`. At
300, foragers strip nectar faster than plants refill it, mass-starve, and take
the plants down with them. That boom-bust crushes effective population size,
and diversity goes with it.

## Mechanics

**Plants.** 94 genes covering roots, stems, leaves, flowers, seeds, tree and
grass architecture, regulation and physiology, each decoded to a trait through a
min/max range. Photosynthesis is gated by light, water, temperature and stomatal
opening; growth is limited by the scarcest resource (Liebig's law of the
minimum); maintenance scales with biomass. Death comes from starvation, shade
stress or age.

**Pollinators.** They forage inside a genetically determined vision cone,
remember per-flower reward quality and prefer honest plants, and can only reach
nectar if their tongue clears the flower's tube depth. They spend energy to
move, reproduce above an energy threshold, and carry both pollen and — via the
`seed_adhesion` gene — seeds.

**Selection pressures.** Pollinator colour preference and tube-depth access gate
who gets pollinated; nectar attracts but costs sugar; taller neighbours shade
seedlings to death; and the soil runs nitrogen-rich on the left,
phosphorus-rich on the right, with a pH gradient across it.

**Seed ownership** is deliberately exclusive: a seed is attached to its parent,
carried by a pollinator, or free in the world — never two at once. Seeds ripen
on the plant for `SEED_ATTACH_TICKS` so foragers have a window to pick them up,
then transfer exactly once. `Seed` is `@dataclass(eq=False)` so membership tests
compare by identity; siblings share a genome and a position and would otherwise
be conflated by `in` and `.remove()`.

## Layout

```
src/genome.py        94 genes -> DecodedTraits
src/plant.py         Plant, Flower, Seed, life stages
src/metabolism.py    photosynthesis, uptake, growth, maintenance
src/reproduction.py  nectar, pollen, pollination, seed set
src/soil.py          soil grid with the N/P/pH spatial gradient
src/weather.py       seasonal climate
src/resources.py     resource budget (Liebig's law of the minimum)
src/simulation.py    World, Pollinator, SpeciesTracker
src/visualizer.py    pygame rendering
src/metrics.py       headless evolution measurement
tools/               interactive gene-slider renderer harnesses
```

## Known gaps

- **Speciation uses a frozen founder genome** as each species' representative,
  so "distance from founder" stands in for cladogenesis. This inflates the
  originated-species count, because a drifting lineage keeps tripping the
  threshold against its own ancestor. A running centroid would be truer.
- **`flower_memories` is positively frequency-dependent** — pollinators boost
  phenotypes they already know, which works against rare morphs. It is the
  remaining lever if diversity needs to go higher.
- **The light calculation is the bottleneck**, about 30 % of runtime and O(n²)
  per tick. See [PERFORMANCE_NOTES.md](PERFORMANCE_NOTES.md).
- **Damping the plant–pollinator boom-bust coupling** would do more for this
  project than any further parameter tuning.
- `legacy/` and `PROJECT_LOG.txt` describe an older architecture (biomes, an
  18-locus genome, Newick export). Reference only; none of it is in `src/`.

## Built with

Python and pygame. Tests with `unittest`.
