# CARSON TANG QOL (payload)

EuroScope plugin payload for HKvACC. The installer downloads a branch ZIP from this repo.

## Branches

| Branch | Use |
|--------|-----|
| `main` | Stable release |
| `developer` | Same payload + `CarsonDebug.on` (writes CarsonDebug.log) |
| `event-*` | Optional event builds |

## Installer

Install downloads from GitHub. Blank / main = stable. `developer` = debug build.
If GitHub is down, the EXE falls back to embedded payload.
Account verification in Advanced is Not Supported Yet (INOP).

## Version check

`version.json` on `main` is the source of truth for latest version + installer download URL.
Installer reads:

`https://raw.githubusercontent.com/HotingtangYT/CarsonTangQol/main/version.json`
