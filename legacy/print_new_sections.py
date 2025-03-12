"""
Script to print the return value of get_new_sections() function.
"""

import logging
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

from evizent.api.seatpacks import get_new_sections

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def main():
    """Main function to get and print new sections."""
    try:
        new_sections = get_new_sections()
        print("\nNew sections found:")
        print("------------------")
        for section in new_sections:
            print(f"Section ID: {section['section_id']}")
            print(f"Skybox Event ID: {section['skybox_event_id']}")
            print("------------------")
    except Exception as e:
        logging.error(f"Error occurred: {str(e)}")

if __name__ == "__main__":
    main() 