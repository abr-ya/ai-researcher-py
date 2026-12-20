# Design

## Context

See proposal.md for motivation. At base SHA 82ce39387926fe1dc7a4e4cce70740dd06cb7033, feature-011 is merged and archived; the text-only real provider adapter exists, while CAP-001 and a tool-call loop do not. Current OpenSpec specs describe implemented behavior. The proposed architecture-audit backlog was written before feature-011 and still says no adapter exists; the audit must re-check every claim against the actual code.

## Goals / Non-Goals

**Goals:** Produce a reproducible as-is map, a gap/dependency matrix, a decision on the separate movie route, and a reviewed H2 handoff that makes the next change unambiguous.

**Non-Goals:** Implement a capability, add a current-behavior spec delta for a nonexistent endpoint, change runtime contracts, access paid providers, or run a production deployment drill.

## Decisions

1. **Use one evidence report and one ADR.** Write docs/architecture/audit.md with date, base SHA, tested SHA, environment, commands, results, exact paths, and PRESENT/ABSENT/UNKNOWN findings for PLAT-001 through PLAT-007. The ADR owns the chosen integration and H2 outcome; the report supplies its evidence. This avoids scattering conclusions across task checkboxes.
2. **Inspect boundaries in dependency order.** Trace FastAPI route to service to repository and test first; then provider/LLM behavior, data model, synchronous I/O and deadlines, security/configuration, and CI/release. Compare current code and specs with both Platform and CAP backlogs. Mark unverified behavior UNKNOWN, not present by implication.
3. **Keep the audit spec-free.** Set skip_specs for this research change. The old audit-backlog instruction to create a movie spec delta here conflicts with the meaning of openspec/specs: archiving such a delta would advertise a route that does not exist. Correct that planning instruction during the audit. Put draft request/response examples and a compatibility decision in the ADR; the eventual CAP-001 change owns normative spec deltas and implementation.
4. **Separate H1 from H2.** H1 records verified extension points and safe work boundaries. H2 states GO, GO WITH DEPENDENCIES, or HOLD, with explicit prerequisites, ownership, contract decisions, and residual unknowns. A dependency becomes a separate OpenSpec change only after this audit is archived, preserving one active change.
5. **Use bounded local verification.** Run Ruff and the isolated PostgreSQL test suite when the disposable database is available. Record PASS/FAIL/NOT_RUN with commands and environment. Review existing release evidence read-only. No production credentials, paid LLM/TMDB calls, or remote mutation are part of the audit.

## Risks / Trade-offs

- **Planning documents predate feature-011** → Cite the merged SHA and distinguish current code from proposed work.
- **A conceptual API contract could be mistaken for an implemented endpoint** → Keep examples in the ADR and put normative OpenSpec requirements in the later product change.
- **A local test environment may be unavailable** → Record NOT_RUN and avoid claiming that a passing archived run proves the current SHA was retested.
- **H2 might identify a shared tool-capable extension** → Name a narrow owned prerequisite instead of adding it speculatively to this audit or feature-012.

## Migration Plan

Documentation-only change. No runtime, data, or deployment migration. Reverting the report/ADR restores the prior planning state without changing the service.
