#!/usr/bin/env python3

import os
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

# Now import other modules
import argparse
import logging
from evizent.api.seats import sync_event_seat_maps
from evizent.models import Event, Schedule
from evizent.api.data import db_session
from sqlalchemy import select

def main():
    # Set up logging
    logging.basicConfig(level=logging.INFO)

    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Sync seats for a given event')
    parser.add_argument('event_id', type=int, help='The event ID to sync')
    args = parser.parse_args()

    # Get event info from database
    with db_session() as session:
        # Use modern SQLAlchemy 2.0 style query
        stmt = select(Event).join(Schedule).where(Event.id == args.event_id)
        event = session.execute(stmt).scalar_one_or_none()
        
        if not event:
            logging.error(f"Event {args.event_id} not found")
            return

        if not event.schedule:
            logging.error(f"Event {args.event_id} has no associated schedule")
            return

        # Create EventInfo dictionary
        event_info = {
            "tickets_event_id": event.tickets_event_id,
            "venue_id": event.venue_id,
            "seat_map_ids": [sm.seatmap_id for sm in event.seatmaps],
            "agency": event.schedule.agency,  # Get agency from schedule
            "org_id": event.schedule.org_id,  # Get org_id from schedule
            "subdomain": event.schedule.subdomain  # Get subdomain from schedule
        }

        logging.info(f"Syncing seats for event {args.event_id}")
        logging.info(f"Event info: {event_info}")

    # Call sync_event_seat_maps
    try:
        sync_event_seat_maps(event_info)
        logging.info(f"Successfully synced seats for event {args.event_id}")
    except Exception as e:
        logging.error(f"Error syncing seats for event {args.event_id}: {str(e)}")

if __name__ == "__main__":
    main() 