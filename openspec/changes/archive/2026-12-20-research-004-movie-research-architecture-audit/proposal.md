# Proposal

## Why

CAP-001 Movie Research is approved as the first Product Track MVP, but its integration boundary and exact Platform dependencies are not yet established. An evidence-based audit is needed before committing to a movie API or shared tool-calling mechanism.

## What Changes

- Inspect the current API, provider, data, execution, security, test, and deployment boundaries at a recorded base SHA.
- Produce an audit report and ADR that identify reuse, gaps, ownership, a dependency order, and an H2 decision of GO, GO WITH DEPENDENCIES, or HOLD for POST /api/v1/movie-research.
- Record proposed request/response behavior and compatibility constraints for the later CAP-001 change; correct the planning documents where they imply an audit delta would become current behavior.

This audit does not implement a movie route, tool loop, TMDB adapter, LLM change, schema migration, or deployment, and it does not change any current API contract.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This change uses skip_specs because it produces decisions and evidence, not implemented system behavior. The eventual product or prerequisite change will carry its own spec delta.

## Impact

- **Layer: docs.** Add an audit report and ADR; align CAP-001 coordination documents with the accepted decision.
- **Layers inspected:** api, db, auth, research, deploy, and ci. Their runtime code and specifications are unchanged by this audit.
- The audit may name future OpenSpec work but will not create or implement a second active change.
