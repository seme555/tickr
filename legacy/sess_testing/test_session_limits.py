#!/usr/bin/env python3
"""
Test session limits for Zyte/seatmap collection.

This script makes an increasing number of requests using the same session
to find the breaking point where sessions start to fail.
"""

import os
import logging
from dotenv import load_dotenv
import json
from datetime import datetime

# Load environment variables first
load_dotenv()

from evizent.env import configure_logging
from evizent.integrations.zyte import get_debug_stats, reset_debug_stats, get_responses


def test_session_limits(base_url_template: str, session_url: str, max_requests: int = 100, step_size: int = 10):
    """
    Test how many requests can be made with a single session before it starts failing.
    
    Args:
        base_url_template: URL template with {i} placeholder for request number
        session_url: Session establishment URL
        max_requests: Maximum number of requests to test
        step_size: Increment size for each test batch
    """
    logging.info(f"Testing session limits up to {max_requests} requests")
    logging.info(f"Session URL: {session_url}")
    logging.info(f"Base URL template: {base_url_template}")
    
    results = []
    
    for num_requests in range(step_size, max_requests + 1, step_size):
        logging.info(f"\n--- Testing {num_requests} requests in single session ---")
        
        # Generate URLs for this test
        urls = [base_url_template.format(i=i) for i in range(1, num_requests + 1)]
        
        # Reset debug stats
        reset_debug_stats()
        
        # Make requests
        try:
            responses = list(get_responses(urls, session_url))
            
            # Analyze results
            successful = sum(1 for url, body in responses if body and len(body) >= 100)
            empty = sum(1 for url, body in responses if body and len(body) < 100)
            failed = sum(1 for url, body in responses if body is None)
            
            debug_stats = get_debug_stats()
            
            test_result = {
                "num_requests": num_requests,
                "successful": successful,
                "empty": empty,
                "failed": failed,
                "success_rate": successful / num_requests,
                "debug_stats": debug_stats,
                "first_failure_at": None
            }
            
            # Find first failure
            for i, (url, body) in enumerate(responses):
                if body is None or (body and len(body) < 100):
                    test_result["first_failure_at"] = i + 1
                    break
            
            results.append(test_result)
            
            logging.info(f"Results for {num_requests} requests: "
                        f"{successful} successful, {empty} empty, {failed} failed "
                        f"(success rate: {test_result['success_rate']:.1%})")
            
            if debug_stats["session_expired_errors"] > 0:
                logging.warning(f"Session expired errors detected: {debug_stats['session_expired_errors']}")
            
            # Stop if success rate drops significantly
            if test_result["success_rate"] < 0.5:
                logging.warning(f"Success rate dropped below 50%, stopping test")
                break
                
        except Exception as e:
            logging.error(f"Error testing {num_requests} requests: {str(e)}")
            break
    
    return results


def analyze_session_limit_results(results):
    """Analyze the session limit test results to find patterns"""
    if not results:
        return None
    
    # Find the sweet spot (highest number of requests with >90% success rate)
    good_results = [r for r in results if r["success_rate"] >= 0.9]
    optimal_batch_size = max(good_results, key=lambda x: x["num_requests"])["num_requests"] if good_results else 0
    
    # Find when session expiry starts happening
    first_session_expiry = None
    for result in results:
        if result["debug_stats"]["session_expired_errors"] > 0:
            first_session_expiry = result["num_requests"]
            break
    
    # Find when failures start happening consistently
    consistent_failure_threshold = None
    for result in results:
        if result["success_rate"] < 0.8:
            consistent_failure_threshold = result["num_requests"]
            break
    
    analysis = {
        "optimal_batch_size": optimal_batch_size,
        "first_session_expiry_at": first_session_expiry,
        "consistent_failure_threshold": consistent_failure_threshold,
        "total_tests": len(results),
        "max_requests_tested": max(r["num_requests"] for r in results),
        "recommendations": []
    }
    
    # Generate recommendations
    if optimal_batch_size > 0:
        analysis["recommendations"].append(f"Use batch sizes up to {optimal_batch_size} requests per session")
    
    if first_session_expiry:
        analysis["recommendations"].append(f"Sessions start expiring around {first_session_expiry} requests")
    
    if consistent_failure_threshold:
        analysis["recommendations"].append(f"Avoid batches larger than {consistent_failure_threshold} requests")
    
    return analysis


