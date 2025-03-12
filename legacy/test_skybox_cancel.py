import logging
import os
from dotenv import load_dotenv
from evizent.integrations.skybox import SkyboxClient
from datetime import datetime

# Create logs directory if it doesn't exist
os.makedirs("logs/skybox_tests", exist_ok=True)

# Set up logging to both console and file
log_filename = f"logs/skybox_tests/cancel_test_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log"
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename),
        logging.StreamHandler()
    ]
)

# Load environment variables from .env file
load_dotenv()

def test_cancel_inventory():
    # Initialize client
    client = SkyboxClient()
    
    # Test data
    purchase_id = 286209664
    line_id = 863831544
    ticketIds = [2533350474, 2533350475, 2533350476, 2533350477]
    
    print(f"\nTesting cancel inventory with:")
    print(f"Purchase ID: {purchase_id}")
    print(f"Line ID: {line_id}")
    print(f"Log file: {log_filename}")


    #response = client.get_skybox_line_ids_by_purchase_id(purchase_id)
    #print(response)
    
    try:
        # Attempt to cancel
        response = client.delete_skybox_inventory(line_id)
        
        print("\nResponse:")
        print(response)
        
    except Exception as e:
        print(f"\nError occurred: {str(e)}")
        if hasattr(e, 'response'):
            print(f"Response status: {e.response.status_code}")
            print(f"Response body: {e.response.text}")

if __name__ == "__main__":
    test_cancel_inventory() 