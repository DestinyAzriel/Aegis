"""
NTFS $Boot sector parser and geometry resolution.
Handles cluster sizing, $MFT/$MFTMirr locations, and negative-exponent record sizing.
"""

import struct
from typing import Optional, Dict, Any
from src.core.media.base import ReadOnlyMedia


class NtfsBootSector:
    """
    Parses and holds the NTFS volume geometry and metadata cluster locations.
    """

    def __init__(
        self,
        bytes_per_sector: int,
        sectors_per_cluster: int,
        total_sectors: int,
        mft_cluster: int,
        mftmirr_cluster: int,
        record_size: int,
        volume_serial: int,
    ):
        self.bytes_per_sector = bytes_per_sector
        self.sectors_per_cluster = sectors_per_cluster
        self.cluster_size = bytes_per_sector * sectors_per_cluster
        self.total_sectors = total_sectors
        self.mft_cluster = mft_cluster
        self.mftmirr_cluster = mftmirr_cluster
        self.record_size = record_size
        self.volume_serial = volume_serial
        self.volume_size = total_sectors * bytes_per_sector

    @property
    def mft_lcn(self) -> int:
        """Alias for mft_cluster in NTFS forensic terminology."""
        return self.mft_cluster

    @classmethod
    def from_bytes(cls, boot_data: bytes) -> "NtfsBootSector":
        if len(boot_data) < 512:
            raise ValueError("NTFS boot sector requires at least 512 bytes")
        if boot_data[3:7] != b"NTFS":
            raise ValueError("Missing 'NTFS' OEM signature in boot sector")

        bytes_per_sec = struct.unpack_from("<H", boot_data, 11)[0]
        sec_per_clus = boot_data[13]
        total_sec = struct.unpack_from("<Q", boot_data, 40)[0]
        mft_clus = struct.unpack_from("<Q", boot_data, 48)[0]
        mftmirr_clus = struct.unpack_from("<Q", boot_data, 56)[0]

        # Record size encoding: signed byte at offset 64
        clus_per_mft = struct.unpack_from("<b", boot_data, 64)[0]
        if clus_per_mft < 0:
            rec_size = 2 ** abs(clus_per_mft)
        else:
            rec_size = clus_per_mft * (bytes_per_sec * sec_per_clus)

        if rec_size <= 0:
            rec_size = 1024  # Standard default fallback

        serial = struct.unpack_from("<Q", boot_data, 72)[0]

        return cls(
            bytes_per_sector=bytes_per_sec,
            sectors_per_cluster=sec_per_clus,
            total_sectors=total_sec,
            mft_cluster=mft_clus,
            mftmirr_cluster=mftmirr_clus,
            record_size=rec_size,
            volume_serial=serial,
        )

    def locate_mft_offset(self, media: ReadOnlyMedia, partition_offset: int) -> int:
        """
        Verify the primary $MFT location; if unreadable or corrupted, fallback to $MFTMirr.
        Returns the absolute byte offset of the active MFT.
        """
        primary_offset = partition_offset + (self.mft_cluster * self.cluster_size)
        primary_test = media.read_at(primary_offset, 4)

        if primary_test == b"FILE":
            return primary_offset

        # Fallback to $MFTMirr
        mirr_offset = partition_offset + (self.mftmirr_cluster * self.cluster_size)
        mirr_test = media.read_at(mirr_offset, 4)
        if mirr_test == b"FILE":
            return mirr_offset

        # Return primary by default even if damaged, to let caller inspect slack/partial records
        return primary_offset

