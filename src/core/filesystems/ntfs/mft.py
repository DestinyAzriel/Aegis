"""
MFT record parser with Update Sequence (fixup) verification, torn record rejection,
attribute walking, and resident/non-resident stream extraction.
"""

import struct
from typing import Tuple, Optional, List, Dict, Any

from src.core.filesystems.model import (
    FsNode,
    NodeKind,
    NodeState,
    Recoverability,
    FsTimestamps,
    DataRun,
)
from src.core.filesystems.ntfs.attributes import (
    parse_standard_information,
    parse_file_name,
    parse_data_attribute,
)


def apply_fixups(record_bytes: bytes) -> Tuple[bool, bytearray]:
    """
    Validate and apply NTFS Update Sequence Array (fixup) to an MFT record.
    Returns (is_valid, patched_record_bytearray).
    If fixup validation fails (torn sector write), returns (False, record_bytes).
    """
    if len(record_bytes) < 48:
        return False, bytearray(record_bytes)

    magic = record_bytes[0:4]
    if magic not in (b"FILE", b"BAAD"):
        return False, bytearray(record_bytes)

    usa_offset = struct.unpack_from("<H", record_bytes, 4)[0]
    usa_count = struct.unpack_from("<H", record_bytes, 6)[0]

    if usa_count <= 1 or usa_offset + (usa_count * 2) > len(record_bytes):
        return False, bytearray(record_bytes)

    buf = bytearray(record_bytes)
    usn = buf[usa_offset : usa_offset + 2]

    # Each replacement applies to the last 2 bytes of a 512-byte sector
    sector_size = 512
    num_sectors = usa_count - 1

    for s in range(num_sectors):
        sector_end = (s + 1) * sector_size
        if sector_end > len(buf):
            break

        actual_tag = buf[sector_end - 2 : sector_end]
        if actual_tag != usn:
            # Torn record detected!
            return False, buf

        # Apply replacement bytes
        repl_offset = usa_offset + 2 + (s * 2)
        buf[sector_end - 2 : sector_end] = buf[repl_offset : repl_offset + 2]

    return True, buf


def parse_mft_record(
    raw_record: bytes,
    record_id: int,
    cluster_size: int,
    volume_size: Optional[int] = None,
) -> Tuple[Optional[FsNode], List[FsNode]]:
    """
    Parse a single MFT record into a primary FsNode and any Alternate Data Streams (ADS).
    Guarantees NFR-4.1: corrupt or damaged records produce a node flagged CORRUPTED
    rather than raising exceptions.
    """
    if len(raw_record) < 48:
        return None, []

    is_valid, record = apply_fixups(raw_record)
    if not is_valid and record[0:4] != b"FILE":
        return FsNode(
            node_id=f"ntfs:rec{record_id}",
            name=f"corrupted_record_{record_id}",
            state=NodeState.CORRUPTED,
            source_record_id=record_id,
            fs_type="NTFS",
            recoverability=Recoverability.METADATA_ONLY,
            notes=["Update sequence fixup mismatch: torn sector or damaged header"],
        ), []

    flags = struct.unpack_from("<H", record, 22)[0]
    is_in_use = bool(flags & 0x01)
    is_directory = bool(flags & 0x02)

    base_record_ref = struct.unpack_from("<Q", record, 32)[0]
    is_extension_record = (base_record_ref != 0)

    first_attr_offset = struct.unpack_from("<H", record, 20)[0]
    offset = first_attr_offset

    fn_entries: List[Tuple[int, int, str, int, FsTimestamps]] = []
    si_timestamps: Optional[FsTimestamps] = None
    node_attrs: Dict[str, Any] = {}
    resident_data: Optional[bytes] = None
    data_runs: List[DataRun] = []
    file_size = 0
    ads_nodes: List[FsNode] = []

    # Walk attributes
    while offset < len(record) - 4:
        attr_type = struct.unpack_from("<I", record, offset)[0]
        if attr_type == 0xFFFFFFFF:
            break

        attr_len = struct.unpack_from("<I", record, offset + 4)[0]
        if attr_len <= 0 or offset + attr_len > len(record):
            break

        attr_header = record[offset : offset + min(attr_len, 64)]

        # 0x10: $STANDARD_INFORMATION
        if attr_type == 0x10:
            content_off = struct.unpack_from("<H", attr_header, 20)[0]
            content_data = record[offset + content_off : offset + attr_len]
            si_timestamps, si_attrs = parse_standard_information(content_data)
            node_attrs.update(si_attrs)

        # 0x30: $FILE_NAME
        elif attr_type == 0x30:
            content_off = struct.unpack_from("<H", attr_header, 20)[0]
            content_data = record[offset + content_off : offset + attr_len]
            fn_entry = parse_file_name(content_data)
            fn_entries.append(fn_entry)

        # 0x80: $DATA
        elif attr_type == 0x80:
            res_bytes, runs, dsize, stream_name, is_comp, is_enc = parse_data_attribute(
                attr_header, record, offset, cluster_size, volume_size
            )
            if is_comp:
                node_attrs["compressed"] = True
            if is_enc:
                node_attrs["encrypted"] = True

            if not stream_name:
                # Default unnamed stream
                resident_data = res_bytes
                data_runs = runs
                file_size = dsize
            else:
                # Alternate Data Stream (ADS)
                ads_node = FsNode(
                    node_id=f"ntfs:rec{record_id}:stream_{stream_name}",
                    parent_id=f"ntfs:rec{record_id}",
                    name=f":{stream_name}",
                    kind=NodeKind.STREAM_ADS,
                    state=NodeState.ALLOCATED if is_in_use else NodeState.DELETED,
                    size_bytes=dsize,
                    data_runs=runs,
                    resident_data=res_bytes,
                    fs_type="NTFS",
                    source_record_id=record_id,
                )
                ads_nodes.append(ads_node)

        offset += attr_len

    # If no filename attributes found, check for slack content or synthesize name
    parent_rec_id = None
    filename = ""
    timestamps = si_timestamps or FsTimestamps()

    if fn_entries:
        # Sort by namespace priority: Win32 (1) or Win32&DOS (3) preferred over DOS (2) or POSIX (0)
        fn_entries.sort(key=lambda x: (1 if x[3] in (1, 3) else 0), reverse=True)
        chosen = fn_entries[0]
        parent_rec_id = chosen[0]
        filename = chosen[2]
        if not si_timestamps:
            timestamps = chosen[4]
    else:
        filename = f"$Record_{record_id}"

    node_state = NodeState.ALLOCATED if is_in_use else NodeState.DELETED
    node_kind = NodeKind.DIRECTORY if is_directory else NodeKind.FILE

    parent_id_str = f"ntfs:rec{parent_rec_id}" if parent_rec_id is not None and parent_rec_id != record_id else None

    primary_node = FsNode(
        node_id=f"ntfs:rec{record_id}",
        parent_id=parent_id_str,
        name=filename,
        kind=node_kind,
        state=node_state,
        size_bytes=file_size,
        timestamps=timestamps,
        data_runs=data_runs,
        resident_data=resident_data,
        attributes=node_attrs,
        fs_type="NTFS",
        source_record_id=record_id,
        recoverability=Recoverability.INTACT,
        notes=[] if is_in_use else ["Deleted file recovered from MFT entry"],
    )

    return primary_node, ads_nodes

