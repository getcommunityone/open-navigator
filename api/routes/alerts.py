"""``POST /api/alerts/proximity``: a radius alert around an exact map point. Nothing in the site calls it.

Not part of topic alerts (#3578). The design drops radius alerts: an exact point is more personal data than a place
needs, a followed place already covers it, and AGENTS.md "Our users' data" says a looked-up address is used, not
stored. The route and its stored rows are left as they are; retiring them, and deleting the points already stored, is
a separate owner call (web_docs/docs/development/weekly-email-and-alerts-design.md, Decision 7).
"""

from fastapi import APIRouter, Depends
from opentelemetry import trace
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from typing import Dict, Any

from api.database import get_db
from api.home_places import without_area
from api.models import User, ProximityAlert
from api.auth import require_auth
from models.proximity_alert import ProximityAlertCreate

router = APIRouter(prefix="/alerts", tags=["alerts"])
tracer = trace.get_tracer(__name__)


@router.post("/proximity", response_model=Dict[str, Any])
def create_proximity_alert_and_scan(
    alert_in: ProximityAlertCreate,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """Create a proximity alert and scan for nearby municipal meeting places.

    Persists a ProximityAlert row for the authenticated user, then runs a
    Haversine-distance scan against ``event_place_geocoded`` (the public
    serving view of geocoded meeting venues) to return nearby items within
    the requested radius.  The alert and scan results are committed
    atomically — if the scan fails the alert is rolled back.

    The ``acos()`` argument is clamped to [-1, 1] via LEAST/GREATEST to
    guard against floating-point rounding on near-identical points, which
    would otherwise raise ``ERROR: input is out of range`` in Postgres.
    """
    with tracer.start_as_current_span("alerts.create_proximity_alert") as span:
        span.set_attribute("alert.radius_meters", alert_in.target_radius_meters)

        # Stage the alert — do NOT commit yet so a scan failure rolls back
        new_alert = ProximityAlert(
            user_id=current_user.user_id,
            alert_name=alert_in.alert_name,
            target_radius_meters=alert_in.target_radius_meters,
            is_active=alert_in.is_active,
            latitude=alert_in.latitude,
            longitude=alert_in.longitude,
        )
        db.add(new_alert)
        db.flush()  # assigns new_alert.id without committing the transaction

        # Haversine distance scan against the public serving view.
        # Table name is UNQUALIFIED so it resolves via the ORM session's
        # search_path (public-first); never hard-code a schema qualifier.
        # acos() input is clamped to [-1, 1] to prevent domain errors, and
        # distance is computed once in a CTE to avoid duplicate evaluation.
        sql_query = """
            WITH scored_places AS (
                SELECT
                    event_place_id AS id,
                    CASE WHEN g.location_is_approximate THEN concat_ws(' in ', 'A home', g.area_name)
                         ELSE COALESCE(normalized_address, raw_text, place_id) END AS name,
                    g.location_is_approximate AS location_is_approximate,
                    latitude,
                    longitude,
                    jurisdiction_name,
                    city,
                    state_code,
                    (6371000 * acos(
                        LEAST(1.0, GREATEST(-1.0,
                            cos(radians(:lat)) * cos(radians(latitude))
                            * cos(radians(longitude) - radians(:lon))
                            + sin(radians(:lat)) * sin(radians(latitude))
                        ))
                    )) AS distance
                FROM event_place_geocoded g
                WHERE latitude IS NOT NULL
                  AND longitude IS NOT NULL
            )
            SELECT
                id,
                name,
                latitude,
                longitude,
                jurisdiction_name,
                city,
                state_code,
                location_is_approximate,
                -- a private home stands at the middle of its Census block group, so its distance isn't known (#5560)
                CASE WHEN NOT location_is_approximate THEN distance END AS distance
            FROM scored_places
            WHERE distance <= :radius
            ORDER BY scored_places.distance
            LIMIT 100;
        """
        where = {"lat": alert_in.latitude, "lon": alert_in.longitude, "radius": alert_in.target_radius_meters}
        try:
            with db.begin_nested():  # a failed read must not lose the alert staged above
                rows = list(db.execute(text(sql_query), where))
        except ProgrammingError:  # the views were published before the two columns (api/home_places.py)
            rows = list(db.execute(text(without_area(sql_query)), where))

        nearby_items = [dict(row._mapping) for row in rows]
        span.set_attribute("alert.nearby_count", len(nearby_items))

        # Commit atomically after the scan succeeds
        db.commit()
        db.refresh(new_alert)

        return {
            "alert_id": new_alert.id,
            "status": "created",
            "nearby_municipal_items_found": len(nearby_items),
            "items": nearby_items,
        }
