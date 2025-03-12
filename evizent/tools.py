import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def retry(
    fn, exceptions: list[type], max_times=3, backoff=0, backoff_multiplier=1, args=(), kwargs={}
):
    """
    Retries a function max_times, each time waiting `backoff` seconds, and then multiplying `backoff`
    by `backoff_multiplier`.

    `exceptions` must be a list of exceptions that will trigger a retry, otherwise it is raised.

    Provide `args` and `kwargs` if necessary.

    If the last try raises an exception it will be raised.
    """
    for i in range(max_times - 1):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            if not _should_retry(e, exceptions):
                raise
            if backoff:
                time.sleep(backoff)
                backoff *= backoff_multiplier
    return fn(*args, **kwargs)


def _should_retry(e: Exception, exceptions: list[type]):
    for typ in exceptions:
        if isinstance(e, typ):
            return True
    return False


def parallel(fn, items, kwargs={}, size=10, raise_first=False, executor=ThreadPoolExecutor):
    """
    Calls the function `fn` for each item in `items` in batches of `size` size.

    If necessary, provide `kwargs` which are sent into every function call.

    If `raise_first` is True, raise the first exception seen.

    Returns a tuple of (results, exceptions).
    """
    with executor(max_workers=size) as ex:
        futures = {ex.submit(fn, item, **kwargs) for item in items}
        exceptions = []
        results = []
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as e:
                exceptions.append(e)
                if raise_first:
                    raise e
    return results, exceptions
