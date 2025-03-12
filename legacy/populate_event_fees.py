'''
This script populates the EventFees table with the data from the CSV file.
The CSV file is manually created based on carting various tickets at this point.
'''
import csv
import logging
from pathlib import Path
from sqlalchemy.orm import Session

import sys
import os
# Add the parent directory (airbyte-airflow-pipeline) to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from plugins.database.models import Database, EventFees, Event

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Get the absolute path to the database
AIRFLOW_HOME = Path('/opt/airflow')
#DB_PATH = AIRFLOW_HOME / 'plugins/database/tickets.db'
DB_PATH = 'tickets.db'
def populate_event_fees(csv_path):
    """
    Populate EventFees table from CSV file.
    
    CSV should have columns:
    - tickets_event_id
    - per_order_fixed 
    - per_ticket_fixed
    - variable_fee
    """
    try:
        # Initialize database connection
        db = Database(f'sqlite:///{DB_PATH}')

        # Create only the EventFees table if it doesn't exist
        # Using inspect() as recommended by SQLAlchemy
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        
        if not inspector.has_table('event_fees'):
            EventFees.__table__.create(db.engine)
            logger.info("Created event_fees table")
        
        with Session(db.engine) as session:
            # Read CSV file
            with open(csv_path, 'r') as file:
                reader = csv.DictReader(file)
                
                for row in reader:
                    try:
                        # Get event by tickets_event_id
                        event = session.query(Event).filter(
                            Event.tickets_event_id == row['tickets_event_id']
                        ).first()
                        
                        if not event:
                            logger.warning(f"Event with tickets_event_id {row['tickets_event_id']} not found")
                            continue
                            
                        # Create or update EventFees record
                        event_fees = session.query(EventFees).filter(
                            EventFees.event_id == event.id
                        ).first()
                        
                        if not event_fees:
                            event_fees = EventFees(
                                event_id=event.id,
                                per_order_fixed=float(row['per_order_fixed']),
                                per_ticket_fixed=float(row['per_ticket_fixed']), 
                                variable_fee=float(row['variable_fee'])
                            )
                            session.add(event_fees)
                            logger.info(f"Added fees for event {event.id}")
                        else:
                            event_fees.per_order_fixed = float(row['per_order_fixed'])
                            event_fees.per_ticket_fixed = float(row['per_ticket_fixed'])
                            event_fees.variable_fee = float(row['variable_fee'])
                            logger.info(f"Updated fees for event {event.id}")
                            
                    except Exception as e:
                        logger.error(f"Error processing row {row}: {str(e)}")
                        continue
                        
                session.commit()
                logger.info("Successfully populated event fees")
                
    except Exception as e:
        logger.error(f"Error populating event fees: {str(e)}")
        raise

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python input_event_fees.py <path_to_csv>")
        sys.exit(1)
        
    csv_path = sys.argv[1]
    populate_event_fees(csv_path)
