# US local government portals, officials and actions

**Open tables of local government places, meeting portals, officials and decisions, with a link to each official record.
No transcripts.**

Found a dead link or a missing decision? You can fix it: see [CONTRIBUTING.md](CONTRIBUTING.md).

For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.

| Folder | What is in it |
|---|---|
| `data/` | The tables as CSV, one file each. Edit these. |
| `open_data/` | The schemas, build script and release check |
| `releases/` | Not in git: built files are attached to each GitHub release |

<details>
<summary>Build and check a release yourself</summary>

```bash
pip install -r requirements.txt
python -m open_data.build_release --source data --out releases/v2026.12 --version v2026.12
python -m open_data.validate_release releases/v2026.12
```

</details>

Data: CC BY 4.0 (`LICENSE-DATA`). Code: MIT (`LICENSE`).
