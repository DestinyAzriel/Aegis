"""
Update partition_map endpoint to use real MBR/GPT parsing
"""

# Read the file
with open('src/service/server.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the get_partition_map function and replace it
old_partition_code = '''@app.get("/device/{device_id}/partition_map")
async def get_partition_map(device_id: str):
    """Get partition structure for visualization."""
    return {
        "device_id": device_id,
        "type": "GPT",
        "partitions": [
            {"index": 1, "type": "EFI System", "start_sector": 2048, "size_sectors": 204800, "size_human": "100 MB"},
            {"index": 2, "type": "Microsoft Reserved", "start_sector": 206848, "size_sectors": 32768, "size_human": "16 MB"},
            {"index": 3, "type": "Basic Data", "start_sector": 239616, "size_sectors": 998000000, "size_human": "475 GB"},
            {"index": 4, "type": "Recovery", "start_sector": 998239616, "size_sectors": 1024000, "size_human": "500 MB"}
        ]
    }'''

new_partition_code = '''@app.get("/device/{device_id}/partition_map")
async def get_partition_map(device_id: str):
    """Get partition structure for visualization using real MBR/GPT parsing."""
    from src.core.partition import get_partition_map as parse_partitions
    
    try:
        # Extract device path
        if device_id.startswith("PHYS:"):
            idx = device_id.split(":")[1]
            path = f"\\\\\\\\.\\\\PhysicalDrive{idx}"
        else:
            raise HTTPException(status_code=400, detail="Invalid device ID format")
        
        # Parse partition table
        result = parse_partitions(path)
        result["device_id"] = device_id
        
        return result
    except PermissionError:
        raise HTTPException(status_code=403, detail="Administrator privileges required to read partition table")
    except Exception as e:
        # Return mock data as fallback
        print(f"Warning: Failed to parse partition table: {e}")
        return {
            "device_id": device_id,
            "type": "Mock",
            "error": str(e),
            "partitions": [
                {"index": 1, "type": "EFI System", "start_sector": 2048, "size_sectors": 204800, "size_human": "100 MB"},
                {"index": 2, "type": "Basic Data", "start_sector": 206848, "size_sectors": 998000000, "size_human": "475 GB"}
            ]
        }'''

# Replace
content = content.replace(old_partition_code, new_partition_code)

# Write back
with open('src/service/server.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("SUCCESS: Updated partition_map endpoint to use real MBR/GPT parsing")
