"""Sports topic detection module for Denver sports analysis."""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from src.database import DatabaseManager, SportsTopic, ChatMessage

logger = logging.getLogger(__name__)


class SportsTopicDetector:
    """Detects and classifies Denver sports topics in chat messages."""

    # Denver sports team names and aliases
    DENVER_TEAMS = {
        "broncos": {
            "category": "nfl",
            "team": "Denver Broncos",
            "aliases": ["broncos", "bronco", "denver broncos", "den broncos"],
        },
        "nuggets": {
            "category": "nba",
            "team": "Denver Nuggets",
            "aliases": ["nuggets", "nug", "denver nuggets", "den nuggets"],
        },
        "avalanche": {
            "category": "nhl",
            "team": "Colorado Avalanche",
            "aliases": ["avalanche", "avos", "colo avalanche", "colorado avalanche"],
        },
        "rockies": {
            "category": "mlb",
            "team": "Colorado Rockies",
            "aliases": ["rockies", "rocky", "colo Rockies", "colorado rock"],
        },
        "buffaloes": {
            "category": "college",
            "team": "Colorado Buffaloes",
            "aliases": ["buffaloes", "buffalo", "cu", "colorado buffalo"],
        },
    }

    # Current Broncos players (2024 season)
    BRONCOS_PLAYERS = {
        "russell wilson": "russell wilson",
        "russ": "russell wilson",
        "sean payton": "sean payton",
        "payton": "sean payton",
        "jarvis landry": "jarvis landry",
        "gabe davis": "gabe davis",
        "courtland sutton": "courtland sutton",
        "sutton": "courtland sutton",
        "patrick atkinson": "patrick atkinson",
        "atkinson": "patrick atkinson",
        "garett bolles": "garett bolles",
        "bolles": "garett bolles",
    }

    # Current Nuggets players (2024 season)
    NUGGETS_PLAYERS = {
        "nikola jokic": "nikola jokic",
        "jokic": "nikola jokic",
        "jamal murray": "jamal murray",
        "murray": "jamal murray",
        "aaron gordon": "aaron gordon",
        "gordon": "aaron gordon",
        "michael porter jr": "michael porter jr",
        "mpj": "michael porter jr",
    }

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    def detect_sports_topics(self, message: str) -> list[dict]:
        """Detect sports topics in a message.

        Args:
            message: The chat message to analyze.

        Returns:
            List of detected topics with category, team, and confidence.
        """
        message_lower = message.lower()
        detected = []

        # Check team keywords
        for team_key, team_info in self.DENVER_TEAMS.items():
            for alias in team_info["aliases"]:
                if alias in message_lower:
                    detected.append({
                        "category": team_info["category"],
                        "team": team_info["team"],
                        "type": "team",
                        "keyword": alias,
                        "confidence": 0.9,
                    })
                    break

        # Check player names
        for player_key, player_name in self.BRONCOS_PLAYERS.items():
            if player_key in message_lower:
                detected.append({
                    "category": "nfl",
                    "team": "Denver Broncos",
                    "type": "player",
                    "player": player_name,
                    "keyword": player_key,
                    "confidence": 0.85,
                })

        for player_key, player_name in self.NUGGETS_PLAYERS.items():
            if player_key in message_lower:
                detected.append({
                    "category": "nba",
                    "team": "Denver Nuggets",
                    "type": "player",
                    "player": player_name,
                    "keyword": player_key,
                    "confidence": 0.85,
                })

        return detected

    def detect_sports_opinion(self, message: str) -> Optional[str]:
        """Detect if a message expresses an opinion about a sports topic.

        Returns:
            Opinion type: 'positive', 'negative', 'neutral', or None.
        """
        message_lower = message.lower()

        # Simple opinion keywords (expand as needed)
        positive_words = ["great", "good", "love", "awesome", "amazing", "best", "fire", "goat", "legend"]
        negative_words = ["terrible", "bad", "hate", "worst", "trash", "disaster", "pathetic", "sucks"]

        positive_count = sum(1 for word in positive_words if word in message_lower)
        negative_count = sum(1 for word in negative_words if word in message_lower)

        if positive_count > negative_count:
            return "positive"
        elif negative_count > positive_count:
            return "negative"
        else:
            return None

    def analyze_all_messages(self) -> dict:
        """Analyze all chat messages for sports topics.

        Returns:
            Dict with aggregated sports topic statistics.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            topic_counts = {}
            opinion_counts = {"positive": 0, "negative": 0, "neutral": 0}
            player_mentions = {}
            team_mentions = {}

            sports_message_count = 0

            for msg in messages:
                topics = self.detect_sports_topics(msg.message)
                if topics:
                    sports_message_count += 1

                    for topic in topics:
                        key = f"{topic['category']}_{topic['team']}"
                        topic_counts[key] = topic_counts.get(key, 0) + 1

                        if topic["type"] == "player":
                            player = topic["player"]
                            player_mentions[player] = player_mentions.get(player, 0) + 1

                        team = topic["team"]
                        team_mentions[team] = team_mentions.get(team, 0) + 1

                    # Detect opinion
                    opinion = self.detect_sports_opinion(msg.message)
                    if opinion:
                        opinion_counts[opinion] += 1

            # Get all unique chatters who mentioned sports
            sports_chatters = set()
            for msg in messages:
                if self.detect_sports_topics(msg.message):
                    sports_chatters.add(msg.username)

            return {
                "total_messages_analyzed": len(messages),
                "sports_message_count": sports_message_count,
                "sports_message_pct": round(sports_message_count / len(messages) * 100, 2) if messages else 0,
                "topic_counts": topic_counts,
                "team_mentions": team_mentions,
                "player_mentions": player_mentions,
                "opinion_counts": opinion_counts,
                "sports_chatter_count": len(sports_chatters),
                "sports_chatters": list(sports_chatters)[:100],  # Top 100
            }

        finally:
            session.close()

    def get_broncos_opinion_summary(self) -> dict:
        """Get a summary of opinions about the Denver Broncos.

        Returns:
            Dict with opinion breakdown and top opinions.
        """
        session = self.db.get_session()
        try:
            messages = session.query(ChatMessage).all()

            opinions = {"positive": [], "negative": [], "neutral": []}
            player_opinions = {}

            for msg in messages:
                topics = self.detect_sports_topics(msg.message)
                broncos_topics = [t for t in topics if t["category"] == "nfl"]

                if broncos_topics:
                    opinion = self.detect_sports_opinion(msg.message)
                    if opinion:
                        opinions[opinion].append({
                            "message": msg.message[:100],  # Truncate for storage
                            "username": msg.username,
                            "timestamp": msg.timestamp,
                        })

                        # Track player-specific opinions
                        for topic in broncos_topics:
                            if topic["type"] == "player":
                                player = topic["player"]
                                if player not in player_opinions:
                                    player_opinions[player] = {"positive": 0, "negative": 0}
                                player_opinions[player][opinion] += 1

            return {
                "total_broncos_messages": len(opinions["positive"]) + len(opinions["negative"]) + len(opinions["neutral"]),
                "opinion_distribution": {
                    "positive": len(opinions["positive"]),
                    "negative": len(opinions["negative"]),
                    "neutral": len(opinions["neutral"]),
                },
                "top_positive_opinions": opinions["positive"][:20],
                "top_negative_opinions": opinions["negative"][:20],
                "player_opinions": player_opinions,
            }

        finally:
            session.close()
