from datetime import datetime
import time
import logging
import traceback
import requests
import os
from requests.exceptions import RequestException
import csv
import pytz

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# Update imports to use the evizent package
from evizent.models import Event, Schedule, Venue
from evizent.integrations.ticketscom.event_xml import EventXMLParser
from evizent.integrations.ticketscom import TicketsComClient
from evizent.integrations import zyte

# Load environment variables
load_dotenv()

# Set up logging directory
current_time = datetime.now()
log_dir = f"logs/{current_time.strftime('%Y%m%d')}"
os.makedirs(log_dir, exist_ok=True)
log_filename = f'{log_dir}/schedule_{current_time.strftime("%H%M%S")}.log'

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(log_filename), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

def process_schedule_data(schedule_data, session):
    """Process schedule data and add new events to the database."""
    for event in schedule_data:
        event_id = event.get('tickets_event_id')
        if not event_id:
            logger.warning(f"No event ID found for {event['name']}")
            continue
        # Get the schedule
        schedule = session.query(Schedule).filter_by(
                agency=event['agency'],
                org_id=event['org_id']
            ).first()

        if not schedule:
            logger.warning(f"No schedule found for {event['agency']}")
            
        # Parse datetime strings into Python datetime objects
        event_date = datetime.fromisoformat(event['event_date'].replace('Z', '+00:00'))
        onsale_date = datetime.fromisoformat(event['onsale_date'].replace('Z', '+00:00'))
        offsale_date = datetime.fromisoformat(event['offsale_date'].replace('Z', '+00:00'))

        # Check if event already exists
        existing_event = session.query(Event).filter_by(tickets_event_id=event_id).first()
        
        if not existing_event:
            logging.info(f"Adding new event: {event['name']}")
            new_event = Event(
                tickets_event_id=event_id,
                name=event.get('name'),
                publicSynopsis=event.get('publicSynopsis'),
                event_date=event_date,
                onsale_date=onsale_date,
                offsale_date=offsale_date,
                schedule_id=schedule.id if schedule else None,
                status='scheduled' #determines if the event will be monitored or not
            )
            session.add(new_event)
            try:
                session.commit()
            except Exception as e:
                logging.error(f"Error saving event {event_id}: {str(e)}")
                logging.error(f"Full traceback: {traceback.format_exc()}")
                session.rollback()
        else:
            logging.info(f"Updating existing event: {event['name']}")
            # Update existing event with new information
            existing_event.name = event.get('name')
            existing_event.publicSynopsis = event.get('publicSynopsis')
            existing_event.event_date = event_date
            existing_event.onsale_date = onsale_date 
            existing_event.offsale_date = offsale_date
            existing_event.schedule_id = schedule.id if schedule else None
            existing_event.status = 'scheduled'
            
            try:
                session.commit()
            except Exception as e:
                logging.error(f"Error updating event {event_id}: {str(e)}")
                logging.error(f"Full traceback: {traceback.format_exc()}")
                session.rollback()

def process_schedule_list(engine, agency_org_ids):
    all_schedule_data = []
    
    with Session(engine) as session:
        # Get existing schedules
        schedules = {}
        for agency, org_id in agency_org_ids:
            schedule = session.query(Schedule).filter_by(agency=agency).first()
            if not schedule:
                schedule = Schedule(agency=agency)
                session.add(schedule)
                session.commit()
            schedules[agency] = schedule
            
        # Now fetch events for each schedule
        client = TicketsComClient()
        for agency, org_id in agency_org_ids:
            try:
                schedule = schedules[agency]
                events = client.get_scheduled_events(agency, org_id)
                logger.info(f"Raw API response for {agency}: {events}")
                
                # Create schedule data with the events list
                schedule_data = {
                    'eventSchedule': {
                        'events': events
                    }
                }
                all_schedule_data.append(schedule_data)
                process_schedule_data(schedule_data['eventSchedule']['events'], session)
                
            except Exception as e:
                logger.error(f"Error processing schedule for {agency}: {e}")
                logger.error(f"Full traceback: {traceback.format_exc()}")
                continue
                
    return all_schedule_data

def update_events_from_schedules(engine):
    '''this function runs periodically and gets all the new events from the schedules in the database
    new events are added to a new_events.csv file to be reviewed by a human. 
    Ideally with an email alerting the user that there are new events to review'''
    pass


if __name__ == "__main__":   
    # Use absolute path for database
    database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"
    engine = create_engine(database_uri)
   
    # initially populate the database with the following agencies
    agency_org_ids = [('FSCV_SNG_MPV',45429), ('LKLD_PLAGENCY_MPV',39189)]
    process_schedule_list(engine, agency_org_ids)

    # subsequently run update_events_from_schedules(engine) to get new events from the schedules in the database 

