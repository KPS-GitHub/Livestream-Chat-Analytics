"""Import a chat-downloader CSV into the database."""

from __future__ import annotations

import csv
import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

logger = logging.getLogger("lca")


def import_csv(csv_path: str, vod_id: str, stream_date: str, channel_name: str, platform: str = "twitch"):
    """Import a chat-downloader CSV into the database.

    Args:
        csv_path: Path to the CSV file.
        vod_id: Twitch VOD ID.
        stream_date: Date of the stream in YYYY-MM-DD format.
        channel_name: Channel username.
        platform: Platform name (default: twitch).
    """
    from src.database import DatabaseManager, Channel, VODMetadata, ChatMessage

    db = DatabaseManager()
    db.create_tables()

    # Drop existing data for this VOD to avoid duplicates on re-import
    session = db.get_session()
    try:
        # Get internal VOD ID
        existing_vod = (
            session.query(VODMetadata)
            .filter(VODMetadata.vod_id == vod_id, VODMetadata.platform == platform)
            .first()
        )
        if existing_vod:
            session.query(ChatMessage).filter(ChatMessage.vod_id == existing_vod.id).delete()
            session.query(VODMetadata).filter(VODMetadata.id == existing_vod.id).delete()
            session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()

    # Add channel
    channel = db.add_channel(platform, channel_name)
    if not channel:
        logger.error("Failed to add channel")
        return

    # Add VOD metadata
    existing_vod = (
        db.get_session()
        .query(VODMetadata)
        .filter(VODMetadata.vod_id == vod_id, VODMetadata.platform == platform)
        .first()
    )
    if not existing_vod:
        session = db.get_session()
        try:
            vod = VODMetadata(
                platform=platform,
                vod_id=vod_id,
                channel_id=channel.id,
                title=f"Imported from {csv_path}",
                url=f"https://www.twitch.tv/videos/{vod_id}",
                published_at=datetime.now(timezone.utc).isoformat(),
            )
            session.add(vod)
            session.commit()
            session.refresh(vod)
            vod_id_internal = vod.id
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    else:
        vod_id_internal = existing_vod.id

    # Parse CSV
    messages = []
    # Altitudesr streams start at 8am EST = 13:00 UTC
    EST = ZoneInfo("America/New_York")
    UTC = ZoneInfo("UTC")

    # Parse the stream date provided by the user
    try:
        stream_date_parsed = datetime.strptime(stream_date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date format: {stream_date}. Use YYYY-MM-DD.")

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Parse timestamp - chat-downloader CSV uses seconds into stream
            time_seconds = float(row.get("time", 0))

            # Calculate actual timestamp: stream_date 8am EST + time_seconds
            base_date = datetime(
                stream_date_parsed.year,
                stream_date_parsed.month,
                stream_date_parsed.day,
                8, 0, 0, tzinfo=EST
            )
            actual_datetime = base_date + timedelta(seconds=time_seconds)
            actual_datetime_utc = actual_datetime.astimezone(UTC)

            timestamp_str = actual_datetime_utc.isoformat()
            timestamp_epoch = actual_datetime_utc.timestamp()

            # Parse badges (chat-downloader doesn't include badges in CSV)
            badges = []
            # Check for subscriber/badge indicators in username or message
            user_name = row.get("user_name", "")
            if "@" in user_name:
                badges.append("subscriber")

            messages.append({
                "vod_id": vod_id_internal,
                "timestamp": timestamp_str,
                "timestamp_epoch": timestamp_epoch,
                "username": user_name,
                "message": row.get("message", ""),
                "badges": json.dumps(badges),  # Convert list to JSON string
                "color": row.get("user_color", ""),
                "user_id": None,
                "message_type": "message",
                "raw_line": None,
            })

    # Store messages
    session = db.get_session()
    try:
        stored = 0
        for msg in messages:
            from src.database import ChatMessage
            chat_msg = ChatMessage(**msg)
            session.add(chat_msg)
            stored += 1

        session.commit()
        logger.info(f"Stored {stored} messages for VOD {vod_id}")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    db.close()
    logger.info(f"Import complete: {csv_path} -> {stored} messages")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python -m src.import_csv <csv_path> <vod_id> <stream_date> [channel_name] [platform]")
        print("  csv_path:   Path to the CSV file (e.g., data/raw/chat.csv)")
        print("  vod_id:     Twitch VOD ID (e.g., 2908442397)")
        print("  stream_date: Date of the stream in YYYY-MM-DD format (e.g., 2026-10-23)")
        print("  channel_name: Channel username (default: altitudesr)")
        print("  platform:   Platform name (default: twitch)")
        print()
        print("Example:")
        print("  python -m src.import_csv data/raw/chat.csv 2908442397 2026-10-23 altitudesr twitch")
        sys.exit(1)

    csv_path = sys.argv[1]
    vod_id = sys.argv[2]
    stream_date = sys.argv[3]
    channel_name = sys.argv[4] if len(sys.argv) > 4 else "altitudesr"
    platform = sys.argv[5] if len(sys.argv) > 5 else "twitch"

    import_csv(csv_path, vod_id, stream_date, channel_name, platform)
