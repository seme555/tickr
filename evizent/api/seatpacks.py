"""
Seat packs API module.

This module provides functions for managing seat packs in the database and Skybox.
"""

import logging
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from .data import db_session
from evizent.models import (
    SeatPack,
    Section,
    Seat,
    PriceScale,
    Row,
    Event,
    EventFees,
    ExtendedDef,
)
from .verification import verify_seat_pack_is_available_on_ticketscom
from .algo import run_seat_pack_algorithm, calculate_list_price
from evizent.integrations.skybox import SkyboxClient
from sqlalchemy import and_
from sqlalchemy.exc import OperationalError
import time
from functools import wraps
import ssl
from evizent.integrations.slack import send_slack_alert, slack_webhook_url
import pytz

def update_seatpacks(only_update_broadcast: bool = True):
    """
    Updates existing seat packs in the database and Skybox.

    This function:
    1. Creates seat packs from updated inventory for those sections that have active seat packs.
    2. Compares to active seat packs in the database (active on Skybox)
    3. Updates and uploads to skybox as needed.
    4. Goes through the new sections and creates and uploads new seat packs to Skybox
    """

    client = SkyboxClient()
    
    with db_session() as session:
        if only_update_broadcast:
            sections_with_active_packs = (
                session.query(Section).join(SeatPack).join(Event).filter(and_(SeatPack.status == "active", SeatPack.broadcast == True, Event.skybox_event_id != None)).all()
            )
        else:
            sections_with_active_packs = (
                session.query(Section).join(SeatPack).join(Event).filter(and_(SeatPack.status == "active", Event.skybox_event_id != None)).all()
            )
        # Update status of all events with active seat packs to "active"
        events_with_active_packs = set(section.event for section in sections_with_active_packs)
        list_of_active_sections = [section.id for section in sections_with_active_packs]
        logging.debug(f"sections_with_active_packs: {list_of_active_sections}")

        logging.info(f"Found {len(sections_with_active_packs)} sections with active, broadcast seatpacks")

        for section in sections_with_active_packs:
            section_id = section.id
            logging.debug(f"section_id: {section_id}")
            #skybox_event_id = section.skybox_event_id
            # queries the database for the section_id and returns a dataframe with the section data
            df = get_section_dataframe(section_id)
            logging.debug(f"df for section_id {section_id}: {df}")
            existing_packs = (
                session.query(SeatPack)
                .filter(
                    SeatPack.section_id == section_id,
                    SeatPack.status != "archived",  # broadcast or not is not relevant here
                )
                .all()
            )
            section.status = "active" #after scanning, the section is no longer "scheduled"
            if df is None:
                logging.warning(f"No seats found for: {section_id} ")
                # Delete any existing seatpacks for this section from Skybox
                inventory_ids =[]# Mark existing packs for this section as archived
                for pack in existing_packs:
                    if pack.section_id == section_id:
                        pack.status = "archived"
                        logging.info(f"Marked seat pack {pack.id} as archived for section {section_id}")
                        if pack.inventory_id:
                            inventory_ids.append(pack.inventory_id)
                        else:
                            logging.warning(f"No inventory id found for seat pack {pack.id}")
                if inventory_ids:
                    logging.info(f"Unbroadcasting {inventory_ids} seatpacks from Skybox for section {section_id}")
                    client.unbroadcast_skybox_inventory(inventory_ids)
                continue
            # Prepare target and cushion seat pack
            pack_size = 4
            cushion_packs = 2
            new_seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)
            logging.info(f"New seat packs found. Pack count: {len(new_seat_packs)}. Section: {section_id}")
            logging.debug(f"new_seat_packs: {new_seat_packs}")

            target_seat_packs = []

            for existing_seat_pack in existing_packs:
                no_seat_available = True
                existing_price = existing_seat_pack.list_price

                for new_seat_pack in new_seat_packs:
                    logging.debug(f"new_seat_pack: {new_seat_pack}")
                    if int(section.id) != int(new_seat_pack["section_id"]):
                        logging.info(
                            f"Skipping section {new_seat_pack['section_id']}FIX THIS: not the same as {section.id}"
                        )
                        continue

                    new_pack_list_price = calculate_list_price(new_seat_pack["total_price"])
                    new_seat_pack = new_seat_pack["target_seat_pack"]
                    new_seat_labels = sorted([int(seat["seat_number"]) for seat in new_seat_pack])
                    logging.debug(f"existing_price: {existing_price}, existing_section_id: {section.id}")
                    logging.debug(f"new_pack_list_price: {new_pack_list_price}, existing_section_id: {section.id}")

                    if abs(float(new_pack_list_price) - float(existing_price)) <= 0.02:
                        # Get existing seat labels from the seat pack's seats
                        existing_seat_labels = sorted([int(seat.seat_number) for seat in existing_seat_pack.seats])
                        existing_row = existing_seat_pack.seats[0].row_label if existing_seat_pack.seats else None
                        logging.debug("price matches")                        
                        if (
                            new_seat_labels == existing_seat_labels
                            and new_seat_pack[0]["row"] == existing_row
                        ):
                            # Seat pack still available and protected, nothing to do
                            logging.info(f"Seat pack {existing_seat_pack.id} of event_id {existing_seat_pack.event_id} still available and protected, nothing to do")
                            if existing_seat_pack.status != "active":
                                logging.warning(f"INCORRECTLY MARKED not active: Updating seat pack {existing_seat_pack.id} to active")
                                existing_seat_pack.status = "active"
                                session.commit()
                            no_seat_available = False
                            break
                        else:
                            # Target pack has changed, update seat pack in Skybox and database
                            no_seat_available = False
                            logging.info(f"Updating seat pack {existing_seat_pack.id} in Skybox")
                            response_data = client.update_skybox_inventory(
                                existing_seat_pack.skybox_PO,
                                existing_seat_pack.skybox_line,
                                section.code,
                                new_seat_labels,
                                new_seat_pack[0]["row"],
                            )
                            # TODO: make this more robust, if there's no response data, we should know why.
                            if response_data:
                                logging.info(f"response_data: {response_data}")
                                # Update database
                                # Clear existing seats
                                existing_seat_pack.seats = []
                                # Add new seats
                                for seat_data in new_seat_pack:
                                    seat = session.query(Seat).get(seat_data["seat_id"])
                                    if seat:
                                        logging.debug(f"found seat: {seat_data["seat_id"]}")
                                        existing_seat_pack.seats.append(seat)
                                    else:
                                        logging.warning(f"Could not find seat {seat_data["seat_id"]}")
                                if existing_seat_pack.status != "active":
                                    logging.warning(f"INCORRECTLY MARKED not active: Updating seat pack {existing_seat_pack.id} to active")
                                    existing_seat_pack.status = "active"
                                session.commit()
                                #TODO: what are we doing with target_seat_packs?
                                target_seat_packs.append(existing_seat_pack)
                                break
                    else:
                        logging.warning(f"Price does not match! New Pack price: {new_pack_list_price}. Old Pack price: {existing_price}")

                if no_seat_available:
                    # TODO: deal with errors in updating skybox, if that fails, this will be out of sync with skybox

                    # Delete from Skybox and mark as inactive in database
                    if existing_seat_pack.inventory_id:
                        logging.debug(f"Unbroadcasting seat pack {existing_seat_pack.id} from Skybox...")
                        response_data = client.unbroadcast_skybox_inventory(
                            existing_seat_pack.inventory_id)
                        logging.debug(f"response_data: {response_data}")
                        if response_data is None:  # Deletion successful
                            existing_seat_pack.status = "archived"
                            session.commit()


