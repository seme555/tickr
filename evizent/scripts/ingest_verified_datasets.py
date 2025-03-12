"""
Update with Verified Skybox Info Workflow

Updates skybox venue from the manually created, verified csv files.
"""

from evizent.env import logging, configure_logging
import os
import csv
import argparse
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from evizent.models import Event
from evizent.api.data import db_session
import pandas as pd

# Load environment variables
load_dotenv()

def get_db_session():
    """
    Create a database session using connection info from .env
    """
    database_uri = os.getenv('DATABASE_URI')
    if not database_uri:
        raise ValueError("DATABASE_URI not found in environment variables")
    
    engine = create_engine(database_uri)
    Session = sessionmaker(bind=engine)
    return Session()

def ingest_verified_datasets(csv_path):
    """
    Dispatch to the appropriate ingestion function based on CSV file contents.
    
    Args:
        csv_path: Path to the CSV file containing verified data
    """
    try:
        # Read CSV headers to determine type
        df = pd.read_csv(csv_path, nrows=0)
        columns = set(df.columns)
        
        # Check if it's an event ID mapping file
        if {"DB Event ID", "Skybox Event ID"}.issubset(columns):
            return ingest_verified_event_ids(csv_path)
        else:
            logging.error(f"Unrecognized CSV format with columns: {columns}")
            return "Error: Unrecognized CSV format"
    
    except Exception as e:
        logging.error(f"Error reading CSV file: {str(e)}")
        return f"Error: {str(e)}"

def ingest_verified_event_ids(csv_path):
    """
    Update event Skybox IDs from a verified CSV file.
    
    Args:
        csv_path: Path to the CSV file containing verified event ID mappings
        
    Returns:
        Summary message of the operation
    """
    logging.info(f"Starting ingest_verified_event_ids workflow with file: {csv_path}")
    
    # Track statistics
    total_rows = 0
    successful_updates = 0
    skipped_rows = 0
    error_rows = 0
    
    # Read CSV file
    try:
        df = pd.read_csv(csv_path)
        total_rows = len(df)
        logging.info(f"Loaded CSV with {total_rows} rows")
    except Exception as e:
        logging.error(f"Error reading CSV file: {str(e)}")
        return f"Error reading CSV file: {str(e)}"
    
    # Process data within a db_session context manager
    with db_session() as session:
        # Process each row
        for _, row in df.iterrows():
            try:
                # Get event by primary key
                event = session.get(Event, int(row["DB Event ID"]))
                
                if not event:
                    logging.warning(f"Event with ID {row['DB Event ID']} not found in database")
                    skipped_rows += 1
                    continue
                
                # Update skybox_event_id
                event.skybox_event_id = int(row["Skybox Event ID"])
                successful_updates += 1
                
                logging.info(
                    f"Updated event {event.id} ({event.name}) with Skybox ID {event.skybox_event_id}"
                )
                
            except ValueError as e:
                logging.error(f"Error parsing row data: {str(e)}")
                error_rows += 1
                continue
            except Exception as e:
                logging.error(f"Unexpected error processing row: {str(e)}")
                error_rows += 1
                continue
        
        # No need for explicit commit - handled by db_session context manager
        
    # Log summary (after session is closed)
    logging.info(
        f"Completed ingest_verified_event_ids workflow:\n"
        f"- Total rows processed: {total_rows}\n"
        f"- Successful updates: {successful_updates}\n"
        f"- Skipped rows: {skipped_rows}\n"
        f"- Error rows: {error_rows}"
    )
    
    return f"Processed {total_rows} rows: {successful_updates} updated, {skipped_rows} skipped, {error_rows} errors"

def main():
    parser = argparse.ArgumentParser(description='Update Skybox event IDs from verified CSV file')
    parser.add_argument('csv_file', help='Path to the CSV file containing verified event mappings')
    args = parser.parse_args()

    configure_logging("ingest_verified_datasets")
    ingest_verified_datasets(args.csv_file)

if __name__ == "__main__":
    main()
