from evizent.models import Venue
from evizent.api.data import db_session
import os

def check_venues():
    os.environ["DATABASE_URI"] = "sqlite:///data/evizent.db"
    
    with db_session() as session:
        venues = session.query(Venue).all()
        for venue in venues:
            print(f"ID: {venue.tickets_venue_id}, Code: {venue.code}, Name: {venue.name}")

if __name__ == "__main__":
    check_venues() 