def create_seatpacks_scheduled_events():
    """
    Creates and uploads seatpacks for scheduled events.
    
    This function goes through the database and uploads seatpacks for "scheduled" events
    (those scanned from schedules, but not yet in skybox). We should only find new sections 
    after update_ticket_schedules is run.
    """
    # Upload new seatpacks - The below should go through the database and upload seatpacks for "scheduled" events
    # ie those scanned from schedules, but not yet in skybox. We should only find new sections after update_ticket_schedules is run 
    mark_events_sold_out()
    new_sections = get_new_sections()
    logging.info(f"found {len(new_sections)} new_sections: {new_sections}")
    
    with db_session() as session:
        for section in new_sections:
            logging.info(f"Processing active section {section} with no active seatpack")
            section_id = section["section_id"]
            skybox_event_id = section["skybox_event_id"]
            # Get event from database using skybox_event_id
            event = session.query(Event).filter(Event.skybox_event_id == skybox_event_id).first()
            if not event:
                logging.warning(f"Event not found for skybox_event_id: {skybox_event_id}")
                continue
            # queries the database for the section_id and returns a dataframe with the section data
            df = get_section_dataframe(section_id)
            if df is None or len(df) == 0:
                #TODO: form url here so QC can verify the section is empty
                logging.warning(f"No seats found for: {section_id} Moving to next section...")
                session.commit()
                continue
            if df["total_price"].isna().any():
                logging.warning(f"No total_price for {skybox_event_id}")
                event.status = "no total price"
                session.commit()
                continue
            # Prepare target and cushion seat pack
            pack_size = 4
            cushion_packs = 2
            seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)

            if seat_packs:
                logging.info(f"{len(seat_packs)} seat pack(s) found for {section_id}")
                logging.info(f"seat_packs: {seat_packs}")

            else:
                logging.info(f"No seat packs found for {section_id}")
                continue
            # upload the seatpacks to skybox and update the database
            upload_seat_packs(seat_packs, section_id, skybox_event_id)
            event.status = "active" #seatpacks found, so event is active
            session.commit()
    mark_events_no_seatpacks()


