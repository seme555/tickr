#!/usr/bin/env python
"""
Script to run the save_event_map or save_seatmap function from events.py
This avoids the relative import issue by importing from the package instead of using relative imports.
"""
import sys
import logging
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)

# Import the functions from the full package path
from evizent.api.events import save_event_map, save_seatmap
#agency=RSXV_CONCERTS_MPV&orgid=49789&pid=9518097


if __name__ == "__main__":
    # Default values
    # MPV
    '''
    agency = "LKLD_PLAGENCY_MPV"
    org = 39189
    event_id = 3763
    seatmap_id = 2083
    subdomain = "mpv"
    '''
    event_id = 9518097 #this is actually the pid, event id is 22026
    agency = "RSXV_CONCERTS_MPV"
    org = 49789
    subdomain = "mlb"
    seatmap_id = 4665
    '''
    event_id = 9518892 #this is actually the pid, event id is 22026
    agency = "MLB_MPV"
    org = 23
    subdomain = "mlb"
    seatmap_id = 1113

    
    event_id = 9518893 #this is actually the pid, event id is 22026
    agency = "MLB_MPV"
    org = 23
    subdomain = "mlb"
    #seatmap_id = 1113
    '''

    # MLB
    # agency = "MILB_MPV"
    # org = 53713
    # event_id = 9455878
    # seatmap_id = 1856
    # subdomain = "mlb"
    '''
    # Override with command line arguments if provided
    if len(sys.argv) > 1:
        agency = sys.argv[1]
    if len(sys.argv) > 2:
        org = int(sys.argv[2])
    if len(sys.argv) > 3:
        event_id = int(sys.argv[3])
    if len(sys.argv) > 4:
        seatmap_id = int(sys.argv[4])
    # Choose which function to call based on command line arg or default to seatmap
    function_to_run = "seatmap"
    if len(sys.argv) > 5:
        function_to_run = sys.argv[5]
    
    if function_to_run == "event":
        logging.info(f"Saving event map for agency={agency}, org={org}, event_id={event_id}")
        save_event_map(agency, org, event_id)
    else:
        logging.info(f"Saving seatmap for agency={agency}, org={org}, event_id={event_id}, seatmap_id={seatmap_id}")
        save_seatmap(agency, org, event_id, seatmap_id)
    '''
    #save_event_map(agency, org, event_id, subdomain)
    save_seatmap(agency, org, event_id, seatmap_id, subdomain)
    logging.info("Done") 