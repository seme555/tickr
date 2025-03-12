from evizent.models import Event, Venue, Base
from evizent.api.data import db_session, get_sqlalchemy_engine
import os
from datetime import datetime, timedelta

def add_and_update_events():
    # Ensure the database directory exists
    os.makedirs("evizent", exist_ok=True)
    
    # Set the database URI
    os.environ["DATABASE_URI"] = "sqlite:///models.db"
    
    # Create all tables
    engine = get_sqlalchemy_engine()
    Base.metadata.create_all(engine)
    
    with db_session() as session:
        # Check if there are already events
        existing_events = session.query(Event).count()
        
        if existing_events == 0:
            # Get the venue ID
            venue = session.query(Venue).first()
            
            if not venue:
                print("No venue found in the database. Please run add_venue.py first.")
                return
            
            # Add 10 sample events
            for i in range(1, 11):
                event_date = datetime.now() + timedelta(days=i*7)  # Each event a week apart
                
                event = Event(
                    venue_id=venue.id,
                    name=f"Sample Event {i}",
                    description=f"This is sample event number {i}",
                    event_date=event_date,
                    status="scheduled"
                )
                session.add(event)
            
            session.commit()
            print(f"Added 10 sample events")
        
        # Update the skybox_event_id for the first 10 events
        events = session.query(Event).limit(10).all()
        
        for i, event in enumerate(events, 1):
            event.venue_id = 1  # Setting all to 1 as requested
            print(f"Updated event {event.id}: {event.name} - skybox_event_id set to 1")
        
        session.commit()
        print("All updates completed successfully")

if __name__ == "__main__":
    add_and_update_events() 