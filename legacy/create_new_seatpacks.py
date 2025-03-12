"""
Creates new seat packs from new inventory for those sections that have no active seat packs.
"""

from evizent.env import logging, configure_logging
from evizent.api import events, seats
from evizent.api.seatpacks import create_new_seatpacks

if __name__ == "__main__":
    configure_logging("create_new_seatpacks")
    create_new_seatpacks()
