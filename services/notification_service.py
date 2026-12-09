class NotificationRules:
    def __init__(self, aqi_threshold=100, pm25_threshold=35.0, *args, **kwargs):
        self.aqi_threshold = aqi_threshold
        self.pm25_threshold = pm25_threshold


class NotificationService:
    def __init__(self, rules=None, *args, **kwargs):
        self.rules = rules or NotificationRules()
        self._alerts = []

    def evaluate_reading(self, reading=None):
        if not reading:
            return []
        alerts = []
        aqi = reading.get("aqi")
        pm25 = reading.get("pm25")
        if aqi is not None and aqi > self.rules.aqi_threshold:
            alerts.append(f"High AQI alert: {aqi}")
        if pm25 is not None and pm25 > self.rules.pm25_threshold:
            alerts.append(f"High PM2.5 alert: {pm25}")
        self._alerts.extend(alerts)
        return alerts

    def get_recent_alerts(self):
        return list(self._alerts)
