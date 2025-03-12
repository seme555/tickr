import logging
from collections import defaultdict
from typing import TypedDict
from datetime import datetime, timedelta, UTC
from dateutil import parser as dateutil, tz
from sqlalchemy.orm.exc import NoResultFound

from evizent.models import (
    Event,
    Schedule,
    Venue,
    PriceScale,
    Price,
    BuyerType,
    Section,
    ExtendedDef,
    ExtendedDefMapping,
    Seatmap,
)
from evizent.integrations.ticketscom import (
    TicketsComClient,
    EventXMLParser,
    get_seatmap_ids,
)
from evizent.integrations.skybox import SkyboxClient
from evizent.utils import convert_date
from .data import Session, db_session, update_or_create, get_or_create


class EventInfo(TypedDict):
    event_id: int
    tickets_event_id: int
    tickets_pid: int | None
    agency: str
    org_id: str
    seat_map_ids: list[str] | None
    venue_id: int | None


def get_scheduled_events(ignore_cuttoff=False, full_price_only=False) -> list[EventInfo]:
    """
    Returns a list of EventInfo dicts with status='scheduled' from the database.
    'Scheduled' events are events that are scheduled, but not yet populated with seatmaps, other event details, etc.
    'Active' events are events that are actively selling tickets.

    This will only return scheduled events in the next 24 hours unless `ignore_cuttoff = True`
    """
    with db_session() as session:
        current_time = datetime.now(tz=UTC)

        if not ignore_cuttoff:
            future_cutoff = current_time + timedelta(hours=24)
        else:
            future_cutoff = current_time  # past events drop off the exchanges anyway.

        query = (
            session.query(Event, Schedule)
            .join(Schedule)
            .filter(
                Event.status == "scheduled",
                Event.event_date >= future_cutoff,
            )
        )

        # Add full_price filtering if requested
        if full_price_only:
            query = query.join(BuyerType).filter(BuyerType.full_price == True)
            logging.info("Filtering scheduled events to full_price only")

        events = query.all()

        event_list = [
            {
                "event_id": event.id,
                "tickets_pid": event.tickets_pid,
                "tickets_event_id": event.tickets_event_id,
                "agency": schedule.agency,
                "org_id": schedule.org_id,
                "subdomain": schedule.subdomain,
            }
            for event, schedule in events
        ]

        logging.info(f"Found {len(event_list)} scheduled events (full_price_only={full_price_only})")
        return event_list

def get_active_events(ignore_cuttoff=True, full_price_only=False) -> list[EventInfo]:
    """
    Returns a list of EventInfo dicts with status='active' from the database.
    'active' events are populated with seatmaps, etc.
    'Active' events are events that are actively selling tickets.

    This will only return scheduled events in the next 24 hours unless `ignore_cuttoff = True`
    """
    with db_session() as session:
        current_time = datetime.now(tz=UTC)

        if not ignore_cuttoff:
            future_cutoff = current_time + timedelta(hours=24)
        else:
            future_cutoff = current_time  # past events drop off the exchanges anyway.

        events = (
            session.query(Event, Schedule)
            .join(Schedule)
            .filter(
                Event.status == "active",
                Event.event_date >= future_cutoff,
            )
            .all()
        )

        # Add full_price filtering if requested
        if full_price_only:
            query = query.join(BuyerType).filter(BuyerType.full_price == True)
            logging.info("Filtering active events to full_price only")

        event_list = [
            {
                "event_id": event.id,
                "tickets_event_id": event.tickets_event_id,
                "tickets_pid": event.tickets_pid,
                "agency": schedule.agency,
                "org_id": schedule.org_id,
                "subdomain": schedule.subdomain,
            }
            for event, schedule in events
        ]

        logging.info(f"Found {len(event_list)} active events (full_price_only={full_price_only})")
        return event_list

def get_active_scheduled_events(event_ids: list[str] = None, ignore_cutoff=False, full_price_only=False) -> list[EventInfo]:
    """
    Returns a list of EventInfo dicts with events that have a skybox_event_id from the database.
    
    This function mirrors get_scheduled_events with two key differences:
    1. Further filters the returned events by only those events that have a skybox_event_id
    2. If a list of event_ids is passed, it returns an event_list with only those events,
       regardless of if they are status = scheduled or not
    
    Args:
        event_ids: Optional list of skybox_event_ids as strings to filter by
        ignore_cutoff: If False, only returns events in the next 24 hours
        full_price_only: If True, only returns events with full_price buyer types
    
    Returns:
        List of EventInfo dicts
    """
    with db_session() as session:
        current_time = datetime.now(tz=UTC)

        if not ignore_cutoff:
            future_cutoff = current_time + timedelta(hours=24)
        else:
            future_cutoff = current_time  # past events drop off the exchanges anyway.

        # Base query - join Event and Schedule
        query = (
            session.query(Event, Schedule)
            .join(Schedule)
            .filter(
                Event.skybox_event_id.isnot(None),  # Only events with skybox_event_id
                Event.event_date >= future_cutoff,
            )
        )

        # If specific event_ids are provided, filter by them (ignore status)
        if event_ids:
            # Convert string event_ids to integers for filtering
            event_ids_int = [int(eid) for eid in event_ids if eid.isdigit()]
            query = query.filter(Event.tickets_event_id.in_(event_ids_int))
        else:
            # If no specific event_ids, filter by scheduled status
            query = query.filter(Event.status == "scheduled")

        # Add full_price filtering if requested
        if full_price_only:
            query = query.join(BuyerType).filter(BuyerType.full_price == True)
            logging.info("Filtering active scheduled events to full_price only")

        events = query.all()

        event_list = [
            {
                "event_id": event.id,
                "tickets_pid": event.tickets_pid,
                "tickets_event_id": event.tickets_event_id,
                "skybox_event_id": event.skybox_event_id,
                "agency": schedule.agency,
                "org_id": schedule.org_id,
                "subdomain": schedule.subdomain,
                "seat_map_ids": [str(seatmap.seatmap_id) for seatmap in event.seatmaps] if event.seatmaps else None,
                "venue_id": event.venue_id,
            }
            for event, schedule in events
        ]

        logging.info(f"Found {len(event_list)} active scheduled events (full_price_only={full_price_only}, event_ids_filter={bool(event_ids)})")
        return event_list

