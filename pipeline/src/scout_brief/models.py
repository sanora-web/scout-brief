"""Normalised records. Everything downstream of the adapter only sees these.

Coordinates are raw game units (1 unit = 1 cm in VALORANT). Normalisation to the
0..1 map square happens in aggregate.py using the per-map bounds.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ATTACK = "attack"
DEFENSE = "defense"


@dataclass(frozen=True)
class Bounds:
    min_x: float
    max_x: float
    min_y: float
    max_y: float

    def normalise(self, x: float, y: float) -> tuple[float, float]:
        nx = (x - self.min_x) / (self.max_x - self.min_x)
        ny = (y - self.min_y) / (self.max_y - self.min_y)
        return min(max(nx, 0.0), 0.999999), min(max(ny, 0.0), 0.999999)


@dataclass(frozen=True)
class RoundKey:
    series_id: str
    game_id: str
    round_no: int


@dataclass
class RoundRecord:
    """One team playing one round. This is the denominator for every rate."""
    key: RoundKey
    map_name: str
    team_id: str
    team_name: str
    side: str  # ATTACK | DEFENSE


@dataclass
class Cast:
    key: RoundKey
    map_name: str
    team_id: str
    side: str
    player_id: str
    player_name: str
    agent: str
    ability: str
    t_s: float | None  # seconds since freeze time ended
    x: float
    y: float
    quality: str = "ok"
    view_x: float | None = None  # unit aim direction (x, y components), same frame as position
    view_y: float | None = None


@dataclass
class OperatorRound:
    """A round in which a player held an Operator (the sniper rifle)."""
    key: RoundKey
    map_name: str
    team_id: str
    side: str
    player_id: str
    player_name: str
    engage_t_s: float | None = None  # time of first Operator engagement, if any
    engage_x: float | None = None
    engage_y: float | None = None


@dataclass
class GameMeta:
    series_id: str
    game_id: str
    map_name: str
    bounds: Bounds | None = None


@dataclass
class SpawnSample:
    """Mean position of one team's players at the end of freeze time, as 0..1 of the map bounds."""
    map_name: str
    side: str
    nx: float
    ny: float


@dataclass
class ParsedData:
    games: list[GameMeta] = field(default_factory=list)
    rounds: list[RoundRecord] = field(default_factory=list)
    casts: list[Cast] = field(default_factory=list)
    operator_rounds: list[OperatorRound] = field(default_factory=list)
    spawns: list[SpawnSample] = field(default_factory=list)
    series_labels: dict[str, str] = field(default_factory=dict)  # series_id -> "Event · A vs B · date"

    def extend(self, other: "ParsedData") -> None:
        self.games += other.games
        self.rounds += other.rounds
        self.casts += other.casts
        self.operator_rounds += other.operator_rounds
        self.spawns += other.spawns
        self.series_labels.update(other.series_labels)
