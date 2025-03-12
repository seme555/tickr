#!/usr/bin/env python3
"""
Script to find the optimal session limit by testing different values.
"""

import os
import logging
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

from evizent.env import configure_logging
from evizent.integrations.zyte import get_debug_stats, reset_debug_stats, get_responses


def test_session_limit(session_limit: int, num_requests: int = 10):
    """Test a specific session limit with a fixed number of requests"""
    
    # Set the session limit
    os.environ['ZYTE_SESSION_LIMIT'] = str(session_limit)
    
    # Test URLs (using the same seatmap with different parameters to avoid cache)
    agency = "RSXV_CONCERTS_MPV"
    org_id = "49789"
    tickets_pid = "9518097"
    subdomain = "mlb"
    seatmap_id = "4504"
    
    session_url = f"https://{subdomain}.tickets.com/?agency={agency}&orgid={org_id}&pid={tickets_pid}"
    
    from urllib.parse import urlencode
    urls = []
    for i in range(num_requests):
        params = {
            "pid": tickets_pid,
            "agency": agency,
            "orgId": org_id,
            "supportsVoucherRedemption": "true",
            "accessible": "false",
            "test_param": i  # Make each URL unique to avoid cache
        }
        url = f"https://{subdomain}.tickets.com/api/pvodc/v1/events/seatmap/{seatmap_id}/availability/?{urlencode(params)}"
        urls.append(url)
    
    logging.info(f"Testing session limit {session_limit} with {num_requests} requests...")
    
    # Reset stats
    reset_debug_stats()
    
    # Make requests
    try:
        responses = list(get_responses(urls, session_url))
        
        # Analyze results
        stats = get_debug_stats()
        
        successful = stats.get('successful_responses', 0)
        session_expired = stats.get('session_expired_errors', 0)
        other_errors = stats.get('other_errors', 0)
        total_requests = stats.get('total_requests', 0)
        
        success_rate = successful / total_requests if total_requests > 0 else 0
        
        return {
            'session_limit': session_limit,
            'total_requests': total_requests,
            'successful': successful,
            'session_expired': session_expired,
            'other_errors': other_errors,
            'success_rate': success_rate,
            'stats': stats
        }
        
    except Exception as e:
        logging.error(f"Error testing session limit {session_limit}: {str(e)}")
        return None


def find_optimal_session_limit():
    """Test different session limits to find the optimal one"""
    
    # Test different session limits
    session_limits_to_test = [1, 2, 3, 5, 10, 15, 20]
    num_requests = 15  # Test with 15 requests each
    
    logging.info("Finding optimal session limit...")
    logging.info(f"Testing session limits: {session_limits_to_test}")
    logging.info(f"Using {num_requests} requests per test")
    
    results = []
    
    for limit in session_limits_to_test:
        result = test_session_limit(limit, num_requests)
        if result:
            results.append(result)
            logging.info(f"Session limit {limit}: {result['successful']}/{result['total_requests']} successful "
                        f"({result['success_rate']:.1%}), {result['session_expired']} session expired")
    
    # Find the best performing session limit
    if results:
        # Sort by success rate, then by lowest session limit (for stability)
        best_result = max(results, key=lambda x: (x['success_rate'], -x['session_limit']))
        
        print(f"\n{'='*60}")
        print("SESSION LIMIT OPTIMIZATION RESULTS")
        print("="*60)
        print(f"{'Limit':<6} {'Success':<8} {'Total':<6} {'Rate':<8} {'Expired':<8} {'Errors':<8}")
        print("-" * 50)
        
        for result in results:
            print(f"{result['session_limit']:<6} "
                  f"{result['successful']:<8} "
                  f"{result['total_requests']:<6} "
                  f"{result['success_rate']:<8.1%} "
                  f"{result['session_expired']:<8} "
                  f"{result['other_errors']:<8}")
        
        print(f"\n🏆 OPTIMAL SESSION LIMIT: {best_result['session_limit']}")
        print(f"   Success rate: {best_result['success_rate']:.1%}")
        print(f"   Session expired errors: {best_result['session_expired']}")
        
        if best_result['success_rate'] >= 0.8:
            print("✅ Excellent success rate!")
        elif best_result['success_rate'] >= 0.6:
            print("✅ Good success rate")
        elif best_result['success_rate'] >= 0.4:
            print("⚠️  Moderate success rate")
        else:
            print("❌ Low success rate - may need further optimization")
        
        print(f"\nRecommendation: Set ZYTE_SESSION_LIMIT={best_result['session_limit']}")
        
        return best_result['session_limit']
    
    else:
        logging.error("No successful tests - unable to determine optimal session limit")
        return None


def main():
    configure_logging("find_optimal_session_limit")
    
    try:
        optimal_limit = find_optimal_session_limit()
        if optimal_limit:
            print(f"\nTo use this setting, add to your .env file:")
            print(f"ZYTE_SESSION_LIMIT={optimal_limit}")
    except Exception as e:
        logging.error(f"Error during optimization: {str(e)}", exc_info=True)


if __name__ == "__main__":
    main() 