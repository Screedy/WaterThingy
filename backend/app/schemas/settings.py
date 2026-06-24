from pydantic import BaseModel


class GeneralSettings(BaseModel):
    """General instance settings shown in the Settings → General pane."""

    server_name: str
    garden_name: str | None = None
    timezone: str | None = None
    weather_location: str | None = None


class GeneralSettingsUpdate(BaseModel):
    server_name: str | None = None
    garden_name: str | None = None
    timezone: str | None = None
    weather_location: str | None = None
