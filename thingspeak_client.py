from dataclasses import dataclass
from typing import Optional


@dataclass
class TelemetryEntry:
    entry_id: int = 1
    pm25: float = 25.0
    pm10: float = 42.0
    temperature: float = 24.0
    humidity: float = 50.0
    aqi: int = 72
    timestamp: Optional[str] = None


@dataclass
class ChannelStatus:
    channel_id: Optional[str] = None
    name: str = "AEROsense Channel"
    is_online: bool = True
    last_entry_id: int = 1


class ThingSpeakClient:
    def __init__(self, channel_id=None, read_api_key=None, *args, **kwargs):
        self.channel_id = channel_id
        self.read_api_key = read_api_key

    def get_channel_status(self) -> ChannelStatus:
        return ChannelStatus(channel_id=str(self.channel_id) if self.channel_id else None)

    def fetch_recent_feeds(self, results=20):
        return [
            TelemetryEntry(
                entry_id=i + 1,
                pm25=25.0 + i * 0.5,
                pm10=42.0 + i * 0.7,
                temperature=24.0,
                humidity=50.0,
                aqi=72 + i,
            )
            for i in range(results)
        ]
