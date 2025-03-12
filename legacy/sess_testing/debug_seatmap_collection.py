#!/usr/bin/env python3
"""
Debug script for seatmap collection issues.

This script helps identify:
1. Which seatmaps are invalid vs which fail due to session expiry
2. How many seatmaps can be collected per session before they start failing
3. Patterns in failure rates
"""

import os
import asyncio
import logging
from dotenv import load_dotenv
from typing import List, Dict, Any
import json
from datetime import datetime

# Load environment variables first
load_dotenv()

from evizent.env import configure_logging
from evizent.integrations.zyte import get_debug_stats, reset_debug_stats, get_responses
from evizent.integrations.ticketscom import TicketsComClient
from evizent.api.data import db_session
from evizent.models import Event, Schedule
from sqlalchemy import select


def test_seatmap_collection_for_event(event_id: int, batch_size: int = 10):
    """
    Test seatmap collection for a specific event with different batch sizes
    to understand session limits and failure patterns.
    """
    logging.info(f"Testing seatmap collection for event {event_id} with batch size {batch_size}")
    
    # Get event info from database
    with db_session() as session:
        stmt = select(Event).join(Schedule).where(Event.id == event_id)
        event = session.execute(stmt).scalar_one_or_none()
        
        if not event:
            logging.error(f"Event {event_id} not found")
            return None
            
        if not event.schedule:
            logging.error(f"Event {event_id} has no associated schedule")
            return None
        
        event_info = {
            "tickets_event_id": event.tickets_event_id,
            "venue_id": event.venue_id,
            "seat_map_ids": [sm.seatmap_id for sm in event.seatmaps],
            "agency": event.schedule.agency,
            "org_id": event.schedule.org_id,
            "subdomain": event.schedule.subdomain,
            "tickets_pid": getattr(event, 'tickets_pid', None)
        }
    
    logging.info(f"Event info: {json.dumps(event_info, indent=2)}")
    logging.info(f"Total seatmaps to test: {len(event_info['seat_map_ids'])}")
    
    # Build URLs for all seatmaps
    client = TicketsComClient()
    urls = []
    
    if event_info["subdomain"] == "mlb":
        event_id_param = "pid"
        tickets_event_designator = event_info["tickets_pid"]
    else:
        event_id_param = "eventId"
        tickets_event_designator = event_info["tickets_event_id"]
    
    session_url = f"https://{event_info['subdomain']}.tickets.com/?agency={event_info['agency']}&orgid={event_info['org_id']}&{event_id_param}={tickets_event_designator}"
    
    for seatmap_id in event_info["seat_map_ids"]:
        from urllib.parse import urlencode
        params = {
            event_id_param: tickets_event_designator,
            "agency": event_info["agency"],
            "orgId": event_info["org_id"],
            "supportsVoucherRedemption": "true",
            "accessible": "false",
        }
        url = f"https://{event_info['subdomain']}.tickets.com/api/pvodc/v1/events/seatmap/{seatmap_id}/availability/?{urlencode(params)}"
        urls.append((url, seatmap_id))
    
    logging.info(f"Session URL: {session_url}")
    logging.info(f"Sample seatmap URL: {urls[0][0] if urls else 'No URLs'}")
    
    # Test different batch sizes
    results = []
    total_seatmaps = len(urls)
    
    for start_idx in range(0, total_seatmaps, batch_size):
        end_idx = min(start_idx + batch_size, total_seatmaps)
        batch_urls = urls[start_idx:end_idx]
        
        logging.info(f"\n--- Testing batch {start_idx//batch_size + 1}: seatmaps {start_idx+1}-{end_idx} ---")
        
        # Reset stats for this batch
        reset_debug_stats()
        
        # Test this batch
        batch_url_list = [url for url, seatmap_id in batch_urls]
        responses = get_responses(batch_url_list, session_url)
        
        # Analyze results
        batch_results = {
            "batch_number": start_idx//batch_size + 1,
            "start_idx": start_idx,
            "end_idx": end_idx,
            "batch_size": len(batch_urls),
            "successful": 0,
            "empty": 0,
            "failed": 0,
            "debug_stats": get_debug_stats(),
            "seatmap_results": []
        }
        
        for (url, seatmap_id), (response_url, response_body) in zip(batch_urls, responses):
            assert url == response_url, f"URL mismatch: {url} != {response_url}"
            
            if response_body is None:
                status = "failed"
                batch_results["failed"] += 1
            elif not response_body or len(response_body) < 100:
                status = "empty"
                batch_results["empty"] += 1
            else:
                status = "successful"
                batch_results["successful"] += 1
            
            batch_results["seatmap_results"].append({
                "seatmap_id": seatmap_id,
                "status": status,
                "response_size": len(response_body) if response_body else 0
            })
        
        results.append(batch_results)
        
        logging.info(f"Batch {batch_results['batch_number']} results: "
                    f"{batch_results['successful']} successful, "
                    f"{batch_results['empty']} empty, "
                    f"{batch_results['failed']} failed")
        logging.info(f"Debug stats: {batch_results['debug_stats']}")
    
    return {
        "event_id": event_id,
        "event_info": event_info,
        "batch_size": batch_size,
        "total_seatmaps": total_seatmaps,
        "batch_results": results,
        "summary": _summarize_results(results)
    }


