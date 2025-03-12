import os
from sqlalchemy import create_engine

# Load environment
from dotenv import load_dotenv

load_dotenv()
uri = os.environ.get("DATABASE_URI")

# Now we can import models
from evizent.models import Base  # noqa

# Create engine with your database URL
engine = create_engine(uri)

if uri.startswith("sqlite://"):
    # Drop all tables if SQLITE
    Base.metadata.drop_all(engine)

# Recreate all tables
Base.metadata.create_all(engine)

print("\nDB Ready ✅\n")
