import os
import httpx
import logging
from datetime import datetime, timedelta
from urllib.parse import quote
from urllib.parse import urlencode
import time
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Remove conflicting import of logger to avoid confusion
# from evizent.env import logging as logger

import csv
import json
from datetime import datetime
import dateutil.parser
from pathlib import Path
from typing import Optional

from evizent.models import Venue, Event
from evizent.api.data import db_session
import pytz


class SkyboxClient:
    def __init__(self, timeout=10, max_retries=2):
        self.base_url = os.environ["SKYBOX_URL"]
        self.headers = {
            "accept": "application/json",
            "X-Application-Token": os.environ["SKYBOX_APP_TOKEN"],
            "X-Api-Token": os.environ["SKYBOX_API_TOKEN"],
            "X-Account": os.environ["SKYBOX_ACCOUNT_ID"],
        }
        self.timeout = timeout  # seconds
        self.max_retries = max_retries
        # Print headers and env variables for debugging
        print("Skybox headers being sent:", self.headers)
        print("SKYBOX_API_TOKEN:", os.environ.get("SKYBOX_API_TOKEN"))
        print("SKYBOX_APP_TOKEN:", os.environ.get("SKYBOX_APP_TOKEN"))
        print("SKYBOX_ACCOUNT_ID:", os.environ.get("SKYBOX_ACCOUNT_ID"))

    def search_events(
        self,
        venue_name: str,
        venue_city: str,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[dict]:
        """
        Search events using direct API call
        """
        # Set default date range if not provided
        if not start_date:
            start_date = datetime.now()
        if not end_date:
            end_date = start_date + timedelta(days=365)

        # Construct the URL
        params = {
            "venue": venue_name,
            "city": venue_city,
            "eventDateFrom": start_date.strftime("%Y-%m-%d"),
            "eventDateTo": end_date.strftime("%Y-%m-%d"),
            "excludeParking": True,
        }

        url = f"{self.base_url}/event-catalog/search?{urlencode(params)}"

        # Make the request with retry logic
        retry_count = 0
        last_error = None
        
        while retry_count <= self.max_retries:
            try:
                logging.info(f"Requesting events for {venue_name}, {venue_city} (attempt {retry_count + 1}/{self.max_retries + 1})")
                logging.info(f"attempting url: {url}")
                response = httpx.get(url, headers=self.headers, timeout=self.timeout)
                response.raise_for_status()
                
                events = response.json()
                logging.info(f"Found {len(events.get('rows', []))} events")
                return events.get("rows", [])
                
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                last_error = e
                logging.warning(f"Timeout error on attempt {retry_count + 1}: {str(e)}")
                
            except httpx.HTTPStatusError as e:
                last_error = e
                logging.warning(f"HTTP status error on attempt {retry_count + 1}: {e.response.status_code} - {str(e)}")
                # Don't retry if it's a 4xx client error
                if 400 <= e.response.status_code < 500:
                    break
                    
            except Exception as e:
                last_error = e
                logging.warning(f"#00 > Unexpected error on attempt {retry_count + 1}: {str(e)}")
                
            # Increment retry counter and wait before retrying    
            retry_count += 1
            if retry_count <= self.max_retries:
                wait_time = 2 ** retry_count  # Exponential backoff
                logging.info(f"Waiting {wait_time} seconds before retry...")
                time.sleep(wait_time)
        
        # If we got here, all retries failed
        if last_error:
            logging.error(f"All retries failed for {venue_name}, {venue_city}: {str(last_error)}")
        
        return []  # Return empty list instead of raising an exception

    def get(self, path: str, params: dict = {}, **kwargs):
        if not path.startswith("/"):
            path = "/" + path
        url = f"{self.base_url}{path}"
        if params:
            url = f"{url}?{urlencode(params)}"
        kwargs.setdefault("headers", self.headers)
        return httpx.get(url, **kwargs)

    def post(self, path: str, **kwargs):
        if not path.startswith("/"):
            path = "/" + path
        url = f"{self.base_url}{path}"
        kwargs.setdefault("headers", self.headers)
        logging.debug(f"url: {url}, kwargs: {kwargs}")
        return httpx.post(url, **kwargs)

    def put(self, path: str, **kwargs):
        if not path.startswith("/"):
            path = "/" + path
        url = f"{self.base_url}{path}"
        kwargs.setdefault("headers", self.headers)
        logging.debug(f"url: {url}, kwargs: {kwargs}")
        return httpx.put(url, **kwargs)

    def search_events_by_venue_id(
        self,
        venue_id: int,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[dict]:
        """
        Search events using direct API call
        """

        # Set default date range if not provided
        if not start_date:
            start_date = datetime.now()
        if not end_date:
            end_date = start_date + timedelta(days=365)
        

        # Construct the URL
        params = {
            "venueId": venue_id,
            "eventDateFrom": start_date.strftime("%Y-%m-%d"),
            "eventDateTo": end_date.strftime("%Y-%m-%d"),
        }

        url = f"{self.base_url}/event-catalog/search?{urlencode(params)}"
        '''# Make the request
        response = self.get("/event-catalog/search", params)
        response.raise_for_status()

        # Return json
        events = response.json()
        return events.get("rows", ())
        '''
        # Make the request with retry logic
        retry_count = 0
        last_error = None
        
        while retry_count <= self.max_retries:
            try:
                logging.info(f"Requesting events for venue ID {venue_id} (attempt {retry_count + 1}/{self.max_retries + 1})")
                response = httpx.get(url, headers=self.headers, timeout=self.timeout)
                response.raise_for_status()
                
                events = response.json()
                logging.info(f"Found {len(events.get('rows', []))} events for venue ID {venue_id}")
                return events.get("rows", [])
                
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                last_error = e
                logging.warning(f"Timeout error on attempt {retry_count + 1}: {str(e)}")
                
            except httpx.HTTPStatusError as e:
                last_error = e
                logging.warning(f"HTTP status error on attempt {retry_count + 1}: {e.response.status_code} - {str(e)}")
                # Don't retry if it's a 4xx client error
                if 400 <= e.response.status_code < 500:
                    break
                    
            except Exception as e:
                last_error = e
                logging.warning(f"#11 Unexpected error on attempt {retry_count + 1}: {str(e)}")
                
            # Increment retry counter and wait before retrying    
            retry_count += 1
            if retry_count <= self.max_retries:
                wait_time = 2 ** retry_count  # Exponential backoff
                logging.info(f"Waiting {wait_time} seconds before retry...")
                time.sleep(wait_time)
        
        # If we got here, all retries failed
        if last_error:
            logging.error(f"All retries failed for venue ID {venue_id}: {str(last_error)}")
        
        return []  # Return empty list instead of raising an exception

    def insert_purchase_order(self, purchase_order_data: dict) -> dict:
        """
        Insert a purchase order into Skybox using direct API call

        Args:
            purchase_order_data: Dictionary containing the purchase order data with structure:
                {
                    'vendorId': int,
                    'lines': [{
                        'accountId': int,
                        'quantity': int,
                        'amount': float,
                        'lineItemType': str,
                        'inventory': {
                            'eventId': int,
                            'quantity': int,
                            'section': str,
                            'row': str,
                            'lowSeat': int,
                            'highSeat': int,
                            'cost': float,
                            'listPrice': float,
                            'stockType': str,
                            'splitType': str,
                            'publicNotes': str,
                            'inHandDaysBeforeEvent': int,
                            'seatType': str,
                            'broadcast': bool,
                            'zoneSeating': bool,
                            'hideSeatNumbers': bool,
                            'filesUploaded': bool,
                            'barCodesEntered': bool,
                            'instantTransfer': bool
                        },
                        'cancelled': bool,
                        'delete': bool,
                        'cancel': bool
                    }],
                    'purchaseTerm': str,
                    'paymentMethod': str,
                    'deliveryMethod': str
                }

        Returns:
            dict: The purchase order response data from Skybox, or None if the seats already exist
        """
        logging.info(f"Inserting purchase order: {purchase_order_data}")
        try:
            response = self.post("/purchases", json=purchase_order_data)
            response.raise_for_status()

            purchase_order_response = response.json()
            logging.info(
                f"Successfully created purchase order with ID: {purchase_order_response.get('id')}"
            )

            return purchase_order_response
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                try:
                    error_details = e.response.json()
                    logging.warning(f"Skybox found existing seats: {error_details}")
                    # Log the specific error message
                    if isinstance(error_details, dict):
                        error_message = error_details.get('message', 'Unknown error')
                        logging.warning(f"Skybox error message: {error_message}")
                    return None
                except ValueError:
                    logging.warning(f"Could not parse Skybox error response: {e.response.content}")
                    return None
            else:
                logging.error(f"Error creating purchase order: {str(e)}")
                if hasattr(e, 'response') and hasattr(e.response, 'json'):
                    try:
                        error_details = e.response.json()
                        logging.error(f"Skybox error details: {error_details}")
                    except ValueError:
                        logging.error(f"Raw response content: {e.response.content}")
                raise e
        except Exception as e:
            logging.error(f"Error creating purchase order: {str(e)}")
            raise e

    def get_skybox_inventory(self):
        params = {
            "ticketStatus": "AVAILABLE",
            "eventDateFrom": datetime.now().strftime("%Y-%m-%d")#,
            #"eventId": 5279227 #use this only for debugging
        }
        response = self.get("/inventory/purchased", params)
        response.raise_for_status()
        #logging.debug(f"Response: {response.json()}")
        data = response.json()
        # Get rows, strip out ones that are just strings
        rows = data.get("rows") or []
        rows = [o for o in rows if isinstance(o, dict)]

        return rows
    
    def get_broadcast_skybox_inventory(self):
        params = {
            "ticketStatus": "AVAILABLE",
            "broadcast": 'True',
            "eventDateFrom": datetime.now().strftime("%Y-%m-%d")#,
            #"eventId": 5558144 #use this only for debugging
        }
        response = self.get("/inventory/purchased", params)
        response.raise_for_status()
        #logging.debug(f"Response: {response.json()}")
        data = response.json()
        # Get rows, strip out ones that are just strings
        rows = data.get("rows") or []
        rows = [o for o in rows if isinstance(o, dict)]
        # Filter out rows where broadcast is False
        rows = [o for o in rows if o.get("broadcast", True)]

        return rows
    
    def get_skybox_line_ids_by_purchase_id(self, purchase_id):
        response = self.get(f"/purchases/{purchase_id}")
        response.raise_for_status()
        logging.debug(f"Response: {response.json()}")
        data = response.json()
        line_ids = [o['id'] for o in data.get("lines", [])]
        return line_ids

    def update_skybox_inventory(self,purchase_id, line_id, section, seatlabels, row):
        """
        Update skybox inventory with new seat information
        
        Args:
            purchase_id: The purchase ID from Skybox
            line_id: The line ID to update
            section: The section name
            seatlabels: List of seat numbers
            row: The row name
            
        Returns:
            dict: The response from Skybox API
        """
        logging.debug(f"line_ids: {line_id}")

        logging.debug(f"Updating skybox inventory line_id: {line_id}, section: {section}, seatlabels: {seatlabels}, row: {row}")
        # Calculate lowSeat from seatlabels
        lowSeat = min(seatlabels) if seatlabels else None
        
        if lowSeat is None:
            logging.error(f"No valid seat labels provided for line_id: {line_id}")
            return None
            
        # Construct the URL
        url = f"{self.base_url}/purchases/{purchase_id}/lines/{line_id}/actions/replace"
        
        # Prepare the request data
        data = {
            "section": section,
            "row": row,
            "lowSeat": lowSeat,
            "force": True,
            "seatType": "CONSECUTIVE"
        }
        
        # Make the request with retry logic
        retry_count = 0
        last_error = None
        
        while retry_count <= self.max_retries:
            try:
                logging.info(f"Updating inventory for purchase_id: {purchase_id}, line_id: {line_id} (attempt {retry_count + 1}/{self.max_retries + 1})")
                response = httpx.post(url, headers=self.headers, json=data, timeout=self.timeout)
                response.raise_for_status()
                # Check if response has content - empty response means success
                if not response.content:
                    logging.info(f"Empty response received - assuming success")
                    return True
                result = response.json()
                logging.info(f"Successfully updated inventory for purchase_id: {purchase_id}")
                return result
                
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                last_error = e
                logging.warning(f"Timeout error on attempt {retry_count + 1}: {str(e)}")
                
            except httpx.HTTPStatusError as e:
                last_error = e
                logging.warning(f"HTTP status error on attempt {retry_count + 1}: {e.response.status_code} - {str(e)}")
                # Don't retry if it's a 4xx client error
                if 400 <= e.response.status_code < 500:
                    break
                    
            except Exception as e:
                last_error = e
                logging.warning(f"#22 Unexpected error on attempt {retry_count + 1}: {str(e)}")
        
            # Increment retry counter and wait before retrying    
            retry_count += 1
            if retry_count <= self.max_retries:
                wait_time = 2 ** retry_count  # Exponential backoff
                logging.info(f"Waiting {wait_time} seconds before retry...")
                time.sleep(wait_time)
        
        # If we got here, all retries failed
        if last_error:
            logging.error(f"All retries failed for purchase_id: {purchase_id}: {str(last_error)}")
        
        return None  # Return None instead of raising an exception

    def delete_skybox_inventory(self, line_ids):
        """
        Delete skybox inventory by cancelling the purchase line
        
        Args:
            line_id: The line ID to cancel
            
        Returns:
            dict: The response from Skybox API or True if successful with empty response
        """
        if not isinstance(line_ids, list):
            line_ids = [line_ids]
        logging.debug(f"line_ids: {line_ids}")
        try:
            response = self.post(f"/purchases/actions/cancel-lines", json=line_ids)
            response.raise_for_status()
            
            # Check if response has content
            if response.content:
                result = response.json()
                logging.info(f"Successfully cancelled inventory for line_id: {line_ids} == {result}")
                return result
            else:
                # Empty response means success
                logging.info(f"Successfully cancelled inventory for line_id: {line_ids} (empty response)")
                return True
            
        except Exception as e:
            logging.error(f"Error cancelling inventory: {str(e)}")
            if hasattr(e, 'response'):
                logging.error(f"Response status: {e.response.status_code}")
                logging.error(f"Response body: {e.response.text}")
            return None

    def unbroadcast_skybox_inventory(self, inventory_id):
        """
        Unbroadcast skybox inventory by setting the broadcast flag to false via bulk update
        
        Args:
            inventory_id: The inventory ID to unbroadcast
            
        Returns:
            dict: The response from Skybox API or True if successful with empty response
        """
        if not isinstance(inventory_id, list):
            inventory_id = [inventory_id]
            
        payload = {
            "inventoryIds": inventory_id,
            "internalNotesToAdd": "automated unbroadcast by system",
            "broadcast": False
        }
        try:
            response = self.put(f"/inventory/bulk-update", json=payload)
            response.raise_for_status()
            
            # Check if response has content
            if not response.content:
                logging.info(f"Successfully unbroadcast inventory_id: {inventory_id} (empty response)")
                return True
                
            result = response.json()
            logging.info(f"Successfully unbroadcast inventory_id: {inventory_id} == {result}")
            return result
            
        except Exception as e:
            logging.error(f"Error unbroadcasting inventory: {str(e)}")
            if hasattr(e, 'response'):
                logging.error(f"Response status: {e.response.status_code}")
                logging.error(f"Response body: {e.response.text}")
            #raise e

def save_event_data(events: list[dict], venue_name: str) -> str:
    """
    Save event data to JSON file for manual verification
    Returns the filename where data was saved
    """
    # Create output directory if it doesn't exist
    os.makedirs("data", exist_ok=True)

    # Save events with timestamp and venue name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    venue_slug = venue_name.lower().replace(" ", "_")
    filename = f"data/events_{venue_slug}_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(events, f, indent=2, default=str)

    logging.info(f"Saved {len(events)} events to {filename}")
    return filename


def create_event_matches_csv():
    """
    Creates a CSV file matching events from skybox with events in the database
    based on venue and event date.
    """
    
    # Get list of venues with populated skybox_venue_ids
    with db_session() as session:
        venues_with_skybox_ids = (
            session.query(Venue.id, Venue.skybox_venue_id, Venue.name)
            .filter(Venue.skybox_venue_id.isnot(None))
            .all()
        )

        if not venues_with_skybox_ids:
            logging.warning("No venues found with skybox_venue_ids")
            return

        logging.info(f"Found {len(venues_with_skybox_ids)} venues with skybox IDs")

        # Initialize Skybox client
        client = SkyboxClient()

        # Create timestamp for directory name
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        # Create logs directory with script-specific subdirectory
        log_dir = Path(f"logs/skybox_events")
        log_dir.mkdir(exist_ok=True, parents=True)

        # Search for events at this venue
        for venue_db_id, skybox_venue_id, venue_name in venues_with_skybox_ids:
            skybox_events = client.search_events_by_venue_id(venue_id=skybox_venue_id)

            if not skybox_events:
                logging.warning(f"No events found for venue {venue_name} (ID: {skybox_venue_id})")
                continue

            # Save the event data to a JSON file in the logs directory
            venue_slug = venue_name.lower().replace(" ", "_").replace("/", "_")
            json_filename = f"{venue_slug}_{timestamp}.json"
            json_file = log_dir / json_filename

            with open(json_file, "w") as f:
                json.dump(skybox_events, f, indent=2, default=str)

            logging.info(f"Saved {len(skybox_events)} events to {json_file}")

            # Create output CSV filename based on input filename
            csv_filename = str(json_file).replace(".json", "_matches.csv")

            # Process each event from JSON
            with open(csv_filename, "w", newline="") as csvfile:
                writer = csv.writer(csvfile)
                # Write header
                writer.writerow(
                    [
                        "DB Event Name",
                        "Skybox Event Name",
                        "DB Event ID",
                        "Skybox Event ID",
                        "Event Date (Local)",
                        "Event Date (UTC)",
                    ]
                )

                for event in skybox_events:
                    try:
                        # Get venue timezone from Skybox data
                        venue_timezone = event['venue']['timeZone']
                        logging.info(f"Venue timezone: {venue_timezone}")

                        # Parse the event date from Skybox JSON
                        local_event_date = dateutil.parser.parse(event["date"])
                        
                        # Convert to UTC for database comparison
                        if local_event_date.tzinfo is None:
                            # If naive, assume it's in the venue's timezone
                            try:
                                venue_tz = pytz.timezone(venue_timezone)
                                local_event_date = venue_tz.localize(local_event_date)
                            except pytz.UnknownTimeZoneError:
                                logging.warning(f"Unknown timezone {venue_timezone}, assuming UTC")
                                local_event_date = pytz.UTC.localize(local_event_date)
                        
                        utc_event_date = local_event_date.astimezone(pytz.UTC)
                        
                        logging.info(
                            f"Skybox Event: {event['name']}, Local Date={local_event_date}, UTC Date={utc_event_date}, Venue ID={skybox_venue_id}"
                        )
                        logging.debug(f"Raw event date from Skybox: '{event['date']}'")

                        # Log the exact query parameters we're using
                        logging.info(
                            f"Searching with parameters: venue.skybox_venue_id={skybox_venue_id}, event_date={utc_event_date}"
                        )

                        # Query database for matching events
                        # First try exact UTC match
                        db_events = (
                            session.query(Event)
                            .join(Venue)
                            .filter(Venue.skybox_venue_id == skybox_venue_id)
                            .filter(Event.event_date == utc_event_date)
                            .all()
                        )
                        
                        logging.debug(f"Exact UTC match found {len(db_events)} events")
                        
                        # If no exact match, try fuzzy matching (within 6 hours)
                        if not db_events:
                            time_window = timedelta(hours=6)
                            start_time = utc_event_date - time_window
                            end_time = utc_event_date + time_window
                            
                            db_events = (
                                session.query(Event)
                                .join(Venue)
                                .filter(Venue.skybox_venue_id == skybox_venue_id)
                                .filter(Event.event_date >= start_time)
                                .filter(Event.event_date <= end_time)
                                .all()
                            )
                            
                            logging.debug(f"Fuzzy match (±6 hours) found {len(db_events)} events")
                            for db_event in db_events:
                                if db_event.event_date:
                                    time_diff = abs((db_event.event_date - utc_event_date).total_seconds() / 3600)
                                    logging.info(f"  Fuzzy match: {db_event.name} (ID: {db_event.id}) - {time_diff:.1f} hours difference")

                        # Log number of matching events found
                        logging.info(f"Found {len(db_events)} matching events in database")
                        # Log first matching event if any exist
                        if len(db_events) > 0:
                            logging.info(
                                f"First matching event: {db_events[0].name} (ID: {db_events[0].id})"
                            )

                        # If we found matches, write them to CSV
                        if len(db_events) == 1:
                            for db_event in db_events:
                                writer.writerow(
                                    [
                                        db_event.name,
                                        event["name"],
                                        db_event.id,
                                        event["id"],
                                        local_event_date.strftime("%Y-%m-%d %H:%M:%S %Z"),
                                        utc_event_date.strftime("%Y-%m-%d %H:%M:%S %Z"),
                                    ]
                                )
                        elif len(db_events) > 1:
                            logging.info(
                                f"Multiple events found in db for {event['name']} on {utc_event_date}"
                            )
                        else:
                            # Write JSON event with empty DB fields to show unmatched events
                            logging.info(
                                f"No events found in db for {event['name']} on {utc_event_date}"
                            )
                            writer.writerow(
                                [
                                    "",  # DB Event Name
                                    event["name"],
                                    "",  # DB Event ID
                                    event["id"],
                                    local_event_date.strftime("%Y-%m-%d %H:%M:%S %Z"),
                                    utc_event_date.strftime("%Y-%m-%d %H:%M:%S %Z"),
                                ]
                            )

                    except Exception as e:
                        logging.error(
                            f"Error processing event {event.get('name', 'unknown')}: {str(e)}"
                        )
                        continue

            logging.info(f"Created matches CSV file: {csv_filename}")


def update_skybox_event_ids(csv_path):
    """
    Update event.skybox_event_id using the JSON Event ID from the CSV file.

    Args:
        csv_path: Path to the CSV file containing the event mappings
    """

    with db_session() as session:
        # Read CSV file
        with open(csv_path, "r") as file:
            reader = csv.DictReader(file)

            updates = 0
            for row in reader:
                # Get event by primary key
                event = session.get(Event, int(row["DB Event ID"]))

                if not event:
                    logging.warning(f"Event with tickets_event_id {row['DB Event ID']} not found")
                    continue

                # Update skybox_event_id
                event.skybox_event_id = int(row["Skybox Event ID"])
                updates += 1
                logging.info(
                    f"Updated skybox_event_id for event {event.tickets_event_id} to {event.skybox_event_id}"
                )

            # No need for explicit commit - handled by db_session context manager
            logging.info(f"Successfully updated {updates} events")


if __name__ == "__main__":
    #csv_path = "data/skybox_event_ids.csv"
    #update_skybox_event_ids(csv_path)
    
    # Test unbroadcast function
    client = SkyboxClient()
    try:
        result = client.unbroadcast_skybox_inventory(729037310)
        logging.info(f"Test unbroadcast result: {result}")
    except Exception as e:
        logging.error(f"Test unbroadcast failed: {str(e)}")
