<!--
SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
SPDX-License-Identifier: EUPL-1.2
-->

# Tornus

Check STEP paths, mesh sizes and solver inputs in Rust before starting a CAD job.

[Start with the geometry crate](geometry.md) or [explore the types](#at-a-glance).

<picture>
  <source media="(max-width: 600px)" srcset="assets/readme-phone.png">
  <img src="assets/site-hero.png" alt="A lathe turns a solid in the Tornus workshop" width="100%">
</picture>

## What happens at a limit?

An oversized mesh returns an error. When evaluation reaches its iteration
limit with faces left, it returns `Ok(EvaluationOutcome::StoppedAtIterationBound { .. })`.
Match the outcome to check whether the walk finished.

## Name

*Tornus* is Latin for a lathe, the turner's wheel (from Greek *tornos*); a lathe
shapes a solid by turning it. It is pronounced TOR-noos.

## Why Tornus

- Every length is an integer count of micrometres, so a boundary test is not a
  test on float rounding.
- Both bounds (`MAX_GEOMETRY_ITERATIONS`, `MAX_MESH_ELEMENTS`) are held against
  caller input: the 500,000th mesh element is accepted and the 500,001st is
  refused.
- Each refusal is a typed value.
- No function recurses, and every loop carries a scalar upper bound
  (`MAX_GEOMETRY_ITERATIONS`, `MAX_STEP_PATH_LEN`).
- Every value on a decision path is `Copy`, so no such path allocates
  (`tests/allocation_bounds.rs`).
- There is no `unwrap`, `expect`, `panic!`, slice indexing, unchecked
  arithmetic or `unsafe`.

## At a glance

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'ui-sans-serif, Segoe UI, Helvetica, Arial, sans-serif', 'fontSize': '15px', 'primaryColor': '#111a35', 'primaryTextColor': '#e2e8f0', 'primaryBorderColor': '#3b82f6', 'lineColor': '#3b82f6', 'edgeLabelBackground': '#111a35', 'tertiaryColor': '#0b1020'}}}%%
flowchart TD
  classDef input fill:#0b1020,stroke:#06b6d4,stroke-width:2px,color:#e2e8f0
  classDef step fill:#111a35,stroke:#3b82f6,stroke-width:2px,color:#e2e8f0
  classDef decide fill:#111a35,stroke:#8b5cf6,stroke-width:2px,color:#e2e8f0

  req["Caller request<br/>STEP source name, iterations,<br/>element count"]:::input
  parse["StepPath::parse<br/>validate the name"]:::decide
  eval["BrepEvaluator::evaluate<br/>walk up to MAX_GEOMETRY_ITERATIONS"]:::decide
  mesh["BrepEvaluator::mesh<br/>past MAX_MESH_ELEMENTS<br/>is refused"]:::decide
  plan["MeshPlan<br/>MeshElementCount within bound"]:::step
  solver["SolverAdmission<br/>names three solvers,<br/>starts none"]:::step
  err["GeometryError<br/>typed refusal value"]:::step

  req --> parse
  req --> solver
  parse -->|accepted| eval
  parse -->|refused| iderr["IdError"]:::step
  req --> mesh
  req -->|missing source| eval
  eval -->|all faces visited| done["Completed"]:::step
  eval -->|faces left| stop["StoppedAtIterationBound"]:::step
  eval -->|missing source| err
  mesh -->|accepted| plan
  mesh -->|refused| err
```

| Type | Role |
| :--- | :--- |
| `BrepEvaluator` | `evaluate` requires a STEP source. `mesh` checks the element count independently. |
| `MeshElementCount` | Carries the meshing bound as a value, so an element count on a consumer's wire holds the same bound as the planner. |
| `SolverAdmission` | Names three solvers and starts none; the crate has no dispatch method. |

## Status

The workspace is at version 0.1.0 and has no release yet. It holds one crate,
`tornus-geometry`, which is not published to crates.io. The crate holds the
limits and admissions only: it links no CAD kernel, no mesher and no solver,
and opens no file.

## Pages

- [The geometry crate](geometry.md)
- [Decision records](adr/README.md)

Install steps are in the
[repository README](https://github.com/plurano/tornus#get-started).

The workshop illustrations come from the [Lineamentum Tornus kit](https://github.com/plurano/lineamentum/blob/63073c1/tools/look/projects/tornus.py).
