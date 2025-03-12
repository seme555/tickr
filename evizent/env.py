import os
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from rich.logging import RichHandler

### Setup Environment Variables
# Load .env file first, before setting any defaults
load_dotenv(override=True)  # override=True ensures .env values take precedence

# Debug logging for environment variables
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
logger.debug("Loading environment variables...")
logger.debug(f"DATABASE_URI from env: {os.getenv('DATABASE_URI')}")

envvars = {
    "DATABASE_URI": "sqlite:///evizent/models.db",
    "PYTHONPATH": os.path.abspath("."),
    "LOG_LEVEL": "INFO",
}

for k, v in envvars.items():
    os.environ.setdefault(k, v)
    logger.debug(f"Set {k}={os.getenv(k)}")


### Setup Logging
def configure_logging(script_name=None):
    """
    Configure logging for the application.

    Args:
        script_name: Optional name of the script being run, for per-script logging
    """
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    log_format = os.environ.get(
        "LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Create formatter
    formatter = logging.Formatter(log_format)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level))

    # Clear existing handlers to avoid duplicates when called multiple times
    if root_logger.handlers:
        root_logger.handlers.clear()

    # Add console handler
    console_handler = RichHandler(rich_tracebacks=True)
    root_logger.addHandler(console_handler)

    # Set up file handler
    if script_name:
        # Get current date and time for filename
        date_str = datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H-%M-%S")

        # Create logs directory with script-specific subdirectory
        log_dir = Path(f"logs/{script_name}")
        log_file = log_dir / f"{date_str}_{time_str}.log"
    else:
        # Default log file from .env
        log_file = Path(os.environ.get("LOG_FILE", "logs/evizent.log"))

    # Ensure log directory exists
    log_file.parent.mkdir(exist_ok=True, parents=True)

    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Don't propagate logs from noisy libraries
    for module in ["urllib3", "requests", "chardet"]:
        logging.getLogger(module).setLevel(logging.WARNING)


configure_logging()
