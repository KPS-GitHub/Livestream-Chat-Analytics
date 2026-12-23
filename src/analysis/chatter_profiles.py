"""Chatter profile analysis module."""

from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from datetime import datetime
from typing import Optional

from src.database import DatabaseManager, ChatterProfile, ChatMessage

logger = logging.getLogger(__name__)


class ChatterProfileAnalyzer:
    """Analyzes and computes chatter profiles from chat data."""

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def compute_all_profiles(self) -> list[ChatterProfile]:
        """Compute chatter profiles for all users across all VODs.

        Returns:
            List of ChatterProfile objects.
        """
        session = self.db.get_session()
        try:
            # Get all unique usernames with message counts
            query = session.query(
                ChatMessage.username,
                ChatMessage.vod_id,
                ChatMessage.timestamp,
                ChatMessage.message,
                ChatMessage.badges,
            ).order_by(ChatMessage.username)

            # Group by username
            user_data = defaultdict(lambda: {
                "messages": [],
                "vods": set(),
                "badges": Counter(),
                "timestamps": [],
                "message_lengths": [],
            })

            for msg in query.all():
                username = msg.username
                user_data[username]["messages"].append(msg.message)
                user_data[username]["vods"].add(msg.vod_id)
                user_data[username]["timestamps"].append(msg.timestamp)

                # Parse badges
                if msg.badges:
                    try:
                        badges = json.loads(msg.badges)
                        user_data[username]["badges"].update(badges)
                    except json.JSONDecodeError:
                        pass

                # Message length
                user_data[username]["message_lengths"].append(len(msg.message))

            profiles = []
            for username, data in user_data.items():
                # Calculate timestamps
                timestamps = sorted(data["timestamps"])
                first_seen = timestamps[0] if timestamps else None
                last_seen = timestamps[-1] if timestamps else None

                # Calculate activity patterns
                active_days = Counter()
                active_hours = Counter()
                for ts in timestamps:
                    try:
                        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                        day_name = dt.strftime("%A")
                        active_days[day_name] += 1
                        active_hours[str(dt.hour)] += 1
                    except (ValueError, TypeError):
                        continue

                # Calculate average messages per session (approximate)
                unique_vods = len(data["vods"])
                total_messages = len(data["messages"])
                avg_per_session = total_messages / unique_vods if unique_vods > 0 else 0

                # Calculate average message length
                avg_msg_length = (
                    sum(data["message_lengths"]) / len(data["message_lengths"])
                    if data["message_lengths"]
                    else 0
                )

                profile = ChatterProfile(
                    username=username,
                    total_messages=total_messages,
                    unique_vods=unique_vods,
                    first_seen=first_seen,
                    last_seen=last_seen,
                    avg_messages_per_session=round(avg_per_session, 2),
                    avg_message_length=round(avg_msg_length, 2),
                    top_badges=[badge for badge, _ in data["badges"].most_common(5)],
                    active_days=dict(active_days.most_common()),
                    active_hours=dict(active_hours.most_common(24)),
                )

                profiles.append(profile)

            # Store profiles in database
            self._store_profiles(profiles)

            logger.info(f"Computed profiles for {len(profiles)} chatters")
            return profiles

        finally:
            session.close()

    def _store_profiles(self, profiles: list[ChatterProfile]) -> None:
        """Store computed profiles in the database."""
        session = self.db.get_session()
        try:
            for profile in profiles:
                existing = (
                    session.query(ChatterProfile)
                    .filter(ChatterProfile.username == profile.username)
                    .first()
                )

                if existing:
                    # Update existing profile
                    existing.total_messages = profile.total_messages
                    existing.unique_vods = profile.unique_vods
                    existing.first_seen = profile.first_seen
                    existing.last_seen = profile.last_seen
                    existing.avg_messages_per_session = profile.avg_messages_per_session
                    existing.avg_message_length = profile.avg_message_length
                    existing.top_badges = json.dumps(profile.top_badges)
                    existing.active_days = json.dumps(profile.active_days)
                    existing.active_hours = json.dumps(profile.active_hours)
                    existing.updated_at = datetime.utcnow().isoformat()
                else:
                    # Insert new profile
                    profile_obj = ChatterProfile(
                        username=profile.username,
                        total_messages=profile.total_messages,
                        unique_vods=profile.unique_vods,
                        first_seen=profile.first_seen,
                        last_seen=profile.last_seen,
                        avg_messages_per_session=profile.avg_messages_per_session,
                        avg_message_length=profile.avg_message_length,
                        top_badges=json.dumps(profile.top_badges),
                        active_days=json.dumps(profile.active_days),
                        active_hours=json.dumps(profile.active_hours),
                    )
                    session.add(profile_obj)

            session.commit()
            logger.info("Stored chatter profiles to database")

        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_profile(self, username: str) -> Optional[ChatterProfile]:
        """Get a single chatter's profile."""
        session = self.db.get_session()
        try:
            profile = (
                session.query(ChatterProfile)
                .filter(ChatterProfile.username == username)
                .first()
            )
            return profile
        finally:
            session.close()

    def get_top_chatters(self, limit: int = 20) -> list[ChatterProfile]:
        """Get the top chatters by message count."""
        session = self.db.get_session()
        try:
            profiles = (
                session.query(ChatterProfile)
                .order_by(ChatterProfile.total_messages.desc())
                .limit(limit)
                .all()
            )
            return profiles
        finally:
            session.close()

    def get_chatters_active_in_period(
        self,
        start_date: str,
        end_date: str,
        min_messages: int = 1,
    ) -> list[ChatterProfile]:
        """Get chatters who were active in a specific time period."""
        session = self.db.get_session()
        try:
            profiles = (
                session.query(ChatterProfile)
                .filter(
                    ChatterProfile.first_seen <= end_date,
                    ChatterProfile.last_seen >= start_date,
                    ChatterProfile.total_messages >= min_messages,
                )
                .order_by(ChatterProfile.total_messages.desc())
                .all()
            )
            return profiles
        finally:
            session.close()
