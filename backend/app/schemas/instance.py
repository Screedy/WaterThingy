from pydantic import BaseModel


class InstanceStats(BaseModel):
    water_today_liters: float
    active_zones: int
    avg_moisture_percent: float | None = None


class InstanceInfo(BaseModel):
    """Public, pre-auth instance banner shown on the login screen."""

    server_name: str
    version: str
    status: str  # "online" — if this response is served, the server is up
    stats: InstanceStats
