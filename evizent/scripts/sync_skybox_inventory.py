"""
Sync Skybox Inventory Workflow

Syncs skybox inventory to the database.
"""

from evizent.env import logging, configure_logging
from evizent.api import events, seats, seatpacks


def sync_skybox_inventory(full_price_only: bool = False):
    """
    Syncs skybox inventory to the database.

    This workflow:
    1. Syncs skybox inventory to the seatpacks table
    2. Gets all scheduled events
    3. Syncs event maps for each event
    4. Syncs seat maps for each event
    5. Uploads seatpacks to Skybox
    """
    
    logging.info("Starting sync_skybox_inventory workflow")
    # Step 1: Update seatpacks based on Skybox inventory
    logging.info("Syncing seatpacks")
    seatpacks.sync_skybox_seatpacks()
    
    # Step 2: Get active events from the database
    logging.info("Getting active events")
    active_events_info = events.get_active_events(full_price_only=full_price_only)
    logging.info(f"Found {len(active_events_info)} active events")
    logging.debug(f"Active events: {active_events_info}")
    
    # Step 3: Update all information related to event maps: venues, seatmaps, etc.
    logging.info("Syncing event maps")
    active_events_info = events.sync_event_maps(active_events_info)
    
    # Step 4: Update all information related to seat maps: rows, sections, seats, pricemaps, etc.
    logging.info("Syncing seat maps")
    seats.sync_seat_maps(active_events_info, called_by_sync_skybox=True)
    
    # Step 5: Update seatpacks from inventory and update/delete/upload to Skybox
    logging.info("Updating seatpacks...")
    seatpacks.update_seatpacks()

    # Step 6: Create new seatpacks for scheduled events and upload to Skybox
    logging.info("Creating new seatpacks...")
    seatpacks.create_seatpacks_scheduled_events()

    logging.info("Completed sync_skybox_inventory workflow")
    return "Sync completed successfully"
    

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Sync Skybox inventory")
    parser.add_argument("--full-price-only", action="store_true",
                        help="Only sync events with full_price buyer types")
    
    args = parser.parse_args()
    
    configure_logging("sync_skybox_inventory")
    sync_skybox_inventory(full_price_only=args.full_price_only)
