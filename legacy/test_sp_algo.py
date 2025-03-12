"""
Seat packs API module.

This module provides functions for managing seat packs in the database and Skybox.
"""

import logging
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from evizent.api.data import db_session
from evizent.models import (
    SeatPack,
    Section,
    Seat,
    PriceScale,
    Row,
    Event,
    EventFees,
)
from evizent.api.verification import verify_seat_pack_is_available_on_ticketscom
from evizent.api.algo import run_seat_pack_algorithm, calculate_list_price
from evizent.integrations.skybox import SkyboxClient
from sqlalchemy import and_
from sqlalchemy.exc import OperationalError
from evizent.api.seatpacks import get_section_dataframe
import time
from functools import wraps
import ssl
from evizent.api.seats import sync_seat_maps
from evizent.env import configure_logging

def test_sp_algo(section_id: int):
    with db_session() as session:
        df = get_section_dataframe(section_id)
        logging.debug(f"df: {df}")
        pack_size = 4
        cushion_packs = 2
        new_seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)
        logging.debug(f"new_seat_packs: {new_seat_packs}")

if __name__ == "__main__":

    event_list = [
            {
                "event_id": 68,
                "tickets_event_id": 15088,
                "tickets_pid": 9518097,
                "agency": "RSXV_CONCERTS_MPV",
                "org_id": 49789,
                "subdomain": "mlb",
                "seat_map_ids": [4504],
                "venue_id": 24
            }
        ]
    configure_logging("test_sp_algo")
    sync_seat_maps(event_list, called_by_sync_skybox=False)
    test_sp_algo(11875)