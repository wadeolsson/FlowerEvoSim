"""
Weather system for environmental conditions.

Affects photosynthesis, transpiration, and soil dynamics.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import random


@dataclass
class Weather:
    """
    Current weather conditions.
    Updated each tick based on time of day and random events.
    """
    # Current conditions
    temperature: float = 20.0        # Celsius
    rainfall: float = 0.0            # mm per tick
    humidity: float = 0.5            # 0-1 relative humidity
    light_intensity: float = 1.0     # 0-1 (1 = full sun)
    co2_concentration: float = 400.0 # ppm
    wind_speed: float = 2.0          # m/s

    # Derived values
    evaporation_rate: float = 0.0    # Calculated from temp, humidity, wind

    # Time tracking
    hour: int = 12
    day: int = 1
    season: str = "summer"

    # Climate parameters (can vary by biome)
    base_temperature: float = 20.0
    daily_temp_range: float = 10.0
    seasonal_temp_range: float = 15.0
    rain_probability: float = 0.1
    avg_rainfall: float = 5.0

    def update(self, tick: int):
        """Update weather for the current tick."""
        # Time progression
        self.hour = tick % 24
        self.day = (tick // 24) % 365

        # Season (simplified - northern hemisphere)
        day_of_year = self.day
        if day_of_year < 80 or day_of_year >= 355:
            self.season = "winter"
            season_factor = -1.0
        elif day_of_year < 172:
            self.season = "spring"
            season_factor = (day_of_year - 80) / 92 - 0.5
        elif day_of_year < 264:
            self.season = "summer"
            season_factor = 1.0
        else:
            self.season = "fall"
            season_factor = 1.0 - (day_of_year - 264) / 91

        # Light intensity (day/night cycle)
        if 6 <= self.hour <= 18:
            # Daylight hours - sinusoidal curve
            day_progress = (self.hour - 6) / 12.0  # 0 to 1 over daylight
            self.light_intensity = math.sin(day_progress * math.pi)
        else:
            # Minimal night light (moonlight, prevents total darkness)
            self.light_intensity = 0.05

        # Temperature follows light with a lag
        hour_adjusted = (self.hour - 3) % 24  # Peak at ~3pm
        if 6 <= hour_adjusted <= 18:
            day_progress = (hour_adjusted - 6) / 12.0
            daily_factor = math.sin(day_progress * math.pi)
        else:
            # Night cooling
            if hour_adjusted > 18:
                night_progress = (hour_adjusted - 18) / 12.0
            else:
                night_progress = (hour_adjusted + 6) / 12.0
            daily_factor = -0.5 * (1 + math.cos(night_progress * math.pi))

        self.temperature = (
            self.base_temperature +
            self.seasonal_temp_range * season_factor * 0.5 +
            self.daily_temp_range * daily_factor * 0.5
        )

        # Rainfall (random events)
        if random.random() < self.rain_probability:
            # It's raining
            self.rainfall = random.uniform(1.0, self.avg_rainfall * 3)
            self.light_intensity *= 0.3  # Clouds reduce light
            self.humidity = min(1.0, self.humidity + 0.3)
        else:
            self.rainfall = 0.0

        # Humidity varies with temperature and recent rain
        base_humidity = 0.5 - 0.01 * (self.temperature - 20)
        self.humidity = max(0.2, min(0.95, base_humidity + random.gauss(0, 0.1)))

        # Wind (random with daily pattern)
        base_wind = 2.0 + 2.0 * abs(math.sin(self.hour * math.pi / 12))
        self.wind_speed = max(0.5, base_wind + random.gauss(0, 1.0))

        # Calculate evaporation rate (Penman-Monteith simplified)
        # Higher temp, lower humidity, more wind = more evaporation
        temp_factor = 1.0 + 0.05 * (self.temperature - 20)
        humidity_factor = 1.0 - self.humidity
        wind_factor = 0.5 + 0.1 * self.wind_speed

        self.evaporation_rate = temp_factor * humidity_factor * wind_factor

    def get_vapor_pressure_deficit(self) -> float:
        """
        VPD affects transpiration rate.
        Higher VPD = more water loss through stomata.
        """
        # Saturation vapor pressure (simplified)
        svp = 0.611 * math.exp(17.27 * self.temperature / (self.temperature + 237.3))
        # Actual vapor pressure
        avp = svp * self.humidity
        # Deficit
        return max(0, svp - avp)

    def get_photosynthesis_conditions(self) -> dict:
        """Get all conditions relevant to photosynthesis."""
        return {
            'light': self.light_intensity,
            'temperature': self.temperature,
            'co2': self.co2_concentration,
            'vpd': self.get_vapor_pressure_deficit(),
        }


@dataclass
class Climate:
    """
    Long-term climate parameters for a biome.
    Used to initialize Weather with appropriate settings.
    """
    name: str
    base_temperature: float
    daily_temp_range: float
    seasonal_temp_range: float
    rain_probability: float
    avg_rainfall: float
    base_humidity: float

    def create_weather(self) -> Weather:
        """Create a Weather instance with this climate's parameters."""
        return Weather(
            base_temperature=self.base_temperature,
            daily_temp_range=self.daily_temp_range,
            seasonal_temp_range=self.seasonal_temp_range,
            rain_probability=self.rain_probability,
            avg_rainfall=self.avg_rainfall,
            humidity=self.base_humidity,
        )


# Preset climates
CLIMATES = {
    'temperate': Climate(
        name='temperate',
        base_temperature=15.0,
        daily_temp_range=10.0,
        seasonal_temp_range=20.0,
        rain_probability=0.15,
        avg_rainfall=5.0,
        base_humidity=0.6,
    ),
    'tropical': Climate(
        name='tropical',
        base_temperature=28.0,
        daily_temp_range=8.0,
        seasonal_temp_range=5.0,
        rain_probability=0.25,
        avg_rainfall=10.0,
        base_humidity=0.8,
    ),
    'arid': Climate(
        name='arid',
        base_temperature=25.0,
        daily_temp_range=15.0,
        seasonal_temp_range=15.0,
        rain_probability=0.03,
        avg_rainfall=2.0,
        base_humidity=0.2,
    ),
    'mediterranean': Climate(
        name='mediterranean',
        base_temperature=18.0,
        daily_temp_range=12.0,
        seasonal_temp_range=15.0,
        rain_probability=0.1,
        avg_rainfall=4.0,
        base_humidity=0.5,
    ),
    'alpine': Climate(
        name='alpine',
        base_temperature=8.0,
        daily_temp_range=12.0,
        seasonal_temp_range=25.0,
        rain_probability=0.2,
        avg_rainfall=6.0,
        base_humidity=0.5,
    ),
}
