"""
Verify Skybox Inventory Workflow
Verifies that the seatpacks on skybox are actually available on the tickets.com site.
This script is intended to be as independent as possible from the rest of the system so that it provides a high level 
check on the system to make sure that there's not something wrong with the system overall and to pull down tickets 
in a worst case scenario.

"""

# Load environment variables first, before any other imports
from dotenv import load_dotenv
load_dotenv()

from evizent.env import logging, configure_logging
from evizent.api import events, seats, seatpacks


def verify_skybox_inventory():
    """
    Verifies that the seatpacks on skybox are actually available on the tickets.com site.
    """
    
    logging.info("Starting verify_skybox_inventory workflow")
    seatpacks.verify_skybox_seatpacks()

    return "Sync completed successfully"
    

if __name__ == "__main__":
    configure_logging("verify_skybox_inventory")
    verify_skybox_inventory()