def get_section_dataframe(section_id: int) -> pd.DataFrame:
    """
    Get all available seats for a section with their full prices.

    Args:
        section_id: ID of the section to query

    Returns:
        DataFrame containing available seats with their prices and related information
    """

    with db_session() as session:
        # Query section to get its event and related data
        section = session.query(Section).filter(Section.id == section_id).first()

        if not section:
            raise ValueError(f"Section {section_id} not found")

        # Get all available seats with their related data.
        #For simplicty, we have eliminated the joins to the Price, BuyerType tables and onlu used the ref_price from the PriceScale table for the seat price.
        """ returns a list of seat objects with the following structure:
        [
            <Seat Object 1> {
                .section -> <Section Object>  # From join(Section)
                .row -> <Row Object>         # From join(Row)
                .price_scale -> <PriceScale Object or None>  # From outerjoin(PriceScale)
                    .prices -> [             # From outerjoin(Price)
                        <Price Object> {
                            .buyer_type -> <BuyerType Object or None>  # From outerjoin(BuyerType)
                        }
                    ]
            },
            <Seat Object 2>,
            ...
        ]
        """
        seats = (
            session.query(Seat)
            .join(Section, Seat.section_id == Section.id)
            .join(Row, Seat.row_id == Row.id)
            .join(PriceScale, Seat.price_scale_id == PriceScale.id)
            .filter(and_(Seat.section_id == section_id, Seat.is_available == True))  # noqa: E712
            .all()
        )
        logging.info(f"No. of Seats: {len(seats)} for section {section_id} of event_id: {section.event_id}")
        if len(seats) == 0:
            return None

        # Prepare data for DataFrame
        seat_data = []
        '''
        #this query is using section.event_id, it doesn't have to be in the loop
        fees = (
                    session.query(EventFees).filter(EventFees.event_id == section.event_id).first()
                )
        if not fees:
            logging.warning(f"No fees found for event {section.event_id}")
        ''' 

        for seat in seats:
            # Get the price data directly from the joined data
            seat_price = None
            currency = None
            total_price = None

            if seat.price_scale:# and fees:
                # logging.info(f"Price scale found for seat {seat.id}: ref_price={seat.price_scale.ref_price}")
                seat_price = seat.price_scale.ref_price
                total_price = seat.price_scale.all_in_ref_price #calculate_total_price(seat_price, fees)
                    
            seat_data.append(
                {
                    "seat_id": seat.id,
                    "section_id": seat.section_id,
                    "section_code": seat.section.code if seat.section else None,
                    "row": seat.row_label if seat.row else None,
                    "seat_number": seat.seat_number,
                    "x_coord": seat.x_coord,
                    "y_coord": seat.y_coord,
                    "price_scale_id": seat.price_scale_id,
                    "seat_price": seat_price,
                    "total_price": total_price,
                    "currency": currency,
                }
            )

        # Convert to DataFrame
        df = pd.DataFrame(seat_data)

        # Debug: print column names
    logging.info(f"DataFrame columns: {df.columns.tolist()}")
    # Log first 5 rows of dataframe
    if not df.empty:
        logging.debug("First 5 rows of seat data:")
        logging.debug("\n" + df.head().to_string())
    else:
        logging.info("DataFrame is empty - no seats found")

    # Sort by available columns
    try:
        df = df.sort_values(["section_code", "row", "seat_number"])
        # Log first 5 rows of dataframe
        if not df.empty:
            logging.debug("First 5 rows of seat data:")
            logging.debug("\n" + df.head().to_string())
        else:
            logging.info("DataFrame is empty - no seats found")
    except KeyError as e:
        logging.warning(f"Sorting columns not found: {e}")
        # Fallback sorting if needed
        sort_columns = [col for col in ["section_code", "row", "seat_number"] if col in df.columns]
        if sort_columns:
            df = df.sort_values(sort_columns)

    return df


def get_new_sections(pack_size: int = 4, cushion_packs: int = 2):
    """
    Returns a list of sections for events with status='scheduled' 
    if there's no skybox event id, it's not in their database and we don't need to process it.
    Each section is a dict with section_id and skybox_event_id
    """
    #if fewer than threshold, can't possibly satisfy the cushion and target packs, so filter out
    threshold = pack_size*(cushion_packs+1)
    with db_session() as session:
        # Query sections joined with events
        sections = (
            session.query(Section, Event)
            .join(Event, Section.event_id == Event.id)  # Explicit join condition
            .filter(Event.status == "scheduled")
            .filter(Section.available > threshold)
            .filter(Event.skybox_event_id.isnot(None))  # Proper SQLAlchemy null comparison
            .all()
        )
        # Get list of all scheduled events
        scheduled_events = session.query(Event).filter(Event.status == "scheduled").all()
        
        # Log the scheduled events
        logging.debug(f"Found {len(scheduled_events)} total scheduled events")
        for event in scheduled_events:
            logging.debug(f"Scheduled event: id={event.id}, skybox_event_id={event.skybox_event_id}")

        # Format results as list of dicts
        try:
            section_list = [
                {"section_id": section.id, "skybox_event_id": event.skybox_event_id}
                for section, event in sections
            ]
        except Exception as e:
            logging.error(f"Error formatting section list: {str(e)}")
            section_list = []

        logging.info(f"Found {len(section_list)} new sections to process")
        logging.debug(f"section_list: {section_list}")
        return section_list
    
