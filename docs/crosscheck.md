# DCMTK cross-check report

dcmdump: `dcmdump.exe` — tag/VR/length compared element-for-element;
dcmdump does not emit byte offsets, so offsets were reconstructed from
its lengths for flat files (representation difference, see script docstring).

Files: 33 total, 27 compared, 6 skipped. Elements compared: 585, matching: 585, mismatching: 0. Offsets reconstructed: 444, mismatching: 0. Representation-only differences (dcmdump pads odd lengths to even): 1.

| File | Status | Detail |
|---|---|---|
| `bad_delimiter_length.dcm` | compared | ours=24 dcmdump=24 offsets: skipped (sequences/undefined lengths/order differs) |
| `charset_mismatch.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `decoder_not_available.dcm` | compared | ours=22 dcmdump=22 offsets: skipped (sequences/undefined lengths/order differs) |
| `deep_nesting_parse_limit.dcm` | skipped | our parse limit hit by design (deep nesting fixture) |
| `defined_sequence.dcm` | compared | ours=24 dcmdump=24 offsets: skipped (sequences/undefined lengths/order differs) |
| `deflated.dcm` | skipped | unsupported_dataset_encoding (deflated) |
| `encapsulated_valid.dcm` | compared | ours=22 dcmdump=22 offsets: skipped (sequences/undefined lengths/order differs) |
| `explicit_be.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `implicit_le.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `implicit_meta.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `inconsistent_bitsstored.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `inconsistent_group_length.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `inconsistent_highbit.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `inconsistent_photometric.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `inconsistent_planar.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `missing_required_attribute.dcm` | compared | ours=21 dcmdump=21 offsets: checked 21 offsets, 0 mismatches |
| `multiframe_valid.dcm` | compared | ours=23 dcmdump=23 offsets: checked 23 offsets, 0 mismatches |
| `multiframe_wrong_frames.dcm` | compared | ours=23 dcmdump=23 offsets: checked 23 offsets, 0 mismatches |
| `nested_sequences.dcm` | compared | ours=26 dcmdump=26 offsets: skipped (sequences/undefined lengths/order differs) |
| `no_dicm_marker.dcm` | skipped | dcmdump rc=1 |
| `od_pixel_data.dcm` | compared | ours=23 dcmdump=23 offsets: checked 23 offsets, 0 mismatches |
| `odd_length_value.dcm` | compared | ours=23 dcmdump=23 offsets: skipped (sequences/undefined lengths/order differs) |
| `one_bit.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `pixel_length_mismatch.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `prompt_injection.dcm` | compared | ours=23 dcmdump=23 offsets: checked 23 offsets, 0 mismatches |
| `raw_explicit_be.dcm` | compared | ours=15 dcmdump=15 offsets: checked 15 offsets, 0 mismatches |
| `raw_explicit_le.dcm` | compared | ours=15 dcmdump=15 offsets: checked 15 offsets, 0 mismatches |
| `raw_implicit.dcm` | compared | ours=15 dcmdump=15 offsets: checked 15 offsets, 0 mismatches |
| `truncated_overrun.dcm` | skipped | dcmdump rc=1 |
| `unclosed_undefined_length.dcm` | skipped | dcmdump rc=1 |
| `unknown_trailing_bytes.dcm` | skipped | dcmdump rc=1 |
| `unknown_transfer_syntax.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
| `valid.dcm` | compared | ours=22 dcmdump=22 offsets: checked 22 offsets, 0 mismatches |
