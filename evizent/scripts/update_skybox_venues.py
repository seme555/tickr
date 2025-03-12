"""
Update Skybox Venues Workflow

Takes the events without skybox event ids and populates the database with skybox venue ids where they aren't there
and creates a csv of event matches based on venue and date matches for manual review.
"""

import csv
import logging
from datetime import datetime
from pathlib import Path
from evizent.config.logging import configure_logging
from evizent.api.venues import update_skybox_venue_ids
from evizent.integrations.skybox import create_event_matches_csv

SCRIPT_NAME = "skybox_events"


def update_skybox_venues():
    """
    Updates skybox venues and creates a csv of event matches for manual review.

    This workflow:
    1. Updates skybox venue IDs in the database
    2. Creates a CSV of event matches based on venue and date matches for manual review
    """
    logging.info("Starting update_skybox_venues workflow")

    # Step 1: Update skybox venue IDs
    logging.info("Updating skybox venue IDs")
    conflicts = update_skybox_venue_ids()
    logging.info(f"Found {len(conflicts)} venue conflicts")

    # Save conflicts to CSV
    if conflicts:
        create_venue_conflicts_csv(conflicts)

    # Step 2: Create event matches CSV for manual review
    logging.info("Creating event matches CSV")
    create_event_matches_csv()

    logging.info("Completed update_skybox_venues workflow")


def create_venue_conflicts_csv(conflicts):
    # Create timestamp for filename
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    # Create logs directory with script-specific subdirectory
    log_dir = Path(f"logs/{SCRIPT_NAME}")
    log_dir.mkdir(exist_ok=True, parents=True)

    # Full path to the conflicts CSV file
    csv_path = log_dir / f"venue_conflicts_{timestamp}.csv"

    with open(csv_path, "w") as f:
        writer = csv.writer(f)
        writer.writerow(["venue_id", "venue_name", "skybox_venue_ids", "event_count"])
        for conflict in conflicts:
            venue_id = conflict["venue_id"]
            # Extract unique skybox venue IDs
            skybox_venue_ids = set(event["venue"]["id"] for event in conflict["events"])
            # Extract venue name from first event
            venue_name = conflict["events"][0]["venue"]["name"] if conflict["events"] else "Unknown"
            writer.writerow(
                [
                    venue_id,
                    venue_name,
                    ", ".join(map(str, skybox_venue_ids)),
                    len(conflict["events"]),
                ]
            )

    logging.info(f"Venue conflicts saved to {csv_path}")


if __name__ == "__main__":
    configure_logging("update_skybox_venues")
    update_skybox_venues()