def load_event_data(agency: str, org_id: str, events: list[dict], subdomain: str):
    """
    Loads event data into the the database, will not overwrite existing events, but will update
    them.
    """
    with db_session() as session:
        schedule = _get_or_create_schedule(session, agency, org_id, subdomain)
        updated_count = 0  # Initialize counter

        for event_data in events:
            logging.debug(f"event_data: {event_data}")
            event = session.query(Event).filter_by(tickets_event_id=event_data["eventId"]).first()

            # Create new event if it doesn't exist
            if not event:
                event = Event()
                event.status = "scheduled"
                session.add(event)
                logging.info(f"Creating new event: {event_data['description']}")
            else:
                logging.info(f"Updating existing event: {event_data['description']} (ID: {event.id})")

            # Parse dates
            event_date = datetime.fromisoformat(
                event_data["dateDetails"]["dateTime"].replace("Z", "+00:00")
            )
            onsale_date = datetime.fromisoformat(
                event_data["dateDetails"]["onsaleDate8601"].replace("Z", "+00:00")
            )
            offsale_date = datetime.fromisoformat(
                event_data["dateDetails"]["offsaleDate8601"].replace("Z", "+00:00")
            )

            # Update event fields
            event.tickets_event_id = event_data["eventId"]
            # event.venue_id = venue.id # high level event data doesn't have.
            event.tickets_pid = event_data["id"]
            event.name = event_data["description"]
            
            # Debug logging for tickets_pid
            logging.info(f"Setting event {event_data['description']}: tickets_event_id={event_data['eventId']}, tickets_pid={event_data['id']}")
            event.publicSynopsis = event_data.get("publicSynopsis", "")
            event.event_date = event_date
            event.onsale_date = onsale_date
            event.offsale_date = offsale_date
            event.schedule_id = schedule.id
            updated_count += 1

        # Session commit handled by db_session context manager
        logging.info(f"Updated {updated_count} events for {agency} {org_id}")


# event_data is the eventmap data from ticketscom
#example event_data: https://drive.google.com/file/d/1pAhoau_Oqcm42FBKy9sN0-Ak63hgtofb/view?usp=sharing
def load_event_map(session, event_map):
    venue = _get_or_create_venue(session, event_map["venue"])
    
    # Get all events with this tickets_event_id
    events = session.query(Event).filter_by(tickets_event_id=event_map["event"]["id"]).all()
    
    if len(events) > 1:
        logging.warning(f"Found multiple events with tickets event id: {event_map['event']['id']}, using the most recent one")
        # Sort by ID (assuming higher ID means more recent) and take the last one
        event = sorted(events, key=lambda e: e.id)[-1]
    else:
        event = _get_or_create_event(session, venue, event_map["event"])
    
    session.flush()
    if not event:
        logging.warning(f"No event found or created for tickets event {event_map}")
        return None, None
    
    _load_buyer_types(session, event, event_map)
    _load_price_scales(session, event, event_map)
    logging.debug(f"loading price_scales: {event.price_scales}")
    #TODO: add seatmap_id in the below
    _load_sections_with_inventory(session, event, event_map)
    _load_extended_defs(session, event, event_map)
    # Create basic seatmap records so seatmap IDs are persisted to database
    _load_seatmaps(session, event, event_map)

    # Log important IDs for debugging
    logging.debug(
        "Loaded event: id=%s, tickets_event_id=%s, venue_id=%s",
        event.id,
        event.tickets_event_id,
        event.venue_id,
    )

    # Check the venue relationship is correct
    db_venue = session.query(Venue).get(event.venue_id)
    if db_venue:
        logging.debug(
            "  Corresponding venue: id=%s, tickets_venue_id=%s",
            db_venue.id,
            db_venue.tickets_venue_id,
        )
    # Session commit handled by db_session context manager
    return event.id, event


def sync_event_maps(events: list[EventInfo]):
    results = []

    # Group events by (agency, org_id, subdomain)
    groups = defaultdict(list)
    for event in events:
        subdomain = event.get("subdomain", None)
        key = (event["agency"], event["org_id"], subdomain)
        groups[key].append(event)

    # Sync each group in sequence
    for key, group_events in groups.items():
        agency, org_id, subdomain = key
        results.extend(sync_event_group(agency, org_id, subdomain, group_events))

    return results

