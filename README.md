<!--
SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
SPDX-License-Identifier: EUPL-1.2
-->
<!-- markdownlint-disable MD013 MD023 MD033 MD036 MD041 -->
<!-- The responsive header needs inline HTML, a banner image and
     badge lines past 80 columns, so those five rules are off for this file.
     The prose below still wraps at 80. -->

# Tornus

Tornus checks CAD inputs in Rust before a mesher allocates memory.

[![Version](https://img.shields.io/badge/version-0.1.0_(unreleased)-9a5428?style=for-the-badge&labelColor=2a1a12)](https://github.com/plurano/tornus/blob/main/Cargo.toml)
[![CI](https://img.shields.io/github/actions/workflow/status/plurano/tornus/ci.yml?branch=main&event=push&style=for-the-badge&labelColor=2a1a12&label=CI)](https://github.com/plurano/tornus/actions/workflows/ci.yml)
[![Licence](https://img.shields.io/badge/Licence-EUPL--1.2-9a5428?style=for-the-badge&labelColor=2a1a12)](#licence)

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/readme-phone.png">
  <img src="docs/assets/readme.png" alt="Tornus, a workshop lathe turning a solid beside a set of calipers" width="100%">
</picture>

A mesh of 500,000 elements fits. Ask for one more and `tornus-geometry`
returns an error before your mesher needs to allocate memory.

[Explore the geometry crate](https://plurano.github.io/tornus/geometry/)
for [Rust](https://www.rust-lang.org/).

## Why Tornus

STEP paths, iteration counts and mesh sizes share one set of checks across
applications. A malformed path returns `IdError`. A walk of exactly
`MAX_GEOMETRY_ITERATIONS` faces returns `Completed`; `StoppedAtIterationBound`
is returned only when faces remain at that limit.

## Get started

Use Rust 1.101.0 or later with edition 2024. Add the crate to `Cargo.toml` from Git.

```toml
[dependencies]
tornus-geometry = { git = "https://github.com/plurano/tornus" }
```

### First use

Try both sides of the limit in `src/main.rs`.

```rust
fn main() {
    use tornus_geometry::{MeshElementCount, MAX_MESH_ELEMENTS};

    assert!(MeshElementCount::new(MAX_MESH_ELEMENTS).is_ok());
    assert!(MeshElementCount::new(MAX_MESH_ELEMENTS + 1).is_err());
}
```

## At a glance

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'fontFamily': 'ui-sans-serif, Segoe UI, Helvetica, Arial, sans-serif', 'fontSize': '15px', 'primaryColor': '#2a1a12', 'primaryTextColor': '#e2e8f0', 'primaryBorderColor': '#9a5428', 'lineColor': '#9a5428', 'edgeLabelBackground': '#2a1a12', 'tertiaryColor': '#0b1020'}}}%%
flowchart LR
  count["Element count"] --> check{"Within limit?"}
  check -->|Yes| accepted["MeshElementCount"]
  check -->|No| rejected["GeometryError"]
```

## Guides and reference

- [Check STEP paths, tolerances and solver inputs](docs/geometry.md)
- [See how the types fit together](docs/index.md#at-a-glance)
- [Browse the documentation site](https://plurano.github.io/tornus/)
- [Use the decision record template](docs/adr/README.md)

## Contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Commits
follow Conventional Commits and are signed off.

```sh
cargo build --locked
cargo test --locked
```

## Support

Questions, ideas and defects go to
[issues](https://github.com/plurano/tornus/issues), and security reports to
a [private advisory](https://github.com/plurano/tornus/security/advisories/new),
as described in [SECURITY.md](SECURITY.md). To talk to people, join the
community [Discord](https://discord.gg/xrNmh56vb7).

The maintainer's work on the Plurano libraries can be sponsored on
[GitHub Sponsors](https://github.com/sponsors/lusoris),
[Ko-fi](https://ko-fi.com/lusoris) or
[Patreon](https://www.patreon.com/Lusoris), any amount; sponsors are thanked,
and no support or priority is sold.

## Status

Version 0.1.0 is unreleased. The crate validates requests. Your application
provides the CAD kernel, mesher or solver.

## Licence

Licensed under the European Union Public Licence 1.2
([LICENSES/EUPL-1.2.txt](LICENSES/EUPL-1.2.txt)). The repository follows the
[REUSE](https://reuse.software) specification.

## Name

*Tornus* is Latin for a lathe, the turner's wheel (from Greek *tornos*); a lathe
shapes a solid by turning it. It is pronounced TOR-noos.

## Standards and governance

[![REUSE](https://img.shields.io/github/actions/workflow/status/plurano/tornus/reuse.yml?branch=main&event=push&style=for-the-badge&labelColor=2a1a12&label=REUSE)](https://github.com/plurano/tornus/actions/workflows/reuse.yml)
[![Documentation site](https://img.shields.io/github/actions/workflow/status/plurano/tornus/pages.yml?branch=main&event=push&style=for-the-badge&labelColor=2a1a12&label=Documentation%20site)](https://github.com/plurano/tornus/actions/workflows/pages.yml)
[![HISS-21](https://img.shields.io/badge/Standards-HISS--21-06b6d4?style=for-the-badge&logo=nasa&labelColor=2a1a12)](AGENTS.md)
[![Power of 10](https://img.shields.io/badge/NASA_JPL-Power_of_10-9a5428?style=for-the-badge&logo=nasa&labelColor=2a1a12)](CONTRIBUTING.md)
[![Conventional Commits](https://img.shields.io/badge/Commits-Conventional-8b5cf6?style=for-the-badge&logo=conventionalcommits&logoColor=white&labelColor=2a1a12)](CONTRIBUTING.md)
[![GitHub Sponsors](https://img.shields.io/badge/Sponsor-GitHub-8b5cf6?style=for-the-badge&logo=githubsponsors&logoColor=white&labelColor=2a1a12)](https://github.com/sponsors/lusoris)
[![Ko-fi](https://img.shields.io/badge/Support-Ko--fi-8b5cf6?style=for-the-badge&logo=kofi&logoColor=white&labelColor=2a1a12)](https://ko-fi.com/lusoris)

This repository follows the High-Integrity Systems Standards (HISS-21) and the
NASA/JPL Power of 10 rules; see [AGENTS.md](AGENTS.md) and
[CONTRIBUTING.md](CONTRIBUTING.md).

<!-- praetor:readme-governance:start -->
Praetor manages this repository's declared governance policy. This managed
block records adoption state; it is not a verification certificate.

**Verification**: `make verify-all` runs the repository's configured
verification cascade.

**HISS Audit**: `praetorctl audit` enforces policy, generated-surface
integrity, and the debt ratchet.

**Context Sync**: `praetorctl compile-context --verify` verifies every
generated agent context against `AGENTS.md`.

**Debt Baseline**: `.standards-baseline.json` anchors the debt ratchet at
0 recorded infractions; audit forbids growth.
<!-- praetor:readme-governance:end -->
