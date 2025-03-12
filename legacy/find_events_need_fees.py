#!/usr/bin/env python3
"""
Script to find events that are missing fee information in the event_fees table.
Prints out tickets_event_id, org_id, and agency for each event that needs fees.
"""

import logging
import os
from typing import List, Dict
from sqlalchemy import not_
from dotenv import load_dotenv

from evizent.api.data import db_session
from evizent.models import Event, EventFees, Schedule

# Load environment variables from .env file
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def find_events_needing_fees() -> List[Dict]:
    """
    Find all events that don't have corresponding entries in the event_fees table.
    Returns a list of dictionaries containing tickets_event_id, org_id, and agency.
    """
    with db_session() as session:
        # Query for events that don't have corresponding event_fees entries
        events = (
            session.query(Event.tickets_event_id, Schedule.org_id, Schedule.agency)
            .join(Schedule, Event.schedule_id == Schedule.id)
            .outerjoin(EventFees, Event.id == EventFees.event_id)
            .filter(EventFees.event_id.is_(None))
            .filter(Event.skybox_event_id.isnot(None))  # Only include events with skybox_event_id
            .all()
        )
        
        return [
            {
                "tickets_event_id": event.tickets_event_id,
                "org_id": event.org_id,
                "agency": event.agency
            }
            for event in events
        ]

def main():
    """Main function to run the script"""
    logger.info("Finding events that need fee information...")
    
    events = find_events_needing_fees()
    
    if not events:
        logger.info("No events found missing fee information.")
        return
        
    logger.info(f"Found {len(events)} events missing fee information:")
    for event in events:
        logger.info(f"tickets_event_id: {event['tickets_event_id']}, org_id: {event['org_id']}, agency: {event['agency']}")
        logger.info(f"https://mvp.tickets.com/?agency={event['agency']}&orgid={event['org_id']}&pid={event['tickets_event_id']}#/event/{event['tickets_event_id']}")

if __name__ == "__main__":
    main() 