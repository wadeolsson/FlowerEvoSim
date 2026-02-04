"""
Resource system for plant metabolism.

All resources flow through reserves - no teleporting!
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class Resources:
    """
    A bundle of resources that can be transferred, stored, or consumed.
    Used for costs, production, and transfers.
    """
    water: float = 0.0
    sugars: float = 0.0
    nitrogen: float = 0.0
    phosphorus: float = 0.0
    potassium: float = 0.0

    def __add__(self, other: Resources) -> Resources:
        return Resources(
            water=self.water + other.water,
            sugars=self.sugars + other.sugars,
            nitrogen=self.nitrogen + other.nitrogen,
            phosphorus=self.phosphorus + other.phosphorus,
            potassium=self.potassium + other.potassium,
        )

    def __sub__(self, other: Resources) -> Resources:
        return Resources(
            water=self.water - other.water,
            sugars=self.sugars - other.sugars,
            nitrogen=self.nitrogen - other.nitrogen,
            phosphorus=self.phosphorus - other.phosphorus,
            potassium=self.potassium - other.potassium,
        )

    def __mul__(self, scalar: float) -> Resources:
        return Resources(
            water=self.water * scalar,
            sugars=self.sugars * scalar,
            nitrogen=self.nitrogen * scalar,
            phosphorus=self.phosphorus * scalar,
            potassium=self.potassium * scalar,
        )

    def __rmul__(self, scalar: float) -> Resources:
        return self.__mul__(scalar)

    def min_ratio(self, cost: Resources) -> float:
        """
        Calculate how many 'units' of cost we can afford.
        Returns the limiting factor.
        """
        ratios = []
        if cost.water > 0:
            ratios.append(self.water / cost.water)
        if cost.sugars > 0:
            ratios.append(self.sugars / cost.sugars)
        if cost.nitrogen > 0:
            ratios.append(self.nitrogen / cost.nitrogen)
        if cost.phosphorus > 0:
            ratios.append(self.phosphorus / cost.phosphorus)
        if cost.potassium > 0:
            ratios.append(self.potassium / cost.potassium)
        return min(ratios) if ratios else float('inf')

    def clamp_non_negative(self) -> Resources:
        """Return a copy with all values clamped to >= 0."""
        return Resources(
            water=max(0.0, self.water),
            sugars=max(0.0, self.sugars),
            nitrogen=max(0.0, self.nitrogen),
            phosphorus=max(0.0, self.phosphorus),
            potassium=max(0.0, self.potassium),
        )

    def total(self) -> float:
        """Sum of all resources."""
        return self.water + self.sugars + self.nitrogen + self.phosphorus + self.potassium

    def is_empty(self) -> bool:
        """Check if all resources are zero or negative."""
        return (self.water <= 0 and self.sugars <= 0 and
                self.nitrogen <= 0 and self.phosphorus <= 0 and
                self.potassium <= 0)

    def has_any_negative(self) -> bool:
        """Check if any resource is negative."""
        return (self.water < 0 or self.sugars < 0 or
                self.nitrogen < 0 or self.phosphorus < 0 or
                self.potassium < 0)


@dataclass
class PlantReserves:
    """
    Multi-pool reserve system for a plant.

    Resources flow: Environment -> Uptake -> Reserves -> Spending
    """
    # Current amounts
    water: float = 0.0
    sugars: float = 0.0
    nitrogen: float = 0.0
    phosphorus: float = 0.0
    potassium: float = 0.0

    # Special pool for reproduction
    reproductive_reserve: float = 0.0

    # Capacities (set based on genes + biomass)
    water_capacity: float = 100.0
    sugar_capacity: float = 50.0
    mineral_capacity: float = 30.0  # Shared N/P/K capacity
    reproductive_capacity: float = 20.0

    # Deficit tracking (for death conditions)
    sugar_debt: float = 0.0
    wilting_ticks: int = 0
    nitrogen_deficiency_ticks: int = 0

    def add_water(self, amount: float) -> float:
        """Add water, return overflow."""
        space = self.water_capacity - self.water
        added = min(amount, space)
        self.water += added
        return amount - added

    def add_sugars(self, amount: float) -> float:
        """Add sugars, return overflow."""
        space = self.sugar_capacity - self.sugars
        added = min(amount, space)
        self.sugars += added
        return amount - added

    def add_mineral(self, mineral: str, amount: float) -> float:
        """Add a mineral (N/P/K), return overflow."""
        current = getattr(self, mineral)
        space = self.mineral_capacity - current
        added = min(amount, space)
        setattr(self, mineral, current + added)
        return amount - added

    def add_to_reproductive(self, amount: float) -> float:
        """Add sugars to reproductive reserve, return overflow."""
        space = self.reproductive_capacity - self.reproductive_reserve
        added = min(amount, space)
        self.reproductive_reserve += added
        return amount - added

    def draw_water(self, amount: float) -> float:
        """Draw water, return actual amount drawn."""
        drawn = min(amount, self.water)
        self.water -= drawn
        return drawn

    def draw_sugars(self, amount: float) -> float:
        """Draw sugars, return actual amount drawn."""
        drawn = min(amount, self.sugars)
        self.sugars -= drawn
        return drawn

    def draw_mineral(self, mineral: str, amount: float) -> float:
        """Draw a mineral, return actual amount drawn."""
        current = getattr(self, mineral)
        drawn = min(amount, current)
        setattr(self, mineral, current - drawn)
        return drawn

    def draw_resources(self, cost: Resources) -> Resources:
        """
        Attempt to draw a bundle of resources.
        Returns what was actually drawn.
        """
        return Resources(
            water=self.draw_water(cost.water),
            sugars=self.draw_sugars(cost.sugars),
            nitrogen=self.draw_mineral('nitrogen', cost.nitrogen),
            phosphorus=self.draw_mineral('phosphorus', cost.phosphorus),
            potassium=self.draw_mineral('potassium', cost.potassium),
        )

    def can_afford(self, cost: Resources) -> bool:
        """Check if we have enough resources for a cost."""
        return (self.water >= cost.water and
                self.sugars >= cost.sugars and
                self.nitrogen >= cost.nitrogen and
                self.phosphorus >= cost.phosphorus and
                self.potassium >= cost.potassium)

    def get_fill_levels(self) -> Dict[str, float]:
        """Get fill level (0-1) for each reserve type."""
        return {
            'water': self.water / self.water_capacity if self.water_capacity > 0 else 0,
            'sugars': self.sugars / self.sugar_capacity if self.sugar_capacity > 0 else 0,
            'nitrogen': self.nitrogen / self.mineral_capacity if self.mineral_capacity > 0 else 0,
            'phosphorus': self.phosphorus / self.mineral_capacity if self.mineral_capacity > 0 else 0,
            'potassium': self.potassium / self.mineral_capacity if self.mineral_capacity > 0 else 0,
            'reproductive': self.reproductive_reserve / self.reproductive_capacity if self.reproductive_capacity > 0 else 0,
        }

    def as_resources(self) -> Resources:
        """Get current reserves as a Resources bundle."""
        return Resources(
            water=self.water,
            sugars=self.sugars,
            nitrogen=self.nitrogen,
            phosphorus=self.phosphorus,
            potassium=self.potassium,
        )

    def update_capacities(self, biomass: float, genes: dict):
        """
        Update capacities based on plant size and genes.
        Larger plants can store more.
        """
        base_water = 50.0
        base_sugar = 25.0
        base_mineral = 15.0
        base_repro = 10.0

        # Scale with biomass
        biomass_factor = 1.0 + biomass * 0.1

        # Gene modifiers (if provided)
        storage_efficiency = genes.get('energy_storage_capacity', 1.0)

        self.water_capacity = base_water * biomass_factor * storage_efficiency
        self.sugar_capacity = base_sugar * biomass_factor * storage_efficiency
        self.mineral_capacity = base_mineral * biomass_factor * storage_efficiency
        self.reproductive_capacity = base_repro * biomass_factor
