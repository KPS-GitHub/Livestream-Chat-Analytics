"""SQLAlchemy database models and connection management."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    ForeignKey,
    Index,
    create_engine,
    inspect,
    text,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
)

from dotenv import load_dotenv
import os

load_dotenv()


class Base(DeclarativeBase):
    pass


class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform: Mapped[str] = mapped_column(String, nullable=False)
    channel_name: Mapped[str] = mapped_column(String, nullable=False)
    channel_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    added_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )

    vod_metadata = relationship("VODMetadata", back_populates="channel")

    def __repr__(self) -> str:
        return f"<Channel(platform={self.platform}, name={self.channel_name})>"


class VODMetadata(Base):
    __tablename__ = "vod_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform: Mapped[str] = mapped_column(String, nullable=False)
    vod_id: Mapped[str] = mapped_column(String, nullable=False)
    channel_id: Mapped[int] = mapped_column(ForeignKey("channels.id"))
    title: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    published_at: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    viewed_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )

    channel = relationship("Channel", back_populates="vod_metadata")
    chat_messages = relationship("ChatMessage", back_populates="vod")
    vod_summary = relationship("VODSummary", back_populates="vod", uselist=False)

    __table_args__ = ()

    def __repr__(self) -> str:
        title_preview = self.title[:30] + '...' if self.title else 'None'
        return f"<VOD(id={self.vod_id}, title={title_preview})>"


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vod_id: Mapped[int] = mapped_column(ForeignKey("vod_metadata.id"))
    timestamp: Mapped[str] = mapped_column(String, nullable=False)
    timestamp_epoch: Mapped[float] = mapped_column(Float, nullable=False)
    username: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    badges: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON string
    color: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    user_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    message_type: Mapped[str] = mapped_column(String, default="message")
    raw_line: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )

    vod = relationship("VODMetadata", back_populates="chat_messages")

    def get_badges(self) -> list[str]:
        """Parse badges from JSON string."""
        if self.badges:
            try:
                return json.loads(self.badges)
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    def __repr__(self) -> str:
        return f"<ChatMessage(user={self.username}, ts={self.timestamp})>"


class ChatterProfile(Base):
    __tablename__ = "chatter_profiles"

    username: Mapped[str] = mapped_column(String, primary_key=True)
    platform: Mapped[str] = mapped_column(String, nullable=True)
    total_messages: Mapped[int] = mapped_column(Integer, default=0)
    unique_vods: Mapped[int] = mapped_column(Integer, default=0)
    first_seen: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    last_seen: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    avg_messages_per_session: Mapped[float] = mapped_column(Float, default=0.0)
    avg_message_length: Mapped[float] = mapped_column(Float, default=0.0)
    top_badges: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    active_days: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    active_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    sentiment_std: Mapped[float] = mapped_column(Float, default=0.0)
    sports_mention_count: Mapped[int] = mapped_column(Integer, default=0)
    sports_opinion_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )
    updated_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )

    def get_top_badges(self) -> list[str]:
        if self.top_badges:
            try:
                return json.loads(self.top_badges)
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    def get_active_days(self) -> dict[str, int]:
        if self.active_days:
            try:
                return json.loads(self.active_days)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def get_active_hours(self) -> dict[str, int]:
        if self.active_hours:
            try:
                return json.loads(self.active_hours)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}


class VODSummary(Base):
    __tablename__ = "vod_summaries"

    vod_id: Mapped[int] = mapped_column(Integer, ForeignKey("vod_metadata.id"), primary_key=True)
    total_messages: Mapped[int] = mapped_column(Integer, default=0)
    unique_chatters: Mapped[int] = mapped_column(Integer, default=0)
    messages_per_minute: Mapped[float] = mapped_column(Float, default=0.0)
    top_chatter: Mapped[str] = mapped_column(String, default="")
    top_chatter_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_message_length: Mapped[float] = mapped_column(Float, default=0.0)
    sentiment_mean: Mapped[float] = mapped_column(Float, default=0.0)
    sentiment_std: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[str] = mapped_column(
        String, default=lambda: datetime.utcnow().isoformat()
    )

    vod = relationship("VODMetadata", back_populates="vod_summary")


class SportsTopic(Base):
    __tablename__ = "sports_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String, nullable=False)  # nfl, nba, nhl, mlb, college
    team: Mapped[str] = mapped_column(String, nullable=False)
    player: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    keywords: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON


# Indexes
Index("idx_messages_vod", ChatMessage.vod_id)
Index("idx_messages_timestamp", ChatMessage.timestamp)
Index("idx_messages_username", ChatMessage.username)
Index("idx_vod_platform", VODMetadata.platform, VODMetadata.vod_id)
Index("idx_vod_channel", VODMetadata.channel_id)


class DatabaseManager:
    """Manages SQLAlchemy engine, session, and schema creation."""

    def __init__(self, database_url: Optional[str] = None):
        if database_url is None:
            database_url = os.getenv(
                "DATABASE_URL", "sqlite:///data/chat_analytics.db"
            )
        self.database_url = database_url
        self.engine = create_engine(database_url, echo=False)
        self.Session = sessionmaker(bind=self.engine)

    def create_tables(self) -> None:
        """Create all tables defined in the models."""
        Base.metadata.create_all(self.engine)

    def get_session(self):
        """Return a new database session."""
        return self.Session()

    def get_all_channels(self) -> list[Channel]:
        """Get all channels in the database."""
        session = self.get_session()
        try:
            return session.query(Channel).all()
        finally:
            session.close()

    def get_channel_by_name(self, platform: str, name: str) -> Optional[Channel]:
        """Get a channel by platform and name."""
        session = self.get_session()
        try:
            return (
                session.query(Channel)
                .filter(Channel.platform == platform, Channel.channel_name == name)
                .first()
            )
        finally:
            session.close()

    def add_channel(self, platform: str, name: str, url: Optional[str] = None) -> Channel:
        """Add a channel to the database. Returns the channel if new or existing."""
        existing = self.get_channel_by_name(platform, name)
        if existing:
            return existing

        session = self.get_session()
        try:
            channel = Channel(platform=platform, channel_name=name, channel_url=url)
            session.add(channel)
            session.commit()
            session.refresh(channel)
            return channel
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_vod_count(self, channel_id: Optional[int] = None) -> int:
        """Get count of VODs, optionally filtered by channel."""
        session = self.get_session()
        try:
            query = session.query(VODMetadata)
            if channel_id:
                query = query.filter(VODMetadata.channel_id == channel_id)
            return query.count()
        finally:
            session.close()

    def get_total_messages(self) -> int:
        """Get total message count across all VODs."""
        session = self.get_session()
        try:
            return session.query(ChatMessage).count()
        finally:
            session.close()

    def store_vod_metadata(
        self,
        vod_id: str,
        platform: str,
        channel_id: int,
        metadata: dict,
    ) -> VODMetadata:
        """Store or update VOD metadata in the database."""
        session = self.get_session()
        try:
            # Check if VOD already exists
            existing = (
                session.query(VODMetadata)
                .filter(VODMetadata.platform == platform, VODMetadata.vod_id == vod_id)
                .first()
            )

            if existing:
                # Update existing VOD
                existing.title = metadata.get("title") or existing.title
                existing.url = metadata.get("url") or existing.url
                existing.duration_seconds = metadata.get("duration") or existing.duration_seconds
                existing.published_at = metadata.get("published_at") or existing.published_at
                existing.viewed_count = metadata.get("viewed_count") or existing.viewed_count
            else:
                # Insert new VOD
                vod = VODMetadata(
                    platform=platform,
                    vod_id=vod_id,
                    channel_id=channel_id,
                    title=metadata.get("title"),
                    url=metadata.get("url"),
                    duration_seconds=metadata.get("duration"),
                    published_at=metadata.get("published_at"),
                    viewed_count=metadata.get("viewed_count"),
                )
                session.add(vod)

            session.commit()
            return existing if existing else session.query(VODMetadata).filter_by(vod_id=vod_id).first()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def store_chat_messages(
        self,
        vod_id: str,
        messages: list,
    ) -> int:
        """Store chat messages for a VOD. Returns count of stored messages."""
        # Get the VOD's internal ID
        session = self.get_session()
        try:
            vod = (
                session.query(VODMetadata)
                .filter(VODMetadata.vod_id == vod_id)
                .first()
            )
            if not vod:
                raise ValueError(f"VOD {vod_id} not found in database")

            stored = 0
            for msg in messages:
                # Convert Pydantic model to dict
                if hasattr(msg, "model_dump"):
                    msg_dict = msg.model_dump()
                elif hasattr(msg, "dict"):
                    msg_dict = msg.dict()
                else:
                    msg_dict = msg

                # Convert badges list to JSON string
                badges = msg_dict.get("badges", [])
                if isinstance(badges, list):
                    badges = json.dumps(badges)

                chat_msg = ChatMessage(
                    vod_id=vod.id,
                    timestamp=msg_dict.get("timestamp"),
                    timestamp_epoch=msg_dict.get("timestamp_epoch"),
                    username=msg_dict.get("username"),
                    message=msg_dict.get("message"),
                    badges=badges,
                    color=msg_dict.get("color"),
                    user_id=msg_dict.get("user_id"),
                    message_type=msg_dict.get("message_type", "message"),
                    raw_line=msg_dict.get("raw_line"),
                )
                session.add(chat_msg)
                stored += 1

            session.commit()
            logger.info(f"Stored {stored} messages for VOD {vod_id}")
            return stored
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        """Close the engine."""
        self.engine.dispose()