def main():
    """Main function for session limit testing"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test session limits for seatmap collection")
    parser.add_argument("--max-requests", type=int, default=100,
                       help="Maximum number of requests to test (default: 100)")
    parser.add_argument("--step-size", type=int, default=10,
                       help="Step size for increasing requests (default: 10)")
    parser.add_argument("--agency", type=str, default="RSXV_CONCERTS_MPV",
                       help="Agency code (default: RSXV_CONCERTS_MPV)")
    parser.add_argument("--org-id", type=str, default="49789",
                       help="Organization ID (default: 49789)")
    parser.add_argument("--event-id", type=str, default="15088",
                       help="Event ID (default: 15088)")
    parser.add_argument("--subdomain", type=str, default="mlb",
                       help="Subdomain (default: mlb)")
    parser.add_argument("--seatmap-id", type=str, default="4504",
                       help="Base seatmap ID for testing (default: 4504)")
    
    args = parser.parse_args()
    
    configure_logging("session_limit_test", level=logging.INFO)
    
    # Construct URLs based on arguments
    if args.subdomain == "mlb":
        event_param = "pid"
        # You might need to get the actual PID for MLB events
        event_value = "9518097"  # This should be the tickets_pid for event 15088
    else:
        event_param = "eventId"
        event_value = args.event_id
    
    session_url = f"https://{args.subdomain}.tickets.com/?agency={args.agency}&orgid={args.org_id}&{event_param}={event_value}"
    
    # Create a URL template that varies the seatmap ID to simulate different requests
    # In practice, you'd use actual seatmap IDs, but for testing we'll just vary a parameter
    from urllib.parse import urlencode
    base_params = {
        event_param: event_value,
        "agency": args.agency,
        "orgId": args.org_id,
        "supportsVoucherRedemption": "true",
        "accessible": "false",
    }
    base_url = f"https://{args.subdomain}.tickets.com/api/pvodc/v1/events/seatmap/{args.seatmap_id}/availability/"
    base_url_template = base_url + "?" + urlencode(base_params) + "&test_param={i}"
    
    logging.info(f"Testing session limits for {args.subdomain} events")
    logging.info(f"Agency: {args.agency}, Org ID: {args.org_id}, Event: {event_value}")
    
    try:
        results = test_session_limits(base_url_template, session_url, args.max_requests, args.step_size)
        
        if results:
            # Save results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            os.makedirs("debug_results", exist_ok=True)
            results_file = f"debug_results/session_limit_test_{timestamp}.json"
            
            with open(results_file, 'w') as f:
                json.dump(results, f, indent=2)
            
            # Analyze results
            analysis = analyze_session_limit_results(results)
            
            # Print summary
            print(f"\n{'='*60}")
            print(f"SESSION LIMIT TEST RESULTS")
            print(f"{'='*60}")
            print(f"Max requests tested: {analysis['max_requests_tested']}")
            print(f"Optimal batch size: {analysis['optimal_batch_size']}")
            print(f"First session expiry at: {analysis['first_session_expiry_at'] or 'None detected'}")
            print(f"Consistent failure threshold: {analysis['consistent_failure_threshold'] or 'Not reached'}")
            print(f"")
            print("Recommendations:")
            for rec in analysis['recommendations']:
                print(f"  • {rec}")
            print(f"")
            print(f"Detailed results saved to: {results_file}")
            
            # Print detailed results table
            print(f"\nDetailed Results:")
            print(f"{'Requests':<10} {'Success':<8} {'Empty':<8} {'Failed':<8} {'Rate':<8} {'Session Exp':<12}")
            print("-" * 60)
            for result in results:
                print(f"{result['num_requests']:<10} "
                      f"{result['successful']:<8} "
                      f"{result['empty']:<8} "
                      f"{result['failed']:<8} "
                      f"{result['success_rate']:<8.1%} "
                      f"{result['debug_stats']['session_expired_errors']:<12}")
        
        else:
            logging.error("No results obtained from testing")
            
    except Exception as e:
        logging.error(f"Error during session limit testing: {str(e)}", exc_info=True)


if __name__ == "__main__":
    main() 