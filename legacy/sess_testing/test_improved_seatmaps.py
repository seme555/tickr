#!/usr/bin/env python3
"""
Test script to verify the improved session management and batch processing for seatmap collection.
"""

import os
import logging
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

from evizent.env import configure_logging
from evizent.integrations.zyte import get_debug_stats, reset_debug_stats, get_session_usage_stats
from evizent.api.seats import sync_event_seat_maps


def test_improved_seatmap_collection():
    """Test the improved seatmap collection with session limit = 1 and batch processing"""
    
    # Environment variables should be set in .env file
    # ZYTE_SESSION_LIMIT=1
    # SEATMAP_BATCH_SIZE=3
    
    # Event details for the problematic event 15088
    event_info = {
        "tickets_event_id": 15088,
        "venue_id": 3,
        "seat_map_ids": [4503,4504,4505,4506,4507,4508, 4540, 4573, 4650, 4613],  # Just first 5 for testing
        "agency": "RSXV_CONCERTS_MPV",
        "org_id": "49789",
        "subdomain": "mlb",
        "tickets_pid": "9518097"
    }
    
    logging.info("Testing improved seatmap collection with:")
    logging.info(f"  Session limit: {os.getenv('ZYTE_SESSION_LIMIT')}")
    logging.info(f"  Batch size: {os.getenv('SEATMAP_BATCH_SIZE')}")
    logging.info(f"  Event: {event_info['tickets_event_id']}")
    logging.info(f"  Seatmaps to test: {event_info['seat_map_ids']}")
    
    # Reset debug stats
    reset_debug_stats()
    
    # Run the improved sync
    try:
        sync_event_seat_maps(event_info, called_by_sync_skybox=False)
        
        # Get results
        stats = get_debug_stats()
        session_stats = get_session_usage_stats()
        
        logging.info("\n" + "="*60)
        logging.info("IMPROVED SEATMAP COLLECTION RESULTS")
        logging.info("="*60)
        logging.info(f"Debug stats: {stats}")
        logging.info(f"Session stats: {session_stats}")
        
        # Analyze results
        total_requests = stats.get('total_requests', 0)
        successful = stats.get('successful_responses', 0)
        cache_hits = stats.get('cache_hits', 0)
        session_expired = stats.get('session_expired_errors', 0)
        
        if total_requests > 0:
            success_rate = (successful + cache_hits) / total_requests
            logging.info(f"\nSUMMARY:")
            logging.info(f"  Total requests: {total_requests}")
            logging.info(f"  Successful responses: {successful}")
            logging.info(f"  Cache hits: {cache_hits}")
            logging.info(f"  Session expired errors: {session_expired}")
            logging.info(f"  Success rate: {success_rate:.1%}")
            logging.info(f"  Sessions created: {session_stats.get('total_sessions_created', 0)}")
            
            if success_rate > 0.5:
                logging.info("✅ IMPROVEMENT SUCCESSFUL - Better than 50% success rate!")
            else:
                logging.warning("⚠️  Still seeing significant failures")
        else:
            logging.error("No requests made - something is wrong")
            
    except Exception as e:
        logging.error(f"Error during improved sync: {str(e)}", exc_info=True)


def main():
    configure_logging("test_improved_seatmaps")
    
    try:
        test_improved_seatmap_collection()
    except Exception as e:
        logging.error(f"Error during testing: {str(e)}", exc_info=True)


if __name__ == "__main__":
    main() 