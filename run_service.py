#!/usr/bin/env python3
"""
Aegis Recover v2.0 - Service Runner
CLI-FIRST · IMAGE-DEFAULT · SERVICE-CAPABLE
"""

import logging
import sys

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

from src.service.server import run_server, app

if __name__ == "__main__":
    # Run the Aegis Recover service on port 8002
    logger.info("Starting Aegis Recover service on port 8002")
    try:
        # Print all registered routes
        print("Registered routes:")
        for route in app.routes:
            print(f"  {getattr(route, 'methods', 'N/A')} {getattr(route, 'path', 'N/A')}")
        
        run_server(host="127.0.0.1", port=8002)
    except Exception as e:
        logger.error(f"Failed to start service: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)