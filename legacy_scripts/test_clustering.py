#!/usr/bin/env python3
"""
Test script for clustering functionality
"""

import sys
import os
import time
import threading
import requests

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_cluster_initialization():
    """Test cluster manager initialization."""
    print("Testing cluster manager initialization...")
    
    try:
        from src.service.cluster import ClusterManager
        
        # Test master node initialization
        master = ClusterManager("master", "127.0.0.1", 8002)
        assert master.is_master == True
        assert master.node_id == "master"
        print("✅ Master node initialization successful")
        
        # Test worker node initialization
        worker = ClusterManager("worker1", "127.0.0.1", 8003, "127.0.0.1", 8002)
        assert worker.is_master == False
        assert worker.node_id == "worker1"
        print("✅ Worker node initialization successful")
        
        return True
    except Exception as e:
        print(f"❌ Cluster initialization failed: {e}")
        return False

def test_cluster_status():
    """Test cluster status functionality."""
    print("\nTesting cluster status...")
    
    try:
        from src.service.cluster import ClusterManager
        
        # Create master node
        master = ClusterManager("master", "127.0.0.1", 8002)
        
        # Get cluster status
        status = master.get_cluster_status()
        assert status["node_id"] == "master"
        assert status["is_master"] == True
        assert status["total_nodes"] == 1
        print("✅ Cluster status retrieval successful")
        
        return True
    except Exception as e:
        print(f"❌ Cluster status test failed: {e}")
        return False

def test_node_registration():
    """Test node registration functionality."""
    print("\nTesting node registration...")
    
    try:
        from src.service.cluster import ClusterManager, NodeInfo
        
        # Create master node
        master = ClusterManager("master", "127.0.0.1", 8002)
        
        # Register a worker node
        worker_info = NodeInfo(
            node_id="worker1",
            host="127.0.0.1",
            port=8003,
            last_heartbeat=time.time(),
            status="active"
        )
        
        master.register_node(worker_info)
        
        # Check that node is registered
        status = master.get_cluster_status()
        assert status["total_nodes"] == 2
        print("✅ Node registration successful")
        
        return True
    except Exception as e:
        print(f"❌ Node registration test failed: {e}")
        return False

def test_healthy_nodes():
    """Test healthy nodes functionality."""
    print("\nTesting healthy nodes...")
    
    try:
        from src.service.cluster import ClusterManager, NodeInfo
        
        # Create master node
        master = ClusterManager("master", "127.0.0.1", 8002)
        
        # Register a healthy worker node
        worker_info = NodeInfo(
            node_id="worker1",
            host="127.0.0.1",
            port=8003,
            last_heartbeat=time.time(),
            status="active"
        )
        
        master.register_node(worker_info)
        
        # Get healthy nodes
        healthy_nodes = master.get_healthy_nodes()
        assert len(healthy_nodes) == 2  # Master and worker
        print("✅ Healthy nodes test successful")
        
        return True
    except Exception as e:
        print(f"❌ Healthy nodes test failed: {e}")
        return False

def main():
    """Run all clustering tests."""
    print("Running clustering functionality tests...\n")
    
    tests = [
        test_cluster_initialization,
        test_cluster_status,
        test_node_registration,
        test_healthy_nodes
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n{'='*50}")
    print(f"Clustering Tests Summary: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All clustering tests passed!")
        return True
    else:
        print("❌ Some tests failed.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)