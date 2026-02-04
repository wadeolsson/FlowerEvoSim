"""
Soil system for plant resource competition.

Soil is divided into cells. Plants' root systems overlap cells.
Dense planting = resource competition.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import math
import random


@dataclass
class SoilCell:
    """
    A patch of soil with resources.
    Resources deplete as plants draw from them and slowly regenerate.
    """
    # Current resource levels
    water: float = 50.0
    nitrogen: float = 10.0
    phosphorus: float = 5.0
    potassium: float = 8.0

    # Soil properties (fixed per cell, vary across world)
    water_capacity: float = 100.0
    field_capacity: float = 70.0  # Water level after drainage
    drainage_rate: float = 0.1   # How fast excess water drains
    infiltration_rate: float = 0.8  # How much rain soaks in vs runs off

    organic_matter: float = 0.5  # Affects nutrient retention and regeneration
    pH: float = 6.5              # Affects nutrient availability
    soil_type: str = "loam"      # sand, loam, clay - affects water dynamics

    # Nutrient regeneration rates (per tick)
    nitrogen_regen: float = 0.02
    phosphorus_regen: float = 0.005
    potassium_regen: float = 0.01

    # Maximum nutrient levels
    nitrogen_max: float = 20.0
    phosphorus_max: float = 10.0
    potassium_max: float = 15.0

    def get_water_potential(self) -> float:
        """
        Water potential determines flow direction.
        Higher potential = water flows away from here.
        Depends on water content relative to capacity.
        """
        saturation = self.water / self.water_capacity
        # Simplified water potential (more negative when dry)
        return -1.5 * (1.0 - saturation) ** 2

    def get_nutrient_availability(self, nutrient: str) -> float:
        """
        pH affects nutrient availability.
        Most nutrients available at pH 6-7.
        """
        base_amount = getattr(self, nutrient)

        # pH availability curve (simplified)
        optimal_ph = 6.5
        ph_effect = 1.0 - 0.1 * abs(self.pH - optimal_ph)
        ph_effect = max(0.3, min(1.0, ph_effect))

        return base_amount * ph_effect

    def update(self, rainfall: float, evaporation: float, temperature: float):
        """
        Update soil state for one tick.
        """
        # Rain adds water
        water_in = rainfall * self.infiltration_rate
        self.water = min(self.water + water_in, self.water_capacity)

        # Evaporation removes water from surface
        evap_loss = evaporation * 0.3  # Only surface evaporates
        self.water = max(0, self.water - evap_loss)

        # Drainage of excess water
        if self.water > self.field_capacity:
            excess = self.water - self.field_capacity
            drain = excess * self.drainage_rate
            self.water -= drain

        # Nutrient regeneration (decomposition, weathering, fixation)
        regen_factor = self.organic_matter * (0.5 + 0.5 * (temperature / 25.0))
        regen_factor = max(0.1, min(2.0, regen_factor))

        self.nitrogen = min(
            self.nitrogen + self.nitrogen_regen * regen_factor,
            self.nitrogen_max
        )
        self.phosphorus = min(
            self.phosphorus + self.phosphorus_regen * regen_factor,
            self.phosphorus_max
        )
        self.potassium = min(
            self.potassium + self.potassium_regen * regen_factor,
            self.potassium_max
        )

    def extract_water(self, amount: float, max_fraction: float = 0.3) -> float:
        """
        Extract water from soil. Returns actual amount extracted.
        Can't extract below wilting point.
        """
        wilting_point = self.water_capacity * 0.1
        available = max(0, self.water - wilting_point)
        max_extract = available * max_fraction
        extracted = min(amount, max_extract)
        self.water -= extracted
        return extracted

    def extract_nutrient(self, nutrient: str, amount: float, max_fraction: float = 0.2) -> float:
        """
        Extract a nutrient from soil. Returns actual amount extracted.
        """
        current = getattr(self, nutrient)
        available = self.get_nutrient_availability(nutrient)
        max_extract = available * max_fraction
        extracted = min(amount, max_extract, current)
        setattr(self, nutrient, current - extracted)
        return extracted

    def add_dead_matter(self, resources: 'Resources'):
        """
        Dead plant matter returns nutrients to soil.
        """
        # Decomposition adds nutrients (not instant - simplified here)
        decomp_rate = self.organic_matter * 0.5

        self.nitrogen = min(
            self.nitrogen + resources.nitrogen * decomp_rate,
            self.nitrogen_max
        )
        self.phosphorus = min(
            self.phosphorus + resources.phosphorus * decomp_rate,
            self.phosphorus_max
        )
        self.potassium = min(
            self.potassium + resources.potassium * decomp_rate,
            self.potassium_max
        )


@dataclass
class SoilGrid:
    """
    2D grid of soil cells covering the world.
    """
    width: int
    height: int
    cell_size: float  # meters per cell

    cells: List[List[SoilCell]] = field(default_factory=list)

    def __post_init__(self):
        if not self.cells:
            self.cells = [
                [self._create_cell(x, y) for x in range(self.width)]
                for y in range(self.height)
            ]

    def _create_cell(self, x: int, y: int) -> SoilCell:
        """
        Create a soil cell with spatial gradients to promote speciation.
        Left-right nutrient gradient creates different niches.
        """
        # Spatial gradient: left side is nitrogen-rich, right side is phosphorus-rich
        # This creates disruptive selection for nutrient uptake strategies
        x_fraction = x / max(1, self.width - 1)  # 0.0 at left, 1.0 at right

        # Nitrogen: high on left, low on right
        nitrogen_gradient = 15.0 * (1.0 - x_fraction) + 5.0 * x_fraction
        nitrogen_base = nitrogen_gradient + random.gauss(0, 1.5)

        # Phosphorus: low on left, high on right
        phosphorus_gradient = 2.0 * (1.0 - x_fraction) + 8.0 * x_fraction
        phosphorus_base = phosphorus_gradient + random.gauss(0, 0.8)

        # Potassium: moderate everywhere
        potassium_base = 7.0 + random.gauss(0, 1.0)

        # pH gradient: slightly acidic on left (favors nitrogen), neutral/basic on right
        ph_gradient = 5.8 * (1.0 - x_fraction) + 7.2 * x_fraction
        base_ph = ph_gradient + random.gauss(0, 0.3)
        base_ph = max(4.5, min(8.5, base_ph))

        # Organic matter: higher on left (nitrogen-rich area)
        organic_gradient = 0.7 * (1.0 - x_fraction) + 0.3 * x_fraction
        base_organic = organic_gradient + random.gauss(0, 0.1)
        base_organic = max(0.1, min(1.0, base_organic))

        # Soil type: create patches
        if x < self.width // 3:
            soil_type = "loam"  # Good water + nitrogen
            drainage = 0.1
            water_cap = 100.0
            infiltration = 0.8
        elif x > 2 * self.width // 3:
            soil_type = "sand"  # Better drainage + phosphorus
            drainage = 0.3
            water_cap = 70.0
            infiltration = 0.95
        else:
            soil_type = "clay" if random.random() < 0.5 else "loam"
            if soil_type == "clay":
                drainage = 0.05
                water_cap = 120.0
                infiltration = 0.5
            else:
                drainage = 0.1
                water_cap = 100.0
                infiltration = 0.8

        return SoilCell(
            water=water_cap * 0.5,
            nitrogen=max(2.0, nitrogen_base),
            phosphorus=max(1.0, phosphorus_base),
            potassium=max(3.0, potassium_base),
            water_capacity=water_cap,
            field_capacity=water_cap * 0.7,
            drainage_rate=drainage,
            infiltration_rate=infiltration,
            organic_matter=base_organic,
            pH=base_ph,
            soil_type=soil_type,
            # Adjust max levels based on gradient
            nitrogen_max=nitrogen_gradient * 1.5,
            phosphorus_max=phosphorus_gradient * 1.5,
            potassium_max=15.0,
        )

    def get_cell_at(self, x: float, y: float) -> Optional[SoilCell]:
        """Get the soil cell at world coordinates."""
        cell_x = int(x / self.cell_size)
        cell_y = int(y / self.cell_size)

        if 0 <= cell_x < self.width and 0 <= cell_y < self.height:
            return self.cells[cell_y][cell_x]
        return None

    def get_cells_in_radius(self, x: float, y: float, radius: float) -> List[Tuple[SoilCell, float]]:
        """
        Get all soil cells within radius of a point.
        Returns list of (cell, overlap_fraction) tuples.
        """
        cells = []

        # Calculate cell range to check
        min_cx = max(0, int((x - radius) / self.cell_size))
        max_cx = min(self.width - 1, int((x + radius) / self.cell_size))
        min_cy = max(0, int((y - radius) / self.cell_size))
        max_cy = min(self.height - 1, int((y + radius) / self.cell_size))

        for cy in range(min_cy, max_cy + 1):
            for cx in range(min_cx, max_cx + 1):
                # Calculate overlap between circle and cell
                cell_center_x = (cx + 0.5) * self.cell_size
                cell_center_y = (cy + 0.5) * self.cell_size

                dist = math.sqrt((x - cell_center_x)**2 + (y - cell_center_y)**2)

                if dist < radius + self.cell_size * 0.7:  # Approximate overlap
                    # Simplified overlap calculation
                    if dist < radius - self.cell_size * 0.5:
                        overlap = 1.0
                    else:
                        overlap = max(0, 1.0 - (dist - radius + self.cell_size * 0.5) / self.cell_size)

                    cells.append((self.cells[cy][cx], overlap))

        return cells

    def update(self, weather: 'Weather'):
        """Update all soil cells based on weather."""
        for row in self.cells:
            for cell in row:
                cell.update(
                    rainfall=weather.rainfall,
                    evaporation=weather.evaporation_rate,
                    temperature=weather.temperature
                )

    def get_average_resources(self) -> dict:
        """Get average resource levels across all cells."""
        total_water = 0
        total_n = 0
        total_p = 0
        total_k = 0
        count = 0

        for row in self.cells:
            for cell in row:
                total_water += cell.water
                total_n += cell.nitrogen
                total_p += cell.phosphorus
                total_k += cell.potassium
                count += 1

        return {
            'water': total_water / count,
            'nitrogen': total_n / count,
            'phosphorus': total_p / count,
            'potassium': total_k / count,
        }

    def world_width(self) -> float:
        """Get world width in meters."""
        return self.width * self.cell_size

    def world_height(self) -> float:
        """Get world height in meters."""
        return self.height * self.cell_size
