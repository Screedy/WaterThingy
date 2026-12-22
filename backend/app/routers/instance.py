from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.version import get_app_version
from app.db.session import get_db
from app.routers.setup import setup_needed
from app.schemas.instance import InstanceInfo, InstanceStats

router = APIRouter(prefix="/instance", tags=["instance"])


@router.get("", response_model=InstanceInfo)
def get_instance(db: Session = Depends(get_db)) -> InstanceInfo:
    """Public, pre-auth banner for the login screen: server identity + live stats.

    NOTE: this is intentionally unauthenticated so the login page can render it.
    Keep it limited to non-sensitive, aggregate data only.
    """
    server_name = db.scalar(text("SELECT server_name FROM instance_setting LIMIT 1"))

    # "Today" is measured in the garden's local timezone.
    tz = db.scalar(text("SELECT timezone FROM garden ORDER BY created_at LIMIT 1")) or "UTC"

    water_today = db.scalar(
        text(
            """
            SELECT COALESCE(SUM(estimated_liters), 0)
            FROM watering_event
            WHERE status = 'completed'
              AND started_at >= date_trunc('day', now() AT TIME ZONE :tz) AT TIME ZONE :tz
            """
        ),
        {"tz": tz},
    )

    active_zones = db.scalar(
        text("SELECT COUNT(*) FROM watering_zone WHERE is_active")
    )

    avg_moisture = db.scalar(
        text(
            """
            SELECT AVG(last_value)
            FROM sensor
            WHERE sensor_type = 'soil_moisture'
              AND is_active
              AND last_value IS NOT NULL
            """
        )
    )

    return InstanceInfo(
        server_name=server_name or "home-server-01",
        version=get_app_version(),
        status="online",
        setup_needed=setup_needed(db),
        stats=InstanceStats(
            water_today_liters=round(float(water_today or 0), 2),
            active_zones=int(active_zones or 0),
            avg_moisture_percent=round(float(avg_moisture), 1) if avg_moisture is not None else None,
        ),
    )
