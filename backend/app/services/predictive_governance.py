"""
SVANI — Predictive Governance Engine
======================================
The "God-View" feature from the Phase 1 submission.

Aggregates real-time call data to identify "Grievance Clusters" —
sudden spikes in similar complaints from the same geographic area.

This moves Karnataka governance from:
  REACTIVE:   Citizens call → log-book entry → eventual response
  PROACTIVE:  AI detects cluster → auto-alert department → pre-emptive action

Example: 15 power-cut complaints from Ward 42, Dharwad in 20 minutes
  → SVANI raises proactive alert to BESCOM
  → District officer dashboard shows cluster heatmap
  → Response dispatched BEFORE helpline is overwhelmed

Directly addresses Phase 1 claim:
  "God-View Heatmap: Aggregates real-time call data to identify
   Grievance Clusters, alerting departments proactively"
"""
from __future__ import annotations
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import structlog

logger = structlog.get_logger()

# Thresholds for spike detection
SPIKE_THRESHOLDS = {
    "power_outage":       {"count": 5,  "window_minutes": 15, "severity": "high"},
    "flood":              {"count": 3,  "window_minutes": 10, "severity": "critical"},
    "fire":               {"count": 2,  "window_minutes": 5,  "severity": "critical"},
    "road_damage":        {"count": 8,  "window_minutes": 30, "severity": "medium"},
    "water_supply":       {"count": 6,  "window_minutes": 20, "severity": "medium"},
    "medical_emergency":  {"count": 3,  "window_minutes": 10, "severity": "critical"},
    "building_collapse":  {"count": 2,  "window_minutes": 5,  "severity": "critical"},
    "other":              {"count": 15, "window_minutes": 60, "severity": "low"},
}

DEPARTMENT_MAP = {
    "power_outage":       "BESCOM / Karnataka Power Transmission",
    "flood":              "SDRF / Karnataka State Disaster Response Force",
    "fire":               "Karnataka Fire & Emergency Services",
    "road_damage":        "BBMP / PWD / NHAI",
    "water_supply":       "BWSSB / Gram Panchayat Water Dept",
    "medical_emergency":  "Karnataka Health Department / 108 Ambulance",
    "building_collapse":  "SDRF + Municipal Corporation",
    "missing_person":     "Karnataka Police",
    "law_order":          "Karnataka Police",
    "other":              "District Collector's Office",
}


class GrievanceCluster:
    """A detected spike in grievances from a geographic area."""
    def __init__(self, category: str, location: str, district: str,
                 count: int, window_minutes: int, severity: str,
                 department: str):
        self.id = f"CLUSTER-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{category[:3].upper()}"
        self.category = category
        self.location = location
        self.district = district
        self.count = count
        self.window_minutes = window_minutes
        self.severity = severity
        self.department = department
        self.detected_at = datetime.utcnow().isoformat()
        self.alert_sent = False
        self.sample_calls: List[str] = []

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__

    def to_alert_message(self) -> str:
        return (
            f"🚨 GRIEVANCE CLUSTER DETECTED — {self.id}\n"
            f"Category  : {self.category.replace('_', ' ').upper()}\n"
            f"Location  : {self.location} ({self.district})\n"
            f"Severity  : {self.severity.upper()}\n"
            f"Count     : {self.count} complaints in {self.window_minutes} minutes\n"
            f"Department: {self.department}\n"
            f"Action    : Proactive dispatch recommended BEFORE helpline overwhelmed.\n"
            f"Detected  : {self.detected_at}"
        )


