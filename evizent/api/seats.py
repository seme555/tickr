import logging
from copy import deepcopy
from typing import Optional
from collections import defaultdict
from typing import Sequence, List, Dict, Optional, Any
import hashlib
import time

from evizent.models import (
    Event,
    Venue,
    Seatmap,
    Row,
    Seat,
    Section,
    PriceScale,
    SeatPack,
    ExtendedDef,
    ExtendedDefMapping,
)
from evizent.integrations.ticketscom import (
    PriceScaleMapping,
    SeatAvailability,
    TicketsComClient,
    EventXMLParser,
)
from .events import EventInfo
from .data import db_session
import os

def sync_seat_maps(events: list[EventInfo], called_by_sync_skybox: bool = True):
    """
    Sync seat maps from event info items.

    NOTE: These items are expected to have "seat_map_ids" and "venue_id" populated.
    """
    for event in events:
        logging.info(
            "sync_seat_maps: tickets_event_id=%r seat_map_ids=%r",
            event["tickets_event_id"],
            event["seat_map_ids"],
        )
        sync_event_seat_maps(event, called_by_sync_skybox)

    return events


def hash_xml(xml: str) -> str:
    return hashlib.sha256(xml.encode("utf-8")).hexdigest()


def sync_event_seat_maps(event: EventInfo, called_by_sync_skybox: bool = True):
    client = TicketsComClient()
    seat_map_ids = event.get("seat_map_ids", [])
    event_id = event.get("event_id", None)
    if called_by_sync_skybox:
        seat_map_ids = filter_active_seat_maps(event_id, seat_map_ids)
    if not seat_map_ids:
        logging.info("No active seat maps found for event %s", event["tickets_event_id"])
        return
    
    logging.info("Fetching seat map xml sources for tickets_event_id %s with %d seatmaps...", 
                event["tickets_event_id"], len(seat_map_ids))
    
    batch_size = int(os.getenv('SEATMAP_BATCH_SIZE', '5'))  # Default to 5 seatmaps per batch
    total_processed = 0
    from evizent.models import Seatmap, Event
    overall_start = time.time()
    for i in range(0, len(seat_map_ids), batch_size):
        batch_seat_map_ids = seat_map_ids[i:i+batch_size]
        logging.info("Processing seatmap batch %d/%d: seatmaps %d-%d (%d total)", 
                    (i // batch_size) + 1, 
                    (len(seat_map_ids) + batch_size - 1) // batch_size,
                    i + 1, 
                    min(i + batch_size, len(seat_map_ids)),
                    len(batch_seat_map_ids))
        if event["subdomain"] == "mlb":
            maps = client.get_seat_maps_xml(
                event["agency"],
                event["org_id"],
                event["tickets_pid"],
                batch_seat_map_ids,
                event["subdomain"]
            )
        else:
            maps = client.get_seat_maps_xml(
                event["agency"],
                event["org_id"],
                event["tickets_event_id"],
                batch_seat_map_ids,
                event["subdomain"]
            )
        batch_successful = 0
        for map_id, source in maps:
            seatmap_start = time.time()
            if source is None:
                logging.warning(f"No source data for tickets_event_id {event['tickets_event_id']} seat_map_id {map_id}")
                total_processed += 1
                if called_by_sync_skybox:
                    logging.error(f"RED ALERT: CANT FIND LISTED TICKETS!!!")
                continue
            # --- Change detection logic ---
            xml_hash = hash_xml(source)
            with db_session() as session:
                event_obj = session.query(Event).filter(Event.tickets_event_id == event["tickets_event_id"]).first()
                seatmap_obj = session.query(Seatmap).filter_by(seatmap_id=map_id, event_id=event_obj.id).first()
                if seatmap_obj and seatmap_obj.last_hash == xml_hash:
                    logging.info(f"Skipping seatmap {map_id} for tickets_event_id {event['tickets_event_id']} (unchanged hash)")
                    continue
            # --- End change detection logic ---
            logging.info(
                "Parsing and loading seat map for tickets_event_id %s - seat map %s...",
                event["tickets_event_id"],
                map_id,
            )
            seatmap_data = EventXMLParser().parse_seatmap_xml(source)
            if not called_by_sync_skybox:
                load_seatmap_data(event["tickets_event_id"], event["venue_id"], seatmap_data=seatmap_data,
                                  seatmap_id=map_id)
                update_section_inventory(event["venue_id"], seatmap_data)
                batch_successful += 1
                total_processed += 1
            elif need_to_update_seatmap(event["tickets_event_id"], seatmap_data):
                update_seatmap_data(event["tickets_event_id"], event["venue_id"], seatmap_data=seatmap_data,
                                  seatmap_id=map_id)
                update_section_inventory(event["venue_id"], seatmap_data)
                batch_successful += 1
                total_processed += 1
            else:
                logging.info(f"Skipping seatmap {map_id} for tickets_event_id {event['tickets_event_id']} because it doesn't need to be updated")
            # --- Store new hash after processing ---
            with db_session() as session:
                event_obj = session.query(Event).filter(Event.tickets_event_id == event["tickets_event_id"]).first()
                seatmap_obj = session.query(Seatmap).filter_by(seatmap_id=map_id, event_id=event_obj.id).first()
                if seatmap_obj:
                    seatmap_obj.last_hash = xml_hash
                    session.commit()
            seatmap_end = time.time()
            logging.info(f"Time taken for seatmap {map_id}: {seatmap_end - seatmap_start:.2f} seconds")
        logging.info("Batch completed: %d/%d seatmaps successful in this batch", 
                    batch_successful, total_processed)
    overall_end = time.time()
    logging.info(f"Total time for sync_event_seat_maps (event {event['tickets_event_id']}): {overall_end - overall_start:.2f} seconds")


def locate_in_dict(
        k: str,
        v: Any,
        list_of_dict: Sequence[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """
    Search for a dictionary in a list where the key `k` has the value `v`.

    Parameters:
    ----------
    k : str
        The key to look for in each dictionary.
    v : Any
        The value to match for the given key.
    list_of_dict : List[Dict[str, Any]]
        A list of dictionaries to search.

    Returns:
    -------
    Optional[Dict[str, Any]]
        The first dictionary where x[k] == v, or None if no match is found.
    """

    for idx, x in enumerate(list_of_dict):
        if k not in x:
            continue
        if x[k] == v:
            return x

    return None


def map_if_new_data(
        section: Dict[str, Any],
        section_id: Any,
        event: Any,
        layout_data: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """
    Returns a modified copy of `section` if any values differ from the new data.
    Otherwise, returns None.
    """
    updated = False
    new_section = deepcopy(section)

    if section.get('tickets_section_id') != section_id:
        new_section['tickets_section_id'] = section_id
        updated = True

    if section.get('event_id') != event.id:
        new_section['event_id'] = event.id
        updated = True

    if section.get('desc') != layout_data["desc"]:
        new_section['desc'] = layout_data["desc"]
        updated = True

    if section.get('public_desc', '') != layout_data.get("public_desc", ""):
        new_section['public_desc'] = layout_data.get("public_desc", "")
        updated = True

    if section.get('section_public_code', '') != layout_data.get("section_public_code", ""):
        new_section['section_public_code'] = layout_data.get("section_public_code", "")
        updated = True

    if section.get('short_public_desc', '') != layout_data.get("short_public_desc", ""):
        new_section['short_public_desc'] = layout_data.get("short_public_desc", "")
        updated = True

    if section.get('type') != layout_data["type"]:
        new_section['type'] = layout_data["type"]
        updated = True

    return new_section if updated else None


def convert_to_dict(db_dicts: List[Any]) -> List[Dict[str, Any]]:
    """
    Converts a list of SQLAlchemy model instances into a list of dictionaries
    containing only the column data.

    Parameters:
    ----------
    db_dicts : List[Any]
        List of SQLAlchemy model instances.

    Returns:
    -------
    List[Dict[str, Any]]
        List of dictionaries representing the column data of each model instance.
    """
    return [
        {column.key: getattr(x, column.key) for column in x.__table__.columns}
        for x in db_dicts if hasattr(x, '__table__')
    ]

def _process_extended_definitions_from_seatmap(session, seatmap_data, event, seatmap):
    """
    Process extended definitions from seatmap data and create/update ExtendedDef and ExtendedDefMapping records.
    
    Args:
        session: Database session
        seatmap_data: Parsed seatmap data containing extended definitions
        event: Event object
        seatmap: Seatmap object
    """
    # Process extended definitions from seatmap data
    for ed_data in seatmap_data.get("extended_defs", []):
        # Get or create extended definition
        extended_def = session.query(ExtendedDef).filter_by(
            tickets_extended_def_id=ed_data["id"],
            event_id=event.id
        ).first()

        if not extended_def:
            # Create new extended definition - but seatmap data is often incomplete
            # so only create if we have actual data to work with
            if ed_data.get("code") or ed_data.get("desc") or ed_data.get("public_desc"):
                extended_def = ExtendedDef(
                    tickets_extended_def_id=ed_data["id"],
                    event_id=event.id,
                    code=ed_data.get("code"),
                    desc=ed_data.get("desc"),
                    display_indicator=ed_data.get("display_indicator"),
                    display_message=ed_data.get("display_message"),
                    display_message_requires_acknowledgement=ed_data.get("display_message_requires_acknowledgement", False),
                    display_order=ed_data.get("display_order", 0),
                    extended_group_id=ed_data.get("extended_group_id", 0),
                    public_desc=ed_data.get("public_desc"),
                    public_synopsis=ed_data.get("public_synopsis"),
                    short_public_desc=ed_data.get("short_public_desc"),
                    type=ed_data.get("type"),
                    available_as_filter=ed_data.get("available_as_filter")
                )
                session.add(extended_def)
                logging.info(f"Created new extended definition {ed_data.get('code')} for event {event.id}")
            else:
                # Seatmap data doesn't have enough info - skip creating the ExtendedDef
                # but we still need to create the mapping if we can find the ExtendedDef later
                logging.warning(f"Seatmap data for extended_def {ed_data['id']} lacks complete information - skipping creation")
                continue
        else:
            # ExtendedDef already exists - DO NOT overwrite with potentially incomplete seatmap data
            # The event XML processing (_load_extended_defs) should have already populated complete data
            logging.info(f"Extended definition {extended_def.code} (ID: {extended_def.id}) already exists - preserving existing data")

        session.flush()  # Ensure extended_def has an ID

        # Create or update extended definition mapping - this is what seatmap processing should focus on
        mapping = session.query(ExtendedDefMapping).filter_by(
            extended_def_id=extended_def.id,
            seatmap_id=seatmap.id
        ).first()

        if not mapping:
            mapping = ExtendedDefMapping(
                extended_def_id=extended_def.id,
                seatmap_id=seatmap.id,
                mask=ed_data.get("mask")
            )
            session.add(mapping)
            logging.info(f"Created new extended definition mapping for {extended_def.code} in seatmap {seatmap.id}")
        else:
            mapping.mask = ed_data.get("mask")
            logging.info(f"Updated existing extended definition mapping for {extended_def.code} in seatmap {seatmap.id}")


def load_seatmap_data(
        tickets_event_id: int,
        venue_id: int | None,
        seatmap_data: dict,
        price_mapping: Optional[PriceScaleMapping] = None,
        seatmap_id: Optional[int] = None,
):
    """
    This function is only called by update_scheduled_seatmaps when called_by_sync_skybox is False. 
    Thus this is expected to be the first time the seatmap data is being loaded for an event. Thus if 
    theres no availabily, we can skip the seatmap 'update'. 
    update_seatmap_data is called when called_by_sync_skybox is True and intended to update the seatmap data.
    """
    # Get availability masks from view modes, if no availablity, nothing to load.
    available_selected_mask = None
    for view_mode in seatmap_data.get("view_modes", []):
        if view_mode["code"] == "core":
            available_selected_mask = view_mode["availability"].get("available_selectable_mask")
            break
    if available_selected_mask is None or available_selected_mask == "":
        logging.info(f"No available_selectable_mask found for event {tickets_event_id}, {seatmap_id},skipping")
        return
    #if there's availability, proceed to load the seatmap data
    update_seatmap_data(tickets_event_id, venue_id, seatmap_data, price_mapping, seatmap_id, available_selected_mask)

def update_seatmap_data(tickets_event_id: int, venue_id: int | None, seatmap_data: dict, price_mapping: Optional[PriceScaleMapping] = None, seatmap_id: Optional[int] = None, available_selected_mask: Optional[str] = None):
    """Update/save parsed seatmap data to database"""

    from evizent.models import Event, Venue, Seatmap, Section, Row, Seat, ExtendedDef, ExtendedDefMapping
    from evizent.integrations.ticketscom import PriceScaleMapping

    # Handle None venue_id
    if venue_id is None:
        # TODO: eliminate this if it never appears in the logs, didn't in 3-25-25. Should fix elsewhere if it does.
        logging.error("venue_id is None, attempting to find venue from event")
        with db_session() as session:
            event = session.query(Event).filter(Event.tickets_event_id == tickets_event_id).first()
            if event and event.venue_id:
                venue_id = event.venue_id
                logging.info("Found venue_id %s from event database lookup", venue_id)
            else:
                logging.error("Could not determine venue_id. Cannot load seatmap data.")
                return

    venue_id = int(venue_id)
    # if seatmaps are missing, defective or not found, we should assume seats aren't available.
    logging.debug(
        f"Clearing seat availability prior to processing seatmap for event {tickets_event_id}, seatmap {seatmap_id}")
    set_seats_unavailable(tickets_event_id, seatmap_id)
    if not seatmap_data or not seatmap_data.get("id"):
        logging.error(f"No seatmap data found for event {tickets_event_id}")
        return

    with db_session() as session:
        event = session.query(Event).filter(Event.tickets_event_id == tickets_event_id).first()
        if not event:
            logging.debug('event ', convert_to_dict(session.query(Event).all()))
            raise ValueError(f"Event with tickets_event_id {tickets_event_id} not found")

        event_id = event.id

        # Get or create the Venue
        venue = session.query(Venue).get(venue_id)
        if not venue:
            raise ValueError(f"Venue with ID {venue_id} not found")

        availability, available_selectable_range = _get_availability(
            seatmap_data)

        # Get or create seatmap, seatmap_id + event_id is unique.
        seatmap = (
            session.query(Seatmap)
            .filter_by(seatmap_id=seatmap_data["id"], event_id=event_id)
            .first()
        )
        if not seatmap:
            seatmap = Seatmap(
                seatmap_id=seatmap_data["id"],
                event_id=event_id,
                code=seatmap_data["code"],
                desc=seatmap_data["desc"],
                available_selected_mask=available_selected_mask
            )
            session.add(seatmap)
        else:
            seatmap.available_selected_mask = available_selected_mask
        event.seatmaps.append(seatmap)

        _process_extended_definitions_from_seatmap(session, seatmap_data, event, seatmap)

        # Add price scale data to the price_mapping and update each seat
        pricescale_config = seatmap_data.get("pricescale_config")
        logging.info(f"pricescale_config: {pricescale_config}")
        if not price_mapping:
            price_mapping = PriceScaleMapping()
        price_mapping.add_from_seatmap(pricescale_config, event_id)

        # Process sections/layouts (the two are synonymous). If a section has no availability, no use in processing it.
        all_sections_w_availability = (
            session.query(Section)
            .filter_by(event_id=event.id)
            .filter(Section.available != 0)
            .all()
        )
        logging.debug("Section IDs with availability: %s", [section.id for section in all_sections_w_availability])
        section_dicts = convert_to_dict(all_sections_w_availability)
        logging.debug(f"section_dicts: {section_dicts}")
        
        # Get capacity info to check availability before creating sections
        capacity_info = seatmap_data.get("capacity_info", {})
        section_capacity = capacity_info.get("section_capacity", {})
        
        sections_to_process = []
        for layout_data in seatmap_data.get("layouts", []):
            #logging.debug(f"layout_data: {layout_data}")
            if not layout_data.get("rows"):
                continue

            tickets_section_id = layout_data["rows"][0]["seats"][0]["section_id"]

            #Is this section among those already in the database and with availability > 0?
            section = locate_in_dict('tickets_section_id', tickets_section_id, section_dicts)
            if section is None:
                # if not, create it only if the section will have availability > 0 (based on the seatmap)
                section_capacity_data = section_capacity.get(str(tickets_section_id), {})
                section_available = safe_int(section_capacity_data.get("available", 0))
                
                if section_available > 0:
                    logging.debug(f"Creating new section: {layout_data['code']} with availability {section_available}")
                    section = Section(
                        tickets_section_id=tickets_section_id,
                        seatmap_id=seatmap.id,
                        event_id=event.id,
                        code=layout_data["code"],
                        desc=layout_data["desc"],
                        public_desc=layout_data.get("public_desc", ""),
                        section_public_code=layout_data.get("section_public_code", ""),
                        short_public_desc=layout_data.get("short_public_desc", ""),
                        type=layout_data["type"],
                    )
                    sections_to_process.append([section, layout_data])
                else:
                    logging.debug(f"Skipping creation of section {layout_data['code']} with 0 availability")
            else:
                # Update existing section fields - need to query the actual SQLAlchemy object
                logging.debug(f"Updating existing section: {layout_data['code']}")
                section_obj = (
                    session.query(Section)
                    .filter_by(
                        tickets_section_id=tickets_section_id,
                        event_id=event.id
                    )
                    .all()
                )
                if len(section_obj) > 1:
                    logging.error(f"Multiple sections found for tickets_section_id {tickets_section_id} and event_id {event.id}")
                    continue
                section_obj = section_obj[0]
                if section_obj:
                    #section_obj.code = layout_data["code"] #layout_data["code"] is not the section code
                    section_obj.desc = layout_data["desc"] 
                    section_obj.seatmap_id = seatmap.id
                    section_obj.public_desc = layout_data.get("public_desc", "")
                    section_obj.section_public_code = layout_data.get("section_public_code", "")
                    section_obj.short_public_desc = layout_data.get("short_public_desc", "")
                    section_obj.type = layout_data["type"]
                    
                    sections_to_process.append([section_obj, layout_data])
    
        # preloading PriceScale data and converting that to list of dicts
        all_price_scale = (
            session.query(PriceScale)
            .filter_by(
                event_id=event.id,
            )
            .all()
        )

        price_scale_dicts = convert_to_dict(all_price_scale)
        # Now process each section
        for section, layout_data in sections_to_process:
            if section not in seatmap.sections:
                seatmap.sections.append(section)

            # Initialize counters for seats
            seats_created = 0
            seats_updated = 0

            # Process rows
            row_no = 0
            logging.debug(f"no of rows: {len(layout_data.get('rows', []))}")
            for row_data in layout_data.get("rows", []):
                row_no += 1
                row =(session.query(Row)
                    .filter_by(section_id=section.id, y_cell_coord=row_data["y_cell_coord"])
                    .first())
                if row:
                    logging.info(f'row found row.id: {row.id}, row.section_id: {row.section_id}, row.y_cell_coord: {row.y_cell_coord}')
                
                if not row:
                    logging.info(f'Row for section_id {section.id} and y_cell_coord: {row_data["y_cell_coord"]} don\'t exist creating new')
                    row = Row(section_id=section.id, y_cell_coord=row_data["y_cell_coord"])
                    session.add(row)
                    section.rows.append(row)
                    session.commit()
                      
                all_seats = (
                    session.query(Seat)
                    .filter_by(row_id=row.id)
                    .all()
                )
                
                all_seats_dicts = convert_to_dict(all_seats)
                logging.info(f"row_id: {row.id}, section_id: {section.id}")
                logging.info(f"all_seats_dicts: {all_seats_dicts}")
                seats_to_update = []
                # Process seats
                logging.debug(f"no of seats in row: {len(row_data.get('seats', []))}")
                for seat_data in row_data.get("seats", []):
                    logging.info(f'seat_data: {seat_data}')
                    
                    # Get price scale ID for this seat
                    pricescale_id = None
                    if price_mapping is not None:
                        mapped_price_scale_id = price_mapping.get_pricescale_id(
                            seat_data["seat_index"]
                        )
                        logging.debug(
                            f"Seat {seat_data['seat_index']} in section {section.code} row {seat_data['row_label']} mapped to price scale {mapped_price_scale_id}")
                        if mapped_price_scale_id is not None:
                            price_scale = locate_in_dict('price_scale_id', mapped_price_scale_id, price_scale_dicts)
                            if price_scale is not None:
                                pricescale_id = price_scale['id']
                                logging.debug(
                                    f"Found price scale {pricescale_id} (mapped from {mapped_price_scale_id}) for seat {seat_data['seat_index']}")
                            else:
                                logging.warning(
                                    f"Could not find PriceScale record for price_scale_id={mapped_price_scale_id}, "
                                    f"event_id={event.id} seat_data={seat_data['seat_number']}"
                                )

                    # Create or update seat

                    seat = locate_in_dict('seat_id', seat_data["id"], all_seats_dicts)
                    
                    # logging.info(f'seat {seat}')
                    if seat is not None:
                        update = False
                        # # Update existing seat only if there is new data instead of updating accross the board.

                        if seat['is_available'] != availability.is_available(seat_data["seat_index"]):
                            update = True
                        if seat['available_reason'] != availability.get_reason(seat_data["seat_index"]):
                            update = True
                        if pricescale_id is not None:
                            if seat['price_scale_id'] != pricescale_id:
                                update = True
                         

                        if update is True:
                            seat['is_available'] = availability.is_available(seat_data["seat_index"])
                            seat['available_reason'] = availability.get_reason(seat_data["seat_index"])
                            if pricescale_id is not None:
                                seat['price_scale_id'] = pricescale_id
                            # logging.info(f'updated seat {seat}')
                            seats_to_update.append(seat)

                    else:
                        # No existing seat found - create new one
                        if pricescale_id is not None:
                            if seat_data.get("seat_index") not in available_selectable_range:
                                logging.info(
                                    f"Skipping seat {seat_data.get('seat_index')} - not in availability mask")
                                continue
                            seat_kwargs = {
                                "seat_id": seat_data["id"],
                                "row_id": row.id,
                                "seat_index": seat_data.get("seat_index", 0),
                                "x_coord": seat_data.get("x_coord", 0),
                                "y_coord": seat_data.get("y_coord", 0),
                                "section_id": section.id,
                                "row_label": seat_data[
                                    "row_label"
                                ],  # this the row letter, A, B, C, etc. we'll need for posting inventory
                                "seat_number": seat_data["seat_number"],  # this is the seat number, 1, 2, 3, etc.
                                # We'll need for posting inventory.
                                "is_reserved": seat_data["is_reserved"],
                                "is_available": availability.is_available(seat_data["seat_index"]),
                                "available_reason": availability.get_reason(seat_data["seat_index"]),
                                "price_scale_id": pricescale_id,
                            }
                            seat = Seat(**seat_kwargs)
                            session.add(seat)
                            row.seats.append(seat)
                            session.commit()
                            seats_created += 1
                            logging.debug(
                                f"Created new seat: section={section.code}, row={seat_data['row_label']}, seat={seat_data['seat_number']}, price_scale_id={pricescale_id}")
                        else:
                            logging.debug(
                                f"Skipping seat {seat_data['seat_index']} in section {section.code} row {seat_data['row_label']} - no price scale ID")
                # Query and update only those seats where seats
                logging.debug(f"no of seats_to_update: {len(seats_to_update)}")
                for seat in seats_to_update:
                    
                    update_seat = (
                        session.query(Seat)
                        .filter_by(seat_id=seat['seat_id'], row_id=row.id)
                        .first()
                    )
                    #input(f'update_seat: {seat}\navailable_selectable_range: {available_selectable_range}')
                    if seat['seat_index'] not in available_selectable_range:
                        update_seat.is_available = False
                        update_seat.available_reason = 'Seat not in Availability Mask'
                        logging.info(f'SKIPPED(Not in Availability Mask): {seat['seat_id']}\navailable_selectable_range: {available_selectable_range}')
                    else:
                        update_seat.is_available = seat['is_available']    
                        update_seat.available_reason = seat['available_reason']
                    if pricescale_id is not None:
                        update_seat.price_scale_id = seat['price_scale_id']
                    row.seats.append(update_seat)
                    seats_updated += 1

            logging.info(f"Section.id {section.id}: Created {seats_created} seats, Updated {seats_updated} seats")
        logging.info(f"Committing Total process sections: {len(sections_to_process)}")
        session.commit()
        logging.info(f"Successfully inserted >> {len(sections_to_process)} << sections")


def set_seats_unavailable(tickets_event_id: int, seatmap_id: int):
    """Set all seats to unavailable for a given event and seatmap"""
    """
    Set all seats to unavailable for a given event and seatmap.
    
    Args:
        tickets_event_id: The tickets.com event ID
        seatmap_id: The seatmap ID to update
    """
    with db_session() as session:
        # Get the event
        event = session.query(Event).filter(Event.tickets_event_id == tickets_event_id).first()
        if not event:
            logging.warning(f"Event with tickets_event_id {tickets_event_id} not found")
            return

        # Get the seatmap
        seatmap = session.query(Seatmap).filter_by(seatmap_id=seatmap_id, event_id=event.id).first()
        if not seatmap:
            logging.warning(f"00 Seatmap {seatmap_id} "
                            f"not found for event {tickets_event_id}")
            return

        # Update all seats in this seatmap's sections to unavailable
        seats = (
            session.query(Seat)
            .join(Row, Seat.row_id == Row.id)
            .join(Section, Row.section_id == Section.id)
            .join(Seatmap, Section.seatmap_id == Seatmap.id)
            .filter(Section.event_id == event.id)
            .filter(Seatmap.seatmap_id == seatmap_id)
            .all()
        )

        for seat in seats:
            seat.is_available = False
            seat.available_reason = "Seatmap unavailable"
        session.commit()
        logging.debug(
            f"Reset {len(seats)} seats to unavailable for processing event {tickets_event_id}, seatmap {seatmap_id}")


# TODO: This is erroneous, availability is based on events, not venues
def update_seatmap_availability(venue_id: int, seatmap_data: dict):
    """Update seat availability without creating new records"""
    with db_session() as session:
        seat_availability, available_selectable_range = _get_availability(
            seatmap_data)

        # Update each layout's seats
        for layout_data in seatmap_data["layouts"]:
            for row_data in layout_data["rows"]:
                for seat_data in row_data["seats"]:
                    # Get existing seat
                    
                    seat = (
                        session.query(Seat)
                        .filter(
                            Seat.id == seat_data["id"],
                            Seat.seat_index == seat_data["seat_index"],
                        )
                        .first()
                    )

                    if seat:
                        #input(
                        #    f'update_seat: {seat.__dict__}\navailable_selectable_range: {available_selectable_range}')
                        if seat.seat_index not in available_selectable_range:
                            seat.is_available = False
                            seat.available_reason =  'Not in Availability Mask'
                            logging.info(
                                '(Not in Availability Mask): {seat.id}\navailable_selectable_range: {available_selectable_range}')
                        else:
                            # Update availability
                            # Update the seat
                            seat.is_available = seat_availability.is_available(seat_data["seat_index"])
                            seat.available_reason = seat_availability.get_reason(
                                seat_data["seat_index"]
                            )


def safe_int(val):
    """used to avoid runtime errors"""
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def update_section_inventory(venue_id: int | None, seatmap_data: dict):
    """Update section inventory based on seatmap metadata. Not actual seat-level data."""
    if venue_id is None:
        logging.error("Cannot update section inventory: venue_id is None")
        return

    if not seatmap_data.get("capacity_info"):
        return

    capacity_info = seatmap_data["capacity_info"]
    section_capacity = capacity_info.get("section_capacity", {})

    with db_session() as session:
        all_sections = session.query(Section).all()
        section_dicts = convert_to_dict(all_sections)

        sections_updated = []

        for section_id, data in section_capacity.items():
            section = locate_in_dict('id', section_id, section_dicts)
            if section:
                available = safe_int(data.get("available"))
                # Skip sections with 0 availability - don't update them
                if available > 0:
                    section['available'] = available
                    section['capacity'] = safe_int(data.get("total"))
                    section['max_contiguous'] = safe_int(data.get("max_contiguous"))
                    sections_updated.append(section)
                else:
                    logging.debug(f"Skipping section {section_id} with 0 availability")
            else:
                logging.warning(f"Section with id {section_id} not found for venue {venue_id}")

        for section in sections_updated:
            u_section = session.query(Section).filter_by(id=section['id']).first()
            if u_section:
                u_section.available = section['available']
                u_section.capacity = section['capacity']
                u_section.max_contiguous = section['max_contiguous']

        session.commit()
        logging.info(f"Updated inventory for {len(sections_updated)} sections")

def mask_to_range(masks: str) -> list:
    if masks is None or masks == '':
        return []
    mask_range = []
    for mask in masks.split('|'):
        mask = mask.strip()  # Remove any whitespace
        if not mask:  # Skip empty masks
            continue
        if len(mask.split('-'))==1:
            mask_range.append(int(mask))
            continue
        a, b = mask.split('-')
        mask_range += list(range(int(a), int(b)+1))
    return mask_range
def _get_availability(seatmap_data: dict) -> SeatAvailability | None:
    for view_mode in seatmap_data.get("view_modes", []):
        if view_mode["code"] == "core":
            availability_mask = view_mode['availability'].get(
                'available_selectable_mask')
            logging.info(f'view_mode: {view_mode}')
            available_selectable_mask = mask_to_range(availability_mask)
            logging.info(f'available_selectable_mask {available_selectable_mask}')
            
            return SeatAvailability(view_mode["availability"]), available_selectable_mask
    return SeatAvailability({}), []


def need_to_update_seatmap(tickets_event_id: int, seatmap_data: dict) -> bool:
    """Check if the seatmap needs to be updated based on the status of the seatpacks in that seatmap:
    If there are no seatpacks with status "active" in the section corresponding to that seatmap, return False
    If there are seatpacks with status "active" in the section corresponding to that seatmap, return True
    """
    # TODO: if an active seatpack is found in that seatmap, then check if any of the seats in the target or cusion seatpacks are unavailable.
    # If so, return True, otherwise return False    
    with db_session() as session:
        event = session.query(Event).filter(Event.tickets_event_id == tickets_event_id).first()
        if not event:
            logging.warning(f"Event with tickets_event_id {tickets_event_id} not found")
            return False

        # Get the seatmap ID from the data
        seatmap_id = seatmap_data.get("id")
        if not seatmap_id:
            logging.warning(f"No seatmap ID found in seatmap data for tickets_event_id {tickets_event_id}")
            return False

        # Get sections from the database that are associated with this seatmap
        seatmap = session.query(Seatmap).filter(Seatmap.seatmap_id == seatmap_id, Seatmap.event_id == event.id).first()
        if not seatmap:
            logging.warning(f"No seatmap found in database for tickets_event_id {tickets_event_id} and seatmap {seatmap_id}")
            return False
        
        sections = session.query(Section).filter(Section.seatmap_id == seatmap.id).all()
        if not sections:
            logging.warning(f"No sections found in seatmap data for tickets_event_id {tickets_event_id}")
            return False

        # Check if available_selected_mask has changed, if not, no need to update the data.
        new_available_selected_mask = None
        for view_mode in seatmap_data.get("view_modes", []):
            if view_mode["code"] == "core":
                new_available_selected_mask = view_mode["availability"].get("available_selectable_mask")
                break
        
        db_mask = seatmap.available_selected_mask
        xml_mask = new_available_selected_mask
        
        # Handle None values and strip whitespace for comparison
        db_mask_clean = db_mask.strip() if db_mask else None
        xml_mask_clean = xml_mask.strip() if xml_mask else None
               
        if db_mask_clean == xml_mask_clean:
            logging.info(f"Available selected mask UNCHANGED for tickets_event_id {tickets_event_id} seatmap {seatmap_id} - skipping update")
            return False
        else:
            logging.info(f"Available selected mask CHANGED for tickets_event_id {tickets_event_id} seatmap {seatmap_id}: "
                        f"DB={db_mask_clean} vs XML={xml_mask_clean}")

        # Check if any seatpacks exist for these sections, if not, no need to update the seatmap.
        seatpacks = (
            session.query(SeatPack)
            .filter(
                SeatPack.event_id == event.id,
                SeatPack.section_id.in_([s.id for s in sections]),
                SeatPack.status == "active"
            )
            .first()
        )
        if seatpacks is None:
            logging.warning(f"No seatpacks found for tickets_event_id {tickets_event_id} and seatmap {seatmap_id}")
            return False
        else:
            logging.info(f"Found active seatpack for tickets_event_id {tickets_event_id} and seatmap {seatmap_id}")
            return True

def filter_active_seat_maps(event_id: int, seat_map_ids: list[int]) -> list[int]:
    """Filter out seatmaps that are not active"""
    with db_session() as session:
        # Get the event first
        event = session.get(Event, event_id)
        if not event:
            logging.warning(f"Event with event_id {event_id} not found")
            return []

        # Query for seatmaps that have active, broadcast seatpacks for this event
        active_seatmap_ids = (
            session.query(Seatmap.seatmap_id)
            .distinct()
            .join(Section, Section.seatmap_id == Seatmap.id)
            .join(SeatPack, SeatPack.section_id == Section.id)
            .filter(
                Seatmap.event_id == event.id,
                SeatPack.status == "active",
                SeatPack.broadcast == True
            )
            .all()
        )
        # Convert list of tuples to list of ids, we're ignoring the provided seat_map_ids, not clear what they are for.
        result = [seatmap_id for (seatmap_id,) in active_seatmap_ids]
        return result