def sync_event_group(agency: str, org: str, subdomain: str, events: list[EventInfo]):
    """This 'syncs' a group of events, a group is a set of events that share the same schedule:
    agency, org_id, and subdomain. Helps with session management presumably."""

    client = TicketsComClient()
    if subdomain == "mlb":
        # Debug logging for MLB events
        for event in events:
            logging.info(f"MLB event: tickets_event_id={event.get('tickets_event_id')}, tickets_pid={event.get('tickets_pid')}")
        tickets_events = {event["tickets_pid"]: event for event in events}
    else:
        tickets_events = {event["tickets_event_id"]: event for event in events}

    logging.info(
        f"Fetching event map xml sources for {agency} {org} on {subdomain} -- {len(tickets_events)} events..."
    )
    logging.debug(f"Events: {tickets_events}")

    # Log each ticket ID being requested
    ticket_ev_ids = list(tickets_events.keys())
    logging.info(f"Requesting maps for {len(ticket_ev_ids)} tickets.com event IDs: {ticket_ev_ids}")

    maps = client.get_event_maps_xml(agency, org, tickets_events.keys(), subdomain)

    # Count the returned maps and log which ticket IDs got maps
    map_list = list(maps)  # Convert generator to list so we can analyze it
    logging.info(f"Received {len(map_list)} maps out of {len(ticket_ev_ids)} requested")

    # Log which ticket IDs got maps and which didn't
    returned_ticket_ids = [ticket_id for ticket_id, source in map_list if source is not None]
    missing_ticket_ids = set(ticket_ev_ids) - set(returned_ticket_ids)

    if returned_ticket_ids:
        logging.debug(f"Got maps for these ticket IDs: {returned_ticket_ids}")

    if missing_ticket_ids:
        logging.warning(f"Missing maps for these ticket IDs: {missing_ticket_ids}")

     # Process all maps within a single session
    with db_session() as session:
        # Process the maps we did receive
        for ticket_event_id, source in map_list:
            if source is None:
                logging.warning(f"No source data for tickets.com Event ID {ticket_event_id}")
                continue

            event_info = tickets_events[int(ticket_event_id)]
            logging.debug("parsing and loading event map for event %s...", ticket_event_id)

            #try:
            event_map = EventXMLParser().parse_event_xml(source)

            # Debug logging for venue data - print relevant IDs
            venue_data = event_map["venue"]
            logging.debug("Venue data for event %s:", ticket_event_id)
            logging.debug("  tickets.com venue code: %s", venue_data.get("code"))
            logging.debug("  venue_id field: %s", venue_data.get("venue_id"))

            # Print first 1000 chars of XML source for analysis
            sample_xml = source[:1000] + "..." if len(source) > 1000 else source
            logging.debug("Sample XML data: %s", sample_xml)

            # Get the database event ID and event object from the loaded event map
            db_event_id, db_event = load_event_map(session, event_map)
            
            # Update event_info with venue_id directly from the db event object
            if db_event and db_event.venue_id:
                event_info["venue_id"] = db_event.venue_id
                logging.debug(
                    "Using database-generated venue_id from event: %s", event_info["venue_id"]
                )
            else:
                logging.warning(f"No venue_id found for event {ticket_event_id}")
                # Fallback: try to look up the venue by tickets_venue_code
                tickets_venue_code = event_map["venue"]["code"]
                venue = (
                    session.query(Venue)
                    .filter_by(code=tickets_venue_code)
                    .first()
                )

                if venue:
                    event_info["venue_id"] = venue.id
                    event_info["venue_code"] = venue.code
                    logging.debug(
                        "Found venue by tickets_venue_id: using venue.id=%s", venue.id
                    )

                    # If we found the event but venue_id wasn't set correctly, update it
                    if db_event and not db_event.venue_id:
                        logging.warning(
                            "Fixing missing venue_id on event %s to %s", db_event.id, venue.id
                        )
                        db_event.venue_id = venue.id

                else:
                    # Last resort fallback to using the original venue code
                    original_venue_code = tickets_venue_code
                    logging.warning(
                        "Failed to find any venue record. Using original tickets_venue_code: %s",
                        original_venue_code,
                    )
                    event_info["venue_code"] = original_venue_code

            event_info["seat_map_ids"] = get_seatmap_ids(event_map)

            logging.debug(
                "Final event_info for event %s:, venue_id=%s, seat_map_ids=%s",
                event_info["tickets_event_id"],
                event_info.get("venue_id"),
                event_info["seat_map_ids"],
            )

            yield event_info
            #except Exception as e:
            #    logging.error(f"Error processing event map for ticket ID {ticket_event_id}: {str(e)}")
            #    # Continue with the next event rather than failing the entire process


def get_skybox_event_matches():
    """
    Matches events from Skybox with events in the database based on venue and event date.
    Returns a list of tuples [(db_event, skybox_event)].
    """
    client = SkyboxClient()
    matched_events = []

    with db_session() as session:
        # Get venues with a Skybox ID
        venues = session.query(Venue.skybox_venue_id).filter(Venue.skybox_venue_id.isnot(0)).all()

        if not venues:
            return []  # No venues with Skybox IDs, return early

        for (venue_id,) in venues:
            events = client.search_events_by_venue_id(venue_id=venue_id)

            if not events:
                continue  # No events found for this venue, move to next

            for event in events:
                event_date = dateutil.parse(event["date"])

                db_events = (
                    session.query(Event)
                    .join(Venue)
                    .filter(Venue.skybox_venue_id == venue_id)
                    .filter(Event.event_date == event_date)
                    .all()
                )

                # Skip if any matching event already has a skybox_event_id
                if any(db_event.skybox_event_id for db_event in db_events):
                    continue

                # Collect valid matches
                for db_event in db_events:
                    matched_events.append((db_event, event))

    return matched_events

def save_event_map(agency: str, org: str, event_id: int, subdomain: str):
    """
    Save event map XML to a JSON file for debugging/archival purposes.
    
    Args:
        agency: The agency code
        org: The organization ID 
        event_id: The tickets.com event ID
        subdomain: The subdomain (mpv or mlb)
    """
    import json
    import os
    from datetime import datetime
    from evizent.integrations.ticketscom import TicketsComClient

    # Create maps directory if it doesn't exist
    maps_dir = os.path.join("data", "maps")
    os.makedirs(maps_dir, exist_ok=True)

    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{agency}_{org}_{event_id}_{timestamp}.json"
    filepath = os.path.join(maps_dir, filename)

    # Get event map XML
    client = TicketsComClient()
    xml_source = client.get_event_maps_xml(agency, org, [event_id], subdomain)
    # Save raw XML to file for debugging
    xml_dir = os.path.join("data", "xml")
    os.makedirs(xml_dir, exist_ok=True)
    xml_filename = f"{agency}_{org}_{event_id}_{timestamp}.xml"
    xml_filepath = os.path.join(xml_dir, xml_filename)

    # Save XML for each event
    for ticket_id, source in xml_source:
        if source is not None and int(ticket_id) == int(event_id):
            with open(xml_filepath, 'w') as f:
                f.write(source)
            logging.info(f"Saved raw XML to {xml_filepath}")
            break
    # Parse XML to dict
    from evizent.integrations.ticketscom import EventXMLParser
    event_map = None
    for ticket_id, source in xml_source:
        if source is not None and int(ticket_id) == int(event_id):
            event_map = EventXMLParser().parse_event_xml(source)
            break

    if event_map:
        # Save to JSON file
        with open(filepath, 'w') as f:
            json.dump(event_map, f, indent=2)
        logging.info(f"Saved event map to {filepath}")
    else:
        logging.warning(f"No event map data found for event {event_id}")

