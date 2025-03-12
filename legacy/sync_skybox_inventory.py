"""
Functions to sync skybox inventory to the database
"""

# TODO: replace this with however we store the credentials
# from skybox_credentials import SKYBOX_API_CREDENTIALS
import sys
import os
from pathlib import Path

# Add the parent directory (airbyte-airflow-pipeline) to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Now we can import from plugins
from plugins.database.models import (
    Database,
    Section,
    SeatPack,
    Seat,
    Event,
    Schedule,
    Venue,
)

# Get the absolute path to the database
AIRFLOW_HOME = Path("/opt/airflow")  # or however you define your base path
# DB_PATH = AIRFLOW_HOME / 'plugins/database/tickets.db'
DB_PATH = "tickets.db"


# TODO: eliminate this dependency
from joe_plugins.skybox_credentials import SKYBOX_API_CREDENTIALS

from datetime import datetime, timedelta
import requests
import json
import logging
from typing import Dict, List, Optional
from urllib.parse import quote
import csv
import dateutil.parser

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class SkyboxDirectClient:
    def __init__(self):
        self.base_url = "https://skybox.vividseats.com/services/event-catalog/search"
        # Load credentials from skybox_credentials.py
        # from skybox_credentials import SKYBOX_API_CREDENTIALS
        self.headers = {
            "accept": "application/json",
            "X-Application-Token": SKYBOX_API_CREDENTIALS["application_token"],
            "X-Api-Token": SKYBOX_API_CREDENTIALS["authorization_token"],
            "X-Account": SKYBOX_API_CREDENTIALS["account_id"],
        }

    # TODO: replace with search_events_by_venue_id
    def search_events(
        self,
        venue_name: str,
        venue_city: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict]:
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
            start_date_str = start_date.strftime("%Y-%m-%d")
            end_date_str = end_date.strftime("%Y-%m-%d")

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


def get_skybox_inventory() -> str:
    """
    Get all available inventory from Skybox API and save to JSON file
    Returns the filename where data was saved
    """
    try:
        base_url = "https://skybox.vividseats.com/services/inventory"

        # Get today's date in YYYY-MM-DD format
        start_date = datetime.now().strftime("%Y-%m-%d")

        # Construct the URL with parameters
        url = f"{base_url}?ticketStatus=AVAILABLE&eventDateFrom={start_date}"

        # Use the same headers from SkyboxDirectClient
        headers = {
            "accept": "application/json",
            "X-Application-Token": SKYBOX_API_CREDENTIALS["application_token"],
            "X-Api-Token": SKYBOX_API_CREDENTIALS["authorization_token"],
            "X-Account": SKYBOX_API_CREDENTIALS["account_id"],
        }

        logger.info(f"Making request to: {url}")

        # Make the request
        response = requests.get(url, headers=headers)

        if response.status_code == 200:
            inventory = response.json()
            logger.info(f"Found inventory data")

            # Create output directory if it doesn't exist
            os.makedirs("data", exist_ok=True)

            # Save inventory with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"data/skybox_inventory_{timestamp}.json"

            with open(filename, "w") as f:
                json.dump(inventory, f, indent=2, default=str)

            logger.info(f"Saved inventory data to {filename}")
            return filename
        else:
            logger.error(f"Error {response.status_code}: {response.text}")
            return None

    except Exception as e:
        logger.error(f"Error getting Skybox inventory: {e}")
        return None


