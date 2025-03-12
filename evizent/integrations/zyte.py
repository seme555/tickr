'''
TODO:These mods were done to batch the requests to zyte because we were missing seatmap data for the large stadium shows.
ie https://mlb.tickets.com/?agency=RSXV_CONCERTS_MPV&orgid=49789&pid=9518097 with dozens of seatmaps. The below
is some Claude generated horsepoop, but it seems to work with 
ZYTE_SESSION_LIMIT=4
SEATMAP_BATCH_SIZE=8 added to .env  it errors with =5 and 10 respectively. 
This will undoubtably need to be redone, and further testing is needed.  There are test files in legacy/sess_testing, but they don't seem to measure the 
right things from what I can tell. 

'''

import asyncio
import json
import logging
import os
from zyte_api import AsyncZyteAPI, RequestError
from uuid import uuid4
from base64 import b64decode
from evizent.caching import get_from_cache, save_to_cache

client = AsyncZyteAPI(n_conn=32, api_key=os.getenv('ZYTE_API_KEY'))
_sessions = {}
_session_usage = {}  # Track how many requests each session has made

retriable_errors = ["/download/internal-error", "/problem/session-expired"]

# Debug counters
_debug_stats = {
    "total_requests": 0,
    "cache_hits": 0,
    "successful_responses": 0,
    "empty_responses": 0,
    "session_expired_errors": 0,
    "other_errors": 0,
    "invalid_seatmap_errors": 0
}

def get_debug_stats():
    """Get current debug statistics"""
    return _debug_stats.copy()

def reset_debug_stats():
    """Reset debug statistics"""
    global _debug_stats
    _debug_stats = {
        "total_requests": 0,
        "cache_hits": 0,
        "successful_responses": 0,
        "empty_responses": 0,
        "session_expired_errors": 0,
        "other_errors": 0,
        "invalid_seatmap_errors": 0
    }

def get_responses(urls: list[str], session_url=None):
    """
    Get the body of the response from requesting `urls` with zyte.

    If `session_url` is provided, the session will be established by visiting that URL.
    Returns a list of (url, body) tuples.
    """
    logging.debug("zyte::get_responses %r", urls)
    
    # Get the current event loop or create a new one
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    try:
        # Run the async function in the existing loop and collect results
        async def collect_results():
            return [result async for result in get_responses_async(urls, session_url)]
        return loop.run_until_complete(collect_results())
    except Exception as e:
        logging.error(f"Error in get_responses: {str(e)}")
        return []
    finally:
        # Don't close the loop, just clean up pending tasks
        pending = asyncio.all_tasks(loop)
        for task in pending:
            task.cancel()
        if pending:
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))


async def get_responses_async(urls: list[str], session_url=None):
    todo = set(urls)
    _debug_stats["total_requests"] += len(urls)

    # First check the cache
    for url in tuple(todo):
        logging.debug("zyte::get_responses_async %r", url)
        existing = get_from_cache(url)
        if existing:
            todo.remove(url)
            _debug_stats["cache_hits"] += 1
            yield (url, existing)

    # If there are no URLs to process, we're done
    if not todo:
        return

    # Check session limit to determine if we need to break up the batch
    session_limit = int(os.getenv('ZYTE_SESSION_LIMIT', '1'))
    
    # If we have more URLs than the session limit, process in smaller chunks
    if len(todo) > session_limit and session_limit <= 5:
        logging.info(f"zyte::get_responses_async breaking {len(todo)} URLs into chunks of {session_limit} due to low session limit")
        todo_list = list(todo)
        
        for i in range(0, len(todo_list), session_limit):
            chunk = set(todo_list[i:i+session_limit])
            logging.debug(f"Processing chunk {i//session_limit + 1}: {len(chunk)} URLs")
            
            # Process each chunk with its own session
            chunk_tries = 0
            while chunk and chunk_tries < 3:
                chunk_tries += 1
                
                async with client.session() as client_session:
                    # Send requests and yield results
                    async for url, body in _send_requests(client_session, chunk, session_url):
                        chunk.remove(url)
                        todo.remove(url)
                        yield (url, body)
            
            # If chunk still has URLs left, mark them as failed
            if chunk:
                logging.error(f"zyte::get_responses_async chunk failed: {len(chunk)} URLs")
                _debug_stats["other_errors"] += len(chunk)
                for url in chunk:
                    todo.remove(url)
                    yield (url, None)
        return

    # Original logic for larger session limits or small batches
    # We try 3 times, because it will sometimes fail with a session expired error
    tries = 0
    while todo and tries < 3:
        tries += 1
        logging.info(f"zyte::get_responses_async attempt {tries}/3, remaining URLs: {len(todo)}")

        async with client.session() as client_session:
            # Send requests and yield results
            async for url, body in _send_requests(client_session, todo, session_url):
                todo.remove(url)
                yield (url, body)

    # If we still have URLs left, we log an error, and yield them with None
    if todo:
        logging.error("zyte::get_responses_async %d URLs failed after 3 attempts", len(todo))
        _debug_stats["other_errors"] += len(todo)
        for url in todo:
            yield (url, None)


