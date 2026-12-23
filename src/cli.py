"""CLI entry point for livestream-chat-analytics."""

from __future__ import annotations

import click
import logging
import os
import sys
from rich.console import Console
from rich.table import Table

from src.harvester import ChatHarvester
from src.database import DatabaseManager
from src.analysis.chatter_profiles import ChatterProfileAnalyzer
from src.analysis.sentiment import SentimentAnalyzer
from src.analysis.sports_topics import SportsTopicDetector
from src.analysis.temporal import TemporalAnalyzer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("lca")

console = Console()


def load_config():
    """Load configuration from settings.yaml."""
    import yaml
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "settings.yaml")
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    return {}


@click.group()
@click.version_option("0.1.0")
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging.")
def cli(verbose):
    """Livestream Chat Analytics - Harvest and analyze livestream chat data."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)


@cli.command()
@click.argument("channel_name")
@click.option("--platform", "-p", "platform", default="twitch", help="Platform name (twitch, youtube, kick).")
@click.option("--max-vods", "-m", default=180, help="Maximum VODs to harvest.")
@click.option("--output-dir", "-o", default="data/raw", help="Directory for raw chat exports.")
def harvest(channel_name, platform, max_vods, output_dir):
    """Harvest chat data from a channel's VODs.

    CHANNEL_NAME can be a username OR a full VOD URL.
    If a URL is provided, OAuth is not needed.

    Examples:
        lca harvest altitudesr
        lca harvest https://www.twitch.tv/videos/1234567890
    """
    import re

    # Check if channel_name is a URL
    if re.match(r"https?://", channel_name):
        console.print(f"[bold blue]Harvesting VOD from URL: {channel_name}[/bold blue]")
        harvester = ChatHarvester()
        summary = harvester.harvest_vod_from_url(
            platform=platform,
            vod_url=channel_name,
            output_dir=output_dir,
        )

        if summary.get("chat_file"):
            console.print(f"\n[bold green]Harvest Complete![/bold green]")
            console.print(f"  VOD ID: {summary['vod_id']}")
            console.print(f"  Platform: {summary['platform']}")
            console.print(f"  Messages: {summary['message_count']}")
            console.print(f"  Chat file: {summary['chat_file']}")
        else:
            console.print(f"[bold red]Error: {summary.get('error', 'Unknown error')}[/bold red]")
            sys.exit(1)
        return

    # Regular channel harvest (requires OAuth)
    console.print(f"[bold blue]Harvesting chat data from {channel_name} on {platform}...[/bold blue]")
    harvester = ChatHarvester()
    db = DatabaseManager()
    db.create_tables()

    try:
        summary = harvester.harvest_channel(
            platform=platform,
            channel_name=channel_name,
            max_vods=max_vods,
            output_dir=output_dir,
            db_manager=db,
        )

        # Print summary
        console.print(f"\n[bold green]Harvest Complete![/bold green]")
        console.print(f"  Channel: {summary['channel']}")
        console.print(f"  Platform: {summary['platform']}")
        console.print(f"  VODs downloaded: {summary['downloaded']}/{len(summary['vod_ids'])}")
        console.print(f"  Total messages: {summary['total_messages']}")
        if summary['errors']:
            console.print(f"  Errors: {len(summary['errors'])}")
            for error in summary['errors'][:5]:
                console.print(f"    - {error['vod_id']}: {error['error']}")

    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)
    finally:
        db.close()


@cli.command("vod")
@click.argument("vod_url")
@click.option("--platform", "-p", "platform", default="twitch", help="Platform name.")
@click.option("--output-dir", "-o", default="data/raw", help="Directory for raw chat exports.")
def harvest_vod(vod_url, platform, output_dir):
    """Harvest chat from a single VOD URL (no OAuth needed).

    VOD_URL can be a full URL or just the VOD ID.

    Examples:
        lca vod https://www.twitch.tv/videos/1234567890
        lca vod 1234567890
    """
    console.print(f"[bold blue]Harvesting VOD: {vod_url}[/bold blue]")

    harvester = ChatHarvester()

    # Check if input is a URL or just an ID
    import re
    if re.match(r"https?://", vod_url):
        summary = harvester.harvest_vod_from_url(
            platform=platform,
            vod_url=vod_url,
            output_dir=output_dir,
        )
    else:
        # Treat as VOD ID
        summary = harvester.harvest_single_vod(
            platform=platform,
            vod_id=vod_url,
            output_dir=output_dir,
        )

    if summary.get("chat_file"):
        console.print(f"\n[bold green]Harvest Complete![/bold green]")
        console.print(f"  VOD ID: {summary['vod_id']}")
        console.print(f"  Platform: {summary['platform']}")
        console.print(f"  Messages: {summary['message_count']}")
        console.print(f"  Chat file: {summary['chat_file']}")
    else:
        console.print(f"[bold red]Error: {summary.get('error', 'Unknown error')}[/bold red]")
        sys.exit(1)


@cli.command()
@click.argument("channel_name")
@click.option("--platform", "-p", "platform", default="twitch", help="Platform name.")
def profile(channel_name, platform):
    """Compute chatter profiles for a channel."""
    console.print(f"[bold blue]Computing chatter profiles for {channel_name}...[/bold blue]")

    db = DatabaseManager()
    db.create_tables()

    try:
        analyzer = ChatterProfileAnalyzer(db)
        profiles = analyzer.compute_all_profiles()

        # Show top chatters
        table = Table(title=f"Top Chatters for {channel_name}")
        table.add_column("Rank", style="cyan")
        table.add_column("Username", style="green")
        table.add_column("Messages", justify="right", style="yellow")
        table.add_column("VODs", justify="right")
        table.add_column("Avg Msg Length", justify="right")
        table.add_column("Top Day", style="blue")
        table.add_column("Top Hour", justify="right")

        top_chatters = analyzer.get_top_chatters(20)
        for i, profile in enumerate(top_chatters, 1):
            active_days = profile.get_active_days()
            active_hours = profile.get_active_hours()
            top_day = max(active_days, key=active_days.get) if active_days else "N/A"
            top_hour = max(active_hours, key=active_hours.get) if active_hours else "N/A"

            table.add_row(
                str(i),
                profile.username,
                str(profile.total_messages),
                str(profile.unique_vods),
                f"{profile.avg_message_length:.1f}",
                top_day,
                f"{top_hour}:00",
            )

        console.print(table)

    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)
    finally:
        db.close()


@cli.command()
@click.argument("channel_name")
@click.option("--platform", "-p", "platform", default="twitch", help="Platform name.")
def sports(channel_name, platform):
    """Analyze sports topics in chat messages."""
    console.print(f"[bold blue]Analyzing sports topics for {channel_name}...[/bold blue]")

    db = DatabaseManager()
    db.create_tables()

    try:
        detector = SportsTopicDetector(db)
        results = detector.analyze_all_messages()

        console.print("\n[bold green]Sports Topic Analysis[/bold green]")
        console.print(f"  Total messages analyzed: {results['total_messages_analyzed']}")
        console.print(f"  Sports-related messages: {results['sports_message_count']} "
                      f"({results['sports_message_pct']}%)")
        console.print(f"  Sports chatters: {results['sports_chatter_count']}")

        # Topic counts
        console.print("\n[bold]Topic Counts:[/bold]")
        for topic, count in sorted(results['topic_counts'].items(), key=lambda x: x[1], reverse=True):
            console.print(f"  {topic}: {count}")

        # Player mentions
        if results['player_mentions']:
            console.print("\n[bold]Player Mentions:[/bold]")
            for player, count in sorted(results['player_mentions'].items(), key=lambda x: x[1], reverse=True)[:15]:
                console.print(f"  {player}: {count}")

        # Broncos opinion summary
        broncos_opinion = detector.get_broncos_opinion_summary()
        console.print(f"\n[bold]Broncos Opinion Summary:[/bold]")
        console.print(f"  Total Broncos messages: {broncos_opinion['total_broncos_messages']}")
        console.print(f"  Positive: {broncos_opinion['opinion_distribution']['positive']}")
        console.print(f"  Negative: {broncos_opinion['opinion_distribution']['negative']}")
        console.print(f"  Neutral: {broncos_opinion['opinion_distribution']['neutral']}")

    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)
    finally:
        db.close()


@cli.command()
@click.argument("channel_name")
@click.option("--platform", "-p", "platform", default="twitch", help="Platform name.")
def temporal(channel_name, platform):
    """Analyze temporal patterns in chat activity."""
    console.print(f"[bold blue]Analyzing temporal patterns for {channel_name}...[/bold blue]")

    db = DatabaseManager()
    db.create_tables()

    try:
        analyzer = TemporalAnalyzer(db)

        # Messages per hour
        hour_counts = analyzer.get_messages_per_hour()
        console.print("\n[bold]Messages per Hour:[/bold]")
        for hour in sorted(hour_counts.keys()):
            bar = "█" * (hour_counts[hour] // 10)
            console.print(f"  {hour:02d}:00 | {bar} {hour_counts[hour]}")

        # Messages per day
        day_counts = analyzer.get_messages_per_day()
        console.print("\n[bold]Messages per Day:[/bold]")
        for day, count in sorted(day_counts.items(), key=lambda x: x[1], reverse=True):
            bar = "█" * (count // 50)
            console.print(f"  {day:9s} | {bar} {count}")

        # Streamer activity patterns
        streamer_patterns = analyzer.get_streamer_activity_patterns()
        console.print(f"\n[bold]Streamer Activity:[/bold]")
        console.print(f"  Total streams: {streamer_patterns['total_streams']}")
        console.print(f"  Avg start hour: {streamer_patterns['avg_start_hour']}:00")
        console.print(f"  Most common stream day: {streamer_patterns['most_common_stream_day']}")
        console.print(f"  Streams per week: {streamer_patterns['streams_per_week']}")

    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
        sys.exit(1)
    finally:
        db.close()


@cli.command()
def status():
    """Show database status and statistics."""
    db = DatabaseManager()
    db.create_tables()

    try:
        channels = db.get_all_channels()
        vod_count = db.get_vod_count()
        message_count = db.get_total_messages()

        console.print("[bold blue]Database Status[/bold blue]")
        console.print(f"  Channels: {len(channels)}")
        for channel in channels:
            console.print(f"    - {channel.platform}: {channel.channel_name}")
        console.print(f"  VODs: {vod_count}")
        console.print(f"  Messages: {message_count:,}")

    except Exception as e:
        console.print(f"[bold red]Error: {e}[/bold red]")
    finally:
        db.close()


if __name__ == "__main__":
    cli()
