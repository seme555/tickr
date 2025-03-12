"""
Export Active Seatpacks Script

This script exports all active seatpacks to a CSV file with the following columns:
- Event Name
- Event Date
- Section Code
- Row
- Seat Numbers
"""

import csv
from datetime import datetime
import sys
import os

# Add the current directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from evizent.env import logging, configure_logging
from evizent.api.data import db_session
from evizent.models import SeatPack, Event, Section, Seat
from sqlalchemy.orm import selectinload

def export_active_seatpacks():
    """
    Exports all active seatpacks to a CSV file.
    """
    logging.info("Starting export of active seatpacks")
    
    # Create output directory if it doesn't exist
    output_dir = "logs/exports"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{output_dir}/active_seatpacks_{timestamp}.csv"
    
    with db_session() as session:
        # Query active seatpacks with related data
        seatpacks = (
            session.query(SeatPack, Event, Section)
            .join(Event, SeatPack.event_id == Event.id)
            .join(Section, SeatPack.section_id == Section.id)
            .options(selectinload(SeatPack.seats))
            .filter(SeatPack.status == "active")
            .all()
        )
        
        logging.info(f"Found {len(seatpacks)} active seatpacks")
        
        # Write to CSV
        with open(filename, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow([
                'Event Name',
                'Event Date',
                'Section Code',
                'Row',
                'Seat Numbers',
                'List Price'
            ])
            
            # Write data rows
            for pack, event, section in seatpacks:
                # Get seat numbers and sort them
                seat_numbers = sorted([int(seat.seat_number) for seat in pack.seats])
                
                # Format seat numbers as a range if consecutive, otherwise list them
                if len(seat_numbers) > 1 and seat_numbers[-1] - seat_numbers[0] == len(seat_numbers) - 1:
                    seat_range = f"{seat_numbers[0]}-{seat_numbers[-1]}"
                else:
                    seat_range = ",".join(map(str, seat_numbers))
                
                # Get row label from first seat
                row_label = pack.seats[0].row_label if pack.seats else ""
                
                writer.writerow([
                    event.name,
                    event.event_date.strftime("%Y-%m-%d"),
                    section.code,
                    row_label,
                    seat_range,
                    pack.list_price
                ])
    
    logging.info(f"Exported active seatpacks to {filename}")
    return filename

if __name__ == "__main__":
    configure_logging("export_active_seatpacks")
    export_active_seatpacks() 