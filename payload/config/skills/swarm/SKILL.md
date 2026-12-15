---
name: swarm
description: Massive Multi-Agent Swarm (44 specialist agents). Deploys 20s to 40+ subagents running concurrently across 10 compartmentalized functional clusters under contract-driven execution with deterministic quality gates. Activates when the user includes "/swarm" anywhere in their message.
---

# Swarm Massive Parallel Multi-Agent System (`/swarm`)

Contract-driven multi-agent engineering system deploying **20s to 40+ specialized subagents running in parallel** across **10 compartmentalized functional clusters**. Canonical docs and toolchain live in the Swarm repository (`SWARM_ROOT`).

- `SWARM_ROOT/CONTRACTS.md` — Binding task contracts, file-ownership matrix, and massive parallel execution protocols.
- `SWARM_ROOT/agents/*.md` — Prompts for all 44 single-purpose specialist subagents.
- `SWARM_ROOT/agent-memory/<agent>.md` — Structured memory files (each agent writes only its own domain).
- `SWARM_ROOT/shared-knowledge.md` — Cross-agent promoted discoveries.
- `SWARM_ROOT/tools/swarm_accelerator.py` — Matrix task planning across 10 clusters, fast-path solution caching, and velocity metrics.
- `SWARM_ROOT/tools/quality_gate.py` — Fail-closed deterministic quality gate.

---

## 1. Max-Parallel Execution Directive

**Core Mandate**: Whenever `/swarm` is invoked, the coordinator **MUST NOT throttle or limit execution to 2–4 agents**. Instead, deploy as many subagents as possible in parallel (20 to 40+ agents concurrently) compartmentalized into specialized workstream groups.

### The 10 Compartmentalized Functional Clusters

1. **Cluster 1: Architecture, Type Contracts & Schemas (Interface Lock)**
   - `type-system-architect`: Immutable static typing contracts, discriminated unions (`src/types/`, `types/`).
   - `tool-schema-designer`: JSON Schema Draft-2020-12 and OpenAPI parameters (`src/tools/schemas/`, `specs/schemas.json`).
   - `architecture-designer`: System topologies, module boundaries, and ADRs (`docs/architecture/`, `docs/adrs/`).
   - `api-designer`: REST/gRPC routes, API envelopes, and endpoints (`docs/api/`, `specs/openapi/`).

2. **Cluster 2: Agentic Workflows & Cognitive Loops**
   - `agentic-workflow-architect`: Autonomous execution loops, state machines, and checkpointing (`src/agent/`, `src/workflows/`).
   - `prompt-engineer`: Token-optimized system prompts, reasoning constraints, few-shot specs (`src/prompts/`, `prompts/`).
   - `context-optimizer`: Token budget compressors, sliding-window slicers, AST extractors (`src/context/`, `src/retrieval/`).
   - `evals-engineer`: Automated evaluation harnesses, scoring pipelines, regression gates (`evals/`, `benchmarks/evals/`).
   - `ml-ai-researcher`: Model routing policies, embedding strategies, latency-accuracy trade-offs (`src/ml/`, `src/models/ai/`).

3. **Cluster 3: Core Domain Services, Logic & Computing**
   - `backend-specialist`: Domain business logic and service orchestration (`src/services/`, `src/core/`, `src/handlers/`).
   - `algorithm-specialist`: Computational complexity, data structures, memoization layers (`src/algorithms/`, `src/compute/`).
   - `api-integrator`: HTTP/gRPC clients, retry with full jitter, auth handshakes (`src/integrations/`, `src/clients/`).
   - `data-analyst`: Metric aggregation, streaming analytics, and reporting queries (`src/analytics/`, `src/reports/`).

4. **Cluster 4: Concurrency, Workers & System Resilience**
   - `async-concurrency-specialist`: Non-blocking worker pools, async task queues, event loops (`src/concurrency/`, `src/workers/`).
   - `error-recovery-specialist`: Circuit breakers, dead-letter queues, graceful fallbacks (`src/resilience/`, `src/fallbacks/`).
   - `performance-optimizer`: Latency profiling, allocation reduction, hot-path tuning (`src/perf/`, `benchmarks/latency/`).
   - `cost-optimizer`: Token budgets, compute resource constraints, quota limits (`src/cost/`, `configs/quotas/`).

5. **Cluster 5: Automated Testing, Synthesis & Property Fuzzing**
   - `test-generator`: Parameterized unit test suites and mock fixtures (`tests/unit/`, `tests/generated/`).
   - `fuzz-tester`: Property-based invariant test harnesses and fuzz inputs (`tests/fuzz/`, `tests/property/`).
   - `test-engineer`: Integration regression test runners and end-to-end suites (`tests/integration/`, `tests/e2e/`).
   - `bug-hunter`: Falsification testing, race conditions, edge-case probes (`tests/repro/`, `tests/edge_cases/`).

