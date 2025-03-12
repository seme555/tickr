"""
Update Scheduled Events Workflow

Get scheduled events from the database and process them to ultimately create seatpacks.
"""

from evizent.env import logging, configure_logging
from evizent.api import events, seats


def update_scheduled_seatmaps(event_ids: list[str] = None, full_price_only: bool = False):
    """
    Get scheduled events from the database and process them to ultimately create seatpacks.

    This workflow:

    1. Syncs seat maps for each event
    """
    logging.info("Starting update_scheduled_events workflow")

    # Step 1: Get scheduled events from the database
    logging.info("Getting scheduled events...")

    active_events = events.get_active_scheduled_events(event_ids=event_ids, full_price_only=full_price_only)

    # Log details of each scheduled event for debugging
    for idx, event in enumerate(active_events):
        logging.debug(
            f"Event {idx + 1}/{len(active_events)}: ID={event['event_id']}, tickets_event_id={event['tickets_event_id']}, "
            f"agency={event['agency']}, org_id={event['org_id']}"
        )

    
    # Step 2: Sync all information related to seat maps: rows, sections, seats, pricemaps, etc.
    logging.info("Syncing seat maps...")
    seats.sync_seat_maps(active_events, called_by_sync_skybox=False)
    
    # Complete
    logging.info("\n✅ Workflow complete")
    return f"Updated {len(active_events)} events"


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Update scheduled eventmaps")
    parser.add_argument("--event-ids", nargs="+", help="Specific event IDs to process")
    #example python -m evizent.scripts.update_scheduled_seatmaps --event-ids 15088
    parser.add_argument("--full-price-only", action="store_true", 
                        help="Only process events with full_price buyer types")
    
    args = parser.parse_args()
    
    configure_logging("update_scheduled_seatmaps")
    update_scheduled_seatmaps(event_ids=args.event_ids, full_price_only=args.full_price_only)
