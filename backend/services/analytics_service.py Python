class AnalyticsService:
    def __init__(self, db_service=None, *args, **kwargs):
        self.db_service = db_service

    def get_summary_metrics(self):
        summary = self.db_service.get_database_summary() if self.db_service else {}
        latest = summary.get("latest_reading") or {}
        return {
            "aqi": latest.get("aqi", 72),
            "pm25": latest.get("pm25", 28.5),
            "pm10": latest.get("pm10", 46.0),
            "temperature": latest.get("temperature", 24.5),
            "humidity": latest.get("humidity", 52.0),
            "total_records": summary.get("total_records", 0),
        }

    def analyze_trend(self, values=None):
        if not values:
            return {"slope": 0.0, "trend": "stable"}
        nums = [float(v) for v in values if v is not None]
        if len(nums) < 2:
            return {"slope": 0.0, "trend": "stable"}
        diff = nums[-1] - nums[0]
        trend = "increasing" if diff > 0 else ("decreasing" if diff < 0 else "stable")
        return {"slope": diff / max(len(nums) - 1, 1), "trend": trend}

    def run_analytics(self, *args, **kwargs):
        return self.get_summary_metrics()
