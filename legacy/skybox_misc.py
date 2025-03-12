'''
Functions to get tickets.com event and venue ids and save the matches to files so 
they can be verified by hand
'''

#TODO: replace this with however we store the credentials
#from skybox_credentials import SKYBOX_API_CREDENTIALS
import sys
import os
from pathlib import Path

# Add the parent directory (airbyte-airflow-pipeline) to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Now we can import from plugins
from plugins.database.models import Database, Section, SeatPack, Seat, Event, Schedule, Venue

# Get the absolute path to the database
AIRFLOW_HOME = Path('/opt/airflow')  # or however you define your base path
#DB_PATH = AIRFLOW_HOME / 'plugins/database/tickets.db'
DB_PATH ='tickets.db'

#from plugins.constants import *

#TODO: eliminate this dependency
from joe_plugins.skybox_credentials import SKYBOX_API_CREDENTIALS
'''
import skybox_openapi_client
from skybox_openapi_client.api import events_api
from skybox_openapi_client.configuration import Configuration
from skybox_openapi_client.models import Event
'''
from datetime import datetime, timedelta
import requests
import json
import logging
from typing import Dict, List, Optional
from urllib.parse import quote
import csv
import dateutil.parser

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SkyboxDirectClient:
    def __init__(self):
        self.base_url = "https://skybox.vividseats.com/services/event-catalog/search"
        # Load credentials from skybox_credentials.py
        #from skybox_credentials import SKYBOX_API_CREDENTIALS
        self.headers = {
            'accept': 'application/json',
            'X-Application-Token': SKYBOX_API_CREDENTIALS["application_token"],
            'X-Api-Token': SKYBOX_API_CREDENTIALS["authorization_token"],
            'X-Account': SKYBOX_API_CREDENTIALS["account_id"]
        }

    def search_events(self, 
                     venue_name: str,
                     venue_city: str,
                     start_date: Optional[datetime] = None,
                     end_date: Optional[datetime] = None) -> List[Dict]:
        """
        Search events using direct API call
        """
        try:
            # Set default date range if not provided
            if not start_date:
                start_date = datetime.now()
            if not end_date:
                end_date = start_date + timedelta(days=365)

            # Format dates as YYYY-MM-DD
            start_date_str = start_date.strftime('%Y-%m-%d')
            end_date_str = end_date.strftime('%Y-%m-%d')

            # URL encode the venue name
            venue_encoded = quote(venue_name)
            city_encoded = quote(venue_city)

            # Construct the URL
            url = f"{self.base_url}?venue={venue_encoded}&city={city_encoded}&eventDateFrom={start_date_str}&eventDateTo={end_date_str}"
            
            logger.info(f"Making request to: {url}")

            # Make the request
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                events = response.json()
                logger.info(f"Found {len(events['rows'])} events")
                return events
            else:
                logger.error(f"Error {response.status_code}: {response.text}")
                return []

        except Exception as e:
            logger.error(f"Error searching events: {e}")
            return []
        
    def search_events_by_venue_id(self, 
                     venue_id: int,
                     start_date: Optional[datetime] = None,
                     end_date: Optional[datetime] = None) -> List[Dict]:
        """
        Search events using direct API call
        """
        try:
            # Set default date range if not provided
            if not start_date:
                start_date = datetime.now()
            if not end_date:
                end_date = start_date + timedelta(days=365)

            # Format dates as YYYY-MM-DD
            start_date_str = start_date.strftime('%Y-%m-%d')
            end_date_str = end_date.strftime('%Y-%m-%d')

            # URL encode the venue name
            venue_encoded = quote(venue_id)

            # Construct the URL
            url = f"{self.base_url}?venueId={venue_encoded}&eventDateFrom={start_date_str}&eventDateTo={end_date_str}"
            
            logger.info(f"Making request to: {url}")

            # Make the request
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                events = response.json()
                logger.info(f"Found {len(events['rows'])} events")
                return events
            else:
                logger.error(f"Error {response.status_code}: {response.text}")
                return []

        except Exception as e:
            logger.error(f"Error searching events: {e}")
            return []

def save_event_data(events: List[Dict], venue_name: str) -> str:
    """
    Save event data to JSON file for manual verification
    Returns the filename where data was saved
    """
    # Create output directory if it doesn't exist
    os.makedirs('data', exist_ok=True)
    
    # Save events with timestamp and venue name
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    venue_slug = venue_name.lower().replace(' ', '_')
    filename = f'data/events_{venue_slug}_{timestamp}.json'
    
    with open(filename, 'w') as f:
        json.dump(events, f, indent=2, default=str)
    
    logger.info(f"Saved {len(events['rows'])} events to {filename}")
    return filename

