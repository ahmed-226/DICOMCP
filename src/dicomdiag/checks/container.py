from __future__ import annotations

from dicomdiag.checks.base import FileContext, Finding


def check_dicm_marker(ctx: FileContext) -> list[Finding]:
    if len(ctx.data) < 132:
        return [
            Finding(
                code="NO_DICM_MARKER",
                offset=len(ctx.data),
                evidence={"file_size": len(ctx.data), "needed": 132},
            )
        ]
    magic = ctx.data[128:132]
    if magic != b"DICM":
        return [
            Finding(
                code="NO_DICM_MARKER",
                offset=128,
                evidence={"found_bytes_hex": magic.hex(), "file_size": len(ctx.data)},
            )
        ]
    return []
