"""
Ingest Event Fees Workflow

This script ingests event fees from a CSV file and updates the database.
"""

import logging
from decimal import Decimal, InvalidOperation
from typing import Optional


import pandas as pd

from evizent.api.data import db_session
from evizent.env import configure_logging
from evizent.models import Event, EventFees


def ingest_event_fees(csv_path: str) -> str:
    """
    Ingest event fees from a CSV file and update the database.
    
    Args:
        csv_path: Path to the CSV file containing event fees
        
    Returns:
        Summary message of the operation
    """
    logging.info(f"Starting ingest_event_fees workflow with file: {csv_path}")
    
    # Track statistics
    total_rows = 0
    successful_updates = 0
    skipped_rows = 0
    error_rows = 0
    
    with db_session() as session:
        # Read CSV file
        df = None
        try:
            df = pd.read_csv(csv_path)
            logging.info(f"Loaded CSV with {len(df)} rows")
        except Exception as e:
            logging.error(f"Error reading CSV file: {str(e)}")
            return f"Error reading CSV file: {str(e)}"
            
        if df is not None:
            # Process each row
            for _, row in df.iterrows():
                total_rows += 1
                
                try:
                    # Extract values - ensure proper types with validation
                    tickets_event_id = validate_event_id(row.get('tickets_event_id'))
                    per_order_fixed = validate_fee(row.get('per_order_fixed'))
                    per_ticket_fixed = validate_fee(row.get('per_ticket_fixed'))
                    variable_fee = validate_percentage(row.get('variable_fee'))
                    
                    if not tickets_event_id:
                        logging.warning(f"Skipping row {total_rows}: Invalid tickets_event_id")
                        skipped_rows += 1
                        continue
                    
                    # Find the event in the database
                    event = session.query(Event).filter(Event.tickets_event_id == tickets_event_id).first()
                    
                    if not event:
                        logging.warning(f"Skipping row {total_rows}: Event with tickets_event_id {tickets_event_id} not found")
                        skipped_rows += 1
                        continue
                    
                    # Check if fees already exist for this event
                    existing_fees = session.query(EventFees).filter(EventFees.event_id == event.id).first()
                    
                    if existing_fees:
                        # Update existing fees
                        existing_fees.per_order_fixed = per_order_fixed
                        existing_fees.per_ticket_fixed = per_ticket_fixed
                        existing_fees.variable_fee = variable_fee
                        logging.info(f"Updated fees for event {tickets_event_id} (ID: {event.id})")
                    else:
                        # Create new fees
                        new_fees = EventFees(
                            event_id=event.id,
                            per_order_fixed=per_order_fixed,
                            per_ticket_fixed=per_ticket_fixed,
                            variable_fee=variable_fee,
                        )
                        session.add(new_fees)
                        logging.info(f"Created new fees for event {tickets_event_id} (ID: {event.id})")
                    
                    successful_updates += 1
                    
                except Exception as e:
                    logging.error(f"Unexpected error processing row: {str(e)}")
                    error_rows += 1
                    continue
        
        # Log summary
        logging.info(
            f"Completed ingest_event_fees workflow:\n"
            f"- Total rows processed: {total_rows}\n"
            f"- Successful updates: {successful_updates}\n"
            f"- Skipped rows: {skipped_rows}\n"
            f"- Error rows: {error_rows}"
        )
    
    return f"Processed {total_rows} rows: {successful_updates} updated, {skipped_rows} skipped, {error_rows} errors"


def validate_event_id(value) -> Optional[int]:
    """Validate and convert event ID to integer."""
    try:
        if pd.isna(value):
            return None
        return int(value)
    except (ValueError, TypeError):
        return None


def validate_fee(value) -> Decimal:
    """Validate and convert fee to Decimal."""
    try:
        if pd.isna(value):
            return Decimal('0.00')
        fee = Decimal(str(value))
        return fee.quantize(Decimal('0.01'))  # Round to 2 decimal places
    except (ValueError, TypeError, InvalidOperation):
        return Decimal('0.00')


def validate_percentage(value) -> Decimal:
    """Validate and convert percentage to Decimal."""
    try:
        if pd.isna(value):
            return Decimal('0.000')
        fee = Decimal(str(value))
        return fee.quantize(Decimal('0.001'))  # Round to 3 decimal places
    except (ValueError, TypeError, InvalidOperation):
        return Decimal('0.000')


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Ingest event fees from CSV file")
    parser.add_argument("csv_file", help="Path to the CSV file containing event fees")
    args = parser.parse_args()
    
    configure_logging("ingest_event_fees")
    result = ingest_event_fees(args.csv_file)
    print(result) 