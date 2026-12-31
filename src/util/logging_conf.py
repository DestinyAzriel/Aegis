"""
Logging configuration module
"""

import logging
import sys
from pathlib import Path
from typing import Optional

def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    audit_log_file: Optional[str] = None,
    format_string: Optional[str] = None
):
    """
    Set up logging configuration.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional file to log to
        audit_log_file: Optional audit log file
        format_string: Optional format string
    """
    if format_string is None:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=format_string,
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    
    # Add file handler if specified
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(logging.Formatter(format_string))
        logging.getLogger().addHandler(file_handler)
    
    # Set up audit logging if specified
    if audit_log_file:
        audit_log_path = Path(audit_log_file)
        audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        audit_handler = logging.FileHandler(audit_log_path)
        audit_handler.setFormatter(logging.Formatter(
            "%(asctime)s - AUDIT - %(message)s"
        ))
        # Create a separate logger for audit
        audit_logger = logging.getLogger("audit")
        audit_logger.setLevel(logging.INFO)
        audit_logger.addHandler(audit_handler)
        audit_logger.propagate = False  # Don't propagate to root logger

def get_logger(name: str) -> logging.Logger:
    """
    Get a logger with the specified name.
    
    Args:
        name: Logger name
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)

def get_audit_logger() -> logging.Logger:
    """
    Get the audit logger.
    
    Returns:
        Audit logger instance
    """
    return logging.getLogger("audit")