def save_seatmap(agency: str, org: str, event_id: int, seatmap_id: int, subdomain: str):
    """
    Save seatmap XML to a JSON file for debugging/archival purposes.
    
    Args:
        agency: The agency code 
        org: The organization ID 
        event_id: The tickets.com event ID
        seatmap_id: The tickets.com seatmap ID
        subdomain: The subdomain (mpv or mlb)
    """
    import json
    import os   
    from datetime import datetime
    from evizent.integrations.ticketscom import TicketsComClient, EventXMLParser

    # Create maps directory if it doesn't exist
    maps_dir = os.path.join("data", "maps")
    os.makedirs(maps_dir, exist_ok=True)    

    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{agency}_{org}_{event_id}_{seatmap_id}_{timestamp}.json"
    filepath = os.path.join(maps_dir, filename)     

    # Get seatmap XML
    client = TicketsComClient()
    maps = client.get_seat_maps_xml(agency, org, event_id, [seatmap_id], subdomain)
    # Save raw XML to file for debugging
    xml_dir = os.path.join("data", "xml")
    os.makedirs(xml_dir, exist_ok=True)
    xml_filename = f"{agency}_{org}_{event_id}_{seatmap_id}_{timestamp}.xml"
    xml_filepath = os.path.join(xml_dir, xml_filename)
    
    # The XML source generator yields tuples (id, xml_content)
    # We need to extract the actual XML content
    xml_content = None
    for id_value, source in maps:
        if source is not None:
            xml_content = source
            # Save the XML to file for debugging
            with open(xml_filepath, 'w') as f:
                f.write(source)
            logging.info(f"Saved raw XML to {xml_filepath}")
    
    if xml_content is None:
        logging.warning(f"No seatmap data found for event {event_id} and seatmap {seatmap_id}")
        return

    # Parse XML to dict
    seatmap = None
    try:
        seatmap = EventXMLParser().parse_seatmap_xml(xml_content)
    except Exception as e:
        logging.error(f"Error parsing seatmap XML: {str(e)}")
        logging.debug(f"XML source type: {type(xml_content)}")
        if xml_content:
            logging.debug(f"XML source sample: {str(xml_content)[:500]}")
        return

    if seatmap:
        # Save to JSON file
        with open(filepath, 'w') as f:
            json.dump(seatmap, f, indent=2)
        logging.info(f"Saved seatmap to {filepath}")
    else:
        logging.warning(f"No seatmap data found for event {event_id} and seatmap {seatmap_id}")
        
def _get_or_create_schedule(session: Session, agency: str, org_id: str, subdomain: str):
    schedule = session.query(Schedule).filter_by(agency=agency, org_id=org_id).first()
    if not schedule:
        schedule = Schedule(agency=agency, org_id=org_id, active=True, subdomain=subdomain)
        session.add(schedule)
    elif schedule.subdomain != subdomain:
        # Update subdomain if it has changed
        schedule.subdomain = subdomain
    return schedule


def _load_buyer_types(session: Session, event: Event, event_data: dict):
    # Add buyer types and their prices
    venue_data = event_data["venue"]
    for bt_data in venue_data.get("buyer_types", []):
        # First check if buyer type already exists for this event
        buyer_type = (
            session.query(BuyerType)
            .filter(
                BuyerType.tickets_buyer_type_id == bt_data["id"],
                BuyerType.event_id == event.id,
            )
            .first()
        )

        if not buyer_type:
            buyer_type = BuyerType(
                tickets_buyer_type_id=bt_data["id"],
                code=bt_data["code"],
                buyer_type_group_id=bt_data["buyer_type_group_id"],
                defaultable=bt_data["defaultable"],
                desc=bt_data["desc"],
                display_indicator=bt_data["display_indicator"],
                display_order=bt_data["display_order"],
                full_price=bt_data["full_price"],
                min_tickets=bt_data["min_tickets"],
                public_desc=bt_data["public_desc"],
                public_synopsis=bt_data["public_synopsis"],
                short_public_desc=bt_data["short_public_desc"],
                user_selectable=bt_data["user_selectable"],
                event_id=event.id,  # Ensure event_id is set
            )
            session.add(buyer_type)
            session.flush()  # Ensure buyer_type has an ID before adding to relationship
        else:
            # Log differences between existing and new data, If there are multiple types with the same id, we'll have to fix that.
            logging.debug(f"Found existing buyer_type with id {bt_data['id']}")
            for key, new_value in bt_data.items():
                if hasattr(buyer_type, key):
                    existing_value = getattr(buyer_type, key)
                    if existing_value != new_value:
                        logging.debug(f"Buyer Type {bt_data['id']} difference in {key}:")
                        logging.debug(f"  Existing: {existing_value}")
                        logging.debug(f"  New: {new_value}")

        # Only append if it's not already in the relationship
        if buyer_type not in event.buyer_types:
            event.buyer_types.append(buyer_type)


