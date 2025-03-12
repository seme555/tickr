"""
Script to add Dodgers schedule, venue, and event to the database.
"""

import logging
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from evizent.api.data import db_session
from evizent.models import Schedule, Event, Venue

# Load environment variables from .env file
load_dotenv()

def add_dodgers_event():
    """
    Add Dodgers schedule, venue, and event to the database.
    """
    logging.info("Starting to add Dodgers schedule, venue, and event...")

    #https://mlb.tickets.com/?agency=RSXV_CONCERTS_MPV&orgid=49469&pid=9509763&tfl=Boston_Red_Sox-Tickets-Jason_Aldean_and_Brooks_and_Dunn-button-x0-Desktop-Landscape&adobe_mc=MCMID=67972742273958884124588079767782389074&MCORGID=A65F776A5245B01B0A490D44%40AdobeOrg&TS=1747083706&_gl=1*fc6b9x*_ga*MTcyNTAyODc5Mi4xNzQxNTc1NTQx*_ga_N8YFCZLYSZ*czE3NDcwODI2MjYkbzE0JGcxJHQxNzQ3MDgzNzA2JGo2MCRsMCRoNzgxOTQ4OTA1*_gcl_aw*R0NMLjE3NDcwNzE3NDAuQ2owS0NRaUFsYlctQmhDTUFSSXNBRG53YXNxWTk2cWRlQ2lWbXdZSElWSDhnbzhJbnB2c0V5c29qSDJMV0NCM2NDYWJOdnJnQ0JrVjdPMGFBdjJDRUFMd193Y0I.*_gcl_dc*R0NMLjE3NDcwNzE3NDAuQ2owS0NRaUFsYlctQmhDTUFSSXNBRG53YXNxWTk2cWRlQ2lWbXdZSElWSDhnbzhJbnB2c0V5c29qSDJMV0NCM2NDYWJOdnJnQ0JrVjdPMGFBdjJDRUFMd193Y0I.*_gcl_au*NzYyNTAwOTU2LjE3NDE1NzU1NDE.#/event/9509763/ticketlist/?view=sections&minPrice=83.75&maxPrice=247.75&quantity=4&sort=price_desc&ada=false&seatSelection=false&onlyCoupon=true&onlyVoucher=false

    with db_session() as session:
        # First, check if schedule already exists
        existing_schedule = session.query(Schedule).filter_by(
            agency="RSXV_FENWAY_MPV",
            org_id=22406
        ).first()

        if existing_schedule:
            logging.info(f"Schedule already exists: agency={existing_schedule.agency}, org_id={existing_schedule.org_id}")
            schedule = existing_schedule
        else:
            # Add the schedule
            schedule = Schedule(
                agency="RSXV_FENWAY_MPV",
                org_id=22406,  # Convert string to int
                active=True,
                subdomain="mlb",
                last_check=datetime.now(timezone.utc)
            )
            session.add(schedule)
            session.flush()  # Get the schedule ID
            logging.info(f"Added schedule: agency={schedule.agency}, org_id={schedule.org_id}, subdomain={schedule.subdomain}")

        # Check if venue already exists
        existing_venue = session.query(Venue).filter_by(
            code="FEN22MLB"
        ).first()

        if existing_venue:
            logging.info(f"Venue already exists: id={existing_venue.id}, code={existing_venue.code}")
            venue = existing_venue
            #venue.skybox_venue_id = 551
        else:
            # Add the venue
            venue = Venue(
                code="FEN22MLB",
                desc="Fenway Park - MLB Games",
                display_order=1,
                tickets_venue_id=2362,
                skybox_venue_id=551,
                name="Fenway Park",
                orientation="TOP",
                public_desc="Fenway Park",
                public_synopsis="",
                short_public_desc="",
                stage_desc="FIELD DIRECTION",
                # Address fields
                address1="4 Jersey Street",
                address2="",
                city="Boston",
                country_code="USA",
                postal_code="02215",
                sub_country_code="MA",
                sub_country_name=""
            )
            session.add(venue)
            session.flush()  # Get the venue ID
            logging.info(f"Added venue: id={venue.id}, code={venue.code}, name={venue.name}")

        # Check if event already exists
        existing_event = session.query(Event).filter_by(
            tickets_event_id=15501
        ).first()

        if existing_event:
            logging.info(f"Event already exists: id={existing_event.id}, tickets_event_id={existing_event.tickets_event_id}")
            existing_event.venue_id = venue.id
            #existing_event.schedule_id = schedule.id
            #existing_event.event_date = datetime.strptime("2025-05-18 17:35:00", "%Y-%m-%d %H:%M:%S")
            existing_event.status = "scheduled"
            #existing_event.tickets_pid = 9527975
        else:
            # Add the event
            event = Event(
                tickets_event_id=15501,
                tickets_pid=9555389,
                name="Fight Night",
                description="Fight Night",
                event_date=datetime(2025, 6, 7, 21, 00, tzinfo=timezone.utc),  
                schedule_id=schedule.id,
                venue_id=venue.id,
                status="scheduled"
            )
            session.add(event)
            session.flush()  # Get the event ID
            logging.info(f"Added event: id={event.id}, tickets_event_id={event.tickets_event_id}, tickets_pid={event.tickets_pid}, venue_id={event.venue_id}")

        # Commit the transaction
        session.commit()
        logging.info("Successfully added items to the database")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    add_dodgers_event() 