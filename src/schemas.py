"""Pydantic models for validation and configuration."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TwitchVOD(BaseModel):
    """Represents a Twitch VOD (Video on Demand)."""
    id: str
    title: str
    duration: int  # seconds
    published_at: str  # ISO 8601
    url: str
    viewed_count: int = 0
    thumbnail_url: Optional[str] = None


class TwitchChatMessage(BaseModel):
    """Represents a single Twitch chat message."""
    timestamp: str  # ISO 8601
    timestamp_epoch: float
    username: str
    message: str
    badges: list[str] = Field(default_factory=list)
    color: Optional[str] = None
    user_id: Optional[str] = None
    message_type: str = "message"  # message, subscription, raid, etc.
    raw_line: Optional[str] = None


class YouTubeChatMessage(BaseModel):
    """Represents a single YouTube chat message."""
    timestamp: str  # ISO 8601
    timestamp_epoch: float
    username: str
    message: str
    type: str = "message"  # message, super_chat, super_sticker, membership
    super_chat_amount: Optional[float] = None
    super_chat_color: Optional[str] = None
    raw_line: Optional[str] = None


class KickChatMessage(BaseModel):
    """Represents a single Kick chat message."""
    timestamp: str  # ISO 8601
    timestamp_epoch: float
    username: str
    message: str
    color: Optional[str] = None
    badges: list[str] = Field(default_factory=list)
    raw_line: Optional[str] = None


class ChatterProfile(BaseModel):
    """Computed profile for a unique chatter."""
    username: str
    platform: str
    total_messages: int = 0
    unique_vods: int = 0
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    avg_messages_per_session: float = 0.0
    avg_message_length: float = 0.0
    top_badges: list[str] = Field(default_factory=list)
    active_days: dict[str, int] = Field(default_factory=dict)
    active_hours: dict[str, int] = Field(default_factory=dict)
    sentiment_score: float = 0.0
    sentiment_std: float = 0.0
    sports_mention_count: int = 0
    sports_opinion_summary: str = ""
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class VODSummary(BaseModel):
    """Aggregated stats for a single VOD."""
    vod_id: str
    platform: str
    channel: str
    total_messages: int = 0
    unique_chatters: int = 0
    messages_per_minute: float = 0.0
    top_chatter: str = ""
    top_chatter_count: int = 0
    avg_message_length: float = 0.0
    sentiment_mean: float = 0.0
    sentiment_std: float = 0.0