def _summarize_results(batch_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize the test results across all batches"""
    total_successful = sum(batch["successful"] for batch in batch_results)
    total_empty = sum(batch["empty"] for batch in batch_results)
    total_failed = sum(batch["failed"] for batch in batch_results)
    total_requests = total_successful + total_empty + total_failed
    
    # Find patterns
    failure_by_batch = [(i+1, batch["failed"], batch["empty"]) for i, batch in enumerate(batch_results)]
    session_expired_errors = sum(batch["debug_stats"]["session_expired_errors"] for batch in batch_results)
    invalid_seatmap_errors = sum(batch["debug_stats"]["invalid_seatmap_errors"] for batch in batch_results)
    
    return {
        "total_requests": total_requests,
        "total_successful": total_successful,
        "total_empty": total_empty,
        "total_failed": total_failed,
        "success_rate": total_successful / total_requests if total_requests > 0 else 0,
        "empty_rate": total_empty / total_requests if total_requests > 0 else 0,
        "failure_rate": total_failed / total_requests if total_requests > 0 else 0,
        "session_expired_errors": session_expired_errors,
        "invalid_seatmap_errors": invalid_seatmap_errors,
        "failure_by_batch": failure_by_batch
    }


def save_results(results: Dict[str, Any], output_file: str = None):
    """Save test results to a JSON file"""
    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"seatmap_debug_results_{results['event_id']}_{timestamp}.json"
    
    os.makedirs("debug_results", exist_ok=True)
    output_path = os.path.join("debug_results", output_file)
    
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    logging.info(f"Results saved to {output_path}")
    return output_path


def main():
    """Main function to run the seatmap collection debug tests"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Debug seatmap collection issues")
    parser.add_argument("event_id", type=int, help="Event ID to test")
    parser.add_argument("--batch-size", type=int, default=10, 
                       help="Number of seatmaps to test in each batch (default: 10)")
    parser.add_argument("--output", type=str, 
                       help="Output file name (default: auto-generated)")
    
    args = parser.parse_args()
    
    configure_logging("seatmap_debug", level=logging.INFO)
    
    logging.info(f"Starting seatmap collection debug for event {args.event_id}")
    logging.info(f"Batch size: {args.batch_size}")
    
    try:
        results = test_seatmap_collection_for_event(args.event_id, args.batch_size)
        if results:
            output_file = save_results(results, args.output)
            
            # Print summary
            summary = results["summary"]
            print(f"\n{'='*60}")
            print(f"SEATMAP COLLECTION DEBUG RESULTS")
            print(f"{'='*60}")
            print(f"Event ID: {results['event_id']}")
            print(f"Total seatmaps: {results['total_seatmaps']}")
            print(f"Batch size: {results['batch_size']}")
            print(f"")
            print(f"Results:")
            print(f"  Successful: {summary['total_successful']} ({summary['success_rate']:.1%})")
            print(f"  Empty (likely invalid): {summary['total_empty']} ({summary['empty_rate']:.1%})")
            print(f"  Failed: {summary['total_failed']} ({summary['failure_rate']:.1%})")
            print(f"")
            print(f"Error Analysis:")
            print(f"  Session expired errors: {summary['session_expired_errors']}")
            print(f"  Invalid seatmap errors: {summary['invalid_seatmap_errors']}")
            print(f"")
            print(f"Failure by batch (batch_num, failed, empty):")
            for batch_num, failed, empty in summary['failure_by_batch']:
                print(f"  Batch {batch_num}: {failed} failed, {empty} empty")
            print(f"")
            print(f"Results saved to: {output_file}")
            
        else:
            logging.error("Failed to collect test results")
            
    except Exception as e:
        logging.error(f"Error during testing: {str(e)}", exc_info=True)


if __name__ == "__main__":
    main() 