def mark_events_sold_out():
    """
    Marks events as sold out if they have no available seats.
    """
    with db_session() as session:
        # Query events with status='scheduled' where all sections have 0 availability
        sold_out_events = (
            session.query(Event)
            .join(Section)
            .filter(Event.status == "scheduled")
            .group_by(Event.id)
            .having(
                ~session.query(Section.id)
                .filter(Section.event_id == Event.id)
                .filter(Section.available > 0)
                .correlate(Event)
                .exists()
            )
            .all()
        )

        # Find events marked scheduled that have no sections
        events_without_sections = (
            session.query(Event)
            .filter(Event.status == "scheduled")
            .filter(
                ~session.query(Section.id)
                .filter(Section.event_id == Event.id)
                .correlate(Event)
                .exists()
            )
            .all()
        )

        # Mark sold out events
        for event in sold_out_events:
            event.status = "sold out"
            logging.info(f"Marked event {event.id} as sold out")

        # Mark events as having no sections, those aren't necessarily sold out.
        for event in events_without_sections:
            event.status = "no sections"
            logging.info(f"Marked event {event.id} as having no sections")

        session.commit()

def mark_events_no_seatpacks():
    """
    After searching for seatpacks, any events still marked as "scheduled" are marked as "no seatpacks".
    This should only be run after all scheduled events have been searched for seatpacks.
    """
    with db_session() as session:
        events = session.query(Event).filter(Event.status == "scheduled").all()
        for event in events:
            event.status = "no seatpacks"
            logging.info(f"Marked event {event.id} as having no seatpacks")
        session.commit()

def get_active_sections():
    """
    Returns a list of sections for events with status='active' 
    if there's no skybox event id, it's not in their database and we don't need to process it.
    Each section is a dict with section_id and skybox_event_id
    """
    with db_session() as session:
        # Query sections joined with events
        # TODO: add filter for skybox_event_id != None #.filter(Event.skybox_event_id != None)\
        sections = (
            session.query(Section, Event)
            .join(Event)
            .filter(Event.status == "active")
            .filter(Event.skybox_event_id != None)
            .all()
        )

        # Format results as list of dicts
        section_list = [
            {"section_id": section.id, "skybox_event_id": event.skybox_event_id}
            for section, event in sections
        ]

        logging.info(f"Found {len(section_list)} new sections to process")
        logging.debug(f"section_list: {section_list}")
        return section_list
    
def upload_seat_packs(seat_packs, section_id, skybox_event_id):
    """
    Uploads seat packs to Skybox and updates the database.

    Args:
        seat_packs: List of seat pack data
        section_id: ID of the section
        skybox_event_id: ID of the event in Skybox

    Returns:
        None
    """
    skybox_client = SkyboxClient()

    # Prepare skybox purchase order data
    for seat_pack_data in seat_packs:
        seat_labels = sorted(
            [int(seat["seat_number"]) for seat in seat_pack_data["target_seat_pack"]]
        )
        pack_size = len(seat_labels)
        list_price = round(calculate_list_price(seat_pack_data["total_price"]), 2)  # Round to 2 decimal places
        logging.info(f"list_price: {list_price} for {seat_pack_data['section_code']}")
        public_notes = get_public_notes(seat_pack_data)
        request = {
            "vendorId": 2097256,  # default vendor
            "lines": [
                {
                    "accountId": 7911,
                    "quantity": pack_size,
                    "amount": 0,  # I believe this is another cost no we don't use (list_price)*pack_size,
                    "lineItemType": "INVENTORY",
                    "inventory": {
                        "eventId": int(skybox_event_id),
                        "quantity": pack_size,
                        "section": str(seat_pack_data["section_code"]),
                        "row": str(seat_pack_data["target_seat_pack"][0]["row"]),
                        "lowSeat": seat_labels[0],
                        "highSeat": seat_labels[-1],
                        "cost": 0,
                        "listPrice": list_price,
                        "stockType": "MOBILE_TRANSFER",
                        "splitType": "DEFAULT",
                        "publicNotes": public_notes,
                        "inHandDaysBeforeEvent": 1,
                        "seatType": "CONSECUTIVE",
                        "broadcast": False,
                        "zoneSeating": False,
                        "hideSeatNumbers": True,
                        "filesUploaded": False,
                        "barCodesEntered": False,
                        "instantTransfer": False
                    },
                    "cancelled": False,
                    "delete": False,
                    "cancel": False
                }
            ],
            "purchaseTerm": "NET30",
            "paymentMethod": "CREDITCARD",
            "deliveryMethod": "MOBILE_DELIVERY"
        }
        logging.info(f"request: {request}")
        # Insert the purchase order into skybox
        response = skybox_client.insert_purchase_order(request)
        logging.debug(f"Skybox response insert_purchase_order: {response}")

        # Update seat packs from response in our database
        load_seatpacks_from_skybox_response(response, seat_pack_data, section_id, skybox_event_id)


