"""
Device and image discovery module
"""

from typing import List, Optional, Dict, Any
from pathlib import Path
from pydantic import BaseModel
import os

class ImageInfo(BaseModel):
    """Information about a disk image file."""
    path: Path
    size: int
    name: str
    extension: str
    created_time: float
    modified_time: float

class DeviceInfo(BaseModel):
    """Information about a raw device."""
    path: str
    size: int
    model: Optional[str] = None
    serial: Optional[str] = None
    interface: Optional[str] = None
    partitions: List[Dict[str, Any]] = []

class DeviceHealth(BaseModel):
    """Health information for a device."""
    temperature: Optional[float] = None
    reallocated_sectors: Optional[int] = None
    pending_sectors: Optional[int] = None
    offline_uncorrectable: Optional[int] = None
    power_on_hours: Optional[int] = None
    power_cycle_count: Optional[int] = None

def list_images(folder: str) -> List[ImageInfo]:
    """
    Enumerate disk images in a folder and report metadata.
    """
    image_extensions = {'.img', '.dd', '.raw', '.iso', '.bin', '.dmg', '.vhd', '.vhdx'}
    images = []
    
    folder_path = Path(folder)
    if not folder_path.exists():
        raise FileNotFoundError(f"Folder '{folder}' does not exist.")
    
    for file_path in folder_path.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in image_extensions:
            stat = file_path.stat()
            images.append(ImageInfo(
                path=file_path,
                size=stat.st_size,
                name=file_path.name,
                extension=file_path.suffix.lower(),
                created_time=stat.st_ctime,
                modified_time=stat.st_mtime
            ))
    
    return images

def list_devices_admin() -> List[DeviceInfo]:
    """
    List raw devices with partition details (admin/service only).
    Uses a single PowerShell invocation for speed.
    """
    devices = []
    if os.name != 'nt':
        return []

    try:
        import subprocess
        import json
        
        # Single PowerShell call that gathers disks, partitions, and volumes
        ps_script = """
$disks = Get-CimInstance -ClassName Win32_DiskDrive | Select-Object DeviceID,Size,Model,SerialNumber,InterfaceType,Index
$parts = @{}
$vols = @{}
try {
    Get-CimInstance -ClassName Win32_LogicalDisk -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.DeviceID) {
            $vols[$_.DeviceID.Replace(':', '').ToString()] = $_.FileSystem
        }
    }
} catch {}
foreach ($d in $disks) {
    try {
        $p = Get-Partition -DiskNumber $d.Index -ErrorAction SilentlyContinue | Select-Object PartitionNumber,Offset,Size,Type,DriveLetter
        $parts[$d.Index.ToString()] = @($p)
    } catch {}
}
@{ disks = @($disks); partitions = $parts; volumes = $vols } | ConvertTo-Json -Depth 4
"""
        result = subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps_script],
            capture_output=True, text=True, timeout=15
        )
        
        if result.returncode == 0 and result.stdout.strip():
            combo = json.loads(result.stdout)
            disk_list = combo.get('disks', [])
            part_map = combo.get('partitions', {})
            vol_map = combo.get('volumes', {})
            
            if isinstance(disk_list, dict): disk_list = [disk_list]
            
            for disk in disk_list:
                disk_index = str(disk.get('Index', ''))
                device_id = disk.get('DeviceID', '')
                path = device_id if device_id.startswith('\\\\.\\') else f"\\\\.\\{device_id}"
                
                # Get partitions for this disk
                partitions = []
                raw_parts = part_map.get(disk_index, [])
                if isinstance(raw_parts, dict): raw_parts = [raw_parts]
                
                for p in raw_parts:
                    if not isinstance(p, dict):
                        continue
                    offset = p.get('Offset', 0)
                    size = p.get('Size', 0)
                    raw_type = p.get('Type', 'Unknown')
                    drive_letter = p.get('DriveLetter')
                    
                    # Use real filesystem if available
                    fs_type = raw_type
                    if drive_letter and str(drive_letter) in vol_map:
                        real_fs = vol_map[str(drive_letter)]
                        if real_fs:
                            fs_type = real_fs
                    
                    partitions.append({
                        "index": p.get('PartitionNumber', 0),
                        "offset_bytes": offset,
                        "size_bytes": size,
                        "fs_type": fs_type,
                        "label": f"Partition {p.get('PartitionNumber')}",
                        "start_lba": offset // 512,
                        "end_lba": (offset + size) // 512
                    })

                devices.append(DeviceInfo(
                    path=path,
                    size=int(disk.get('Size', 0)) if disk.get('Size') else 0,
                    model=disk.get('Model', 'Unknown Device'),
                    serial=disk.get('SerialNumber', '').strip(),
                    interface=disk.get('InterfaceType', 'SATA/NVMe'),
                    partitions=partitions
                ))
            return devices
    except Exception as e:
        print(f"PowerShell enumeration failed: {e}")
    
    return devices

def probe_device(path: str) -> DeviceHealth:
    """
    Get SMART and health metrics where available.
    """
    return DeviceHealth()