# AI Researcher — Product Vision

**Product:** General Research Agent · **Track:** Platform and product foundation · **Status:** API foundation live; research execution planned

## User problem

A person or application investigating a topic needs a reusable service that can accept a research task, gather relevant information, produce a useful report with sources, and later revisit the work. The research process should be accessible through a stable REST API so different clients can use it without owning the agent logic.

## Intended experience

An external client creates a research task, starts a run, receives a report with sources, and can later inspect or continue the work. The agent should separate observed source material from generated conclusions and make limitations clear. The choice of client, LLM provider, and search provider should not define the product's core behavior.

## Current state and path forward

The deployed MVP 0.1 API creates, lists, reads, and deletes Research records with API-key protection. These records remain in `created` status; the current API does not run research or return reports. The LLM provider contract and adapter exist as shared platform components, but the Research run endpoint is still planned.

Platform MVP 0.2 plans a synchronous, persisted first AI response. MVP 0.3 plans source gathering, cross-checking, citations, and a structured report. MVP 0.4 plans background execution and progress; MVP 0.5 plans a research library and continuation. Each stage needs its own accepted OpenSpec changes before it becomes current behavior.

## Product boundary and success

Researcher is the general research product and platform foundation. Movie Research and Math Tutor are separate focused product capabilities that reuse parts of the platform; they do not redefine the Research CRUD contract. Near-term success is a reliable API foundation and a verified first run. The longer-term measure is whether users receive useful, source-backed reports they can revisit, with clear handling of absent or conflicting evidence.

The [project roadmap](../../ROADMAP.md) owns cross-product order, the [Researcher stage roadmap](roadmap.md) owns MVP 0.1–0.5 scope, the [MVP 0.2 backlog](../../MVP_0.2_BACKLOG.md) owns the next Research run plan, and the [research API spec](../../../openspec/specs/research-api/spec.md) defines current behavior. This vision is a product summary, not an API specification.
