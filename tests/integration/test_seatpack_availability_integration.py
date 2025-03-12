import pytest
from dotenv import load_dotenv
import os
from datetime import datetime

# Load environment variables
load_dotenv()

from evizent.models import SeatPack, Seat, Event, Venue, Section, Base, Schedule
from evizent.api.data import db_session, get_sqlalchemy_engine
from evizent.integrations.ticketscom.client import TicketsComClient


@pytest.mark.integration_test
def test_active_seatpack_availability():
    """
    Test that all active seat packs in the database have available seats
    according to the TicketsCom API.
    This is an integration test that requires the actual TicketsCom API.
    """
    #TODO: lets actually go directly from the skybox inventory json, I'm actually in the process of fixing a bog that underestimated active seatpacks in the database
    
    # Connect to the database
    with db_session() as session:
        # Get all active seat packs
        active_seatpacks = session.query(SeatPack).filter(SeatPack.status == "active").all()
        
        if not active_seatpacks:
            pytest.skip("No active seat packs found in the database")
        
        print(f"Found {len(active_seatpacks)} active seat packs")
        
        # Initialize TicketsCom client
        client = TicketsComClient()
        
        # Track results
        unavailable_seats = []
        
        # Check each seat pack
        for seatpack in active_seatpacks:
            # Get the event for this seat pack
            event = session.query(Event).filter(Event.id == seatpack.event_id).first()
            if not event:
                print(f"Warning: Event not found for seat pack {seatpack.id}")
                continue
                
            # Get the venue for this event
            venue = session.query(Venue).filter(Venue.id == event.venue_id).first()
            if not venue:
                print(f"Warning: Venue not found for event {event.id}")
                continue
            
            # Get agency and org_id from venue
            # Note: In the real data model, you may need to adjust this logic
            agency = venue.code  # This might need adjustment based on actual data
            org_id = str(venue.tickets_venue_id)
            event_id = str(event.tickets_event_id)
            
            if not all([agency, org_id, event_id]):
                print(f"Missing agency/org_id/event_id for venue {venue.id}, event {event.id}")
                continue
            
            # Get the seats for this seat pack
            seats = session.query(Seat).filter(Seat.seat_pack_id == seatpack.id).all()
            if not seats:
                print(f"Warning: No seats found for seat pack {seatpack.id}")
                continue
            
            # Get section information
            section_id = seats[0].section_id
            section = session.query(Section).filter(Section.id == section_id).first()
            if not section:
                print(f"Warning: Section not found for seat {seats[0].id}")
                continue
                
            # Get seatmap ID from section
            seatmap_id = str(section.seatmap_id)
            if not seatmap_id:
                print(f"Warning: No seatmap ID for section {section.id}")
                continue
            
            try:
                print(f"Checking seat pack {seatpack.id} for event {event.name} on {event.event_date}")
                print(f"  Agency: {agency}, OrgID: {org_id}, EventID: {event_id}, SeatmapID: {seatmap_id}")
                
                schedule = session.query(Schedule).filter(Schedule.id == event.schedule_id).first()
                subdomain = schedule.subdomain

                # Get seat map XML for this event's section
                seatmap_xml = client.get_seat_map_xml(agency, org_id, event_id, seatmap_id, subdomain)
                
                # Check each seat in the pack
                for seat in seats:
                    # Check if this seat is available in the XML
                    seat_available = check_seat_availability_in_xml(
                        seatmap_xml, 
                        seat.row_label, 
                        seat.seat_number
                    )
                    
                    if not seat_available:
                        unavailable_seats.append({
                            'seatpack_id': seatpack.id,
                            'seat_id': seat.id,
                            'row': seat.row_label,
                            'seat_number': seat.seat_number,
                            'event_name': event.name,
                            'event_date': event.event_date
                        })
                        print(f"  Seat {seat.row_label}-{seat.seat_number} in pack {seatpack.id} is not available")
            
            except Exception as e:
                print(f"Error checking seat pack {seatpack.id}: {str(e)}")
                continue
        
        # Print summary
        if unavailable_seats:
            print(f"\nFound {len(unavailable_seats)} unavailable seats in active seat packs:")
            for seat in unavailable_seats:
                print(f"  Event: {seat['event_name']}, Seat: {seat['row']}-{seat['seat_number']}, Pack ID: {seat['seatpack_id']}")
        else:
            print("\nAll seats in active seat packs are available!")
        
        # Assert that all seats in active seat packs are available
        assert len(unavailable_seats) == 0, f"Found {len(unavailable_seats)} unavailable seats in active seat packs"


def check_seat_availability_in_xml(xml_data, row, seat_number):
    """
    Parse the XML data to check if a specific seat is available.
    
    Based on the TicketsCom XML structure:
    <row seats="2206749,0,2,7021,A,1|2206750,1,3,7021,A,2|2206751,2,4,7021,A,3|..."/>
    
    The format appears to be:
    seat_id,x_coord,y_coord,price_scale_id,row_label,seat_number|next_seat...
    """
    import xml.etree.ElementTree as ET
    
    # Parse XML
    try:
        root = ET.fromstring(xml_data)
        
        # Find all rows in the XML
        for row_elem in root.findall('.//row'):
            seats_data = row_elem.get('seats')
            if not seats_data:
                continue
                
            # Split the seats string into individual seat data
            seat_entries = seats_data.split('|')
            
            for seat_entry in seat_entries:
                # Split the seat entry into its components
                parts = seat_entry.split(',')
                if len(parts) < 6:
                    continue
                    
                # Extract row label and seat number from the entry
                seat_row = parts[4]
                seat_num = parts[5]
                
                # Check if this is the seat we're looking for
                if seat_row == row and seat_num == seat_number:
                    # Assume all seats listed in the XML are available
                    # If there's a specific attribute indicating availability, 
                    # we'd need to check that here
                    return True
        
        # Seat not found in XML - consider it unavailable
        return False
    
    except Exception as e:
        print(f"Error parsing XML: {str(e)}")
        return False