def _load_price_scales(session: Session, event: Event, event_data: dict):
    """
    Add price scales, merges information with price structure
    """
    # Create a mapping of price scale IDs to price scales for easy lookup
    # same as the price_structure, ie 1001: with the various price for that type of seat.
    price_structure_scales = {
        int(ps["id"]): ps  # Convert string id to int
        for ps in event_data.get("price_structure", {}).get("pricescales", [])
    }
    logging.debug(f"price_structure_scales: {price_structure_scales}")

    venue_data = event_data["venue"]
    for ps_data in venue_data.get("pricescales", []):
        ps_id = ps_data["id"]
        ps_structure = price_structure_scales.get(ps_id, {})

        # ps_id + event_id gives a unique price scale.
        price_scale = (
            session.query(PriceScale)
            .filter(PriceScale.price_scale_id == ps_id, PriceScale.event_id == event.id)
            .first()
        )

        if not price_scale:
            logging.debug(f"not found price scale: {ps_id} for event: {event.id}")
            price_scale = PriceScale(
                event_id=event.id,
                price_scale_id=ps_data["id"],  # this id + event_id gives the standard price.
                code=ps_data["code"],
                color=ps_data["color"],
                desc=ps_data["desc"],
                display_order=ps_data["display_order"],
                min_tickets=ps_data["min_tickets"],
                pricescale_group_id=ps_data["pricescale_group_id"],
                public_desc=ps_data["public_desc"],
                public_synopsis=ps_data["public_synopsis"],
                short_public_desc=ps_data["short_public_desc"],
                text_color=ps_data["text_color"],
                ref_price=ps_structure.get("ref_price", 0.0),
                all_in_ref_price=ps_structure.get("all_in_ref_price", 0.0),
                currency=ps_structure.get("currency", "USD"),
            )
            session.add(price_scale)
            session.flush()  # Ensure price_scale has an ID before adding prices
            logging.debug(f"added price_scale: {price_scale.id}")
        else:
            # Update existing price scale with latest data from price structure
            logging.debug(f"updating existing price scale: {ps_id} for event: {event.id}")
            if ps_structure:
                price_scale.ref_price = ps_structure.get("ref_price", price_scale.ref_price or 0.0)
                price_scale.all_in_ref_price = ps_structure.get("all_in_ref_price", price_scale.all_in_ref_price or 0.0)
                price_scale.currency = ps_structure.get("currency", price_scale.currency or "USD")
                session.add(price_scale)
                logging.debug(f"updated price_scale {ps_id}: ref_price={price_scale.ref_price}, all_in_ref_price={price_scale.all_in_ref_price}")

        # Add buyer type prices from price structure
        if ps_structure:
            for bt_data in ps_structure.get("buyer_types", []):
                # Get or create buyer type first
                buyer_type = (
                    session.query(BuyerType)
                    .filter_by(
                        tickets_buyer_type_id=bt_data["id"],
                        event_id=event.id,
                    )
                    .first()
                )
                
                if not buyer_type:
                    logging.warning(f"Buyer type {bt_data['id']} not found for event {event.id}")
                    continue

                # Check if price already exists
                existing_price = (
                    session.query(Price)
                    .filter_by(
                        price_scale_id=price_scale.id,
                        buyer_type_id=buyer_type.id,
                    )
                    .first()
                )

                if not existing_price:
                    buyer_type_price = Price(
                        price_scale_id=price_scale.id,
                        buyer_type_id=buyer_type.id,
                        price=bt_data["price"],
                        all_in_price=bt_data["all_in_price"],
                        currency=bt_data["currency"],
                    )
                    logging.debug(f"adding buyer_type_price: {buyer_type_price.id}")
                    session.add(buyer_type_price)
                else:
                    # Update existing price with latest data
                    existing_price.price = bt_data["price"]
                    existing_price.all_in_price = bt_data["all_in_price"]
                    existing_price.currency = bt_data["currency"]
                    session.add(existing_price)
                    logging.debug(f"updated existing price for buyer_type {bt_data['id']}: price={existing_price.price}, all_in_price={existing_price.all_in_price}")


def _load_sections_with_inventory(session: Session, event: Event, event_map: dict):
    """
    Add or update sections with inventory to the database
    """
    logging.debug(f"Loading sections with inventory, event_data: {event_map}")
    #TODO: filter out sections that don't have inventory
    inventory_data = event_map["master_config"].get("section_inventory", {}).get("sections", [])
    logging.debug(f"inventory_data: {inventory_data}")
    inventory_map = {inv["id"]: inv for inv in inventory_data}
    logging.debug(f"inventory_map: {inventory_map}")
    logging.debug(f"event_map['master_config']['sections']: {event_map['master_config'].get('sections', [])}")
    # Get list of sections with non-zero availability
    sections_with_inventory = [
        section for section in event_map["master_config"].get("sections", [])
        if str(section.get("id")) in inventory_map and int(inventory_map[str(section.get("id"))]["available"]) > 0
    ]
    logging.debug(f"Sections with inventory: {[s.get('id') for s in sections_with_inventory]}")
    for section_data in sections_with_inventory:
        section_id = int(section_data["id"])
        filter_by = {"tickets_section_id": section_id, "event_id": event.id}

        # Check for multiple sections with same tickets_section_id and event_id
        existing_sections = session.query(Section).filter_by(**filter_by).all()
        if len(existing_sections) > 1:
            logging.warning(
                f"Found multiple sections with tickets_section_id={section_id} and event_id={event.id}. "
                f"Using the most recent one (ID: {existing_sections[-1].id})"
            )
            section = existing_sections[-1]  # Use the most recent section
            created = False
            # Get the inventory data for this section
            section_inventory = inventory_map.get(section_data["id"], {})
            logging.debug(f"section_inventory: {section_inventory}")
            #TODO: we just need to fix this.  There shouldnt be multiple sections with the same tickets_section_id, etc.
        else:
            section_inventory = inventory_map.get(section_data["id"], {})
            logging.debug(f"section_inventory: {section_inventory}")
            #no need to add sections with no inventory
            if int(section_inventory["available"]) > 0:
                updates = {
                    "capacity": section_inventory["capacity"],
                    "available": section_inventory["available"],
                    "max_contiguous": section_inventory["max_contiguous"],
                    "code": section_data["code"],
                }
                defaults = {
                    "desc": section_data["desc"],
                    "public_desc": section_data["public_desc"],
                    "section_public_code": section_data["section_public_code"],
                    "short_public_desc": section_data["short_public_desc"],
                }
                logging.debug(f"update_or_create sections: {section_data}")

                section, created = update_or_create(
                    session=session,
                    model=Section,
                    filter_by=filter_by,
                    updates=updates,
                    defaults=defaults,
                )
        '''
        # Update the section with inventory data if available
        if section_inventory:
            section.capacity = section_inventory["capacity"]
            section.available = section_inventory["available"]
            section.max_contiguous = section_inventory["max_contiguous"]
            session.add(section)
        '''