def load_seatpacks_from_skybox_response(response, seat_pack_data, section_id, skybox_event_id):
    if not response:
        return
    logging.info(f"response: {response} --- fix seatpacks.py lines 513-515 per this")
    skybox_PO = response.get("id")
    skybox_line = response["lines"][0]["id"] #TODO: fix this, this is just another copy of inventory_id
    inventory_id = response["lines"][0]["inventory"]["tickets"][0]["inventoryId"]
    logging.info(f"skybox_PO: {skybox_PO}, skybox_line: {skybox_line}, inventory_id: {inventory_id}")

    with db_session() as session:
        try:
            # Update event status first
            event = session.query(Event).filter(Event.skybox_event_id == skybox_event_id).first()
            if event:
                event.status = "active"
                logging.info(f"Updated event {event.id} status to active")
            else:
                logging.warning(f"Event {skybox_event_id} not found in database")
                return

            # Store the target seat pack data before creating the model
            target_seats = seat_pack_data["target_seat_pack"]

            # Create the SeatPack model instance
            seat_pack = SeatPack(
                event_id=event.id,
                section_id=section_id,
                list_price=calculate_list_price(seat_pack_data["total_price"]),
                inventory_id=inventory_id,
                skybox_PO=skybox_PO,
                skybox_line=skybox_line,
                broadcast=False,
                time_added=datetime.now(),
                time_updated=datetime.now(),
            )
            session.add(seat_pack)

            # Link seats to the pack
            for seat_data in target_seats:
                seat = session.query(Seat).get(seat_data["seat_id"])
                if seat:
                    seat_pack.seats.append(seat)
                else:
                    logging.error(f"No seat found for seat_id: {seat_data['seat_id']}")

            # Commit all changes once at the end
            session.commit()
            logging.info(f"Successfully loaded seatpacks for event {skybox_event_id}")

        except Exception as e:
            session.rollback()
            logging.error(f"Error loading seatpacks: {str(e)}")
            raise

#SHOULD BE OBSOLETE NOW
'''
def calculate_total_price(seat_price: float, fees: list[EventFees]):
    """
    Calculate total price including fees for a seat.

    Args:
        fees: list of fee items to calculate
        seat_price: Base price of the seat

    Returns:
        Total price including fees
    """
    if seat_price is None:
        return None

    # Calculate total price
    # Assuming per_order_fixed is split among 3 tickets on average
    ave_order_size = 3
    total_price = (
        seat_price * (1+fees.variable_fee/100)  # Apply percentage fee
        + fees.per_ticket_fixed  # Add per-ticket fee
        + fees.per_order_fixed / ave_order_size  # Add portion of per-order fee
    )
    
    return round(total_price, 2)  # Round to 2 decimal places
'''

def is_suitable_replacement(original_pack, new_pack):
    """
    Determines if a new seat pack is a suitable replacement for the original.

    Args:
        original_pack: The original SeatPack object
        new_pack: Dictionary containing new seat pack data

    Returns:
        bool: True if the new pack is a suitable replacement, False otherwise
    """
    # Example criteria for a suitable replacement:
    # 1. Similar price (within 10%)
    original_price = original_pack.list_price
    new_price = calculate_list_price(new_pack["total_price"])
    price_difference = abs(original_price - new_price) / original_price

    if price_difference > 0.1:  # More than 10% difference
        return False

    # 2. Same section
    if original_pack.section_id != new_pack["section_id"]:
        return False

    # 3. Same number of seats
    if len(original_pack.seats) != len(new_pack["target_seat_pack"]):
        return False

    return True

def verify_skybox_seatpacks():
    """
    Verifies that the seatpacks on skybox are actually available on the tickets.com site.
    """
    client = SkyboxClient()
    rows = client.get_broadcast_skybox_inventory()
    # Save rows to file for debugging/auditing
    from datetime import datetime
    import json
    import os

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_dir = "logs/skybox_inventory"
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = f"{log_dir}/{timestamp}.json"
    with open(log_file, "w") as f:
        json.dump(rows, f, indent=2)
    
    logging.info(f"Saved Skybox inventory to {log_file}")
    logging.info(f"Found {len(rows)} rows in Skybox inventory")
    unbroadcast_count = 0
    broadcast_count = 0
    for row in rows:
        #no need to review non-broadcasted seat packs
        if row.get("broadcast", True) == False:
            unbroadcast_count += 1
            continue
        skybox_event_date_str = row.get("event", {}).get("date")
        skybox_event_date = datetime.fromisoformat(skybox_event_date_str.replace('Z', '+00:00'))
        # Make datetime.now() timezone-aware for proper comparison
        now_utc = datetime.now(pytz.UTC)
        # Convert skybox_event_date to use the same timezone object as now_utc
        skybox_event_date = skybox_event_date.astimezone(pytz.UTC)
        if skybox_event_date < now_utc + timedelta(hours=18):
            logging.info(f"646-unbroadcasting {row.get('eventId')} as event date is within 18 hours")
            client.unbroadcast_skybox_inventory(row.get('inventoryIds', []))
            continue
        
        inventory_ids = row.get('inventoryIds', [])


        if skybox_event_date_str:
            try:
                skybox_event_date = datetime.fromisoformat(skybox_event_date_str.replace('Z', '+00:00'))
                # Make datetime.now() timezone-aware for proper comparison
                now_utc = datetime.now(pytz.UTC)
                # Convert skybox_event_date to use the same timezone object as now_utc
                skybox_event_date = skybox_event_date.astimezone(pytz.UTC)
                if skybox_event_date < now_utc + timedelta(hours=18):
                    logging.info(f"657-unbroadcasting {row.get('eventId')} as event date is within 18 hours")
                    client.unbroadcast_skybox_inventory(inventory_ids)
                    continue
            except (ValueError, AttributeError) as e:
                logging.warning(f"Could not parse event date {skybox_event_date_str}: {str(e)}")
                continue
        broadcast_count += 1
        # Access the inventory data directly from the row
        skybox_event_name = row.get("event", {}).get("name")
        skybox_event_id = row.get("eventId")
        section = row.get("section")
        row_label = row.get("row")
        low_seat = row.get("lowSeat")
        high_seat = row.get("highSeat")
        
        
        if verify_seat_pack_is_available_on_ticketscom(skybox_event_id, section, row_label, low_seat, high_seat):
            logging.info(f"Seat pack SB Event ID: {skybox_event_id} Section: {section} Row: {row_label} Low Seat: {low_seat} High Seat: {high_seat} is available on tickets.com")
        else:
            send_slack_alert(slack_webhook_url, f"{skybox_event_name} Seat pack, Event ID: {skybox_event_id} Section: {section} Row: {row_label} Low Seat: {low_seat} High Seat: {high_seat} is not available on tickets.com")
            logging.warning(f"Seat pack SB Event ID: {skybox_event_id} Section: {section} Row: {row_label} Low Seat: {low_seat} High Seat: {high_seat} is not available on tickets.com")
            # Get the inventory ID from the row and unbroadcast it from Skybox
            if inventory_ids:
                try:
                    client.unbroadcast_skybox_inventory(inventory_ids)
                    logging.info(f"682-Successfully unbroadcast inventory_id: {inventory_ids}")
                    send_slack_alert(slack_webhook_url, f"Successfully unbroadcast inventory_id: {inventory_ids}")
                except Exception as e:
                    logging.error(f"685-Failed to unbroadcast inventory_id {inventory_ids}: {str(e)}")
                    send_slack_alert(slack_webhook_url, f"Failed to unbroadcast inventory_id: {inventory_ids}")

    logging.info(f"Found {broadcast_count} broadcasted seat packs and {unbroadcast_count} unbroadcasted seat packs")
