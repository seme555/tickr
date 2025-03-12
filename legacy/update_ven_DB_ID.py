import logging
from sqlalchemy.orm import Session
from evizent.api.data import db_session
from evizent.models import Event, Venue # Assuming your Event model is in evizent.models
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def update_single_venue_skybox_id(venue_id_to_update: int, new_skybox_id: int) -> None:
    """
    Updates the skybox_venue_id for a specific venue.
    """
    with db_session() as session:
        venue: Venue | None = session.query(Venue).filter(Venue.id == venue_id_to_update).first()

        if venue:
            logging.info(f"Found venue ID: {venue.id}, Name: {venue.name}. Current skybox_venue_id: {venue.skybox_venue_id}")
            venue.skybox_venue_id = new_skybox_id
            session.commit()
            logging.info(f"Successfully updated skybox_venue_id for venue ID {venue.id} to {new_skybox_id}.")
        else:
            logging.warning(f"Venue with ID {venue_id_to_update} not found.")

if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    # Define the event ID and the new skybox_venue_id
    target_venue_id = 2
    target_skybox_venue_id = 3785 #fenway is 551

    logging.info(f"Starting script to update skybox_venue_id for venue ID {target_venue_id} to {target_skybox_venue_id}.")
    update_single_venue_skybox_id(target_venue_id, target_skybox_venue_id)
    logging.info("Script finished.")