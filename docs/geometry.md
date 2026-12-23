<!--
SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
SPDX-License-Identifier: EUPL-1.2
-->

# The geometry crate

`tornus-geometry`: the bounded geometry and meshing limits.

*Tornus* is Latin for a turner's lathe (TOR-noos); this crate is the part
of it that holds the limits before any tool turns.

The code moved from the Aegis OS `aegis-hephaestus` crate. What moved is the
part that can be checked without a `CAD` kernel, a mesher or a solver – the
bounds and the admissions – with each refusal a typed value. What a geometry
request means on a consumer's wire (the verification request it answers, the
viewport descriptor it hands on, the requirement register) stays with that
consumer.

## The three things a reviewer should look at

* `BrepEvaluator` holds both bounds against caller-supplied input:
  `MAX_GEOMETRY_ITERATIONS` stops a walk that would run past it, and
  `MAX_MESH_ELEMENTS` accepts the 500,000th element and refuses the
  500,001st. Only `evaluate` requires a `STEP` source. You can call
  `mesh` independently with a configuration and an element count.
* `MeshElementCount` is the meshing bound as a value, so a consumer that
  puts an element count on a wire carries the same bound as the planner.
* `SolverAdmission` names three solvers and starts none. There is
  deliberately no dispatch method anywhere in this crate.

## Fixed point, not floating point

Every length here is an integer count of micrometres. A boundary test on a
binary float is a test on rounding.

## Design invariants (see `AGENTS.md`)

* no recursion: every function here is a flat check, a bounded sweep or a
  field access, and no function in the crate calls itself directly or
  through another;
* every loop carries a scalar upper bound: `MAX_GEOMETRY_ITERATIONS` and
  `MAX_STEP_PATH_LEN`;
* every value on a decision path is `Copy`, so no such path allocates;
  `tests/allocation_bounds.rs` is the falsifier;
* no `unwrap`, `expect`, `panic!`, slice indexing or unchecked arithmetic,
  and no `unsafe` (forbidden at the workspace root).

## What this crate does not do

It loads nothing and runs nothing. There is no `CAD` kernel, no `STEP`
parser, no mesher, no `Z3` or other solver, no process, no cgroup and no
filesystem access anywhere in it – a `STEP` source is a validated name and
is never opened. `tests/stubbed_effects.rs` sweeps the crate's own sources
for a recorded list of identifiers that would be needed to do any of it and
fails if one appears outside a comment – a regression gate over an
enumeration, not a proof over every such identifier.

Nothing here returns a verdict: the evaluation outcome has no
`is_watertight`, because no kernel is linked that could say so.

## Input limits

- `StepPath::parse` accepts 1 to 128 bytes. Use ASCII letters, digits or
  the characters `.`, `-`, `_`, `:`, `@` and `/`. The check does not open a file.
- `Tolerance::new` accepts an integer from 1 to 1,000 micrometres, inclusive.
- `SolverAdmission::admit` accepts the exact tags `OpenFOAM`, `CalculiX` and
  `Elmer`. Other tags return `GeometryError::UnknownSolver`.

## Example

Save this program as `src/main.rs` in a project that depends on
`tornus-geometry`. Run it with `cargo run`.

```rust
use tornus_geometry::{
    BrepEvaluator, CadEngine, EvaluationOutcome, MAX_MESH_ELEMENTS, MeshConfig, SolverAdmission, StepPath,
    Tolerance,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let evaluator = BrepEvaluator::new(CadEngine::ExactNurbsBrep, Tolerance::new(100)?);
    let source = StepPath::parse("/var/lib/geometry/bracket.step")?;

    let walked = evaluator.evaluate(Some(source), 120)?;
    assert_eq!(walked, EvaluationOutcome::Completed { iterations: 120 });
    assert!(evaluator.evaluate(None, 120).is_err());

    let config = MeshConfig::new(100, 2_000, true)?;
    let plan = evaluator.mesh(config, 120_000)?;
    assert_eq!(plan.elements.get(), 120_000);
    assert!(evaluator.mesh(config, MAX_MESH_ELEMENTS).is_ok());
    assert!(evaluator.mesh(config, MAX_MESH_ELEMENTS + 1).is_err());

    let mut solvers = SolverAdmission::new();
    let solver = solvers.admit("Elmer")?;
    assert_eq!(solver.tag(), "Elmer");
    Ok(())
}
```
