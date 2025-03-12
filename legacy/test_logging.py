#!/usr/bin/env python3
"""
Simple script to test that logging configuration is working correctly.
"""

from pathlib import Path
from evizent.env import logging, configure_logging


def test_logging():
    # Test default logging (to the file specified in .env)
    configure_logging()
    logging.info("This message goes to the default log file")

    # Test script-specific logging
    script_name = "test_logging"
    configure_logging(script_name)

    logging.debug("This is a debug message")
    logging.info("This is an info message")
    logging.warning("This is a warning message")
    logging.error("This is an error message")
    logging.critical("This is a critical message")

    # Get the logs directory to show to the user
    logs_dir = Path("logs")
    script_logs_dir = logs_dir / script_name

    print("\nLogging test complete!")
    print(f"Default logs: {logs_dir}")
    print(f"Script-specific logs: {script_logs_dir}")
    print("Check the timestamp-named log files in these directories.")


if __name__ == "__main__":
    test_logging()
