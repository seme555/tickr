#!/usr/bin/env python3
"""
Quick test script for analyzing seatmap collection issues for a specific event.
"""

import os
import logging
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

from evizent.env import configure_logging
from evizent.integrations.zyte import get_debug_stats, reset_debug_stats, get_responses, get_session_usage_stats


def test_event_15088():
    """Test the specific event 15088 that was failing in the logs"""
    
    # Event details from the logs
    agency = "RSXV_CONCERTS_MPV"
    org_id = "49789"
    tickets_pid = "9518097"  # For MLB events
    subdomain = "mlb"
    
    # Some of the seatmap IDs that were failing from the logs
    failing_seatmap_ids = [4504, 4540, 4573, 4650, 4613, 4634, 4524, 4578, 4619, 4548]
    
    # Session URL
    session_url = f"https://{subdomain}.tickets.com/?agency={agency}&orgid={org_id}&pid={tickets_pid}"
    
    logging.info(f"Testing event 15088 seatmap collection")
    logging.info(f"Session URL: {session_url}")
    logging.info(f"Testing {len(failing_seatmap_ids)} seatmap IDs that were failing")
    
    # Build URLs
    from urllib.parse import urlencode
    urls = []
    for seatmap_id in failing_seatmap_ids:
        params = {
            "pid": tickets_pid,
            "agency": agency,
            "orgId": org_id,
            "supportsVoucherRedemption": "true",
            "accessible": "false",
        }
        url = f"https://{subdomain}.tickets.com/api/pvodc/v1/events/seatmap/{seatmap_id}/availability/?{urlencode(params)}"
        urls.append(url)
    
    # Test different batch sizes
    batch_sizes = [1, 5, 10, len(failing_seatmap_ids)]
    
    for batch_size in batch_sizes:
        logging.info(f"\n--- Testing batch size {batch_size} ---")
        reset_debug_stats()
        
        # Test in batches
        all_results = []
        for i in range(0, len(urls), batch_size):
            batch_urls = urls[i:i+batch_size]
            batch_seatmap_ids = failing_seatmap_ids[i:i+batch_size]
            
            logging.info(f"Testing batch with seatmap IDs: {batch_seatmap_ids}")
            
            responses = get_responses(batch_urls, session_url)
            
            batch_results = []
            for (url, seatmap_id), (response_url, response_body) in zip(zip(batch_urls, batch_seatmap_ids), responses):
                if response_body is None:
                    status = "FAILED"
                elif not response_body or len(response_body) < 100:
                    status = "EMPTY"
                else:
                    status = "SUCCESS"
                
                batch_results.append({
                    "seatmap_id": seatmap_id,
                    "status": status,
                    "response_size": len(response_body) if response_body else 0
                })
                
                logging.info(f"  Seatmap {seatmap_id}: {status} (size: {len(response_body) if response_body else 0})")
            
            all_results.extend(batch_results)
        
        # Analyze results for this batch size
        stats = get_debug_stats()
        session_stats = get_session_usage_stats()
        
        successful = sum(1 for r in all_results if r["status"] == "SUCCESS")
        empty = sum(1 for r in all_results if r["status"] == "EMPTY")
        failed = sum(1 for r in all_results if r["status"] == "FAILED")
        
        print(f"\nBatch size {batch_size} results:")
        print(f"  Successful: {successful}")
        print(f"  Empty (likely invalid): {empty}")
        print(f"  Failed: {failed}")
        print(f"  Debug stats: {stats}")
        print(f"  Session stats: {session_stats}")
        
        # List specific seatmaps by status
        print(f"  Successful seatmaps: {[r['seatmap_id'] for r in all_results if r['status'] == 'SUCCESS']}")
        print(f"  Empty seatmaps: {[r['seatmap_id'] for r in all_results if r['status'] == 'EMPTY']}")
        print(f"  Failed seatmaps: {[r['seatmap_id'] for r in all_results if r['status'] == 'FAILED']}")


def main():
    configure_logging("quick_seatmap_test")
    
    try:
        test_event_15088()
    except Exception as e:
        logging.error(f"Error during testing: {str(e)}", exc_info=True)


if __name__ == "__main__":
    main() 