class PredictiveGovernanceEngine:
    """
    God-View Heatmap engine.
    Tracks call patterns in real-time and detects grievance clusters.
    """

    def __init__(self):
        # Rolling window: {(category, district): [(timestamp, call_id), ...]}
        self._call_window: Dict[tuple, List[tuple]] = defaultdict(list)
        self._active_clusters: List[GrievanceCluster] = []
        self._all_calls: List[Dict] = []   # For heatmap aggregation
        logger.info("PredictiveGovernanceEngine initialized — God-View active")

    def record_call(
        self,
        call_id: str,
        category: str,
        location: Optional[str],
        district: Optional[str],
        distress_score: float = 0.0,
    ) -> Optional[GrievanceCluster]:
        """
        Record a new call and check for cluster formation.
        Returns a GrievanceCluster if a spike is detected, else None.
        """
        now = datetime.utcnow()
        location = location or "Unknown"
        district = district or "Unknown"

        # Add to rolling window
        key = (category, district)
        self._call_window[key].append((now, call_id))

        # Also add to full call log for heatmap
        self._all_calls.append({
            "call_id": call_id,
            "category": category,
            "location": location,
            "district": district,
            "distress_score": distress_score,
            "timestamp": now.isoformat(),
        })

        # Prune old entries outside the window
        threshold = SPIKE_THRESHOLDS.get(category, SPIKE_THRESHOLDS["other"])
        window = timedelta(minutes=threshold["window_minutes"])
        self._call_window[key] = [
            (ts, cid) for ts, cid in self._call_window[key]
            if now - ts <= window
        ]

        recent_count = len(self._call_window[key])

        # Check for spike
        if recent_count >= threshold["count"]:
            # Don't re-alert if cluster already active for this key
            existing = next(
                (c for c in self._active_clusters
                 if c.category == category and c.district == district
                 and not c.alert_sent),
                None
            )
            if not existing:
                cluster = GrievanceCluster(
                    category=category,
                    location=location,
                    district=district,
                    count=recent_count,
                    window_minutes=threshold["window_minutes"],
                    severity=threshold["severity"],
                    department=DEPARTMENT_MAP.get(category, "District Collector"),
                )
                cluster.sample_calls = [cid for _, cid in self._call_window[key][-5:]]
                cluster.alert_sent = True
                self._active_clusters.append(cluster)

                logger.info(
                    "GRIEVANCE CLUSTER DETECTED",
                    cluster_id=cluster.id,
                    category=category,
                    district=district,
                    count=recent_count,
                    severity=cluster.severity,
                )
                return cluster

        return None

    def get_heatmap_data(self) -> List[Dict[str, Any]]:
        """
        Returns heatmap-ready data: each district × category with count.
        Used by the God-View dashboard widget.
        """
        counts: Dict[tuple, int] = defaultdict(int)
        recent_cutoff = datetime.utcnow() - timedelta(hours=24)

        for call in self._all_calls:
            try:
                ts = datetime.fromisoformat(call["timestamp"])
                if ts >= recent_cutoff:
                    key = (call["district"], call["category"])
                    counts[key] += 1
            except Exception:
                continue

        return [
            {
                "district": district,
                "category": category,
                "count": count,
                "severity": SPIKE_THRESHOLDS.get(
                    category, SPIKE_THRESHOLDS["other"])["severity"],
            }
            for (district, category), count in sorted(
                counts.items(), key=lambda x: x[1], reverse=True
            )
        ]

    def get_active_clusters(self) -> List[Dict]:
        return [c.to_dict() for c in self._active_clusters]

    def get_district_summary(self) -> List[Dict[str, Any]]:
        """Top districts by call volume in last 24h."""
        counts: Counter = Counter()
        recent = datetime.utcnow() - timedelta(hours=24)
        for call in self._all_calls:
            try:
                if datetime.fromisoformat(call["timestamp"]) >= recent:
                    counts[call["district"]] += 1
            except Exception:
                continue
        return [{"district": d, "count": c} for d, c in counts.most_common(10)]

    def get_category_summary(self) -> List[Dict[str, Any]]:
        """Top categories in last 24h."""
        counts: Counter = Counter()
        recent = datetime.utcnow() - timedelta(hours=24)
        for call in self._all_calls:
            try:
                if datetime.fromisoformat(call["timestamp"]) >= recent:
                    counts[call["category"]] += 1
            except Exception:
                continue
        return [{"category": c, "count": n} for c, n in counts.most_common(10)]

    def seed_demo_data(self):
        """Seed realistic demo data for heatmap visualization."""
        import random
        from datetime import timedelta

        districts = ["Bengaluru Urban", "Dharwad", "Mangaluru", "Mysuru",
                     "Belagavi", "Kalaburagi", "Shivamogga"]
        categories = ["power_outage", "flood", "road_damage", "water_supply",
                      "fire", "medical_emergency", "other"]
        weights = [0.25, 0.15, 0.20, 0.15, 0.08, 0.07, 0.10]

        now = datetime.utcnow()
        import uuid
        for _ in range(150):
            mins_ago = random.randint(0, 1440)
            call_time = now - timedelta(minutes=mins_ago)
            district = random.choice(districts)
            category = random.choices(categories, weights=weights)[0]
            self._all_calls.append({
                "call_id": str(uuid.uuid4())[:8],
                "category": category,
                "location": district,
                "district": district,
                "distress_score": random.uniform(0.1, 0.9),
                "timestamp": call_time.isoformat(),
            })

        # Simulate a power-outage spike in Dharwad (matches Phase 1 example)
        for i in range(8):
            self._all_calls.append({
                "call_id": f"spike-dwd-{i}",
                "category": "power_outage",
                "location": f"Ward {40 + i}, Dharwad",
                "district": "Dharwad",
                "distress_score": 0.45,
                "timestamp": (now - timedelta(minutes=random.randint(0, 12))).isoformat(),
            })

        logger.info("Demo data seeded", total_calls=len(self._all_calls))


# Singleton
predictive_engine = PredictiveGovernanceEngine()
predictive_engine.seed_demo_data()   # Pre-seed for demo
