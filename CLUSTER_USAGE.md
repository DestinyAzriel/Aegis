# Aegis Recover Cluster Usage Guide

## Overview

Aegis Recover supports distributed processing through a cluster of nodes, allowing for faster and more scalable data recovery operations. This guide explains how to set up and use the clustering features.

## Cluster Architecture

The cluster consists of:
- **Master Node**: Coordinates the recovery operations and distributes work
- **Worker Nodes**: Perform the actual recovery tasks
- **Cluster Manager**: Manages node registration and workload distribution

## Setting Up a Cluster

### 1. Configure Cluster Nodes

Create a `cluster_config.json` file with the following structure:

```json
{
  "nodes": [
    {
      "node_id": "master",
      "address": "192.168.1.100",
      "port": 8002
    },
    {
      "node_id": "worker1",
      "address": "192.168.1.101",
      "port": 8002
    },
    {
      "node_id": "worker2",
      "address": "192.168.1.102",
      "port": 8002
    }
  ]
}
```

### 2. Start Worker Nodes

On each worker node, start the Aegis Recover service:

```bash
python aegisrecover.py service start
```

### 3. Start Master Node with Clustering

On the master node, start the service with clustering enabled:

```bash
python aegisrecover.py service start --cluster
```

## Using the Cluster

### CLI Commands

The CLI supports cluster-aware commands:

```bash
# Scan with cluster distribution
python aegisrecover.py scan --source /path/to/data --cluster

# Check cluster status
python aegisrecover.py cluster status

# Add a node to the cluster
python aegisrecover.py cluster add --node-id worker3 --address 192.168.1.103 --port 8002

# Remove a node from the cluster
python aegisrecover.py cluster remove --node-id worker3
```

## Workload Distribution

The cluster automatically distributes workload based on:
- Node availability
- Current workload on each node
- Network latency
- Resource capacity

## Monitoring Cluster Performance

Use the built-in monitoring tools to track cluster performance:

```bash
# Monitor cluster metrics
python aegisrecover.py monitor --cluster

# View cluster audit logs
python aegisrecover.py audit-log --cluster
```

## Security Considerations

When setting up a cluster:
1. Ensure all nodes are on a secure network
2. Use authentication tokens for inter-node communication
3. Encrypt data in transit between nodes
4. Regularly update all nodes with security patches

## Troubleshooting

Common issues and solutions:

### Nodes Not Appearing in Cluster
- Check network connectivity between nodes
- Verify cluster_config.json is correctly formatted
- Ensure services are running on all nodes

### Workload Not Distributing
- Check that all nodes are marked as "online"
- Verify that nodes have sufficient resources
- Review cluster logs for error messages

### Performance Issues
- Monitor node resource usage (CPU, memory, disk I/O)
- Check network bandwidth between nodes
- Consider adding more worker nodes for large datasets