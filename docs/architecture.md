# How DICOMCP works

DICOMCP is a local, read-only MCP server. The rule is simple:
**code decides what is broken, the AI agent only explains it.** The agent
never invents a diagnosis code; it can only use the codes the checks emit.

```mermaid
flowchart TD
    A[DICOM file] --> B[Parser<br/>reads elements with exact byte offsets]
    B --> C[Checks in stages<br/>container → structural → transfer / semantic / encoding]
    C --> D[Report<br/>verdict + findings with evidence]
    D --> E[MCP server<br/>9 tools for the agent]
    E --> F[AI agent<br/>explains the findings to you]
```

## The stages

Checks run in order, and a serious failure stops later stages:

1. **Container** — is the `DICM` marker present at bytes 128–131?
2. **Structural** — does any element's declared length run past the end
   of the file? Is a sequence left unclosed? Was a parse limit hit?
3. **Transfer syntax** — is the encoding known, supported, and (for
   compressed data) decodable here?
4. **Semantic** — required attributes present? Does the pixel data size
   match Rows × Columns × samples × bits × frames? Do related fields
   agree (e.g. BitsStored vs BitsAllocated)?
5. **Encoding** — is the declared character set recognized?

A fatal finding in an early stage skips the dependent later stages —
the report lists them as `skipped_stages` — so a truncated file doesn't
also produce confusing warnings about its image attributes.

## What a diagnosis looks like

`validate_file` loads the file (only from allowed folders, under the
size cap), parses it element by element *without repairing anything*
(repairing would hide the damage this tool exists to find), runs the
stages above, and returns a verdict — `no_issues_found`,
`warnings_only`, `likely_load_failure`, or `unloadable` — plus findings
with a code, byte offset, tag, and concrete evidence (declared vs
remaining bytes, expected vs actual pixel length, …). The agent reads
that report and explains it; it doesn't re-derive the diagnosis itself.

## Why not just use pydicom?

pydicom is tolerant: with `force` it quietly repairs or skips damage,
and it doesn't report byte offsets. For diagnosis we need exact offsets
and loud failures, so DICOMCP has its own small parser and uses pydicom
only for the tag dictionary and as one of the comparison readers in
`compare_readers` (alongside GDCM and DCMTK's `dcmdump`, when available).