def sync_skybox_seatpacks():
    """
    Sync skybox inventory to the database. Go line by line through the skybox inventory and
    check if the inventory is already in the database. If it is, check that the seat.row_label and
    seat.seat_number agree with the inventory. If they do, do nothing. If they don't then update the
    seat pack to match the file.

    If it doesn't exist in the database, add it to the database, by adding the seat_pack, and adding
    the seats to the seat_pack. If there are seatpacks in the database that don't exist in the
    skybox inventory file, mark as inactive.

    This function does not upload new seat packs to Skybox.
    """
    client = SkyboxClient()

    rows = client.get_skybox_inventory()
    # Save Skybox inventory rows to CSV for debugging/auditing
    if rows:
        df = pd.DataFrame(rows)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Use relative path from project root, create directory if needed
        import os
        from pathlib import Path  

        output_dir = os.path.join ("data", "skybox_inventory")
        os.makedirs(output_dir, exist_ok=True)
        filename = os.path.join(output_dir, f"skybox_inventory_{timestamp}.csv")
        
        df.to_csv(filename, index=False)
        logging.info(f"Saved Skybox inventory to {filename}")
    logging.info(f"Found {len(rows)} rows in Skybox inventory")

    with db_session() as session:
        for row in rows:
            skybox_line = row.get("purchaseLineId")
            skybox_PO = row.get("purchase", {}).get("id")
            if not skybox_line:
                continue
            existing_pack = session.query(SeatPack).filter_by(skybox_PO=skybox_PO).first()
            if not existing_pack:
                _create_seatpack(session, row)
            elif _should_update_seatpack(existing_pack, row):
                _update_seatpack(session, existing_pack, row)
        # Get all inventory IDs from Skybox rows
        Skybox_line_ids = {row.get('purchaseLineId') for row in rows if row.get('purchaseLineId')}
        # Find and mark inactive any seat packs not in Skybox inventory
        active_packs = (
            session.query(SeatPack)
            .filter(SeatPack.status != 'archived')
            .all()
        )
        for pack in active_packs:
            # Get event from seat pack
            event = session.query(Event).get(pack.event_id)
            event.status = "active" #means not a "scheduled" event, packs already uploaded
            if pack.skybox_line not in Skybox_line_ids:
                logging.info(f"Marking seat pack {pack.id} archived - no longer in Skybox inventory")
                pack.status = 'archived'
                pack.time_updated = datetime.now()
        session.commit()

def _should_update_seatpack(seatpack: SeatPack, item: dict):
    if seatpack.status != 'active':
        logging.warning(f"marking seat pack {seatpack.id} active. Found in Skybox inventory")
        seatpack.status = 'active'
        return True
    low_seat = item.get("lowSeat")
    high_seat = item.get("highSeat")

    if low_seat is None or high_seat is None:
        logging.warning(f"Skipping seat pack {seatpack.id} - no low or high seat")
        return False

    item_seats = list(range(int(low_seat), int(high_seat) + 1))

    #If row or seat_number has changed, update the seatpack
    for seat in seatpack.seats:
        if seat.row_label != item.get("row") or int(seat.seat_number) not in item_seats:
            logging.warning(f"Updating seat pack {seatpack.id} - old row {seat.row_label} seat_number {seat.seat_number} has changed to row {item.get('row')} seat_number {item_seats}")
            return True

    return False


