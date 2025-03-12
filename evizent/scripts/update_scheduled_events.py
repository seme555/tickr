"""
Update Scheduled Events Workflow

Get scheduled events from the database and process them to ultimately create seatpacks.
"""

from evizent.env import logging, configure_logging
from evizent.api import events, seats
from evizent.scripts.update_ticket_schedules import update_ticket_schedules


def update_scheduled_events(event_ids: list[str] = None, full_price_only: bool = False):
    """
    Get scheduled events from the database and process them to ultimately create seatpacks.

    This workflow:
    1. Gets all scheduled events from the database
    2. Syncs event maps for each event
    3. Syncs seat maps for each event
    """
    logging.info("Starting update_scheduled_events workflow")
    #step 1: update ticket schedules
    logging.info("Updating ticket schedules...")
    update_ticket_schedules()

    # Step 2: Get scheduled events from the database
    logging.info("Getting scheduled events...")
    scheduled_events = events.get_scheduled_events(full_price_only=full_price_only)
        
    if event_ids:
        logging.debug(f"Filtering to only events with tickets_event_id in: {event_ids}")
        scheduled_events = [
            event for event in scheduled_events if str(event["tickets_event_id"]) in event_ids
        ]
    logging.info(f"Found {len(scheduled_events)} scheduled events")

    # Log details of each scheduled event for debugging
    for idx, event in enumerate(scheduled_events):
        logging.debug(
            f"Event {idx + 1}/{len(scheduled_events)}: ID={event['event_id']}, tickets_event_id={event['tickets_event_id']}, "
            f"agency={event['agency']}, org_id={event['org_id']}"
        )

    # Step 3: Sync all information related to event maps: venues, seatmaps, etc.
    logging.info("Syncing event maps...")
    synced_events = events.sync_event_maps(scheduled_events)
    logging.debug(
        f"After sync_event_maps: {len(synced_events)} events returned (original count: {len(scheduled_events)})"
    )
    '''
    This has been moved to update_scheduled_seatmaps.py
    # Step 3: Sync all information related to seat maps: rows, sections, seats, pricemaps, etc.
    logging.info("Syncing seat maps...")
    seats.sync_seat_maps(synced_events, called_by_sync_skybox=False)
    '''
    # Complete
    logging.info("\n✅ Workflow complete")
    return f"Updated {len(synced_events)} events"


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Update scheduled events")
    parser.add_argument("--event-ids", nargs="+", help="Specific event IDs to process")
    #example python -m evizent.scripts.update_scheduled_events --event-ids 15088
    parser.add_argument("--full-price-only", action="store_true", 
                        help="Only process events with full_price buyer types")
    
    args = parser.parse_args()
    
    configure_logging("update_scheduled_events")
    update_scheduled_events(event_ids=args.event_ids, full_price_only=args.full_price_only)
