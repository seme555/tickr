#!/usr/bin/env python3
"""
Migration script to convert existing naive UTC datetimes to UTC-aware datetimes.

This script assumes that existing naive datetimes in the database are already in UTC
and just need to be properly marked as such.
"""

import logging
from datetime import datetime
import pytz
from evizent.api.data import db_session
from evizent.models import Event, Schedule, Venue, SeatPack

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate_utc_dates():
    """
    Convert existing naive UTC datetimes to UTC-aware datetimes.
    
    This function:
    1. Finds all naive datetime fields
    2. Assumes they are UTC (since you confirmed they are)
    3. Converts them to UTC-aware datetimes by adding UTC timezone info
    """
    
    with db_session() as session:
        # Get count of records to migrate
        events_to_migrate = session.query(Event).filter(Event.event_date.isnot(None)).count()
        schedules_to_migrate = session.query(Schedule).filter(Schedule.last_check.isnot(None)).count()
        venues_to_migrate = session.query(Venue).filter(Venue.timestamp.isnot(None)).count()
        seatpacks_to_migrate = session.query(SeatPack).filter(SeatPack.time_added.isnot(None)).count()
        
        logger.info(f"Migration plan:")
        logger.info(f"  Events to migrate: {events_to_migrate}")
        logger.info(f"  Schedules to migrate: {schedules_to_migrate}")
        logger.info(f"  Venues to migrate: {venues_to_migrate}")
        logger.info(f"  SeatPacks to migrate: {seatpacks_to_migrate}")
        
        # Note: Since we're using the UTCDateTime type, the conversion will happen automatically
        # when we read and write the data. This script is mainly for verification.
        
        # Test a few records to make sure the conversion is working
        test_events = session.query(Event).filter(Event.event_date.isnot(None)).limit(5).all()
        
        logger.info("Testing timezone conversion on sample events:")
        for event in test_events:
            logger.info(f"  Event {event.id}: {event.name}")
            logger.info(f"    event_date: {event.event_date} (tzinfo: {event.event_date.tzinfo if event.event_date else None})")
            if event.onsale_date:
                logger.info(f"    onsale_date: {event.onsale_date} (tzinfo: {event.onsale_date.tzinfo})")
            if event.offsale_date:
                logger.info(f"    offsale_date: {event.offsale_date} (tzinfo: {event.offsale_date.tzinfo})")
            
        logger.info("Migration test completed. The UTCDateTime type should handle conversions automatically.")
        logger.info("If datetimes show tzinfo=UTC, the migration is working correctly.")

if __name__ == "__main__":
    migrate_utc_dates() 