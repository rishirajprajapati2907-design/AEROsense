class ThingSpeakClient:
    def __init__(self, channel_id=None, read_api_key=None, *args, **kwargs):
        self.channel_id = channel_id
        self.read_api_key = read_api_key

    def fetch_recent_feeds(self, results=20):
        return [
            {
                "entry_id": i + 1,
                "pm25": 25.0 + i * 0.5,
                "pm10": 42.0 + i * 0.7,
                "temperature": 24.0,
                "humidity": 50.0,
            }
            for i in range(results)
        ]

