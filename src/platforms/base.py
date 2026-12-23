"""Abstract base class for platform chat harvesters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from src.schemas import TwitchChatMessage, YouTubeChatMessage, KickChatMessage


class BaseHarvester(ABC):
    """Abstract base class for platform harvesters."""

    platform: str = ""  # e.g., "twitch", "youtube", "kick"

    @abstractmethod
    def get_channel_id(self, channel_name: str) -> str:
        """Get the platform-specific channel ID from a channel name."""
        ...

    @abstractmethod
    def get_vod_ids(self, channel_id: str, limit: int = 100) -> list[str]:
        """Get a list of VOD/video IDs for a channel."""
        ...

    @abstractmethod
    def download_chat(
        self, vod_id: str, output_dir: str = "data/raw"
    ) -> str:
        """Download chat for a VOD. Returns path to the downloaded file."""
        ...

    @abstractmethod
    def parse_chat(self, filepath: str) -> list:
        """Parse a downloaded chat file into message objects.

        Returns list of platform-specific message objects.
        """
        ...

    def get_vod_metadata(
        self, vod_id: str
    ) -> dict:
        """Get metadata for a VOD (title, duration, etc.).

        Override in subclasses. Default returns minimal info.
        """
        return {
            "title": None,
            "duration": None,
            "published_at": None,
            "url": f"https://{self.platform}.com/watch/{vod_id}",
        }

    def _ensure_output_dir(self, output_dir: str) -> str:
        """Ensure the output directory exists."""
        import os
        os.makedirs(output_dir, exist_ok=True)
        return output_dir