async def _send_requests(client_session, urls: set[str], session_url: str):
    # First set up the session
    session = await _establish_server_session(client_session, session_url)
    
    # Track session usage
    session_id = session.get("id") if session else "no_session"
    if session_id not in _session_usage:
        _session_usage[session_id] = 0
    
    logging.info(f"zyte::_send_requests starting with session {session_id}, processing {len(urls)} URLs")

    # Iterate through todo
    queries = ({"url": url, "httpResponseBody": True, "session": session} for url in urls)
    request_count = 0
    session_expired = False
    
    for future in client_session.iter(queries):
        request_count += 1
        _session_usage[session_id] += 1
        
        # If session has already expired, don't continue with remaining requests
        if session_expired:
            logging.debug(f"Skipping remaining requests due to session expiry")
            break
            
        try:
            result = await future
            url = result["url"]
            body = b64decode(result["httpResponseBody"]).decode()
            if not body or len(body) < 100:
                logging.warning("zyte::get_responses_async url=%r EMPTY (session_id=%s, session_requests=%d)", 
                              url, session_id, _session_usage[session_id])
                _debug_stats["empty_responses"] += 1
                # This might be an invalid seatmap rather than a session issue
                _debug_stats["invalid_seatmap_errors"] += 1
            else:
                logging.debug("zyte::get_responses_async url=%r OK (session_id=%s, session_requests=%d)", 
                            url, session_id, _session_usage[session_id])
                _debug_stats["successful_responses"] += 1
                save_to_cache(url, body)
            yield (url, body)
        except RequestError as e:
            url = e.query["url"]
            _session_usage[session_id] += 1  # Count failed requests too
            if e.response_content:
                error = json.loads(e.response_content.decode())
                if error.get("type") in retriable_errors:
                    if "session-expired" in error.get("type", ""):
                        logging.warning(
                            "zyte::get_responses_async SESSION EXPIRED url=%r (session_id=%s, session_requests=%d) -- %r", 
                            url, session_id, _session_usage[session_id], error
                        )
                        _debug_stats["session_expired_errors"] += 1
                        session_expired = True  # Mark session as expired
                    else:
                        logging.debug(
                            "zyte::get_responses_async retriable error url=%r (session_id=%s, session_requests=%d) -- %r", 
                            url, session_id, _session_usage[session_id], error
                        )
                    session = None
                    continue
                else:
                    logging.warning("zyte::get_responses_async url=%r ERROR (session_id=%s, session_requests=%d) -- %r", 
                                  url, session_id, _session_usage[session_id], error)
                    _debug_stats["other_errors"] += 1
                    yield (url, None)
            else:
                logging.warning("zyte::get_responses_async url=%r EXCEPTION (session_id=%s, session_requests=%d) -- %s", 
                              url, session_id, _session_usage[session_id], e)
                _debug_stats["other_errors"] += 1
                yield (url, None)
        except Exception as e:
            # Handle other exceptions like RuntimeError: Session is closed
            url_info = "unknown"
            try:
                # Try to extract URL from the future/query if possible
                if hasattr(future, '_query') and 'url' in future._query:
                    url_info = future._query['url']
            except:
                pass
            
            logging.warning("zyte::get_responses_async UNEXPECTED ERROR url=%r (session_id=%s, session_requests=%d) -- %s: %s", 
                          url_info, session_id, _session_usage[session_id], type(e).__name__, str(e))
            _debug_stats["other_errors"] += 1
            
            # If it's a session closed error, mark session as expired to stop processing
            if "Session is closed" in str(e):
                session_expired = True
                logging.info("Session closed error detected, stopping further requests in this batch")
            
            yield (url_info, None)

    logging.info(f"zyte::_send_requests completed {request_count} requests with session {session_id} (total session requests: {_session_usage[session_id]})")
    _release_session(session_url, session)


async def _establish_server_session(client_session, session_url):
    if not session_url:
        return None
    # Enable session reuse (was previously disabled with "if False")
    if session_url in _sessions:
        session = _sessions.pop(session_url)
        session_id = session.get("id", "unknown")
        current_usage = _session_usage.get(session_id, 0)
        logging.info("zyte::_establish_server_session reusing session %r (used %d times)", session_id, current_usage)
        return session

    last_error = None
    for i in range(3):
        try:
            session = {"id": str(uuid4())}
            logging.debug(
                "zyte::_establish_server_session establishing session %r %r", session, session_url
            )
            await client_session.get({"url": session_url, "browserHtml": True, "session": session})
            await asyncio.sleep(0.2)  # Pretend we are loading the page
            return session
        except RequestError as e:
            last_error = e
            logging.warning("zyte::_establish_server_session error: %s", e)
    raise last_error


def _release_session(session_url: str, session: dict):
    if not session:
        return
    session_id = session.get("id", "unknown")
    current_usage = _session_usage.get(session_id, 0)
    
    # Only reuse session if it hasn't been used too much (configurable threshold)
    session_limit = int(os.getenv('ZYTE_SESSION_LIMIT', '1'))  # Default to 1 request per session due to quick expiry
    
    if current_usage < session_limit:
        _sessions[session_url] = session
        logging.debug(f"zyte::_release_session keeping session {session_id} for reuse (used {current_usage}/{session_limit} times)")
    else:
        logging.info(f"zyte::_release_session discarding session {session_id} (used {current_usage}/{session_limit} times)")
        # Clean up usage tracking for discarded sessions
        if session_id in _session_usage:
            del _session_usage[session_id]


def get_session_usage_stats():
    """Get current session usage statistics"""
    return {
        "active_sessions": len(_sessions),
        "session_usage": _session_usage.copy(),
        "total_sessions_created": len(_session_usage)
    }