def _update_seatpack(session: Session, seatpack: SeatPack, row: dict):
    """
    Update an existing seat pack to match the Skybox inventory item.

    Args:
        session: SQLAlchemy session object
        seatpack: SeatPack object to update
    """
    # Update seat pack to match
    seatpack.time_updated = datetime.now()

    # Clear existing seats from the pack
    seatpack.seats = []

    # Get section
    section = (
        session.query(Section)
        .filter_by(
            event_id=seatpack.event_id,
            code=row.get("section"),
        )
        .first()
    )

    if not section:
        logging.warning(
            f"Could not find section {row.get('section')} for event {seatpack.event_id}"
        )
        return

    # Add new seats to the pack
    ticket_row = row.get("row", "")
    low_seat = row.get("lowSeat")
    high_seat = row.get("highSeat")

    for seat_num in range(int(low_seat), int(high_seat) + 1):
        # Find matching seat in database
        seat = (
            session.query(Seat)
            .filter_by(
                section_id=section.id,
                row_label=ticket_row,
                seat_number=str(seat_num),
            )
            .first()
        )

        if seat:
            seatpack.seats.append(seat)
            logging.debug(f"Found seat {ticket_row}-{seat_num} in section {section.code}")
        else:
            logging.warning(f"Could not find seat {ticket_row}-{seat_num} in section {section.code}")

    # Update other fields from inventory item
    seatpack.list_price = row.get("listPrice")
    seatpack.broadcast = row.get("broadcast", False)
    seatpack.skybox_PO = row.get("purchase", {}).get("id")
    inventory_ids = row.get('inventoryIds', [])
    seatpack.inventory_id = inventory_ids[0] if inventory_ids else None
    seatpack.section_id = section.id
    seatpack.status = 'active'


def _create_seatpack(session: Session, row: dict):
    """
    Create a new seat pack from a Skybox inventory item.

    Args:
        session: SQLAlchemy session object
        item: dictionary containing inventory item data
    """

    skybox_line_id = row["purchaseLineId"]

    # Create new seat pack
    logging.info(f"Creating new seat pack for skybox line {skybox_line_id}")

    # Get event from skybox_event_id
    event = session.query(Event).filter_by(skybox_event_id=row.get("event", {}).get("id")).first()

    if not event:
        logging.warning(f"No matching event found for skybox_event_id {row.get('eventId')}")
        # Create new event if not found
        
        dt_string = row.get("event", {}).get("date")
        event_date = datetime.fromisoformat(dt_string) if dt_string else None
        
        event_name = row.get("event", {}).get("name") 
        skybox_event_id = row.get("event", {}).get("id")
        
        new_event = Event(
            name=event_name,
            event_date=event_date,
            skybox_event_id=skybox_event_id
        )
        session.add(new_event)
        session.flush()
        event = new_event
        return
    inventory_ids = row.get('inventoryIds', [])
    inv_id = inventory_ids[0] if inventory_ids else None
    # Create new seat pack
    new_pack = SeatPack(
        event_id=event.id,
        inventory_id = inv_id,
        skybox_PO = row.get("purchase", {}).get("id"),
        skybox_line=skybox_line_id,
        list_price=row.get("listPrice"),
        broadcast=row.get("broadcast", False),
        time_added=datetime.now(),
        time_updated=datetime.now(),
        status='active'#means it's active/available on skybox
    )

    # Get section
    section = session.query(Section).filter_by(event_id=event.id, code=row.get("section")).first()

    if section:
        new_pack.section_id = section.id
    else:
        logging.warning(f"Could not find section {row.get('section')} for event {event.id}")
        # Create new section if not found
        new_section = Section(
            event_id=event.id,
            code=row.get("section")
        )
        session.add(new_section)
        session.flush()
        new_pack.section_id = new_section.id
        section = new_section

    session.add(new_pack)

    # Add seats to the pack
    ticket_row = row.get("row", "")
    low_seat = row.get("lowSeat")
    high_seat = row.get("highSeat")

    if low_seat is not None and high_seat is not None:
        for seat_num in range(int(low_seat), int(high_seat) + 1):
            # Find matching seat in database
            seat = (
                session.query(Seat)
                .filter_by(
                    section_id=section.id,
                    row_label=ticket_row,
                    seat_number=str(seat_num),
                )
                .first()
            )

            if seat:
                new_pack.seats.append(seat)
                logging.debug(f"Found seat {ticket_row}-{seat_num} in section {section.code}, {section.id}")
            else:
                logging.warning(f"Could not find seat {ticket_row}-{seat_num} in section {section.code}, {section.id}")

def retry_on_db_error(max_retries=5, delay=2):  # Increased retries and delay
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (OperationalError, ssl.SSLError) as e:  # Added SSL errors
                    if attempt == max_retries - 1:
                        logging.error(f"Database operation failed after {max_retries} attempts during maintenance window: {str(e)}")
                        raise
                    logging.warning(f"Database operation failed during maintenance window (attempt {attempt + 1}/{max_retries}): {str(e)}")
                    time.sleep(delay * (attempt + 1))  # Exponential backoff
            return None
        return wrapper
    return decorator

