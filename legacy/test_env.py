import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Print the ZYTE_API_KEY (first few characters only for security)
zyte_key = os.getenv('ZYTE_API_KEY')
if zyte_key:
    print(f"ZYTE_API_KEY is set: {zyte_key[:8]}...")
else:
    print("ZYTE_API_KEY is not set!")

# Print the current working directory
print(f"\nCurrent working directory: {os.getcwd()}") 