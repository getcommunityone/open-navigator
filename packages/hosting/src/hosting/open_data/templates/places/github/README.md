# US local government websites and public bodies

**Open tables of US local governments with a working website, and their councils, boards and commissions. No transcripts,
officials or residents.** Officials and local decisions are left out until they have been checked.

Found a dead link or a wrong website? You can fix it: see [CONTRIBUTING.md](CONTRIBUTING.md).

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
python -m open_data.build_release --source data --out releases/v2026.12 --version v2026.12 \
  --tables us_local_jurisdictions_portals us_local_governing_bodies
python -m open_data.validate_release releases/v2026.12
```

</details>

Data: CC BY 4.0 (`LICENSE-DATA`). Code: MIT (`LICENSE`).
