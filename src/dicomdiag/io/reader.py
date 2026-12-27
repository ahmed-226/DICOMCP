"""Bounds-checked byte access. Never raises a bare IndexError/struct.error."""

from __future__ import annotations

import struct


class TruncatedReadError(Exception):
    def __init__(self, offset: int, needed: int, available: int):
        super().__init__(f"read at offset {offset} needs {needed} bytes, only {available} remain")
        self.offset = offset
        self.needed = needed
        self.available = available


class ByteReader:
    def __init__(self, data: bytes):
        self.data = data

    def __len__(self) -> int:
        return len(self.data)

    def remaining(self, offset: int) -> int:
        return max(0, len(self.data) - offset)

    def slice(self, offset: int, length: int) -> bytes:
        if length < 0 or offset < 0 or offset + length > len(self.data):
            raise TruncatedReadError(offset, length, self.remaining(offset))
        return self.data[offset : offset + length]

    def u16(self, offset: int, endian: str = "<") -> int:
        return struct.unpack_from(endian + "H", self.slice(offset, 2))[0]

    def u32(self, offset: int, endian: str = "<") -> int:
        return struct.unpack_from(endian + "I", self.slice(offset, 4))[0]

    def tag(self, offset: int, endian: str = "<") -> tuple[int, int]:
        group = self.u16(offset, endian)
        element = self.u16(offset + 2, endian)
        return (group, element)
