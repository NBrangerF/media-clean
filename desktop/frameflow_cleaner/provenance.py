from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


C2PA_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
PROVENANCE_UUIDS = {C2PA_UUID}


@dataclass(frozen=True)
class ProvenanceScan:
    box_types: tuple[str, ...]
    uuid_values: tuple[str, ...]

    @property
    def has_provenance(self) -> bool:
        return any(bytes.fromhex(value.replace("-", "")) in PROVENANCE_UUIDS for value in self.uuid_values)


def _uuid_text(value: bytes) -> str:
    return f"{value[0:4].hex()}-{value[4:6].hex()}-{value[6:8].hex()}-{value[8:10].hex()}-{value[10:16].hex()}"


def scan_isobmff(path: Path) -> ProvenanceScan:
    data = path.read_bytes()
    offset, boxes, uuids = 0, [], []
    while offset + 8 <= len(data):
        size, box = struct.unpack_from(">I4s", data, offset)
        header = 8
        if size == 1:
            if offset + 16 > len(data): break
            size = struct.unpack_from(">Q", data, offset + 8)[0]
            header = 16
        elif size == 0:
            size = len(data) - offset
        if size < header or offset + size > len(data):
            break
        text = box.decode("latin-1")
        boxes.append(text)
        if text == "uuid" and size >= header + 16:
            uuids.append(_uuid_text(data[offset + header:offset + header + 16]))
        offset += size
    return ProvenanceScan(tuple(boxes), tuple(uuids))


def assert_clean_provenance(scan: ProvenanceScan) -> None:
    if scan.has_provenance:
        raise ValueError("衍生视频仍包含已知 C2PA/JUMBF 溯源 UUID。")
