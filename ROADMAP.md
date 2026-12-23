# Source SDK Olive — Modernization Roadmap

Source SDK Olive is a modernization-focused fork of Valve's Source SDK 2013. The goal is to make Source 1 mod development and the game code more maintainable, capable, and pleasant to work with on modern systems—without breaking existing Source 2013 projects unnecessarily.

This roadmap separates work that can be done in the public SDK from work that depends on engine source or compatible engine binaries that are not part of this repository.

## Project principles

- **Keep the upstream baseline recoverable.** The `master` branch tracks Valve's SDK. Olive development happens on `olive-dev`.
- **Modernize incrementally.** Prefer small, testable changes over sweeping rewrites.
- **Preserve compatibility where practical.** Existing mods and content should continue to work unless a change is explicitly documented as breaking.
- **Make builds reproducible.** A feature is not complete if other developers cannot reliably build and test it.
- **Be honest about the engine boundary.** The public SDK contains game code and SDK-facing components, but not the complete proprietary Source runtime. Engine-core changes must not be represented as implemented until the required source and runtime support exist.

## What this fork is trying to improve

### 1. Build system and developer experience

- Make clean builds reliable on supported Linux and Windows toolchains.
- Improve build diagnostics and document required dependencies.
- Add automated build checks for the SDK's supported targets.
- Reduce unnecessary rebuilds and improve parallel-build behavior where safe.
- Improve project setup, debugging, and contributor documentation.
- Keep generated project files and local build artifacts out of version control.

### 2. Code quality and maintainability

- Audit compiler warnings and fix real defects before suppressing warnings.
- Identify undefined behavior, unsafe lifetime assumptions, and fragile resource management.
- Improve error handling and diagnostic logging.
- Modernize code in small areas while respecting the SDK's compiler and ABI constraints.
- Add focused tests for reusable code where a practical test harness exists.

### 3. Game-side systems and mod APIs

These are areas where the public SDK gives us useful code to work with:

- Improve input handling and controller support.
- Make HUD and VGUI layouts work better across modern resolutions and aspect ratios.
- Improve game-side audio, effects, and presentation where the exposed interfaces permit it.
- Make common gameplay and entity systems easier to extend.
- Improve filesystem, configuration, and mod setup workflows.
- Document stable extension points for mod authors.

### 4. Modern rendering and runtime capabilities

These are long-term goals, not promises that the current repository can implement by itself:

- A modern graphics backend (for example, Vulkan or a newer DirectX backend).
- A 64-bit client/server/runtime.
- More advanced material workflows, including physically based rendering.
- Modern rendering features such as improved lighting, shadows, and post-processing.
- Modernized audio and platform integration.

**Important dependency:** these features generally require changes to the actual engine runtime, its renderer, platform layer, and linked third-party libraries. The public Source SDK 2013 repository does not contain the complete engine source. A 64-bit game DLL alone is not enough; it must match a compatible 64-bit engine and all relevant binary interfaces and dependencies. We will investigate feasibility before committing to these as deliverables.

## Proposed milestones

### Milestone 0 — Establish a reliable baseline

- [ ] Confirm the exact upstream revision and document how to sync it.
- [ ] Build an unmodified baseline on Linux using the documented Steam Runtime build path.
- [ ] Build an unmodified baseline on Windows using the documented Visual Studio project-generation path.
- [ ] Record known build failures, required dependencies, and tested compiler versions.
- [ ] Add a minimal CI smoke test before making broad code changes.

### Milestone 1 — Make everyday development less painful

- [ ] Improve build logs and actionable error reporting.
- [ ] Document the Linux and Windows workflows from a clean checkout.
- [ ] Add contributor guidance and code-formatting conventions.
- [ ] Audit warnings and fix high-confidence correctness issues.
- [ ] Add small tests for reusable code where feasible.

### Milestone 2 — Improve the mod-development experience

- [ ] Review input and controller support.
- [ ] Review widescreen, high-resolution, and HUD/VGUI behavior.
- [ ] Improve configuration and filesystem ergonomics.
- [ ] Identify game-side APIs that should be easier to extend.
- [ ] Add examples and documentation for new extension points.

### Milestone 3 — Investigate runtime modernization

- [ ] Map which desired features are implementable in this repository.
- [ ] Identify required engine-side source, binary interfaces, and third-party dependencies.
- [ ] Prototype one isolated modernization path before designing a larger rewrite.
- [ ] Document compatibility and migration requirements.

## Branch strategy

- `master`: clean upstream mirror of `ValveSoftware/source-sdk-2013`.
- `olive-dev`: integration branch for Source SDK Olive changes.
- `feature/*`: short-lived branches for individual changes, merged into `olive-dev` after review and testing.

Upstream changes should flow from Valve's `master` into `olive-dev`. Olive-specific work should not be pushed into the upstream-tracking branch.

## Compatibility and release policy

Until a compatibility policy is agreed, treat Source SDK 2013 behavior as the default. New features should be opt-in when that avoids breaking existing mods. Any unavoidable breaking change must be documented with its reason and migration path.

## Licensing

This repository retains Valve's original Source 1 SDK license and third-party notices. Contributions must preserve the applicable license terms. Do not remove or replace Valve's license or third-party notices, and do not assume this repository can be relicensed independently of those materials.

## Current status

The repository begins from Valve's upstream Source SDK 2013 baseline. This document is planning only; it does not claim that any of the modernization features above have been implemented.
