from evizent.models import Venue, Base
from evizent.api.data import db_session, get_sqlalchemy_engine
import os

def add_venue():
    # Ensure the database directory exists
    os.makedirs("data", exist_ok=True)
    
    # Set the database URI
    os.environ["DATABASE_URI"] = "sqlite:///models.db"
    
    # Create all tables
    engine = get_sqlalchemy_engine()
    Base.metadata.create_all(engine)
    
    with db_session() as session:
        # Check if venue already exists
        existing_venue = session.query(Venue).filter(Venue.tickets_venue_id == 3846).first()
        if existing_venue:
            # Update the existing venue
            existing_venue.skybox_venue_id = 3785
            existing_venue.code = "EVCNT_24"
            existing_venue.name = "Fantasy Springs Resort Casino Special Events Center"
            session.commit()
            print(f"Updated venue: {existing_venue.name}")
            print(f"  tickets_venue_id: {existing_venue.tickets_venue_id}")
            print(f"  skybox_venue_id: {existing_venue.skybox_venue_id}")
            return
        
        # Add a new venue
        else:
            venue = Venue(
                tickets_venue_id=3846,
                skybox_venue_id=3785,
                code="EVCNT_24",
                name="Fantasy Springs Resort Casino Special Events Center"
            )
            session.add(venue)
        session.commit()
        print(f"Added venue: {venue.name}")
        print(f"  tickets_venue_id: {venue.tickets_venue_id}")
        print(f"  skybox_venue_id: {venue.skybox_venue_id}")

if __name__ == "__main__":
    add_venue() 