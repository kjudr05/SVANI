"""
SVANI Stream 3: Digital Twin Overlay
=====================================
Provides real-time ground truth by cross-referencing:
  - Caller GPS coordinates
  - Karnataka GIS incident database
  - Smart City IoT sensor feeds (water level, power, traffic)
  - Active disaster alerts

Falls back to mock data when IoT APIs are unavailable.
"""
from __future__ import annotations
import asyncio
import random
from datetime import datetime, timedelta
from typing import List, Optional
import structlog
import httpx

from app.core.config import settings
from app.models.schemas import GisContext, IoTSensorReading

logger = structlog.get_logger()

# Karnataka districts with lat/lon centers
KARNATAKA_DISTRICTS = {
    "Bengaluru Urban": (12.9716, 77.5946),
    "Mysuru": (12.2958, 76.6394),
    "Dharwad": (15.4589, 75.0078),
    "Mangaluru": (12.9141, 74.8560),
    "Belagavi": (15.8497, 74.4977),
    "Kalaburagi": (17.3297, 76.8343),
    "Shivamogga": (13.9299, 75.5681),
    "Tumakuru": (13.3409, 77.1010),
    "Hassan": (13.0033, 76.1004),
    "Ballari": (15.1394, 76.9214),
}

# Mock active incidents for demo
MOCK_INCIDENTS = [
    {
        "id": "INC-2026-001",
        "type": "flood",
        "description": "Heavy flooding reported in low-lying areas",
        "severity": "high",
        "lat": 12.9716,
        "lon": 77.5946,
        "district": "Bengaluru Urban",
        "reported_at": "2026-05-02T06:30:00Z",
        "status": "active",
    },
    {
        "id": "INC-2026-002",
        "type": "power_outage",
        "description": "Grid failure affecting 3 wards",
        "severity": "medium",
        "lat": 15.4589,
        "lon": 75.0078,
        "district": "Dharwad",
        "reported_at": "2026-05-02T04:15:00Z",
        "status": "active",
    },
    {
        "id": "INC-2026-003",
        "type": "road_damage",
        "description": "Major road collapse on NH-48",
        "severity": "high",
        "lat": 12.9141,
        "lon": 74.8560,
        "district": "Mangaluru",
        "reported_at": "2026-05-02T05:00:00Z",
        "status": "active",
    },
]

# Mock IoT sensor data
MOCK_SENSORS = [
    {
        "sensor_id": "WL-BLR-001",
        "sensor_type": "water_level",
        "location_lat": 12.9716,
        "location_lon": 77.5946,
        "value": 4.2,
        "unit": "meters",
        "status": "warning",
    },
    {
        "sensor_id": "PG-DWD-003",
        "sensor_type": "power_grid",
        "location_lat": 15.4589,
        "location_lon": 75.0078,
        "value": 0.0,
        "unit": "kV",
        "status": "critical",
    },
    {
        "sensor_id": "WL-MNG-002",
        "sensor_type": "water_level",
        "location_lat": 12.9141,
        "location_lon": 74.8560,
        "value": 2.1,
        "unit": "meters",
        "status": "normal",
    },
    {
        "sensor_id": "AQ-BLR-010",
        "sensor_type": "air_quality",
        "location_lat": 12.9350,
        "location_lon": 77.6244,
        "value": 145.0,
        "unit": "AQI",
        "status": "warning",
    },
]


