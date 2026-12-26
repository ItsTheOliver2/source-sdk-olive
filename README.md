# Source SDK Olive

<p align="center">
  <img src="assets/branding/olive-source-icon.svg" alt="Olive Source icon" width="128" />
  <br />
  <img src="assets/branding/olive-source-logo.svg" alt="Olive Source wordmark" width="456" />
</p>

**Source SDK Olive** is a modernization-focused fork of [Valve's Source SDK 2013](https://github.com/ValveSoftware/source-sdk-2013).

The goal is to improve the SDK's build system, developer experience, maintainability, and game-side systems while preserving compatibility with existing Source 2013 mods wherever practical.

> **Scope:** This repository contains Source SDK game code and SDK-facing components, not the complete proprietary Source engine runtime. Changes to the renderer, engine core, or a full 64-bit runtime may require engine source and compatible binaries that are not included here. See [ROADMAP.md](ROADMAP.md).

## Branches

- `master` — upstream-tracking baseline; keep it close to Valve's repository.
- `olive-dev` — Source SDK Olive development and integration branch.

For Olive development:

```bash
git clone https://github.com/ItsTheOliver2/source-sdk-olive.git
cd source-sdk-olive
git switch olive-dev
```

## Games included

This fork includes game code for:

- **Half-Life 2**
- **Half-Life 2: Deathmatch**
- **Team Fortress 2**

**Feature branch:** Portal (2007) and **Counter-Strike: Source (CS:S)** integration are available on the [portal-singleplayer branch](https://github.com/ItsTheOliver2/source-sdk-olive/tree/portal-singleplayer).

### In development

- **Portal (2007):** The Portal integration is on the portal-singleplayer feature branch. Portal's original game content is not bundled; an installed copy of Portal is required to test the integration.
- **Half-Life: Source:** Initial game-code integration is underway on the [portal-singleplayer feature branch](https://github.com/ItsTheOliver2/source-sdk-olive/tree/portal-singleplayer). Build-system integration and compilation are still pending; this is not yet a working, verified game target.

### Planned games
We plan to support **Portal 2**, **Day of Defeat: Source**, **Alien Swarm**, and even more through your contributions!
(note: alien swarm and portal 2 will be in a separate repository)

## Build instructions

The current build process follows the upstream Source SDK 2013 workflow. Modernization work should preserve a reproducible baseline before changing it.

### Windows

Requirements:
- Source SDK 2013 Multiplayer installed via Steam
- Visual Studio 2022 with the **Desktop development with C++** workload
- MSVC v143 x64/x86 build tools and a Windows 10/11 SDK
- Python 3.13 or later

From `src`, run:

```bat
createallprojects.bat
```

Open the generated `everything.sln` in Visual Studio and build the solution.

### Linux

Requirements:
- Source SDK 2013 Multiplayer installed via Steam
- Podman

From `src`, run:

```bash
./buildallprojects
```

This builds SDK projects against the Steam Runtime. From `game`, launch a built mod using its launcher, for example `./mod_tf`.

Mods distributed on Steam must be built against the Steam Runtime.

## Status

This fork currently starts from the upstream Source SDK 2013 baseline. The roadmap is a plan, not a claim that the listed features have already been implemented.

## Contributing

See [CONTRIBUTING](CONTRIBUTING). Work from `olive-dev` or a feature branch based on it; do not put Olive-specific changes directly on `master`.

## License

This project retains Valve's [SOURCE 1 SDK LICENSE](LICENSE) and the included third-party legal notices. The SDK may only be used and distributed under the terms of that license. Preserve all applicable copyright notices and third-party license terms.
