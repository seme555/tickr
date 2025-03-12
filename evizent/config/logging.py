"""
Logging configuration for Evizent application.
Reads configuration from environment variables.
"""
import os
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime

def configure_logging(script_name=None):
    """
    Configure logging for the application.
    
    Args:
        script_name: Optional name of the script being run, for per-script logging
    """
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    log_format = os.environ.get("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    # Create formatter
    formatter = logging.Formatter(log_format)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level))
    
    # Clear existing handlers to avoid duplicates when called multiple times
    if root_logger.handlers:
        root_logger.handlers.clear()
    
    # Add console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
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
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    # Don't propagate logs from noisy libraries
    for module in ["urllib3", "requests", "chardet"]:
        logging.getLogger(module).setLevel(logging.WARNING)
    
    logging.info(f"Logging configured. Level: {log_level}, File: {log_file}") 