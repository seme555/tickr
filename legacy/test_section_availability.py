"""
Test script to check section availability for a specific event.
"""

from evizent.env import logging, configure_logging
from evizent.api.data import db_session
from evizent.models import Section, Event
from sqlalchemy import and_

def test_section_availability():
    """
    Test the section availability query for event.id == 59.
    Shows all sections and their available seats count.
    """
    with db_session() as session:
        # First, get the event to verify it exists
        event = session.query(Event).filter(Event.id == 59).first()
        if not event:
            logging.error("Event 59 not found")
            return
        
        logging.info(f"Found event: {event.name} (ID: {event.id})")
        logging.info(f"Event status: {event.status}")
        
        # Get all sections for this event
        all_sections = session.query(Section).filter(Section.event_id == 59).all()
        logging.info(f"\nAll sections for event 59:")
        for section in all_sections:
            logging.info(f" no of sections: {len(all_sections)}")
            logging.info(f"Section {section.code}: available={section.available}, status={section.status}")
        
        # Now test the specific query we're interested in
        logging.info("\nTesting the filtered query:")
        sections = (
            session.query(Section, Event)
            .join(Event, Section.event_id == Event.id)
            .filter(Event.status == "active")
            .filter(Section.available != 0)
            .filter(Event.skybox_event_id.isnot(None))
            .filter(Event.id == 59)
            .all()
        )
        
        logging.info(f"\nFiltered sections (should have available != 0):")
        logging.info(f"no of sections: {len(sections)}")
        for section, event in sections:
            logging.info(f"Section {section.code}: available={section.available}, status={section.status}")

if __name__ == "__main__":
    configure_logging("test_section_availability")
    test_section_availability() 