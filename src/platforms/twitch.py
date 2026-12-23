"""Twitch platform harvester."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from datetime import datetime
from typing import Optional

from src.platforms.base import BaseHarvester
from src.schemas import TwitchChatMessage

logger = logging.getLogger(__name__)


class TwitchHarvester(BaseHarvester):
    """Harvests chat data from Twitch VODs."""

    platform = "twitch"

    def __init__(self, client_id: Optional[str] = None, access_token: Optional[str] = None):
        """Initialize the Twitch harvester.

        Args:
            client_id: Twitch API client ID (for VOD discovery).
            access_token: Twitch OAuth access token (for VOD discovery).
        """
        self.client_id = client_id
        self.access_token = access_token
        self._channel_id_cache: dict[str, str] = {}

    def get_channel_id(self, channel_name: str) -> str:
        """Get the Twitch channel ID using the Helix API.

        Args:
            channel_name: Twitch username (case-insensitive).

        Returns:
            The channel's numeric ID.

        Raises:
            ValueError: If the channel is not found.
        """
        if channel_name in self._channel_id_cache:
            return self._channel_id_cache[channel_name]

        url = "https://api.twitch.tv/helix/users"
        headers = {
            "Client-Id": self.client_id or "",
            "Authorization": f"Bearer {self.access_token or ''}",
        }
        params = {"login": channel_name.lower()}

        try:
            import requests
            response = requests.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if data.get("data") and len(data["data"]) > 0:
                channel_id = str(data["data"][0]["id"])
                self._channel_id_cache[channel_name] = channel_id
                logger.info(f"Found channel ID for {channel_name}: {channel_id}")
                return channel_id
            else:
                raise ValueError(f"Channel '{channel_name}' not found on Twitch")
        except requests.exceptions.RequestException as e:
            logger.warning(f"Could not fetch channel ID via API: {e}")
            logger.info("Falling back to channel name lookup...")
            # Fallback: try to get ID from channel name directly
            return self._fallback_get_channel_id(channel_name)

    def _fallback_get_channel_id(self, channel_name: str) -> str:
        """Fallback method to get channel ID without API access.

        This is limited and may not work for all channels.
        """
        # For now, return the channel name as a placeholder
        # In production, you'd need to use a different approach
        logger.warning(
            f"Using channel name '{channel_name}' as fallback ID. "
            "OAuth token recommended for reliable VOD discovery."
        )
        return channel_name

    def get_vod_ids(self, channel_id: str, limit: int = 180) -> list[str]:
        """Get a list of VOD IDs for a channel.

        Args:
            channel_id: Twitch channel ID.
            limit: Maximum number of VODs to retrieve.

        Returns:
            List of VOD IDs.

        Raises:
            ValueError: If OAuth token is not configured.
        """
        if not self.access_token:
            raise ValueError(
                "OAuth token required for VOD discovery. "
                "Get one free at https://twitchtokengenerator.com/"
            )

        url = "https://api.twitch.tv/helix/videos"
        headers = {
            "Client-Id": self.client_id or "",
            "Authorization": f"Bearer {self.access_token}",
        }
        params = {
            "user_id": channel_id,
            "type": "archive",  # VODs
            "first": min(limit, 100),  # API max per request
            "sort": "time",
        }

        all_vod_ids = []
        pagination = None

        try:
            import requests
            while True:
                if pagination:
                    params["after"] = pagination

                response = requests.get(url, headers=headers, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()

                if data.get("data"):
                    all_vod_ids.extend([str(v["id"]) for v in data["data"]])

                # Get pagination cursor
                pagination = data.get("pagination", {}).get("cursor")
                if not pagination or len(all_vod_ids) >= limit:
                    break

            logger.info(f"Found {len(all_vod_ids)} VODs for channel ID {channel_id}")
            return all_vod_ids[:limit]

        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching VODs: {e}")
            raise

    @staticmethod
    def is_available() -> bool:
        """Check if chat-downloader library is installed.

        Returns:
            True if the library is available.
        """
        try:
            import chat_downloader  # noqa: F401
            return True
        except ImportError:
            return False

    @staticmethod
    def _build_vod_url(vod_id: str) -> str:
        """Build a Twitch VOD URL from a VOD ID.

        Args:
            vod_id: Twitch VOD ID.

        Returns:
            Full Twitch VOD URL.
        """
        return f"https://www.twitch.tv/videos/{vod_id}"

    def download_chat(self, vod_id: str, output_dir: str = "data/raw") -> str:
        """Download chat for a Twitch VOD using the chat-downloader library.

        Args:
            vod_id: Twitch VOD ID.
            output_dir: Directory to save the chat file.

        Returns:
            Path to the downloaded chat file.

        Raises:
            RuntimeError: If chat-downloader library is not installed.
        """
        if not self.is_available():
            raise RuntimeError(
                "chat-downloader library not installed.\n"
                "Install it with:\n"
                "  pip install chat-downloader\n"
                "\n"
                "Or provide a VOD URL directly and use the 'lca vod' command."
            )

        output_dir = self._ensure_output_dir(output_dir)
        output_path = os.path.join(output_dir, f"twitch_vod_{vod_id}.txt")
        vod_url = self._build_vod_url(vod_id)

        try:
            from chat_downloader import ChatDownloader

            downloader = ChatDownloader()
            downloader.get_chat(
                url=vod_url,
                output=output_path,
                overwrite=True,
                timeout=300,  # 5 min timeout
                max_attempts=3,
            )
            downloader.close()

            logger.info(f"Downloaded chat for VOD {vod_id} -> {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"Error downloading chat for VOD {vod_id}: {e}")
            # Check if file was partially created
            if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                logger.info(f"Partial chat file saved to {output_path}")
                return output_path
            raise RuntimeError(
                f"Failed to download chat for VOD {vod_id}.\n"
                f"Error: {e}\n"
                f"\n"
                f"Possible causes:\n"
                f"  - VOD is too old (chat replay expired)\n"
                f"  - VOD is private or deleted\n"
                f"  - Twitch API changes (library may need updating)\n"
                f"\n"
                f"Try a more recent VOD or use a web-based exporter:\n"
                f"  https://twitchchatdownloader.com/"
            )

    def parse_chat(self, filepath: str) -> list[TwitchChatMessage]:
        """Parse a Twitch chat file into message objects.

        Args:
            filepath: Path to the downloaded chat file.

        Returns:
            List of TwitchChatMessage objects.
        """
        messages = []

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except UnicodeDecodeError:
            # Try latin-1 as fallback
            with open(filepath, "r", encoding="latin-1") as f:
                lines = f.readlines()

        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue

            message = self._parse_line(line, line_num)
            if message:
                messages.append(message)

        logger.info(f"Parsed {len(messages)} messages from {filepath}")
        return messages

    def _parse_line(self, line: str, line_num: int) -> Optional[TwitchChatMessage]:
        """Parse a single line from the chat file.

        Twitch chat files have the format:
        [YYYY-MM-DDTHH:MM:SS.sssZ] username: message
        or
        [YYYY-MM-DDTHH:MM:SS.sssZ] username (badges): message
        """
        # Pattern: [timestamp] username: message
        pattern = r"\[([^\]]+)\]\s+(.+?):\s+(.*)"
        match = re.match(pattern, line)

        if not match:
            return None

        timestamp_str = match.group(1)
        username_part = match.group(2)
        message = match.group(3)

        # Parse username and badges
        # Format: "username" or "username (badge1, badge2)"
        badges = []
        if "(" in username_part:
            username, badges_str = username_part.rsplit(" (", 1)
            badges = [b.strip() for b in badges_str.rstrip(")").split(",")]
        else:
            username = username_part

        # Parse timestamp
        try:
            timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            timestamp_epoch = timestamp.timestamp()
        except ValueError:
            # Fallback: try common formats
            for fmt in ["%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"]:
                try:
                    timestamp = datetime.strptime(timestamp_str, fmt)
                    timestamp_epoch = timestamp.timestamp()
                    break
                except ValueError:
                    continue
            else:
                timestamp = datetime.utcnow()
                timestamp_epoch = timestamp.timestamp()
                logger.warning(f"Could not parse timestamp: {timestamp_str}")

        return TwitchChatMessage(
            timestamp=timestamp.isoformat(),
            timestamp_epoch=timestamp_epoch,
            username=username.strip(),
            message=message,
            badges=badges,
            raw_line=line,
        )

    def get_vod_metadata(self, vod_id: str) -> dict:
        """Get metadata for a Twitch VOD.

        Requires OAuth token for accurate metadata.
        """
        if not self.access_token:
            return {
                "title": None,
                "duration": None,
                "published_at": None,
                "url": f"https://www.twitch.tv/videos/{vod_id}",
            }

        url = f"https://api.twitch.tv/helix/videos?id={vod_id}"
        headers = {
            "Client-Id": self.client_id or "",
            "Authorization": f"Bearer {self.access_token}",
        }

        try:
            import requests
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()

            if data.get("data") and len(data["data"]) > 0:
                vod = data["data"][0]
                return {
                    "title": vod.get("title"),
                    "duration": vod.get("duration"),
                    "published_at": vod.get("published_at"),
                    "url": f"https://www.twitch.tv/videos/{vod_id}",
                    "viewed_count": vod.get("view_count"),
                }
        except requests.exceptions.RequestException as e:
            logger.warning(f"Could not fetch VOD metadata for {vod_id}: {e}")

        return {
            "title": None,
            "duration": None,
            "published_at": None,
            "url": f"https://www.twitch.tv/videos/{vod_id}",
        }
