---
name: swarms
description: Massive Hyper-Parallel Multi-Agent Swarm (44 single-purpose agents). Launches 10s of specialized coding, development, and agentic subagents concurrently across 10 compartmentalized functional clusters with interface locks, disjoint file ownership, deterministic quality gate, and continuous learning acceleration. Activates when the user includes "/swarms" (with an "s") anywhere in their message.
---

# Swarm Hyper-Parallel Execution System (`/swarms`)

Massive parallel multi-agent engineering protocol designed for high-velocity coding, system development, and autonomous agentic workflows across **44 single-purpose specialist subagents** grouped into **10 compartmentalized functional clusters**.

When invoked via `/swarms` (with an "s"), the orchestrator unleashes **20s to 40+ agents in parallel** (20 to 34+ specialized agents concurrently during the execution burst) across partitioned file domains.

- `SWARM_ROOT/CONTRACTS.md` — Section 4.3 Hyper-Parallel Swarm Protocol & Disjoint File Ownership Matrix.
- `SWARM_ROOT/tools/swarm_accelerator.py` — 10-Cluster Matrix task planner, solution cache, and continuous speedup engine.
- `SWARM_ROOT/tools/quality_gate.py` — Deterministic verification gate (100% tests, 0 security blockers).
- `SWARM_ROOT/tools/memory_manager.py` — Closed feedback learning loop (Observe → Record → Retrieve → Apply → Test → Validate → Update).

---

## 1. Hyper-Parallel Protocol Execution (The 4 Stages)

### Stage 1: Contract & Interface Lock (Pre-Execution Synchronization)
Before parallel feature implementation begins, Cluster 1 specialists lock the boundaries:
- `type-system-architect`: Defines immutable static type contracts, discriminated unions, and schemas (`src/types/`, `types/`).
- `tool-schema-designer`: Locks JSON Schema Draft-2020-12 / OpenAPI tool calling specs (`src/tools/schemas/`, `specs/schemas.json`).
- `architecture-designer`: Defines component topologies and inter-module APIs (`docs/architecture/`, `docs/adrs/`).
- `api-designer`: Defines declarative REST/gRPC routes and error envelopes (`docs/api/`, `specs/openapi/`).

### Stage 2: Hyper-Parallel Execution Burst (Tens of Agents Concurrently)
Once interfaces are locked, 20 to 34+ single-purpose agents execute in parallel across strictly disjoint write paths organized into functional clusters:

* **Cognitive & Agentic Cluster**: `agentic-workflow-architect` (`src/agent/`, `src/workflows/`), `prompt-engineer` (`src/prompts/`, `prompts/`), `context-optimizer` (`src/context/`, `src/retrieval/`), `evals-engineer` (`evals/`), `ml-ai-researcher` (`src/ml/`).
* **Core Logic & Computation Cluster**: `backend-specialist` (`src/services/`, `src/core/`), `algorithm-specialist` (`src/algorithms/`, `src/compute/`), `api-integrator` (`src/integrations/`, `src/clients/`), `data-analyst` (`src/analytics/`).
* **Concurrency & Resilience Cluster**: `async-concurrency-specialist` (`src/concurrency/`), `error-recovery-specialist` (`src/resilience/`), `performance-optimizer` (`src/perf/`), `cost-optimizer` (`src/cost/`).
* **Testing & Fuzzing Cluster**: `test-generator` (`tests/unit/`), `fuzz-tester` (`tests/fuzz/`), `test-engineer` (`tests/integration/`), `bug-hunter` (`tests/repro/`).
* **Security & Defense Cluster**: `security-hardener` (`src/security/`), `dependency-manager` (`configs/dependencies/`).
* **Database & Migration Cluster**: `database-expert` (`db/`), `migration-specialist` (`migrations/`).
* **Frontend & UX Cluster**: `frontend-specialist` (`src/ui/`), `ux-reviewer` (`reports/ux/`), `accessibility-expert` (`src/a11y/`), `localization-expert` (`src/i18n/`).
* **Infrastructure & CI/CD Cluster**: `devops-engineer` (`infra/`), `ci-cd-specialist` (`.github/workflows/`), `observability-engineer` (`src/observability/`), `git-workflow-specialist` (`.git-hooks/`).
* **Refactoring & Documentation Cluster**: `refactorer` (`src/refactoring/`), `refactor-specialist` (`src/cleanup/`), `docs-writer` (`docs/manual/`), `researcher` (`docs/research/`), `open-source-scout` (`docs/oss_survey/`).

*Disjoint Path Guarantee*: Zero overlapping write paths. All agents run concurrently without merge collisions.

### Stage 3: Verification & Deterministic Quality Gate
- `security-auditor`: Static analysis and security posture verification (`reports/security_audit.md`).
- `code-reviewer`: Evaluates multi-axis code craft (maintainability, cognitive complexity, cleanliness) (`reports/code_review.md`).
- `quality-gate`: Runs `SWARM_ROOT/tools/quality_gate.py` — enforces 100% test pass rate, strict 0 vs null vs missing distinction, and zero security blockers. Any gate failure triggers an immediate rollback.

### Stage 4: Continuous Learning Acceleration (Self-Improvement Loop)
Every execution permanently makes future runs faster, more efficient, and smarter:
1. **Solution Caching**: High-confidence patterns are cached via `SWARM_ROOT/tools/swarm_accelerator.py cache`. On subsequent tasks matching this problem signature, agents hit the fast-path cache, dropping steps from 12 down to 1-3.
2. **Memory Consolidation**: Each agent writes its dated learnings to `SWARM_ROOT/agent-memory/<agent>.md` and structured JSONL.
3. **Cross-Agent Knowledge Promotion**: `memory-curator` promotes broadly useful findings to `SWARM_ROOT/shared-knowledge.md`.
4. **Efficiency Metrics**: View progress anytime with `python3 SWARM_ROOT/tools/swarm_accelerator.py report`.

---

## 2. Invocation Guidelines

When the user runs `/swarms <objective>`:
1. Run `python3 SWARM_ROOT/tools/swarm_accelerator.py plan "<objective>"` to generate the exact 10-cluster decomposition matrix.
2. Check `python3 SWARM_ROOT/tools/swarm_accelerator.py lookup --role <agent> --query "<task>"` for cached fast-path solutions.
3. Launch the subagents in parallel stages according to the matrix (20 to 34+ agents concurrently).
4. Execute `tools/quality_gate.py` on the integrated codebase.
5. Record telemetry and cache newly proven solutions.
6. Present the unified aggregation report with citations and metrics.
