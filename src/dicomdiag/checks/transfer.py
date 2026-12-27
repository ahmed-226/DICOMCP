from __future__ import annotations

from dicomdiag.checks.base import FileContext, Finding
from dicomdiag.registry.transfer_syntaxes import lookup


def check_transfer_syntax(ctx: FileContext) -> list[Finding]:
    uid = ctx.get_str("TransferSyntaxUID")
    info = lookup(uid)
    if info is not None and info.deflated:
        return [
            Finding(
                code="UNSUPPORTED_TRANSFER_SYNTAX",
                tag="(0002,0010)",
                evidence={
                    "transfer_syntax_uid": uid,
                    "transfer_syntax_name": info.name,
                    "reason": "deflated_dataset_not_inflated",
                },
            )
        ]
    if uid is None or not ctx.transfer_syntax_determined:
        return [
            Finding(
                code="TRANSFER_SYNTAX_UNDETERMINED",
                tag="(0002,0010)",
                evidence={
                    "transfer_syntax_uid": uid,
                    "declared_transfer_syntax_name": info.name if info else None,
                    "assumed_encoding": ctx.assumed_encoding or ctx.dataset_encoding_used,
                    "encoding_attempts": ctx.encoding_attempts,
                    "reason": (
                        "no_file_meta_transfer_syntax"
                        if uid is None
                        else "declared_encoding_did_not_parse_cleanly"
                    ),
                },
            )
        ]
    if info is None:
        return [
            Finding(
                code="UNKNOWN_TRANSFER_SYNTAX",
                tag="(0002,0010)",
                evidence={"transfer_syntax_uid": uid, "reason": "unregistered_uid"},
            )
        ]
    if info.compressed and not info.decoder_available:
        return [
            Finding(
                code="DECODER_NOT_AVAILABLE",
                tag="(0002,0010)",
                evidence={
                    "transfer_syntax_uid": uid,
                    "transfer_syntax_name": info.name,
                    "compressed": True,
                    "decoder_available": False,
                    "decoder_hints": list(info.decoder_hints),
                },
            )
        ]
    return []