def _get_or_create_venue(session: Session, venue_data: dict):
    # Log venue data details for debugging
    logging.debug("Creating or updating venue:")
    logging.debug("  venue code: %s", venue_data.get("code"))
    logging.debug("  venue_id field: %s", venue_data.get("venue_id"))
    logging.debug("  Venue name: %s", venue_data.get("name"))

    # Get the tickets_venue_id from id field
    tickets_venue_code = venue_data.get("code")

    # Check if a venue with this tickets_venue_code already exists
    #NOTE: tickets_venue_id is, incredibly, not unique, so we use the code instead.
    venue = session.query(Venue).filter_by(code=tickets_venue_code).first()

    if venue:
        # Update existing venue
        logging.debug("  Updating existing venue with tickets_venue_code: %s", tickets_venue_code)

        # Update fields that might have changed
        venue.tickets_venue_id = venue_data["id"]
        venue.desc = venue_data["desc"]
        venue.display_order = venue_data["display_order"]
        venue.name = venue_data["name"]
        venue.orientation = venue_data["orientation"]
        venue.public_desc = venue_data["public_desc"]
        venue.public_synopsis = venue_data["public_synopsis"]
        venue.short_public_desc = venue_data["short_public_desc"]
        venue.stage_desc = venue_data["stage_desc"]
        venue.timestamp = venue_data["timestamp"]

        # Update address fields
        if "address" in venue_data:
            venue.address1 = venue_data["address"].get("address1")
            venue.address2 = venue_data["address"].get("address2")
            venue.city = venue_data["address"].get("city")
            venue.country_code = venue_data["address"].get("country_code")
            venue.postal_code = venue_data["address"].get("postal_code")
            venue.sub_country_code = venue_data["address"].get("sub_country_code")
            venue.sub_country_name = venue_data["address"].get("sub_country_name")

        session.add(venue)
    else:
        # Create a new venue
        logging.debug("  Creating new venue with tickets_venue_code: %s", venue_data["code"])
        venue = Venue(
            # Let the database assign the primary key id
            tickets_venue_id=venue_data["id"],
            skybox_venue_id=0,  # Initialize to 0, will be set by skybox update process
            code=venue_data["code"],
            desc=venue_data["desc"],
            display_order=venue_data["display_order"],
            name=venue_data["name"],
            orientation=venue_data["orientation"],
            public_desc=venue_data["public_desc"],
            public_synopsis=venue_data["public_synopsis"],
            short_public_desc=venue_data["short_public_desc"],
            stage_desc=venue_data["stage_desc"],
            timestamp=venue_data["timestamp"],
        )

        # Add address fields
        if "address" in venue_data:
            venue.address1 = venue_data["address"].get("address1")
            venue.address2 = venue_data["address"].get("address2")
            venue.city = venue_data["address"].get("city")
            venue.country_code = venue_data["address"].get("country_code")
            venue.postal_code = venue_data["address"].get("postal_code")
            venue.sub_country_code = venue_data["address"].get("sub_country_code")
            venue.sub_country_name = venue_data["address"].get("sub_country_name")

        session.add(venue)

    # Ensure the venue is in the session before returning
    session.flush()

    # Log result
    logging.info(
        "  Venue ID: %s, tickets_venue_id: %s, skybox_venue_id: %s",
        venue.id,
        venue.tickets_venue_id,
        venue.skybox_venue_id,
    )

    return venue

