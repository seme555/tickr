#!/usr/bin/env python3
"""
Script to add a single event and its corresponding schedule to the database.
"""

import logging
import argparse
from datetime import datetime
from dotenv import load_dotenv

from evizent.api.data import db_session
from evizent.models import Event, Schedule

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def add_event_and_schedule(
    tickets_event_id: int,
    agency: str,
    org_id: int,
    subdomain: str,
    name: str,
    event_date: datetime,
    skybox_event_id: int = None,
    venue_id: int = None
) -> None:
    """
    Add a single event and its schedule to the database.
    
    Args:
        tickets_event_id: The tickets.com event ID
        agency: The agency name (e.g., 'tickets')
        org_id: The organization ID
        subdomain: The subdomain (e.g., 'mlb', 'mpv')
        name: The event name
        event_date: The event date and time
        skybox_event_id: Optional Skybox event ID
        venue_id: Optional venue ID
    """
    with db_session() as session:
        # First, create or get the schedule
        schedule = (
            session.query(Schedule)
            .filter_by(agency=agency, org_id=org_id)
            .first()
        )
        
        if not schedule:
            schedule = Schedule(
                agency=agency,
                org_id=org_id,
                subdomain=subdomain,
                active=True,
                last_check=datetime.now()
            )
            session.add(schedule)
            session.flush()  # Get the schedule ID
            logger.info(f"Created new schedule: agency={agency}, org_id={org_id}")
        
        # Create the event
        event = Event(
            tickets_event_id=tickets_event_id,
            skybox_event_id=skybox_event_id,
            name=name,
            event_date=event_date,
            venue_id=venue_id,
            schedule_id=schedule.id,
            status='scheduled'  # Default status
        )
        
        session.add(event)
        session.commit()
        
        logger.info(f"Added event: {name} (tickets_event_id={tickets_event_id}, skybox_event_id={skybox_event_id})")

def main():
    """Main function to parse arguments and add the event"""
    parser = argparse.ArgumentParser(description='Add a single event and schedule to the database')
    
    parser.add_argument('--tickets-event-id', type=int, required=True, help='Tickets.com event ID')
    parser.add_argument('--skybox-event-id', type=int, help='Optional Skybox event ID')
    parser.add_argument('--agency', type=str, required=True, help='Agency name (e.g., tickets)')
    parser.add_argument('--org-id', type=int, required=True, help='Organization ID')
    parser.add_argument('--subdomain', type=str, required=True, help='Subdomain (e.g., mlb, mpv)')
    parser.add_argument('--name', type=str, required=True, help='Event name')
    parser.add_argument('--event-date', type=str, required=True, help='Event date (YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('--venue-id', type=int, help='Optional venue ID')
    
    args = parser.parse_args()
    
    # Parse the event date
    try:
        event_date = datetime.strptime(args.event_date, '%Y-%m-%d %H:%M:%S')
    except ValueError:
        logger.error("Invalid date format. Please use YYYY-MM-DD HH:MM:SS")
        return
    
    add_event_and_schedule(
        tickets_event_id=args.tickets_event_id,
        skybox_event_id=args.skybox_event_id,
        agency=args.agency,
        org_id=args.org_id,
        subdomain=args.subdomain,
        name=args.name,
        event_date=event_date,
        venue_id=args.venue_id
    )

if __name__ == "__main__":
    main() 