def sync_skybox_seatpacks():
    """
    Sync skybox inventory to the database. Go line by line through the skybox inventory file and
    check if the inventory is already in the database. If it is, check that the seat.row_label and seat.seat_number agree with the file. If they do, do nothing.  If they don't then update the seat pack to match the file.
    If it doesn't exist in the database, add it to the database, by adding the seat_pack, and adding the seats to the seat_pack.
    If there are seatpacks in the database that don't exist in the skybox inventory file, do nothing at this point.
    """
    try:
        # Get latest inventory from Skybox
        inventory_file = get_skybox_inventory()
        if not inventory_file:
            logger.error("Failed to get Skybox inventory")
            return

        # Initialize database connection
        db = Database(f"sqlite:///{DB_PATH}")

        # Read the inventory file and debug the structure
        with open(inventory_file, "r") as f:
            inventory_data = json.load(f)

        # Process each inventory item
        items = inventory_data.get("rows", [])

        for item in items:
            try:
                # Debug log each item
                logger.info(f"Processing item: {item}")

                if isinstance(item, str):
                    logger.warning(f"Skipping string item: {item}")
                    continue

                inventory_id = item.get("id")
                if not inventory_id:
                    logger.warning(f"No inventory ID found in item: {item}")
                    continue

                # Check if this inventory already exists in database
                existing_pack = (
                    db.session.query(SeatPack).filter_by(inventory_id=inventory_id).first()
                )

                if existing_pack:
                    # Verify seat information matches
                    seats_match = True
                    file_seats = []

                    # Get seat information from inventory item
                    row = item.get("row", "")
                    low_seat = item.get("lowSeat")
                    high_seat = item.get("highSeat")

                    # Create list of seats from low to high
                    if low_seat is not None and high_seat is not None:
                        file_seats = list(range(int(low_seat), int(high_seat) + 1))

                    # Compare with existing seats
                    db_seats = [(seat.row_label, seat.seat_number) for seat in existing_pack.seats]

                    for seat in existing_pack.seats:
                        if seat.row_label != row or int(seat.seat_number) not in file_seats:
                            seats_match = False
                            break

                    if not seats_match:
                        # Update seat pack to match file
                        logger.info(
                            f"Updating seat pack {existing_pack.id} to match inventory {inventory_id}"
                        )
                        existing_pack.time_updated = datetime.now()

                        # Clear existing seats from the pack
                        existing_pack.seats = []

                        # Get section
                        section = (
                            db.session.query(Section)
                            .filter_by(
                                event_id=existing_pack.event_id,
                                code=item.get("section"),
                            )
                            .first()
                        )

                        if section:
                            # Add new seats to the pack
                            row = item.get("row", "")
                            low_seat = item.get("lowSeat")
                            high_seat = item.get("highSeat")

                            if low_seat is not None and high_seat is not None:
                                for seat_num in range(int(low_seat), int(high_seat) + 1):
                                    # Find matching seat in database
                                    seat = (
                                        db.session.query(Seat)
                                        .filter_by(
                                            section_id=section.id,
                                            row_label=row,
                                            seat_number=str(seat_num),
                                        )
                                        .first()
                                    )

                                    if seat:
                                        existing_pack.seats.append(seat)
                                    else:
                                        logger.warning(
                                            f"Could not find seat {row}-{seat_num} in section {section.code}"
                                        )

                            # Update other fields from inventory item
                            existing_pack.list_price = item.get("listPrice")
                            existing_pack.broadcast = item.get("broadcast", False)
                            existing_pack.skybox_PO = item.get("purchaseOrderId")
                            existing_pack.skybox_line = item.get("lineId")
                            existing_pack.section_id = section.id
                        else:
                            logger.warning(
                                f"Could not find section {item.get('section')} for event {existing_pack.event_id}"
                            )
                else:
                    # Create new seat pack
                    logger.info(f"Creating new seat pack for inventory {inventory_id}")

                    # Get event from skybox_event_id
                    event = (
                        db.session.query(Event)
                        .filter_by(skybox_event_id=item.get("event", {}).get("id"))
                        .first()
                    )

                    if not event:
                        logger.warning(
                            f"No matching event found for skybox_event_id {item.get('eventId')}"
                        )
                        continue

                    # Create new seat pack
                    new_pack = SeatPack(
                        event_id=event.id,
                        inventory_id=inventory_id,
                        skybox_PO=item.get("purchaseOrderId"),
                        skybox_line=item.get("lineId"),
                        list_price=item.get("listPrice"),
                        broadcast=item.get("broadcast", False),
                        time_added=datetime.now(),
                        time_updated=datetime.now(),
                    )

                    # Get section
                    section = (
                        db.session.query(Section)
                        .filter_by(event_id=event.id, code=item.get("section"))
                        .first()
                    )

                    if section:
                        new_pack.section_id = section.id

                    db.session.add(new_pack)

                    # Add seats to the pack
                    row = item.get("row", "")
                    low_seat = item.get("lowSeat")
                    high_seat = item.get("highSeat")

                    if low_seat is not None and high_seat is not None:
                        for seat_num in range(int(low_seat), int(high_seat) + 1):
                            # Find matching seat in database
                            seat = (
                                db.session.query(Seat)
                                .filter_by(
                                    section_id=section.id,
                                    row_label=row,
                                    seat_number=str(seat_num),
                                )
                                .first()
                            )

                            if seat:
                                new_pack.seats.append(seat)
                            else:
                                logger.warning(
                                    f"Could not find seat {row}-{seat_num} in section {section.code}"
                                )

                db.session.commit()

            except Exception as e:
                logger.error(f"Error processing inventory item: {e}")
                logger.error(f"Item causing error: {item}")
                db.session.rollback()
                continue

    except Exception as e:
        logger.error(f"Error in sync_skybox_inventory: {e}")
        if "db" in locals():
            db.session.rollback()
    finally:
        if "db" in locals():
            db.session.close()


if __name__ == "__main__":
    sync_skybox_seatpacks()