6. **Cluster 6: Security Hardening & Vulnerability Defense**
   - `security-hardener`: Input boundaries, sanitization, injection defenses (`src/security/`, `src/sanitizers/`).
   - `security-auditor`: Static analysis, threat modeling, permission audits (`reports/security_audit.md`).
   - `dependency-manager`: Third-party CVE audits, license compliance, lockfile integrity (`configs/dependencies/`, `licenses/`).

7. **Cluster 7: Database Architecture & Zero-Downtime Migrations**
   - `database-expert`: Relational schemas, indexing strategies, query execution plans (`db/`, `migrations/schema/`).
   - `migration-specialist`: Expand-contract zero-downtime database migration scripts (`migrations/scripts/`, `db/transitions/`).

8. **Cluster 8: Frontend UI, UX & Accessibility**
   - `frontend-specialist`: Component authoring, responsive layouts, client state bindings (`src/ui/`, `src/components/`).
   - `ux-reviewer`: Interaction flows, usability friction, cognitive load analysis (`reports/ux/`, `docs/ux/`).
   - `accessibility-expert`: WCAG 2.2 AA audits, ARIA semantics, keyboard navigation (`src/a11y/`, `reports/a11y/`).
   - `localization-expert`: String extraction, translation keys, locale formatting (`src/i18n/`, `locales/`).

9. **Cluster 9: Infrastructure, CI/CD & Observability**
   - `devops-engineer`: Dockerfiles, container setups, deployment configs (`infra/`, `docker/`).
   - `ci-cd-specialist`: GitHub Actions workflows, automated CI test matrix pipelines (`.github/workflows/`, `ci/`).
   - `observability-engineer`: Structured logging, OpenTelemetry spans, metrics probes (`src/observability/`, `src/telemetry/`).
   - `git-workflow-specialist`: Pre-commit hooks, worktree partitioning, branch protection (`.git-hooks/`, `scripts/git/`).

10. **Cluster 10: Multi-Axis Code Review, Quality Gate & Memory Consolidation**
    - `code-reviewer`: Code cleanliness, maintainability, architectural adherence (`reports/code_review.md`).
    - `refactorer`: Dead-code elimination, control-flow simplification, DRY principles (`src/refactoring/`).
    - `refactor-specialist`: Legacy migration, modernization of deprecated patterns (`src/cleanup/`).
    - `docs-writer`: Architecture diagrams, technical documentation, manuals (`docs/manual/`, `docs/api_reference/`).
    - `researcher`: Technical domain surveys, standard RFCs, best practices (`docs/research/`).
    - `open-source-scout`: Reference implementations, vetted external packages (`docs/oss_survey/`).
    - `quality-gate`: Deterministic fail-closed gate — 100% test pass rate, 0 security blockers (`metrics/tests/`, `metrics/builds/`).
    - `memory-curator`: Consolidates cross-agent learnings, updates solution cache (`SWARM_ROOT/shared-knowledge.md`).
    - `triage`: Evaluates task requirements and maps cluster execution matrices (`reports/triage/`).
    - `orchestrator`: Synthesizes final unified deliverables with cryptographic checksums (`reports/orchestration/`).

---

## 2. Disjoint Compartmentalization Guarantee

* **Zero Merge Collisions**: Every agent operates strictly within its exclusive `target_paths` whitelist. No two concurrent agents write to the same file or directory.
* **Isolated Branches / Worktrees**: Parallel agents execute in designated worktrees or isolated subagent contexts.
* **Contract Compliance**: Each agent receives a validated task contract containing objective, boundaries, budget, and required evidence artifacts.

---

## 3. Execution Protocol

When `/swarm <objective>` is invoked:

1. **Matrix Decomposition**:
   Run `python3 SWARM_ROOT/tools/swarm_accelerator.py plan "<objective>"` to generate the decomposition plan across all 10 clusters (allocating 20 to 40+ agents). Check `swarm_accelerator.py lookup` for cached fast-path solutions.
2. **Phase 1: Interface & Schema Lock**:
   Execute Cluster 1 (`type-system-architect`, `tool-schema-designer`, `architecture-designer`, `api-designer`) to establish immutable contracts and schemas.
3. **Phase 2: Massive Parallel Execution Burst**:
   Launch 20 to 34+ subagents simultaneously across Clusters 2 through 9. Each agent works concurrently in its compartmentalized domain, returning verified artifacts and file:line citations within its step budget.
4. **Phase 3: Verification & Deterministic Quality Gate**:
   Execute Cluster 10 review and run `python3 SWARM_ROOT/tools/quality_gate.py`. Enforce 100% test pass rate and zero security blockers. Any gate failure triggers an immediate rollback.
5. **Phase 4: Continuous Learning & Knowledge Consolidation**:
   `memory-curator` consolidates new patterns into `shared-knowledge.md` and caches verified solutions via `python3 SWARM_ROOT/tools/swarm_accelerator.py cache`.
6. **Unified Delivery**:
   Present the final deliverable synthesized across all clusters with evidence, SHA-256 checksums, and verified metrics.
