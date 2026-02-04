"""
Flower Evolution Simulator - Physics-based plant-pollinator coevolution.
"""

from .resources import Resources, PlantReserves
from .soil import SoilCell, SoilGrid
from .weather import Weather, Climate, CLIMATES
from .genome import PlantGenome, DecodedTraits, GENE_DEFINITIONS
from .plant import Plant, Flower, Seed, LifeStage
from .metabolism import run_metabolism_tick
from .reproduction import run_reproduction_tick
from .simulation import World, Pollinator, PollinatorGenome

__all__ = [
    'Resources', 'PlantReserves',
    'SoilCell', 'SoilGrid',
    'Weather', 'Climate', 'CLIMATES',
    'PlantGenome', 'DecodedTraits', 'GENE_DEFINITIONS',
    'Plant', 'Flower', 'Seed', 'LifeStage',
    'run_metabolism_tick', 'run_reproduction_tick',
    'World', 'Pollinator', 'PollinatorGenome',
]