def _get_or_create_event(session: Session, venue: Venue, event_dict: dict):
    tickets_event_id = int(event_dict["id"])

    # Log venue info for debugging
    logging.debug("Creating or updating event for tickets_event_id=%s", tickets_event_id)
    logging.debug("  Using venue ID=%s, tickets_venue_id=%s", venue.id, venue.tickets_venue_id)

    # Log event data for debugging, especially dates
    logging.debug("Event data: event_date='%s', onsale_date='%s', offsale_date='%s'", 
                 event_dict.get("event_date"), 
                 event_dict.get("onsale_date"), 
                 event_dict.get("offsale_date"))

    # Parse dates with error handling
    event_date = convert_date(event_dict.get("event_date"))
    onsale_date = convert_date(event_dict.get("onsale_date"))
    offsale_date = convert_date(event_dict.get("offsale_date"))
    
    # Validate that we have a valid event date
    if not event_date:
        logging.warning(f"Event {tickets_event_id} has invalid event_date: '{event_dict.get('event_date')}'. Skipping event creation.")
        return None
    # Get all events with this tickets_event_id
    existing_events = session.query(Event).filter_by(tickets_event_id=tickets_event_id).all()
    
    if existing_events:
        # If we have multiple events, use the most recent one
        if len(existing_events) > 1:
            logging.warning(f"Found multiple events with tickets_event_id {tickets_event_id}, using the most recent one")
            event = sorted(existing_events, key=lambda e: e.id)[-1]
        else:
            event = existing_events[0]
            
        # Update the existing event
        event.name = event_dict["public_desc"]
        event.description = event_dict["desc"]
        event.event_date = event_date
        event.onsale_date = onsale_date
        event.offsale_date = offsale_date
        event.venue_id = venue.id
        session.add(event)
    else:
        # Create a new event
        event = Event(
            tickets_event_id=tickets_event_id,
            name=event_dict["public_desc"],
            description=event_dict["desc"],
            event_date=event_date,
            onsale_date=onsale_date,
            offsale_date=offsale_date,
            venue_id=venue.id,
            status="scheduled",
        )
        session.add(event)

    # Double-check that venue_id is set correctly
    if event.venue_id != venue.id:
        logging.warning(
            "Event venue_id mismatch. Setting event.venue_id=%s to match venue.id=%s",
            event.venue_id,
            venue.id,
        )
        event.venue_id = venue.id
        session.add(event)

    return event

