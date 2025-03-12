from .data import db_session
from evizent.models import Venue
from evizent.integrations.skybox import SkyboxClient
import logging
from sqlalchemy import or_
import json
import os
from datetime import datetime

# Configure logging to use the same logger as the calling function
logger = logging.getLogger(__name__)

def update_skybox_venue_ids():
    """
    Sync venues with skybox.

    Returns a list of conflicts where we could not match because there were multiple
    possibilities in skybox:

    {
      "venue_id": <database venue id>,
      "events": [
        <list of events returned by skybox>
      ]
    }
    """
    # Initialize client with longer timeout and more retries
    client = SkyboxClient(timeout=30, max_retries=3)
    conflicts = []
    updated_count = 0
    skipped_count = 0
    error_count = 0

    with db_session() as session:
        venues = session.query(Venue).filter(or_(Venue.skybox_venue_id.is_(None), Venue.skybox_venue_id == 0)).all()
        logger.info(f"Found {len(venues)} venues that need skybox_venue_id updates")

        for venue in venues:
            logger.info(f"Processing venue {venue.id}: {venue.name}, {venue.city}")
            
            events = client.search_events(
                venue_name=_short_name(venue.name), venue_city=venue.city
            )
            # Save events to JSON for debugging and verification
            if events:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                venue_slug = venue.name.lower().replace(" ", "_").replace("/", "_")
                filename = f"data/venue_events_{venue_slug}_{timestamp}.json"
                
                # Create data directory if it doesn't exist
                os.makedirs("data", exist_ok=True)
                
                with open(filename, "w") as f:
                    json.dump(events, f, indent=2, default=str)
                
                logger.info(f"Saved {len(events)} events to {filename}")

            if not events:
                logger.warning(f"No events found for venue {venue.name}, {venue.city}")
                skipped_count += 1
                continue

            skybox_venue_ids = set(event["venue"]["id"] for event in events)
            if len(skybox_venue_ids) == 1:
                skybox_venue_id = events[0]["venue"]["id"]
                skybox_venue_name = events[0]["venue"]["name"]
                
                # Store previous value for logging
                previous_id = venue.skybox_venue_id
                
                # Update the venue
                venue.skybox_venue_id = skybox_venue_id
                
                logger.info(f"Updated venue {venue.id}: {venue.name} - skybox_venue_id changed from {previous_id} to {skybox_venue_id} ({skybox_venue_name})")
                updated_count += 1
            else:
                logger.warning(f"Found multiple potential skybox venue IDs for {venue.name}: {skybox_venue_ids}")
                conflicts.append({"venue_id": venue.id, "events": events, "skybox_venue_ids": skybox_venue_ids})
                skipped_count += 1

        # The session.commit() is now handled automatically by the db_session context manager
        logger.info(f"Skybox venue ID update complete: {updated_count} venues updated, {skipped_count} skipped, {len(conflicts)} conflicts")

    return conflicts


def _short_name(name: str):
    words = name.split()
    return " ".join(words[:3])