@retry_on_db_error()
def retry_archived_seatpacks():
    """
    Retry uploading archived seat packs to Skybox.

    This function goes through the database and finds all seat packs that are archived. For example, if tickets.com was temporarily down
    If found available on tickets.com, it then uploads them to Skybox and updates the database to reflect the new status.
    """
    client = SkyboxClient()
    with db_session() as session:
        now = datetime.now()
        archived_seatpacks = session.query(SeatPack).join(Event).filter(
            SeatPack.status == 'archived',
            Event.event_date > now
        ).all()
        logging.info(f"found {len(archived_seatpacks)} archived seatpacks: {archived_seatpacks}")
        for seatpack in archived_seatpacks:
            section_id = seatpack.section_id
            # Get the event through the relationship to access skybox_event_id
            event = seatpack.event
            if not event:
                logging.warning(f"Event not found for seatpack: {seatpack.id}")
                continue
            skybox_event_id = event.skybox_event_id
            # queries the database for the section_id and returns a dataframe with the section data
            df = get_section_dataframe(section_id)
            if df is None or len(df) == 0:
                #TODO: form url here so QC can verify the section is empty
                logging.warning(f"No seats found for: {section_id} Moving to next section...")
                event.status = "active"
                session.commit()
                continue
            logging.debug(f"no of seats in section {section_id}: {len(df)}")
            logging.debug(f"{df}") #TODO: remove
            # Prepare target and cushion seat pack
            pack_size = 4
            cushion_packs = 3
            seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)

            if seat_packs:
                logging.info(f"{len(seat_packs)} seat pack(s) found for {section_id}")
                logging.debug(f"seat_packs: {seat_packs}")

            else:
                logging.info(f"No seat packs found for {section_id}")
                continue
            # uploads the seat packs to skybox
            upload_seat_packs(seat_packs, section_id, skybox_event_id)
            logging.info(f"Uploaded seat pack {seatpack.id} to Skybox for {section_id}")
            seatpack.status = "active"
            event.status = "active"
            session.commit()

def get_public_notes(seat_packs: list | dict) -> str:
    """
    Get any messages that require acknowledgement for the given seat packs.
    
    Args:
        seat_packs: Either a single seat pack dictionary or a list of seat pack dictionaries
                   containing target_seat_pack and cushion_packs
        
    Returns:
        public_desc message from extended_defs that require acknowledgement
        and apply to any seats in the pack
    """
    if not seat_packs:
        return "Mobile XFER"
        
    # Convert single seat pack to list for consistent processing
    if isinstance(seat_packs, dict):
        seat_packs = [seat_packs]
        
    with db_session() as session:
        # Get the section_id from the first seat pack's target_seat_pack
        first_seat = seat_packs[0]['target_seat_pack'][0]
        section_id = first_seat['section_id']
        
        # Get the event_id from the section
        section = session.query(Section).get(section_id)
        if not section:
            logging.warning(f"Section {section_id} not found")
            return "Mobile XFER"
            
        event_id = section.event_id
        
        # Get all extended_defs that require acknowledgement for this event
        #TODO: should really filter by seatmap, but not clear that's important. 
        extended_defs = (
            session.query(ExtendedDef)
            .filter(
                ExtendedDef.event_id == event_id,
                ExtendedDef.display_message_requires_acknowledgement == True
            )
            .all()
        )
        logging.debug(f"extended_def public_desc values: {[ed.public_desc for ed in extended_defs]}")
        if not extended_defs:
            return "Mobile XFER"
            
        # Get all seat IDs from both target and cushion packs
        all_seat_ids = set()
        for pack in seat_packs:
            all_seat_ids.update(seat['seat_id'] for seat in pack['target_seat_pack'])
            if 'cushion_packs' in pack:
                all_seat_ids.update(seat['seat_id'] for seat in pack['cushion_packs'])
            
        # Get all seats from the database
        seats = (
            session.query(Seat)
            .filter(Seat.id.in_(all_seat_ids))
            .all()
        )
        logging.debug(f"seats: {seats}")
        
        # Create a mapping of seat IDs to their seat numbers
        seat_numbers = {
            seat.id: int(seat.seat_index)
            for seat in seats
        }
        
        # Check each extended_def's mappings against the seat index
        messages = []
        for ext_def in extended_defs:
            for mapping in ext_def.mappings:
                # Parse the mask string into ranges
                # Format is like "0-6|305-311"
                mask_ranges = []
                for range_str in mapping.mask.split('|'):
                    if '-' in range_str:
                        start, end = map(int, range_str.split('-'))
                        mask_ranges.append(range(start, end + 1))
                    else:
                        try:
                            mask_ranges.append([int(range_str)])
                        except ValueError:
                            continue
                
                # Check if any seat number matches the mask ranges
                logging.debug(f"mask_ranges: {mask_ranges}")
                logging.debug(f"all_seat_ids: {all_seat_ids}")
                if any(
                    any(seat_numbers.get(seat_id) in mask_range for mask_range in mask_ranges)
                    for seat_id in all_seat_ids
                ):
                    logging.info(f"found match for ext_def: {ext_def}")
                    if ext_def.public_desc:
                        messages.append(ext_def.public_desc)
                    break  # No need to check other mappings for this extended_def
                    
        return " | ".join(messages) if messages else "Mobile XFER"