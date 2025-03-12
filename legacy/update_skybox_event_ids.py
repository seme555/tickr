import csv
import logging
from pathlib import Path
import traceback
from sqlalchemy.orm import Session

import sys
import os
from pathlib import Path

# Add the parent directory (airbyte-airflow-pipeline) to Python path
sys.path.append(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

# Now we can import from plugins
from plugins.database.models import (
    Database,
    Section,
    SeatPack,
    Seat,
    Event,
    Schedule,
    Venue,
)


# Set up logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Get the absolute path to the database
AIRFLOW_HOME = Path("/opt/airflow")
# DB_PATH = AIRFLOW_HOME / 'plugins/database/tickets.db'
DB_PATH = "tickets.db"


def update_skybox_event_ids(csv_path):
    """
    Update event.skybox_event_id using the JSON Event ID from the CSV file.

    Args:
        csv_path: Path to the CSV file containing the event mappings
    """
    try:
        # Initialize database connection
        db = Database(f"sqlite:///{DB_PATH}")

        with Session(db.engine) as session:
            # Read CSV file
            with open(csv_path, "r") as file:
                reader = csv.DictReader(file)

                updates = 0
                for row in reader:
                    try:
                        # Get event by primary key
                        event = session.get(Event, int(row["DB Event ID"]))

                        if not event:
                            logger.warning(
                                f"Event with tickets_event_id {row['DB Event ID']} not found"
                            )
                            continue

                        # Update skybox_event_id
                        event.skybox_event_id = int(row["Skybox Event ID"])
                        updates += 1
                        logger.info(
                            f"Updated skybox_event_id for event {event.tickets_event_id} to {event.skybox_event_id}"
                        )

                    except Exception as e:
                        logger.error(f"Error processing row {row}: {str(e)}")
                        logger.error(traceback.format_exc())
                        continue

                session.commit()
                logger.info(f"Successfully updated {updates} events")

    except Exception as e:
        logger.error(f"Error updating skybox event IDs: {str(e)}")
        logger.error(traceback.format_exc())
        raise


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python update_skybox_event_ids.py <path_to_csv>")
        sys.exit(1)

    csv_path = sys.argv[1]
    update_skybox_event_ids(csv_path)
