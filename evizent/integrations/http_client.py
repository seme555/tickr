"""
Handles http requests using hishel, which manages caching for us and uses our proxy.
"""

import os
import logging
import hishel


def client(proxy=False, **kwargs):
    if proxy:
        proxy = os.getenv("PROXY_URI", None)
        if not proxy:
            logging.error(
                "Unable to proxy http request - "
                "PROXY_URI must be set as an environment variable"
            )
    else:
        proxy = None
    return hishel.CacheClient(proxy=proxy, verify=False, **kwargs)


def get(*args, cookies=None, proxy=False, **kwargs):
    with client(cookies=cookies, proxy=proxy) as c:
        return c.get(*args, **kwargs)


def post(*args, cookies=None, proxy=False, **kwargs):
    with client(cookies=cookies, proxy=proxy) as c:
        return c.post(*args, **kwargs) 