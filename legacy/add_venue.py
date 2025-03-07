from evizent.models import Venue, Base
from evizent.api.data import db_session, get_sqlalchemy_engine
import os

def add_venue():
    # Ensure the database directory exists
    os.makedirs("data", exist_ok=True)
    
    # Set the database URI
    os.environ["DATABASE_URI"] = "sqlite:///models.db"
    
    # Create all tables
