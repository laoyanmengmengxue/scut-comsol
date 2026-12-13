# MCP tools

The server name is `scut-comsol`. Tools operate on the active case within one stdio session. Read `inspect` first and send the current revision with every modifying or exporting call.

- **`eval(code, revision, out?)`** accepts Flow 1 and Flow 2. With `out="input"` it validates and delivers a frozen input before committing, returning only status, revision, input ID, artifact path and dimensionless numbers. Native delivery remains an explicit export. Without `out` it applies the program in one transaction. The receipt includes changed sections, dependency-ordered stages, and pending checks.
- **`inspect(section?, query?, stage?, exclude_case_groups?)`** reads the current state without changing the revision. Use [quick, topics or summary](controls.md) for focused replies. A full case section returns its schema and value. With a query, it searches the configured local knowledge bundle.
- **`tx(action, revision, tag?)`** creates a named checkpoint or rolls back to one. A rollback returns a new revision.
- **`export(target, revision)`** accepts `input`, `mph`, or `solved_mph`. A native target requires the corresponding server mode and case intent.

See [0.3 staged repairs and requirements](repair.md) for draft IDs, one-line patches, retrieval filters and accepted-stage audits. A normalized submission can include `normalized_lines`.

An error response includes the current revision and a message. Engineering and workflow errors also include a code and field. Common codes include `REVISION_CONFLICT`, `DIMENSIONLESS_CONFLICT`, `REVIEW_REQUIRED`, `NATIVE_DISABLED`, and `RAG_UNCONFIGURED`.