class DigitalTwinOverlay:
    """
    Real-time ground truth provider using GIS and IoT data.
    Automatically cross-references caller location with live incident data.
    """

    def __init__(self):
        self._gis_client: Optional[httpx.AsyncClient] = None
        self._iot_client: Optional[httpx.AsyncClient] = None
        logger.info("DigitalTwinOverlay initialized", mock_mode=settings.USE_MOCK_IOT)

    async def get_ground_truth(
        self,
        lat: Optional[float],
        lon: Optional[float],
        radius_km: float = 5.0,
    ) -> GisContext:
        """
        Fetch complete ground truth for a caller's location.
        Returns GisContext with all nearby incidents, sensors, and alerts.
        """
        if settings.USE_MOCK_IOT or not settings.KARNATAKA_GIS_API_KEY:
            return await self._mock_ground_truth(lat, lon, radius_km)

        # Parallel fetch: incidents, sensors, alerts
        incidents_task = self._fetch_incidents(lat, lon, radius_km)
        sensors_task = self._fetch_iot_sensors(lat, lon, radius_km)
        alerts_task = self._fetch_active_alerts(lat, lon)

        incidents, sensors, alerts = await asyncio.gather(
            incidents_task, sensors_task, alerts_task,
            return_exceptions=True,
        )

        return self._build_context(lat, lon, incidents, sensors, alerts)

    async def _fetch_incidents(
        self,
        lat: Optional[float],
        lon: Optional[float],
        radius_km: float,
    ) -> list:
        """Fetch active incidents from Karnataka GIS."""
        if not self._gis_client:
            self._gis_client = httpx.AsyncClient(
                base_url=settings.KARNATAKA_GIS_BASE_URL,
                headers={"X-API-Key": settings.KARNATAKA_GIS_API_KEY},
                timeout=5.0,
            )
        try:
            params = {"lat": lat, "lon": lon, "radius": radius_km, "status": "active"}
            resp = await self._gis_client.get("/incidents", params=params)
            resp.raise_for_status()
            return resp.json().get("incidents", [])
        except Exception as e:
            logger.warning("GIS incident fetch failed", error=str(e))
            return []

    async def _fetch_iot_sensors(
        self,
        lat: Optional[float],
        lon: Optional[float],
        radius_km: float,
    ) -> List[IoTSensorReading]:
        """Fetch IoT sensor readings near caller location."""
        if not self._iot_client:
            self._iot_client = httpx.AsyncClient(
                base_url=settings.SMART_CITY_IOT_URL,
                headers={"Authorization": f"Bearer {settings.SMART_CITY_IOT_KEY}"},
                timeout=5.0,
            )
        try:
            params = {"lat": lat, "lon": lon, "radius": radius_km}
            resp = await self._iot_client.get("/sensors/nearby", params=params)
            resp.raise_for_status()
            return [IoTSensorReading(**s) for s in resp.json().get("sensors", [])]
        except Exception as e:
            logger.warning("IoT sensor fetch failed", error=str(e))
            return []

    async def _fetch_active_alerts(
        self,
        lat: Optional[float],
        lon: Optional[float],
    ) -> dict:
        """Fetch state-level disaster alerts."""
        return {"flood_zones": [], "cyclone_alerts": [], "fire_alerts": []}

    async def _mock_ground_truth(
        self,
        lat: Optional[float],
        lon: Optional[float],
        radius_km: float,
    ) -> GisContext:
        """Generate realistic mock ground truth for demo."""
        await asyncio.sleep(0.2)  # Simulate API latency

        # Filter incidents within rough radius
        nearby_incidents = []
        nearby_sensors = []
        flood_zones = []
        power_outage_zones = []
        road_closures = []

        if lat and lon:
            for incident in MOCK_INCIDENTS:
                dist = self._haversine_km(lat, lon, incident["lat"], incident["lon"])
                if dist <= radius_km:
                    nearby_incidents.append(incident)
                    if incident["type"] == "flood":
                        flood_zones.append(incident["district"])
                    elif incident["type"] == "power_outage":
                        power_outage_zones.append(incident["district"])
                    elif incident["type"] == "road_damage":
                        road_closures.append(f"NH-48 near {incident['district']}")

            for sensor_data in MOCK_SENSORS:
                dist = self._haversine_km(
                    lat, lon, sensor_data["location_lat"], sensor_data["location_lon"]
                )
                if dist <= radius_km * 2:
                    nearby_sensors.append(
                        IoTSensorReading(
                            **sensor_data,
                            timestamp=datetime.utcnow(),
                        )
                    )

        # Build human-readable summary
        summary_parts = []
        if nearby_incidents:
            summary_parts.append(
                f"⚠️ {len(nearby_incidents)} active incident(s) within {radius_km}km of caller."
            )
            for inc in nearby_incidents:
                summary_parts.append(f"  → {inc['type'].upper()}: {inc['description']}")

        for sensor in nearby_sensors:
            if sensor.status in ("warning", "critical"):
                icon = "🔴" if sensor.status == "critical" else "🟡"
                summary_parts.append(
                    f"{icon} Sensor {sensor.sensor_id}: {sensor.sensor_type} = {sensor.value} {sensor.unit} [{sensor.status.upper()}]"
                )

        if flood_zones:
            summary_parts.append(f"🌊 FLOOD ALERT active in: {', '.join(flood_zones)}")
        if power_outage_zones:
            summary_parts.append(f"⚡ POWER OUTAGE in: {', '.join(power_outage_zones)}")

        ground_truth = "\n".join(summary_parts) if summary_parts else "No active incidents near caller location."

        return GisContext(
            caller_location={"lat": lat, "lon": lon} if lat and lon else None,
            active_incidents=nearby_incidents,
            nearby_sensors=nearby_sensors,
            flood_alert_zones=flood_zones,
            power_outage_zones=power_outage_zones,
            road_closures=road_closures,
            ground_truth_summary=ground_truth,
        )

    def _build_context(self, lat, lon, incidents, sensors, alerts) -> GisContext:
        """Build GisContext from real API responses."""
        if isinstance(incidents, Exception):
            incidents = []
        if isinstance(sensors, Exception):
            sensors = []
        if isinstance(alerts, Exception):
            alerts = {}

        flood_zones = [i["district"] for i in incidents if i.get("type") == "flood"]
        power_zones = [i["district"] for i in incidents if i.get("type") == "power_outage"]
        road_closures = [i["description"] for i in incidents if i.get("type") == "road_damage"]

        summary = f"{len(incidents)} active incidents. "
        if flood_zones:
            summary += f"Flood alerts: {', '.join(flood_zones)}. "
        if power_zones:
            summary += f"Power outages: {', '.join(power_zones)}. "

        return GisContext(
            caller_location={"lat": lat, "lon": lon} if lat and lon else None,
            active_incidents=incidents,
            nearby_sensors=sensors,
            flood_alert_zones=flood_zones,
            power_outage_zones=power_zones,
            road_closures=road_closures,
            ground_truth_summary=summary.strip(),
        )

    @staticmethod
    def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance in km between two lat/lon points."""
        import math
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlon / 2) ** 2
        )
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# Singleton
digital_twin = DigitalTwinOverlay()
