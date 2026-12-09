class _SensorsStore:
    def __init__(self, parent):
        self._parent = parent

    def get_reading_count(self):
        return len(self._parent._readings)


class DatabaseService:
    def __init__(self, *args, **kwargs):
        self._readings = []
        self._initialized = False
        self.sensors = _SensorsStore(self)

    def initialize(self):
        self._initialized = True
        return True

    def import_historical_archive(self, *args, **kwargs):
        if not self._readings:
            self._readings = [
                {
                    "timestamp": "2026-12-09T08:00:00Z",
                    "pm25": 28.5,
                    "pm10": 46.0,
                    "aqi": 72,
                    "temperature": 24.5,
                    "humidity": 52.0,
                }
            ]
        return len(self._readings)

    def get_database_summary(self):
        count = len(self._readings)
        latest = self._readings[-1] if self._readings else {}
        return {
            "initialized": self._initialized,
            "total_records": count,
            "latest_reading": latest,
        }