def _load_extended_defs(session: Session, event: Event, event_data: dict):
    """Load extended definitions from event data into the database"""
    logging.info(f"Loading {len(event_data.get('extended_defs', []))} extended definitions for event {event.id}")
    
    for ed_data in event_data.get("extended_defs", []):
        # Debug: Log the complete ed_data structure
        logging.info(f"Processing extended_def data: {ed_data}")
        
        # Check if extended def already exists
        existing_ed = session.query(ExtendedDef).filter_by(
            tickets_extended_def_id=ed_data["id"],
            event_id=event.id
        ).first()
        
        if not existing_ed:
            # Create new extended def
            extended_def = ExtendedDef(
                tickets_extended_def_id=ed_data["id"],
                event_id=event.id,
                code=ed_data.get("code"),  # Use .get() to avoid KeyError and handle None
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
            '''
            session.flush()  # Force write to database immediately
            
            # Verify the data was written
            verification = session.query(ExtendedDef).filter_by(id=extended_def.id).first()
            logging.info(f"VERIFICATION - New ExtendedDef {extended_def.id}: code='{verification.code}', desc='{verification.desc}', public_desc='{verification.public_desc}'")
            
            logging.info(f"Added new extended definition {ed_data.get('code')} for event {event.id}")
            '''
        else:
            '''
            logging.info(f"existing_ed: {existing_ed.code}, {existing_ed.desc}, id: {existing_ed.id}")
            
            # Debug: Log what we're about to update with
            logging.info(f"Updating extended_def {existing_ed.id} with new data:")
            logging.info(f"  code: '{existing_ed.code}' -> '{ed_data.get('code')}'")
            logging.info(f"  desc: '{existing_ed.desc}' -> '{ed_data.get('desc')}'")
            logging.info(f"  display_message: '{existing_ed.display_message}' -> '{ed_data.get('display_message')}'")
            logging.info(f"  public_desc: '{existing_ed.public_desc}' -> '{ed_data.get('public_desc')}'")
            '''
            # Update existing extended def - use .get() to handle missing keys gracefully
            existing_ed.code = ed_data.get("code")
            existing_ed.desc = ed_data.get("desc")
            existing_ed.display_indicator = ed_data.get("display_indicator")
            existing_ed.display_message = ed_data.get("display_message")
            existing_ed.display_message_requires_acknowledgement = ed_data.get("display_message_requires_acknowledgement", False)
            existing_ed.display_order = ed_data.get("display_order", 0)
            existing_ed.extended_group_id = ed_data.get("extended_group_id", 0)
            existing_ed.public_desc = ed_data.get("public_desc")
            existing_ed.public_synopsis = ed_data.get("public_synopsis")
            existing_ed.short_public_desc = ed_data.get("short_public_desc")
            existing_ed.type = ed_data.get("type")
            existing_ed.available_as_filter = ed_data.get("available_as_filter")
            '''
            session.flush()  # Force write to database immediately
            
            # Verify the update was written
            session.refresh(existing_ed)  # Refresh from database
            logging.info(f"VERIFICATION - Updated ExtendedDef {existing_ed.id}: code='{existing_ed.code}', desc='{existing_ed.desc}', public_desc='{existing_ed.public_desc}'")
            
            logging.info(f"Updated existing extended definition {ed_data.get('code')}: {ed_data.get('display_message_requires_acknowledgement')} for event {event.id}")
    
    # Final verification - check all extended defs for this event
    all_extended_defs = session.query(ExtendedDef).filter_by(event_id=event.id).all()
    logging.info(f"FINAL VERIFICATION - Event {event.id} has {len(all_extended_defs)} extended definitions:")
    for ed in all_extended_defs:
        logging.info(f"  ExtendedDef {ed.id}: code='{ed.code}', desc='{ed.desc}', public_desc='{ed.public_desc}'")
    '''
def _load_extended_def_mappings(session: Session, event: Event, seatmap_data: dict):
    """Load extended definition mappings from seatmap data into the database"""
    # Get the seatmap
    seatmap = session.query(Seatmap).filter_by(
        seatmap_id=seatmap_data["id"],
        event_id=event.id
    ).first()

    if not seatmap:
        logging.warning(f"No seatmap found for id {seatmap_data['id']} and event {event.id}")
        return

    # Process each extended definition mapping
    for ed_data in seatmap_data.get("extended_defs", []):
        # Get the extended definition
        extended_def = session.query(ExtendedDef).filter_by(
            tickets_extended_def_id=ed_data["id"],
            event_id=event.id
        ).first()

        if not extended_def:
            logging.warning(f"No extended definition found for id {ed_data['id']} and event {event.id}")
            continue

        # Check if mapping already exists
        existing_mapping = session.query(ExtendedDefMapping).filter_by(
            extended_def_id=extended_def.id,
            seatmap_id=seatmap.id
        ).first()

        if not existing_mapping:
            # Create new mapping
            mapping = ExtendedDefMapping(
                extended_def_id=extended_def.id,
                seatmap_id=seatmap.id,
                mask=ed_data["mask"]
            )
            session.add(mapping)
            logging.info(f"Added new extended definition mapping for {extended_def.code} in seatmap {seatmap.id}")
        else:
            # Update existing mapping
            existing_mapping.mask = ed_data["mask"]
            logging.info(f"Updated existing extended definition mapping for {extended_def.code} in seatmap {seatmap.id}")

def load_seatmap(session: Session, event: Event, seatmap_data: dict):
    """Load seatmap data into the database"""
    from evizent.models import Seatmap

    # Create or update seatmap
    seatmap = session.query(Seatmap).filter_by(
        seatmap_id=seatmap_data["id"],
        event_id=event.id
    ).first()

    # Get availability masks from view modes
    available_selected_mask = None
    for view_mode in seatmap_data.get("view_modes", []):
        if view_mode["code"] == "core":
            available_selected_mask = view_mode["availability"].get("available_selectable_mask")
            break

    if not seatmap:
        seatmap = Seatmap(
            seatmap_id=seatmap_data["id"],
            event_id=event.id,
            code=seatmap_data["code"],
            desc=seatmap_data["desc"],
            is_primary=False,  # This should be set based on some logic
            available_selected_mask=available_selected_mask
        )
        session.add(seatmap)
        logging.info(f"Created new seatmap {seatmap_data['id']} for event {event.id}")
    else:
        seatmap.code = seatmap_data["code"]
        seatmap.desc = seatmap_data["desc"]
        if available_selected_mask is not None:
            seatmap.available_selected_mask = available_selected_mask
        logging.info(f"Updated existing seatmap {seatmap_data['id']} for event {event.id}")

    session.flush()

    # Load extended definition mappings
    _load_extended_def_mappings(session, event, seatmap_data)

    return seatmap

def _load_seatmaps(session: Session, event: Event, event_map: dict):
    """Create basic seatmap records so seatmap IDs are persisted to database"""
    from evizent.models import Seatmap
    
    seatmap_config = event_map.get("seatmap_config", {})
    seatmaps = seatmap_config.get("seatmap", [])
    
    # Handle both single seatmap dict and list of seatmaps
    if isinstance(seatmaps, dict):
        seatmaps = [seatmaps]
    
    for seatmap_data in seatmaps:
        seatmap_id = seatmap_data.get("id")
        if not seatmap_id:
            continue
            
        # Check if seatmap already exists
        existing_seatmap = session.query(Seatmap).filter_by(
            seatmap_id=seatmap_id,
            event_id=event.id
        ).first()
        
        if not existing_seatmap:
            # Create basic seatmap record with minimal info
            seatmap = Seatmap(
                seatmap_id=seatmap_id,
                event_id=event.id,
                code=seatmap_data.get("code", ""),
                desc=seatmap_data.get("desc", ""),
                is_primary=False  # Will be set properly later by update_scheduled_seatmaps
            )
            session.add(seatmap)
            logging.debug(f"Created basic seatmap record: {seatmap_id} ({seatmap_data.get('code')}) for event {event.id}")
        else:
            # Update basic info if seatmap exists
            existing_seatmap.code = seatmap_data.get("code", existing_seatmap.code)
            existing_seatmap.desc = seatmap_data.get("desc", existing_seatmap.desc)
            logging.debug(f"Updated existing seatmap record: {seatmap_id} for event {event.id}")
    
    session.flush()

def get_events_with_seatmaps(ignore_cutoff=False, full_price_only=False) -> list[EventInfo]:
    """
    Returns a list of EventInfo dicts for events that have seatmap records in the database.
    This is used by update_scheduled_seatmaps to know which events have seatmaps to process.
    
    Args:
        ignore_cutoff: If False, only returns events in the next 24 hours
        full_price_only: If True, only returns events with full_price buyer types
    
    Returns:
        List of EventInfo dicts with seat_map_ids populated from database
    """
    with db_session() as session:
        current_time = datetime.now(tz=UTC)

        if not ignore_cutoff:
            future_cutoff = current_time + timedelta(hours=24)
        else:
            future_cutoff = current_time  # past events drop off the exchanges anyway.

        # Query for events that have seatmap records
        query = (
            session.query(Event, Schedule)
            .join(Schedule)
            .join(Seatmap, Event.id == Seatmap.event_id)
            .filter(
                Event.event_date >= future_cutoff,
            )
            .distinct()  # Avoid duplicates if event has multiple seatmaps
        )

        # Add full_price filtering if requested
        if full_price_only:
            query = query.join(BuyerType).filter(BuyerType.full_price == True)
            logging.info("Filtering events with seatmaps to full_price only")

        events = query.all()

        event_list = []
        for event, schedule in events:
            # Get seatmap IDs for this event from database
            seatmap_ids = [
                str(seatmap.seatmap_id) for seatmap in 
                session.query(Seatmap).filter_by(event_id=event.id).all()
            ]
            
            event_info = {
                "event_id": event.id,
                "tickets_event_id": event.tickets_event_id,
                "tickets_pid": event.tickets_pid,
                "agency": schedule.agency,
                "org_id": schedule.org_id,
                "subdomain": schedule.subdomain,
                "seat_map_ids": seatmap_ids,
                "venue_id": event.venue_id,
            }
            event_list.append(event_info)

        logging.info(f"Found {len(event_list)} events with seatmaps (full_price_only={full_price_only})")
        return event_list
