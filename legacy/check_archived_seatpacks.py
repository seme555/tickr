"""
Sync Skybox Inventory Workflow

Syncs skybox inventory to the database.
"""

from evizent.env import logging, configure_logging
from evizent.api import events, seats, seatpacks


def check_archived_seatpacks():
    """
    Checks archived seatpacks and retries uploading them to Skybox.

    Seats packs are archived if tickets.com was temporarily down and the seatpacks were removed from Skybox for example.
    """
    logging.info("Checking archived seatpacks...")
    seatpacks.retry_archived_seatpacks()    
    logging.info("Completed check_archived_seatpacks workflow")
    return "Check completed successfully"
    
if __name__ == "__main__":
    configure_logging("check_archived_seatpacks")
    check_archived_seatpacks()
