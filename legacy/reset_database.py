import os
import sys
import logging
from sqlalchemy import create_engine, inspect
from dotenv import load_dotenv

# Import the models
from evizent.models import Base

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def reset_database():
    """
    Reset the database by dropping all tables and recreating them.
    """
    load_dotenv()
    database_uri = os.getenv("DATABASE_URI")
    
    if not database_uri:
        logger.error("DATABASE_URI environment variable not found")
        sys.exit(1)
    
    # Determine database type
    db_type = "Unknown"
    if database_uri.startswith("postgresql://"):
        db_type = "PostgreSQL"
    elif database_uri.startswith("sqlite:///"):
        db_type = "SQLite"
    elif database_uri.startswith("mysql://"):
        db_type = "MySQL"
    
    logger.info(f"Connecting to {db_type} database...")
    engine = create_engine(database_uri)
    
    # Get database information
    try:
        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        
        # Create a sanitized URI for display (hide password)
        display_uri = database_uri
        if '@' in database_uri:
            # Extract the username and password part
            auth_part = database_uri.split('://')[1].split('@')[0]
            if ':' in auth_part:
                username = auth_part.split(':')[0]
                display_uri = database_uri.replace(auth_part, f"{username}:****")
    except Exception as e:
        logger.error(f"Error inspecting database: {e}")
        display_uri = "[Unable to connect to database]"
        table_names = []
    
    # Prompt user to confirm
    print("\n⚠️  WARNING: This will DELETE ALL DATA in the database! ⚠️\n")
    print(f"Database Type: {db_type}")
    print(f"Database URI: {display_uri}")
    print(f"Tables to be dropped: {', '.join(table_names) if table_names else 'None found'}")
    confirmation = input("\nType 'YES' to confirm: ")
    
    if confirmation != "YES":
        logger.info("Operation cancelled.")
        return
    
    try:
        logger.info("Dropping all tables...")
        Base.metadata.drop_all(engine)
        logger.info("All tables dropped successfully.")
        
        logger.info("Recreating tables...")
        Base.metadata.create_all(engine)
        logger.info("All tables recreated successfully.")
        
        logger.info("Database reset complete.")
    except Exception as e:
        logger.error(f"Error resetting database: {e}")
        sys.exit(1)

if __name__ == "__main__":
    reset_database() 