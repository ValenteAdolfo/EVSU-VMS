from dataclasses import dataclass

DISTANCE_KM = 0.6


@dataclass(frozen=True)
class VehicleType:
    id: int
    name: str
    short: str
    icon: str
    color: str
    g_per_km: int

    @property
    def co2(self) -> int:
        """Grams of CO₂ per vehicle over the campus route."""
        return int(round(self.g_per_km * DISTANCE_KM))

    @property
    def field(self) -> str:
        return f"c{self.id}"

    @property
    def agg(self) -> str:
        return f"s{self.id}"


VEHICLE_TYPES = [
    VehicleType(1, "2 Wheeled Non-Motorized", "2W NM", "🚲", "#db2777", 0),
    VehicleType(2, "2 Wheeled Motorized", "2W M", "🛵", "#7c3aed", 83),
    VehicleType(3, "3 Wheel", "3W", "🛺", "#1d4ed8", 100),
    VehicleType(4, "4 Wheel Light", "4W-L", "🚗", "#047857", 120),
    VehicleType(5, "4 Wheel Medium", "4W-M", "🚐", "#b45309", 170),
    VehicleType(6, "4 and Up Wheel Large", "4W+ L", "🚛", "#b91c1c", 240),
]
TYPE_BY_ID = {t.id: t for t in VEHICLE_TYPES}
