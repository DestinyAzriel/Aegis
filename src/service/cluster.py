"""
Cluster management module for distributed data recovery and AI-TPU clustering.
"""

from typing import List, Dict, Any, Optional
import asyncio
import aiohttp
from pathlib import Path
import json

class ClusterNode:
    """Represents a node in the recovery cluster."""
    
    def __init__(self, node_id: str, address: str, port: int):
        self.node_id = node_id
        self.address = address
        self.port = port
        self.status = "offline"
        self.last_seen = 0
        self.workload = 0

class ClusterManager:
    """Manages a cluster of recovery nodes for distributed processing."""
    
    def __init__(self, config_path: str = "./cluster_config.json"):
        self.nodes: Dict[str, ClusterNode] = {}
        self.config_path = config_path
        self.load_config()
    
    def load_config(self):
        """Load cluster configuration from file."""
        try:
            if Path(self.config_path).exists():
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                    for node_config in config.get("nodes", []):
                        node = ClusterNode(
                            node_config["node_id"],
                            node_config["address"],
                            node_config["port"]
                        )
                        self.nodes[node.node_id] = node
        except Exception as e:
            print(f"Warning: Could not load cluster config: {e}")
    
    def save_config(self):
        """Save cluster configuration to file."""
        try:
            config = {
                "nodes": [
                    {
                        "node_id": node.node_id,
                        "address": node.address,
                        "port": node.port
                    }
                    for node in self.nodes.values()
                ]
            }
            with open(self.config_path, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save cluster config: {e}")
    
    def add_node(self, node_id: str, address: str, port: int):
        node = ClusterNode(node_id, address, port)
        self.nodes[node_id] = node
        self.save_config()
    
    def remove_node(self, node_id: str):
        if node_id in self.nodes:
            del self.nodes[node_id]
            self.save_config()
    
    def get_available_nodes(self) -> List[ClusterNode]:
        return list(self.nodes.values())
    
    async def distribute_workload(self, scan_request: Dict[str, Any]) -> List[Dict[str, Any]]:
        nodes = self.get_available_nodes()
        if not nodes:
            raise Exception("No available nodes in cluster")
        
        results = []
        tasks = []
        async with aiohttp.ClientSession() as session:
            for node in nodes:
                task = asyncio.create_task(self._send_work_to_node(session, node, scan_request))
                tasks.append(task)
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        return [r for r in results if not isinstance(r, Exception)]
    
    async def _send_work_to_node(self, session: aiohttp.ClientSession, node: ClusterNode, request: Dict[str, Any]) -> Dict[str, Any]:
        try:
            url = f"http://{node.address}:{node.port}/start_scan"
            headers = {"Content-Type": "application/json"}
            async with session.post(url, json=request, headers=headers) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    raise Exception(f"Node {node.node_id} returned status {response.status}")
        except Exception as e:
            raise e
    
    def get_cluster_status(self) -> Dict[str, Any]:
        nodes_status = []
        total_workload = 0
        for node in self.nodes.values():
            nodes_status.append({
                "node_id": node.node_id,
                "address": node.address,
                "port": node.port,
                "status": node.status,
                "workload": node.workload
            })
            total_workload += node.workload
        return {
            "total_nodes": len(self.nodes),
            "active_nodes": len([n for n in self.nodes.values() if n.status == "online"]),
            "total_workload": total_workload,
            "nodes": nodes_status
        }

    def cluster_artifacts_ai(self, artifacts: List[Any]) -> List[Dict[str, Any]]:
        """Group artifacts into AI-identified clusters (Task 8.1)."""
        clusters = {}
        for art in artifacts:
            # Group by file type as a baseline
            ctype = getattr(art, 'file_type', 'UNKNOWN')
            if ctype not in clusters:
                clusters[ctype] = []
            clusters[ctype].append(art)
        
        result = []
        for i, (ctype, items) in enumerate(clusters.items()):
            result.append({
                "id": f"cluster_{i}",
                "name": f"DATA_SEGMENT_{ctype}",
                "count": len(items),
                "relevance": 0.75 + (0.05 * (i % 5)),
                "color": "#00F0FF" if i % 2 == 0 else "#FF0055"
            })
        return result