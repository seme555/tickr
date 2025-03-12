#!/usr/bin/env python
"""
Command-line tool to save event maps or seatmaps to JSON files.

Usage:
  python bin/save_map.py [event|seatmap] [agency] [org_id] [event_id] [seatmap_id] [subdomain]

Examples:
  python bin/save_map.py event LKLD_PLAGENCY_MPV 39189 3776 mpv
  python bin/save_map.py seatmap LKLD_PLAGENCY_MPV 39189 3776 2081 mpv
"""
import sys
import logging
import os

# Add the parent directory to sys.path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from evizent.api.events import save_event_map, save_seatmap

def print_usage():
    print(__doc__)

def main():
    # Default values
    map_type = "event"
    agency = "LKLD_PLAGENCY_MPV"
    org_id = 39189
    event_id = 3776
    seatmap_id = 2081
    subdomain = 'mpv'
    
    # Parse command line arguments
    if len(sys.argv) > 1:
        map_type = sys.argv[1]
    if len(sys.argv) > 2:
        agency = sys.argv[2]
    if len(sys.argv) > 3:
        org_id = int(sys.argv[3])
    if len(sys.argv) > 4:
        event_id = int(sys.argv[4])
    if len(sys.argv) > 5 and map_type == "seatmap":
        seatmap_id = int(sys.argv[5])
    if len(sys.argv) > 5 and map_type != "seatmap":
        subdomain = sys.argv[5]
    if len(sys.argv) > 6 and map_type == "seatmap":
        subdomain = sys.argv[6]
    
    # Validate inputs
    if map_type not in ["event", "seatmap"]:
        print(f"Error: Invalid map type '{map_type}'. Must be 'event' or 'seatmap'.")
        print_usage()
        return 1
    
    if subdomain not in ['mlb', 'mpv']:
        print(f"Error: Invalid subdomain '{subdomain}'. Must be 'mlb' or 'mpv'.")
        print_usage()
        return 1

    # Save the requested map
    if map_type == "event":
        logging.info(f"Saving event map for agency={agency}, org={org_id}, event_id={event_id}")
        save_event_map(agency, org_id, event_id, subdomain)
    else:
        logging.info(f"Saving seatmap for agency={agency}, org={org_id}, event_id={event_id}, seatmap_id={seatmap_id}")
        save_seatmap(agency, org_id, event_id, seatmap_id, subdomain)
    
    logging.info("Done")
    return 0

if __name__ == "__main__":
    sys.exit(main()) 