def create_event_matches_csv():
    """
    Creates a CSV file matching events from skybox with events in the database
    based on venue and event date.
    """    
    # Get list of venues with populated skybox_venue_ids
    db = Database(f'sqlite:///{DB_PATH}')
    venues_with_skybox_ids = (
        db.session.query(Venue.skybox_venue_id, Venue.name)
        .filter(Venue.skybox_venue_id.isnot(None))
        .all()
    )

    if not venues_with_skybox_ids:
        logger.warning("No venues found with skybox_venue_ids")
        return

    logger.info(f"Found {len(venues_with_skybox_ids)} venues with skybox IDs")

    # Initialize Skybox client
    client = SkyboxDirectClient()
    # Search for events at this venue
    for venue_id, venue_name in venues_with_skybox_ids:
        events = client.search_events_by_venue_id(
                venue_id=venue_id,
            )

        if events and 'rows' in events:
            # Save the event data to a JSON file
            json_file = save_event_data(events, venue_name)
            
            # Read the JSON file
            with open(json_file, 'r') as f:
                json_data = json.load(f)
            
            # Create output CSV filename based on input filename
            csv_filename = json_file.replace('.json', '_matches.csv')
            
            # Open CSV file for writing
            with open(csv_filename, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                # Write header
                writer.writerow(['DB Event Name', 'Skybox Event Name', 'DB Event ID', 'Skybox Event ID', 'Event Date'])
            
            # Process each event from JSON
            for json_event in json_data['rows']:
                # Parse the event date from JSON
                event_date = dateutil.parser.parse(json_event['date'])
                venue_id = json_event['venue']['id']
                logger.info(f"Searching for events in venue {venue_id} on {event_date}")
                # Query database for matching events
                db_events = (db.session.query(Event)
                           .join(Venue)
                           .filter(Venue.skybox_venue_id == venue_id)
                           .filter(Event.event_date == event_date)
                           .all())
                
                # Log number of matching events found
                logger.info(f"Found {len(db_events)} matching events in database")
                # Skip if any matching event already has a skybox_event_id
                
                if any(db_event.skybox_event_id for db_event in db_events):
                    logger.info(f"Skipping {json_event['name']} - matching event already has skybox_event_id")
                    continue
                
                # Log first matching event if any exist
                if len(db_events) > 0:
                    logger.info(f"First matching event: {db_events[0].name} (ID: {db_events[0].id})")
                
                # If we found matches, write them to CSV
                if len(db_events) == 1:
                    for db_event in db_events:
                        writer.writerow([
                            db_event.name,
                            json_event['name'],
                            db_event.id,
                            json_event['id'],
                            event_date.strftime('%Y-%m-%d %H:%M:%S')
                        ])
                elif len(db_events) > 1:
                    logger.info(f"Multiple events found in db for {json_event['name']} on {event_date}")
                else:
                    # Write JSON event with empty DB fields to show unmatched events
                    logger.info(f"No events found in db for {json_event['name']} on {event_date}")
        
        logger.info(f"Created matches CSV file: {csv_filename}")
        
    db.session.close()

def get_venue_names_and_cities():
    """
    Query the database for venues and return a list of tuples containing
    the first three words of venue names and their cities
    """
    db = Database(f'sqlite:///{DB_PATH}')
    try:
        # Query all venues
        venues = db.session.query(Venue.id, Venue.name, Venue.city).all()
        
        # Process each venue name to get first three words and pair with city
        venue_info = []
        for venue_id, venue_name, city in venues:
            # Split name into words and take first three
            words = venue_name.split()
            truncated_name = ' '.join(words[:3])
            venue_info.append((venue_id, truncated_name, city))
        
        logger.info(f"Found {len(venue_info)} venues")
        return venue_info

    except Exception as e:
        logger.error(f"Error querying venues: {e}")
        return []
    finally:
        db.session.close()

def update_skybox_venue_ids():
    """
    Updates the skybox_venue_id field for events in the database by matching
    venue names and event dates with Skybox API data
    """
    client = SkyboxDirectClient()
    db = Database(f'sqlite:///{DB_PATH}')
    
    try:
        # Get all venues from database
        venue_info = get_venue_names_and_cities()
        
        for db_venue_id, db_venue_name, venue_city in venue_info:
            logger.info(f"Processing venue: {db_venue_name} in {venue_city}")
            
            # Search for skybox events at this venue
            events_response = client.search_events(
                venue_name=db_venue_name,
                venue_city=venue_city
            )
            
            if not events_response or 'rows' not in events_response:
                logger.warning(f"No events found for venue: {db_venue_name}")
                continue
            # Check if all venue IDs match
            venue_ids = set(row['venue']['id'] for row in events_response['rows'])
            if len(venue_ids) > 1:
                logger.error(f"Multiple venue IDs found for venue {db_venue_name}: {venue_ids}")
                # Save the problematic response to a JSON file for investigation
                venue_name_safe = db_venue_name.replace(' ', '_').replace('/', '_')
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f'events_{venue_name_safe}_{timestamp}.json'
                filepath = os.path.join(os.path.dirname(__file__), 'data', filename)
                
                # Ensure data directory exists
                os.makedirs(os.path.dirname(filepath), exist_ok=True)
                
                with open(filepath, 'w') as f:
                    json.dump(events_response, f, indent=2)
                logger.info(f"Saved problematic venue response to {filepath}")
                continue
            # Get the first event to extract venue ID
            if events_response['rows']:
                skybox_venue_id = events_response['rows'][0]['venue']['id']
                skybox_venue_name = events_response['rows'][0]['venue']['name']
                
                # Update venue's skybox_venue_id in database
                venue = db.session.query(Venue).filter(Venue.id == db_venue_id).first()
                if venue:
                    venue.skybox_venue_id = skybox_venue_id
                    logger.info(f"Updated venue {db_venue_name} with Skybox venue info: {skybox_venue_id} ({skybox_venue_name})")
                
                # Save changes
                db.session.commit()
            else:
                logger.warning(f"No events found to extract venue ID for: {db_venue_name}")
                
    except Exception as e:
        logger.error(f"Error updating skybox venue IDs: {e}")
        db.session.rollback()
    finally:
        db.session.close()

if __name__ == "__main__":

    # Initialize the Skybox client
    client = SkyboxDirectClient()
    update_skybox_venue_ids()
    # Create matches CSV file
    create_event_matches_csv()
    