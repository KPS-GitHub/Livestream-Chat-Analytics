"""Temporal analysis module for chat activity patterns."""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from datetime import datetime

from src.database import DatabaseManager, ChatMessage, VODMetadata

logger = logging.getLogger(__name__)


class TemporalAnalyzer:
    """Analyzes temporal patterns in chat activity."""

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def get_messages_per_hour(self) -> dict:
        """Get message counts by hour of day (across all VODs).

        Returns:
            Dict mapping hour (0-23) to message count.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            hour_counts = Counter()
            for msg in messages:
                try:
                    dt = datetime.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                    hour_counts[dt.hour] += 1
                except (ValueError, TypeError):
                    continue

            return dict(hour_counts.most_common())

        finally:
            session.close()

    def get_messages_per_day(self) -> dict:
        """Get message counts by day of week.

        Returns:
            Dict mapping day name to message count.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            day_counts = Counter()
            for msg in messages:
                try:
                    dt = datetime.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                    day_name = dt.strftime("%A")
                    day_counts[day_name] += 1
                except (ValueError, TypeError):
                    continue

            return dict(day_counts.most_common())

        finally:
            session.close()

    def get_messages_per_day_of_week(self) -> dict:
        """Get message counts by day of week (Monday-Sunday).

        Returns:
            Dict mapping day number (0=Monday) to message count.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            day_counts = Counter()
            for msg in messages:
                try:
                    dt = datetime.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                    day_counts[dt.weekday()] += 1
                except (ValueError, TypeError):
                    continue

            return dict(day_counts.most_common())

        finally:
            session.close()

    def get_messages_over_time(self) -> list[dict]:
        """Get message counts over time (daily aggregation).

        Returns:
            List of dicts with date and count.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            date_counts = Counter()
            for msg in messages:
                try:
                    dt = datetime.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                    date_key = dt.strftime("%Y-%m-%d")
                    date_counts[date_key] += 1
                except (ValueError, TypeError):
                    continue

            return [
                {"date": date, "count": count}
                for date, count in sorted(date_counts.items())
            ]

        finally:
            session.close()

    def get_vod_activity_summary(self) -> list[dict]:
        """Get activity summary for each VOD.

        Returns:
            List of dicts with VOD metadata and activity stats.
        """
        session = self.db.get_session()
        try:
            vods = session.query(VODMetadata).all()
            results = []

            for vod in vods:
                messages = (
                    session.query(ChatMessage)
                    .filter(ChatMessage.vod_id == vod.id)
                    .all()
                )

                if not messages:
                    continue

                # Calculate messages per minute
                duration = vod.duration_seconds or 0
                duration_minutes = duration / 60 if duration > 0 else 1
                messages_per_minute = len(messages) / duration_minutes

                # Get unique chatters
                unique_chatters = len(set(msg.username for msg in messages))

                # Get activity peak (hour with most messages)
                hour_counts = Counter()
                for msg in messages:
                    try:
                        dt = datetime.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                        hour_counts[dt.hour] += 1
                    except (ValueError, TypeError):
                        continue

                peak_hour = hour_counts.most_common(1)[0][0] if hour_counts else 0

                results.append({
                    "vod_id": vod.vod_id,
                    "title": vod.title,
                    "published_at": vod.published_at,
                    "duration_seconds": duration,
                    "total_messages": len(messages),
                    "unique_chatters": unique_chatters,
                    "messages_per_minute": round(messages_per_minute, 2),
                    "peak_hour": peak_hour,
                })

            return sorted(results, key=lambda x: x["published_at"] or "", reverse=True)

        finally:
            session.close()

    def get_streamer_activity_patterns(self) -> dict:
        """Analyze streamer's typical streaming schedule.

        Returns:
            Dict with activity patterns.
        """
        session = self.db.get_session()
        try:
            vods = session.query(VODMetadata).all()

            published_hours = []
            published_days = Counter()
            published_dates = []

            for vod in vods:
                if vod.published_at:
                    try:
                        dt = datetime.fromisoformat(vod.published_at.replace("Z", "+00:00"))
                        published_hours.append(dt.hour)
                        published_days[dt.strftime("%A")] += 1
                        published_dates.append(dt.date())
                    except (ValueError, TypeError):
                        continue

            # Calculate average start time
            avg_hour = sum(published_hours) / len(published_hours) if published_hours else 0

            # Calculate streaming frequency
            if published_dates:
                date_range = (max(published_dates) - min(published_dates)).days
                streams_per_week = len(published_dates) / (date_range / 7) if date_range > 0 else 0
            else:
                streams_per_week = 0

            return {
                "total_streams": len(vods),
                "avg_start_hour": round(avg_hour, 1),
                "most_common_stream_day": published_days.most_common(1)[0][0] if published_days else None,
                "stream_days": dict(published_days.most_common()),
                "streams_per_week": round(streams_per_week, 2),
                "date_range": {
                    "start": min(published_dates).isoformat() if published_dates else None,
                    "end": max(published_dates).isoformat() if published_dates else None,
                },
            }

        finally:
            session.close()
