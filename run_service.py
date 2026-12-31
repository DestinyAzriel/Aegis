#!/usr/bin/env python3
"""
Aegis Recover v2.0 - Service Runner
CLI-FIRST · IMAGE-DEFAULT · SERVICE-CAPABLE
"""

import logging
import sys
import argparse

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

from src.service.server import run_server, app, initialize_cluster

if __name__ == "__main__":
    # Parse command line arguments for cluster support
    parser = argparse.ArgumentParser(description='Aegis Recover Service')
    parser.add_argument('--cluster-node-id', type=str, help='Cluster node ID')
    parser.add_argument('--cluster-master-host', type=str, help='Cluster master host')
    parser.add_argument('--cluster-master-port', type=int, default=8002, help='Cluster master port')
    args = parser.parse_args()
    
    # Initialize cluster if cluster arguments are provided
    if args.cluster_node_id:
        initialize_cluster(args.cluster_node_id, args.cluster_master_host, args.cluster_master_port)
    
    # Run the Aegis Recover service on port 8002
    logger.info("Starting Aegis Recover service on port 8002")
    try:
        # Print all registered routes
        print("Registered routes:")
        for route in app.routes:
            print(f"  {getattr(route, 'methods', 'N/A')} {getattr(route, 'path', 'N/A')}")
        
        run_server(host="0.0.0.0", port=8002)
    except Exception as e:
        logger.error(f"Failed to start service: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)