"""Unified chat harvester that orchestrates platform-specific harvesters."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Optional

from src.platforms.twitch import TwitchHarvester
from src.platforms.base import BaseHarvester
from src.schemas import TwitchChatMessage

logger = logging.getLogger(__name__)


class ChatHarvester:
    """Orchestrates chat harvesting across platforms."""

    def __init__(self):
        self._harvesters: dict[str, BaseHarvester] = {}
        self._register_harvesters()

    def _register_harvesters(self):
        """Register available platform harvesters."""
        self._harvesters["twitch"] = TwitchHarvester(
            client_id=os.getenv("TWITCH_CLIENT_ID"),
            access_token=os.getenv("TWITCH_ACCESS_TOKEN"),
        )

    def get_harvester(self, platform: str) -> BaseHarvester:
        """Get the harvester for a platform.

        Args:
            platform: Platform name (e.g., "twitch", "youtube", "kick").

        Returns:
            The platform-specific harvester.

        Raises:
            ValueError: If the platform is not supported.
        """
        if platform not in self._harvesters:
            supported = list(self._harvesters.keys())
            raise ValueError(f"Platform '{platform}' not supported. Available: {supported}")
        return self._harvesters[platform]

    def harvest_channel(
        self,
        platform: str,
        channel_name: str,
        max_vods: int = 180,
        output_dir: str = "data/raw",
        db_manager=None,
    ) -> dict:
        """Harvest all VODs for a channel.

        Args:
            platform: Platform name.
            channel_name: Channel username.
            max_vods: Maximum VODs to process.
            output_dir: Directory for raw chat exports.
            db_manager: Optional database manager for storing metadata.

        Returns:
            Summary dict with counts and paths.
        """
        harvester = self.get_harvester(platform)

        # Get channel ID
        logger.info(f"Getting channel ID for {channel_name} on {platform}...")
        channel_id = harvester.get_channel_id(channel_name)
        logger.info(f"Channel ID: {channel_id}")

        # Get VOD IDs
        logger.info(f"Fetching VOD IDs for {channel_name}...")
        vod_ids = harvester.get_vod_ids(channel_id, limit=max_vods)
        logger.info(f"Found {len(vod_ids)} VODs")

        if not vod_ids:
            logger.warning(f"No VODs found for {channel_name}")
            return {
                "channel": channel_name,
                "platform": platform,
                "vod_ids": [],
                "downloaded": 0,
                "errors": [],
            }

        # Add channel to database if provided
        if db_manager:
            db_manager.add_channel(platform, channel_name)

        # Download and parse each VOD
        downloaded = 0
        errors = []
        chat_files = []

        for i, vod_id in enumerate(vod_ids, 1):
            logger.info(f"[{i}/{len(vod_ids)}] Processing VOD {vod_id}...")

            try:
                # Download chat
                chat_file = harvester.download_chat(vod_id, output_dir)
                chat_files.append(chat_file)

                # Parse chat
                messages = harvester.parse_chat(chat_file)

                # Store metadata in database if provided
                if db_manager:
                    vod_meta = harvester.get_vod_metadata(vod_id)
                    db_manager.store_vod_metadata(vod_id, platform, channel_id, vod_meta)
                    db_manager.store_chat_messages(vod_id, messages)

                downloaded += 1
                logger.info(f"  -> Downloaded {len(messages)} messages")

            except Exception as e:
                error_msg = f"Error processing VOD {vod_id}: {str(e)}"
                logger.error(error_msg)
                errors.append({"vod_id": vod_id, "error": str(e)})

        summary = {
            "channel": channel_name,
            "platform": platform,
            "vod_ids": vod_ids,
            "downloaded": downloaded,
            "total_messages": sum(
                len(self.get_harvester(platform).parse_chat(f))
                for f in chat_files
                if os.path.exists(f)
            ),
            "errors": errors,
            "chat_files": chat_files,
        }

        logger.info(
            f"Completed harvesting for {channel_name}: "
            f"{downloaded}/{len(vod_ids)} VODs, "
            f"{summary['total_messages']} messages, "
            f"{len(errors)} errors"
        )

        return summary

    def harvest_single_vod(
        self,
        platform: str,
        vod_id: str,
        output_dir: str = "data/raw",
    ) -> dict:
        """Harvest a single VOD by ID.

        Args:
            platform: Platform name.
            vod_id: VOD/video ID.
            output_dir: Directory for raw chat exports.

        Returns:
            Dict with download path and message count.
        """
        harvester = self.get_harvester(platform)

        try:
            chat_file = harvester.download_chat(vod_id, output_dir)
            messages = harvester.parse_chat(chat_file)

            return {
                "vod_id": vod_id,
                "platform": platform,
                "chat_file": chat_file,
                "message_count": len(messages),
                "messages": messages,
            }
        except Exception as e:
            return {
                "vod_id": vod_id,
                "platform": platform,
                "error": str(e),
                "chat_file": None,
                "message_count": 0,
                "messages": [],
            }

    def harvest_vod_from_url(
        self,
        platform: str,
        vod_url: str,
        output_dir: str = "data/raw",
    ) -> dict:
        """Harvest a single VOD from its URL (bypasses OAuth requirement).

        Extracts the VOD ID from the URL. No OAuth token needed.

        Args:
            platform: Platform name.
            vod_url: Full VOD URL (e.g., 'https://www.twitch.tv/videos/1234567890').
            output_dir: Directory for raw chat exports.

        Returns:
            Dict with download path and message count.
        """
        # Extract VOD ID from URL
        if platform == "twitch":
            # Handle both /videos/ and /v/ formats
            import re
            match = re.search(r"/(?:videos|v)/?(\d+)", vod_url)
            if not match:
                return {
                    "vod_id": None,
                    "platform": platform,
                    "error": f"Could not extract VOD ID from URL: {vod_url}",
                    "chat_file": None,
                    "message_count": 0,
                }
            vod_id = match.group(1)
        else:
            return {
                "vod_id": None,
                "platform": platform,
                "error": f"URL extraction not yet implemented for {platform}",
                "chat_file": None,
                "message_count": 0,
            }

        logger.info(f"Extracted VOD ID {vod_id} from URL")
        return self.harvest_single_vod(platform, vod_id, output_dir)
