import logging
from sqlalchemy.orm import Session
from evizent.api.data import db_session
from evizent.models import Event, Venue # Assuming your Event model is in evizent.models
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def update_single_venue_skybox_id(event_id_to_update: int) -> None:
    """
    Updates the skybox_venue_id for a specific venue.
    """
    with db_session() as session:
        event: Event | None = session.query(Event).filter(Event.id == event_id_to_update).first()

        if event:
            logging.info(f"Found event ID: {event.id}, Name: {event.name}.")
            event.status = 'scheduled'
            #event.tickets_pid = 9518097
            #event.skybox_event_id = 5486509
            session.commit()
            logging.info(f"Successfully updated status for event ID {event.id} to scheduled.")
        else:
            logging.warning(f"Event with ID {event_id_to_update} not found.")

if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    # Define the event IDs to update
    target_event_ids = [19] #list(range(1, 51))
    for target_event_id in target_event_ids:
        logging.info(f"Starting script to update status for event ID {target_event_id} to scheduled.")
        update_single_venue_skybox_id(target_event_id)
    logging.info("Script finished.")