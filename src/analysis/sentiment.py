"""Sentiment analysis module for chat messages."""

from __future__ import annotations

import logging
from typing import Optional

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from src.database import DatabaseManager, ChatMessage

logger = logging.getLogger(__name__)


class SentimentAnalyzer:
    """Analyzes sentiment of chat messages."""

    def __init__(self, db_manager: DatabaseManager, min_message_length: int = 4):
        self.db = db_manager
        self.min_length = min_message_length
        self.analyzer = SentimentIntensityAnalyzer()

    def analyze_message(self, message: str) -> dict:
        """Analyze sentiment of a single message.

        Returns:
            Dict with compound, positive, neutral, negative scores.
        """
        if len(message) < self.min_length:
            return {"compound": 0.0, "positive": 0.0, "neutral": 1.0, "negative": 0.0}

        return self.analyzer.polarity_scores(message)

    def classify_sentiment(self, scores: dict) -> str:
        """Classify sentiment based on compound score.

        Args:
            scores: Dict from analyze_message().

        Returns:
            'positive', 'negative', or 'neutral'
        """
        compound = scores["compound"]
        if compound >= 0.05:
            return "positive"
        elif compound <= -0.05:
            return "negative"
        else:
            return "neutral"

    def analyze_vod_sentiment(self, vod_id: str) -> dict:
        """Analyze sentiment for all messages in a VOD.

        Returns:
            Dict with aggregated sentiment stats.
        """
        session = self.db.get_session()
        try:
            messages = (
                session.query(ChatMessage)
                .filter(ChatMessage.vod_id == vod_id)
                .all()
            )

            if not messages:
                return {"count": 0, "mean": 0.0, "std": 0.0, "distribution": {}}

            scores = []
            distribution = {"positive": 0, "neutral": 0, "negative": 0}

            for msg in messages:
                if len(msg.message) < self.min_length:
                    continue

                score = self.analyze_message(msg.message)
                scores.append(score["compound"])
                classification = self.classify_sentiment(score)
                distribution[classification] += 1

            mean_score = sum(scores) / len(scores) if scores else 0.0
            variance = (
                sum((s - mean_score) ** 2 for s in scores) / len(scores)
                if scores
                else 0.0
            )
            std_score = variance ** 0.5

            return {
                "count": len(scores),
                "mean": round(mean_score, 4),
                "std": round(std_score, 4),
                "distribution": distribution,
                "positive_pct": round(distribution["positive"] / len(scores) * 100, 2) if scores else 0,
                "negative_pct": round(distribution["negative"] / len(scores) * 100, 2) if scores else 0,
            }

        finally:
            session.close()

    def update_chatter_sentiment(self) -> None:
        """Update sentiment scores in chatter profiles."""
        session = self.db.get_session()
        try:
            from src.database import ChatterProfile

            profiles = session.query(ChatterProfile).all()

            for profile in profiles:
                # Get all messages from this chatter
                messages = (
                    session.query(ChatMessage)
                    .join(ChatMessage.vod)
                    .all()
                )

                scores = []
                for msg in messages:
                    if len(msg.message) >= self.min_length:
                        score = self.analyze_message(msg.message)
                        scores.append(score["compound"])

                if scores:
                    mean = sum(scores) / len(scores)
                    variance = (
                        sum((s - mean) ** 2 for s in scores) / len(scores)
                    )
                    std = variance ** 0.5

                    profile.sentiment_score = round(mean, 4)
                    profile.sentiment_std = round(std, 4)

            session.commit()
            logger.info("Updated chatter sentiment scores")

        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
