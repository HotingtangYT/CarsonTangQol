# CARSON TANG QOL (payload)

EuroScope plugin payload for HKvACC. The installer downloads a branch ZIP from this repo.

## Branches

| Branch | Use |
|--------|-----|
| `main` | Stable release (no login) |
| `beta` | Beta 2.0.0 — Voice PTT + `CarsonDebug.on` (tester+ only). Stable `main` stays 1.9.6. |
| `developer` | Debug marker build (tester+) |
| `event-*` | Optional event builds |

## beta contents

- `PushbackColour.dll` with Voice bridge
- `CarsonDebug.on` (enables `CarsonDebug.log`)
- `CarsonVoice/` companion (install via Voice bridge ON or `install.ps1`)
