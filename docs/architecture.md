# Architecture

| Package | Job | May import |
|---|---|---|
| `ui` | Show things, ask things, run menus | - |
| `menus` | Which options exist and what they call | `ui`, `modules` |
| `modules` | Guide the user through a task | `ui`, `services`, `core`, `storage` |
| `services` | Coordinate a job; never prints or asks | `core`, `tools`, `storage` |
| `core` | Block list rules and profile format | - |
| `tools` | Talk to the iPhone and Windows USB | `core` |
| `storage` | `dust.json` and the supervision key | `core` |

Any package may import its own files and `config`. `__main__` may import `ui`, `menus`,
`modules` and `services`. `tests/unit/test_architecture.py` enforces this table.

- **Errors:** tools and storage raise, services pass it on or raise `DeviceError`, modules explain it.
- **USB attachment:** owned by `services/connection.py`; `__main__` releases it when Dust ends.
- **Saved state:** `blocklist` in `.dust/dust.json` (repository root, not in git) is what the user *chose*. `on_phone` is the list the
  phone last confirmed, since a phone can't report which apps are blocked. `pending_push` is true
  while it differs from what's on the phone. `profile_version` only goes up after the phone
  confirms the profile. Set `DUST_HOME` to keep the data somewhere else.
