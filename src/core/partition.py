"""
Partition table parsing module for MBR and GPT with extended EBR chains,
overlap detection, hybrid MBR/GPT support, and exact unallocated range computation.
"""

from typing import Dict, List, Optional, Tuple, Any
import struct
import zlib

from src.core.media.factory import open_media


class PartitionInfo:
    """Information about a partition."""
    def __init__(self, index: int, type_name: str, start_sector: int, size_sectors: int, **kwargs):
        self.index = index
        self.type_name = type_name
        self.start_sector = start_sector
        self.size_sectors = size_sectors
        self.bootable = kwargs.get('bootable', False)
        self.guid = kwargs.get('guid', '')
        self.name = kwargs.get('name', '')
        self.is_logical = kwargs.get('is_logical', False)
        self.is_extended = kwargs.get('is_extended', False)
        self.is_overlapping = kwargs.get('is_overlapping', False)
        self.is_truncated = kwargs.get('is_truncated', False)
        self.has_zero_length = kwargs.get('has_zero_length', False)
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API response."""
        size_gb = (self.size_sectors * 512) / (1024**3)
        result: Dict[str, Any] = {
            "index": self.index,
            "type": self.type_name,
            "start_sector": self.start_sector,
            "size_sectors": self.size_sectors,
            "end_sector": self.start_sector + max(0, self.size_sectors - 1),
            "size_human": f"{size_gb:.2f} GB" if size_gb >= 1 else f"{(self.size_sectors * 512) / (1024**2):.0f} MB"
        }
        if self.bootable:
            result["bootable"] = True
        if self.guid:
            result["guid"] = self.guid
        if self.name:
            result["name"] = self.name
        if self.is_logical:
            result["is_logical"] = True
        if self.is_extended:
            result["is_extended"] = True
        if self.is_overlapping:
            result["is_overlapping"] = True
        if self.is_truncated:
            result["is_truncated"] = True
        if self.has_zero_length:
            result["has_zero_length"] = True
        return result


# MBR Partition Type Codes
MBR_PARTITION_TYPES = {
    0x00: "Empty",
    0x01: "FAT12",
    0x04: "FAT16 <32MB",
    0x05: "Extended",
    0x06: "FAT16",
    0x07: "NTFS/exFAT",
    0x0B: "FAT32",
    0x0C: "FAT32 LBA",
    0x0E: "FAT16 LBA",
    0x0F: "Extended LBA",
    0x11: "Hidden FAT12",
    0x12: "Compaq diagnostics",
    0x14: "Hidden FAT16 <32MB",
    0x16: "Hidden FAT16",
    0x17: "Hidden NTFS",
    0x1B: "Hidden FAT32",
    0x1C: "Hidden FAT32 LBA",
    0x1E: "Hidden FAT16 LBA",
    0x27: "Windows RE",
    0x42: "Windows Dynamic",
    0x82: "Linux Swap",
    0x83: "Linux",
    0x84: "Hibernation",
    0x85: "Linux Extended",
    0x86: "NTFS Volume Set",
    0x87: "NTFS Volume Set",
    0x8E: "Linux LVM",
    0xA0: "Hibernation",
    0xA5: "FreeBSD",
    0xA6: "OpenBSD",
    0xA8: "Mac OS X",
    0xA9: "NetBSD",
    0xAB: "Mac OS X Boot",
    0xAF: "Mac OS X HFS",
    0xBE: "Solaris Boot",
    0xBF: "Solaris",
    0xEB: "BeOS",
    0xEE: "GPT Protective",
    0xEF: "EFI System",
    0xFB: "VMware VMFS",
    0xFC: "VMware Swap",
}

# GPT Partition Type GUIDs
GPT_PARTITION_TYPES = {
    "C12A7328-F81F-11D2-BA4B-00A0C93EC93B": "EFI System",
    "024DEE41-33E7-11D3-9D69-0008C781F39F": "MBR Partition Scheme",
    "E3C9E316-0B5C-4DB8-817D-F92DF00215AE": "Microsoft Reserved",
    "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7": "Basic Data",
    "5808C8AA-7E8F-42E0-85D2-E1E90434CFB3": "LDM Metadata",
    "AF9B60A0-1431-4F62-BC68-3311714A69AD": "LDM Data",
    "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC": "Windows Recovery",
    "37AFFC90-EF7D-4E96-91C3-2D7AE055B174": "IBM GPFS",
    "E75CAF8F-F680-4CEE-AFA3-B001E56EFC2D": "Storage Spaces",
    "0FC63DAF-8483-4772-8E79-3D69D8477DE4": "Linux Filesystem",
    "0657FD6D-A4AB-43C4-84E5-0933C84B4F4F": "Linux Swap",
    "933AC7E1-2EB4-4F13-B844-0E14E2AEF915": "Linux Home",
    "8DA63339-0007-60C0-C436-083AC8230908": "Linux Reserved",
    "83BD6B9D-7F41-11DC-BE0B-001560B84F0F": "FreeBSD Boot",
    "516E7CB4-6ECF-11D6-8FF8-00022D09712B": "FreeBSD Data",
    "516E7CB5-6ECF-11D6-8FF8-00022D09712B": "FreeBSD Swap",
    "516E7CB6-6ECF-11D6-8FF8-00022D09712B": "FreeBSD UFS",
    "516E7CB8-6ECF-11D6-8FF8-00022D09712B": "FreeBSD Vinum",
    "516E7CBA-6ECF-11D6-8FF8-00022D09712B": "FreeBSD ZFS",
    "48465300-0000-11AA-AA11-00306543ECAC": "Apple HFS+",
    "55465300-0000-11AA-AA11-00306543ECAC": "Apple UFS",
    "6A898CC3-1DD2-11B2-99A6-080020736631": "Apple ZFS",
    "52414944-0000-11AA-AA11-00306543ECAC": "Apple RAID",
    "52414944-5F4F-11AA-AA11-00306543ECAC": "Apple RAID Offline",
    "426F6F74-0000-11AA-AA11-00306543ECAC": "Apple Boot",
    "4C616265-6C00-11AA-AA11-00306543ECAC": "Apple Label",
    "5265636F-7665-11AA-AA11-00306543ECAC": "Apple TV Recovery",
    "53746F72-6167-11AA-AA11-00306543ECAC": "Apple Core Storage",
}

EXTENDED_TYPES = {0x05, 0x0F, 0x85}


def _walk_ebr_chain(
    media: Any,
    ext_start_lba: int,
    ext_size_lba: int,
    base_index: int,
) -> Tuple[List[PartitionInfo], bool]:
    """
    Walk Extended Boot Record (EBR) linked list with loop protection and bounds checks.
    Returns (logical_partitions, loop_detected).
    """
    logical_partitions: List[PartitionInfo] = []
    visited_ebrs: set = set()
    current_ebr_lba = ext_start_lba
    current_index = base_index
    loop_detected = False
    max_ebr_count = 64  # Guard against unbounded chains

    while current_ebr_lba and len(visited_ebrs) < max_ebr_count:
        if current_ebr_lba in visited_ebrs:
            loop_detected = True
            break
        visited_ebrs.add(current_ebr_lba)

        ebr_bytes = media.read_at(current_ebr_lba * 512, 512)
        if len(ebr_bytes) < 512 or ebr_bytes[510:512] != b'\x55\xAA':
            break

        # Entry 1 at offset 446: logical partition in this EBR
        entry1 = ebr_bytes[446:446+16]
        part_type1 = entry1[4]
        if part_type1 != 0:
            bootable = entry1[0] == 0x80
            rel_start = struct.unpack('<I', entry1[8:12])[0]
            size_sec = struct.unpack('<I', entry1[12:16])[0]
            abs_start = current_ebr_lba + rel_start

            p = PartitionInfo(
                index=current_index,
                type_name=MBR_PARTITION_TYPES.get(part_type1, f"Unknown (0x{part_type1:02X})"),
                start_sector=abs_start,
                size_sectors=size_sec,
                bootable=bootable,
                is_logical=True,
                has_zero_length=(size_sec == 0),
            )
            logical_partitions.append(p)
            current_index += 1

        # Entry 2 at offset 462: link to next EBR (offset relative to extended partition start)
        entry2 = ebr_bytes[462:462+16]
        part_type2 = entry2[4]
        if part_type2 in EXTENDED_TYPES:
            rel_next = struct.unpack('<I', entry2[8:12])[0]
            if rel_next == 0 and current_ebr_lba != ext_start_lba:
                # Relative 0 back to ext_start implies loop
                loop_detected = True
                break
            next_lba = ext_start_lba + rel_next
            if next_lba == current_ebr_lba or next_lba in visited_ebrs:
                loop_detected = True
                break
            current_ebr_lba = next_lba
        else:
            break

    return logical_partitions, loop_detected


def _check_overlaps_and_truncation(
    partitions: List[PartitionInfo],
    total_sectors: int,
) -> Tuple[bool, bool]:
    """
    Check for overlapping partitions and truncation beyond media capacity.
    Mutates PartitionInfo instances to set is_overlapping and is_truncated flags.
    Returns (has_overlap, has_truncated).
    """
    has_overlap = False
    has_truncated = False

    # Check truncation
    for p in partitions:
        if total_sectors > 0 and (p.start_sector + p.size_sectors) > total_sectors:
            p.is_truncated = True
            has_truncated = True

    # Check overlaps among non-extended partitions
    active = [p for p in partitions if not p.is_extended and p.size_sectors > 0]
    sorted_parts = sorted(active, key=lambda x: x.start_sector)

    for i in range(len(sorted_parts) - 1):
        curr_p = sorted_parts[i]
        next_p = sorted_parts[i + 1]
        curr_end = curr_p.start_sector + curr_p.size_sectors  # exclusive end
        if curr_end > next_p.start_sector:
            curr_p.is_overlapping = True
            next_p.is_overlapping = True
            has_overlap = True

    return has_overlap, has_truncated


def parse_mbr(device_path: str) -> Dict[str, Any]:
    """
    Parse Master Boot Record partition table, including EBR extended chains,
    overlap detection, and truncation checks.
    """
    try:
        with open_media(device_path) as media:
            mbr = media.read_at(0, 512)
            if len(mbr) < 512:
                raise ValueError("Incomplete sector read for MBR")

            if mbr[510:512] != b'\x55\xAA':
                raise ValueError("Invalid MBR signature")

            total_sectors = media.size // (media.sector_size or 512)
            partitions: List[PartitionInfo] = []
            extended_entries: List[Tuple[int, int, int]] = []  # (index, start_lba, size_lba)

            # Parse 4 primary partition entries
            for i in range(4):
                offset = 446 + (i * 16)
                entry = mbr[offset:offset+16]
                partition_type = entry[4]
                if partition_type == 0:
                    continue

                bootable = entry[0] == 0x80
                start_sector = struct.unpack('<I', entry[8:12])[0]
                size_sectors = struct.unpack('<I', entry[12:16])[0]
                type_name = MBR_PARTITION_TYPES.get(partition_type, f"Unknown (0x{partition_type:02X})")

                is_ext = partition_type in EXTENDED_TYPES
                p = PartitionInfo(
                    index=i + 1,
                    type_name=type_name,
                    start_sector=start_sector,
                    size_sectors=size_sectors,
                    bootable=bootable,
                    is_extended=is_ext,
                    has_zero_length=(size_sectors == 0),
                )
                partitions.append(p)
                if is_ext:
                    extended_entries.append((i + 1, start_sector, size_sectors))

            # Walk EBR chains if extended partition exists
            ebr_loop_detected = False
            next_logical_index = len(partitions) + 1
            for _, ext_start, ext_size in extended_entries:
                logicals, loop_flag = _walk_ebr_chain(media, ext_start, ext_size, next_logical_index)
                if loop_flag:
                    ebr_loop_detected = True
                partitions.extend(logicals)
                next_logical_index += len(logicals)

            has_overlap, has_truncated = _check_overlaps_and_truncation(partitions, total_sectors)

            return {
                "type": "MBR",
                "total_sectors": total_sectors,
                "has_overlap": has_overlap,
                "has_truncated": has_truncated,
                "ebr_loop_detected": ebr_loop_detected,
                "partitions": [p.to_dict() for p in partitions],
            }

    except PermissionError:
        raise PermissionError("Administrator privileges required to read device")
    except Exception as e:
        raise Exception(f"Failed to parse MBR: {e}")


def parse_gpt(device_path: str) -> Dict[str, Any]:
    """
    Parse GUID Partition Table with primary and backup header validation,
    overlap detection, and truncation checks.
    """
    try:
        with open_media(device_path) as media:
            sec_size = media.sector_size or 512
            total_sectors = media.size // sec_size

            # 1. Try Primary GPT Header at LBA 1
            gpt_header = media.read_at(1 * sec_size, 512)
            is_primary_valid = False

            if len(gpt_header) >= 92 and gpt_header[0:8] == b'EFI PART':
                orig_crc = struct.unpack('<I', gpt_header[16:20])[0]
                zeroed_header = gpt_header[:16] + b'\x00\x00\x00\x00' + gpt_header[20:92]
                calc_crc = zlib.crc32(zeroed_header) & 0xFFFFFFFF
                if orig_crc == calc_crc:
                    is_primary_valid = True

            selected_header = gpt_header
            is_backup = False

            if not is_primary_valid:
                # 2. Try Backup GPT Header at last sector
                if total_sectors > 1:
                    backup_lba = total_sectors - 1
                    backup_header = media.read_at(backup_lba * sec_size, 512)
                    if len(backup_header) >= 92 and backup_header[0:8] == b'EFI PART':
                        orig_crc = struct.unpack('<I', backup_header[16:20])[0]
                        zeroed_header = backup_header[:16] + b'\x00\x00\x00\x00' + backup_header[20:92]
                        calc_crc = zlib.crc32(zeroed_header) & 0xFFFFFFFF
                        if orig_crc == calc_crc:
                            selected_header = backup_header
                            is_backup = True

            if len(selected_header) < 92 or selected_header[0:8] != b'EFI PART':
                raise ValueError("Invalid GPT signature")

            num_partitions = struct.unpack('<I', selected_header[80:84])[0]
            partition_entry_size = struct.unpack('<I', selected_header[84:88])[0]
            partition_array_lba = struct.unpack('<Q', selected_header[72:80])[0]

            if partition_entry_size < 128:
                partition_entry_size = 128

            entries_offset = partition_array_lba * sec_size
            partitions: List[PartitionInfo] = []

            for i in range(min(num_partitions, 128)):
                entry = media.read_at(entries_offset + (i * partition_entry_size), partition_entry_size)
                if len(entry) < partition_entry_size:
                    break

                if entry[0:16] == b'\x00' * 16:
                    continue

                type_guid_bytes = entry[0:16]
                partition_guid_bytes = entry[16:32]
                start_lba = struct.unpack('<Q', entry[32:40])[0]
                end_lba = struct.unpack('<Q', entry[40:48])[0]
                attributes = struct.unpack('<Q', entry[48:56])[0]
                name_bytes = entry[56:128]

                type_guid = format_guid(type_guid_bytes)
                partition_guid = format_guid(partition_guid_bytes)

                try:
                    name = name_bytes.decode('utf-16le').rstrip('\x00')
                except Exception:
                    name = ""

                type_name = GPT_PARTITION_TYPES.get(type_guid.upper(), f"Unknown ({type_guid})")
                size_sectors = max(0, end_lba - start_lba + 1) if end_lba >= start_lba else 0

                partition = PartitionInfo(
                    index=i + 1,
                    type_name=type_name,
                    start_sector=start_lba,
                    size_sectors=size_sectors,
                    guid=partition_guid,
                    name=name,
                    has_zero_length=(size_sectors == 0),
                )
                partitions.append(partition)

            has_overlap, has_truncated = _check_overlaps_and_truncation(partitions, total_sectors)

            return {
                "type": "GPT",
                "total_sectors": total_sectors,
                "is_backup_header": is_backup,
                "has_overlap": has_overlap,
                "has_truncated": has_truncated,
                "partitions": [p.to_dict() for p in partitions],
            }

    except PermissionError:
        raise PermissionError("Administrator privileges required to read device")
    except Exception as e:
        raise Exception(f"Failed to parse GPT: {e}")


def format_guid(guid_bytes: bytes) -> str:
    """Convert 16 GUID bytes to string format."""
    d1 = struct.unpack('<I', guid_bytes[0:4])[0]
    d2 = struct.unpack('<H', guid_bytes[4:6])[0]
    d3 = struct.unpack('<H', guid_bytes[6:8])[0]
    d4 = guid_bytes[8:10]
    d5 = guid_bytes[10:16]
    return f"{d1:08X}-{d2:04X}-{d3:04X}-{d4.hex().upper()}-{d5.hex().upper()}"


def compute_unallocated_ranges(
    media_size_bytes: int,
    partitions: List[Dict[str, Any]],
    sector_size: int = 512,
) -> List[Dict[str, Any]]:
    """
    Compute exact unallocated sector ranges between partitions.
    Asserts off-by-one boundary correctness: end_sector = start_sector + size_sectors - 1.
    """
    if media_size_bytes <= 0 or sector_size <= 0:
        return []

    total_sectors = media_size_bytes // sector_size
    if total_sectors == 0:
        return []

    # Filter valid non-overlapping allocated ranges
    allocated_spans: List[Tuple[int, int]] = []
    for p in partitions:
        if p.get("is_extended"):
            continue  # Extended partition is a container, logical partitions define actual allocations
        s = int(p.get("start_sector", 0))
        cnt = int(p.get("size_sectors", 0))
        if cnt > 0 and s < total_sectors:
            e = min(total_sectors - 1, s + cnt - 1)
            allocated_spans.append((s, e))

    # Sort and merge overlapping spans
    allocated_spans.sort(key=lambda x: x[0])
    merged_spans: List[Tuple[int, int]] = []
    for s, e in allocated_spans:
        if not merged_spans:
            merged_spans.append((s, e))
        else:
            prev_s, prev_e = merged_spans[-1]
            if s <= prev_e + 1:
                merged_spans[-1] = (prev_s, max(prev_e, e))
            else:
                merged_spans.append((s, e))

    # Compute unallocated gaps
    unallocated: List[Dict[str, Any]] = []
    current_cursor = 0

    for s, e in merged_spans:
        if s > current_cursor:
            gap_start = current_cursor
            gap_end = s - 1
            gap_count = gap_end - gap_start + 1
            unallocated.append({
                "start_sector": gap_start,
                "end_sector": gap_end,
                "size_sectors": gap_count,
                "size_bytes": gap_count * sector_size,
            })
        current_cursor = max(current_cursor, e + 1)

    if current_cursor < total_sectors:
        gap_start = current_cursor
        gap_end = total_sectors - 1
        gap_count = gap_end - gap_start + 1
        unallocated.append({
            "start_sector": gap_start,
            "end_sector": gap_end,
            "size_sectors": gap_count,
            "size_bytes": gap_count * sector_size,
        })

    return unallocated


def _detect_volume_vbr(boot: bytes) -> Optional[str]:
    """Return filesystem name if LBA 0 is an unambiguous formatted volume VBR (not an MBR disk)."""
    if len(boot) < 512 or boot[510:512] != b"\x55\xAA":
        return None
    if boot[3:11] == b"EXFAT   ":
        return "EXFAT"
    if boot[3:7] == b"NTFS":
        return "NTFS"
    if boot[82:90] == b"FAT32   ":
        return "FAT32"
    if boot[54:62] in (b"FAT16   ", b"FAT12   ", b"FAT     "):
        bps = struct.unpack_from("<H", boot, 11)[0]
        spc = boot[13]
        if bps in (512, 1024, 2048, 4096) and spc in (1, 2, 4, 8, 16, 32, 64, 128):
            return boot[54:62].decode("ascii", errors="ignore").strip()
    return None


def get_partition_map(device_path: str) -> Dict[str, Any]:
    r"""
    Auto-detect and parse partition table (GPT, Hybrid MBR/GPT, MBR, or Volume VBR).
    
    Args:
        device_path: Path to device (e.g., \\.\PhysicalDrive0, \\.\E:, or image file)
        
    Returns:
        Dictionary with partition information and detected scheme
    """
    try:
        # Probe LBA 0 first: formatted volume handles (\\.\E:) or partitionless images start with a VBR.
        # Detecting VBR early avoids reading the last sector (backup GPT) which can stall USB volume handles.
        try:
            with open_media(device_path) as media:
                sec_size = media.sector_size or 512
                total_sectors = media.size // sec_size if sec_size > 0 else 0
                boot0 = media.read_at(0, 512)
            vbr_fs = _detect_volume_vbr(boot0)
            if vbr_fs is not None:
                return {
                    "type": "Volume",
                    "scheme": "VBR",
                    "filesystem": vbr_fs,
                    "total_sectors": total_sectors,
                    "partitions": [
                        {
                            "index": 0,
                            "type": vbr_fs,
                            "start_sector": 0,
                            "size_sectors": total_sectors,
                            "name": "Volume Root",
                        }
                    ],
                }
        except Exception:
            pass

        # Check GPT first
        gpt_result = None
        try:
            gpt_result = parse_gpt(device_path)
        except Exception:
            gpt_result = None

        # Check MBR
        mbr_result = None
        try:
            mbr_result = parse_mbr(device_path)
        except Exception:
            mbr_result = None

        if gpt_result and gpt_result.get("type") == "GPT":
            # Check for Hybrid MBR/GPT
            if mbr_result and mbr_result.get("type") == "MBR":
                non_ee = [p for p in mbr_result.get("partitions", []) if p.get("type") != "GPT Protective"]
                if non_ee:
                    gpt_result["is_hybrid"] = True
                    gpt_result["hybrid_mbr_partitions"] = non_ee
            return gpt_result

        if mbr_result and mbr_result.get("type") == "MBR":
            return mbr_result

        return {
            "type": "Unknown",
            "error": "No valid MBR or GPT partition table found",
            "partitions": []
        }
    except Exception as e:
        return {
            "type": "Unknown",
            "error": str(e),
            "partitions": []
        }
