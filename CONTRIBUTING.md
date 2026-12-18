# Contributing to CommunityOne Navigator

Thank you for your interest in contributing to the CommunityOne Navigator project!
 
## How to Contribute

### Reporting Bugs

If you find a bug, please open an issue with:
- A clear description of the problem
- Steps to reproduce
- Expected vs actual behavior
- Your environment (OS, Python version, etc.)

### Suggesting Features

Feature requests are welcome! Please:
- Check if the feature has already been requested
- Clearly describe the feature and its use case
- Explain how it would benefit advocacy groups

### Development Setup

Follow the [Quick Start Guide](web_docs/docs/quickstart.md) to get the three
services running locally. Pick the path for your OS:

- **macOS / Linux:** `./install.sh`, then `./start-all.sh` (see
  [Option 1](web_docs/docs/quickstart.md#option-1-start-everything-at-once-recommended)).
- **Windows:** `.\install.ps1`, then `.\start-all.ps1` (see
  [Option 4: Windows (PowerShell)](web_docs/docs/quickstart.md#option-4-windows-powershell)).

> **Heads-up — don't run `uv sync` to install the backend.** The root
> `pyproject.toml` is a uv *workspace*; `uv sync` installs only the `packages/*`
> libraries and skips the top-level `requirements.txt`, so the dev tools
> (`pytest`/`black`/`ruff`) and runtime deps like `yt-dlp` go missing. Install with
> `install.sh` / `install.ps1` / `pip install -r requirements.txt` instead.

### Code Contributions

> **Developing on Windows?** The `Makefile` / `install.sh` flow is Unix-oriented — see [Developing on Windows](web_docs/docs/development/developing-on-windows.md) for `uv`-workspace setup and test-running notes.

#### Join before you code (required for outside contributors)

We are a small 501(c)(3). **We do not accept unsolicited pull requests from public forks**, and we do not grant repository write access to strangers who open a PR cold.

**How to join:**

1. Sign up on our [DemocracyLab project](https://www.democracylab.org/projects/1951) and apply for a volunteer role there.
2. After you are accepted, pick a first task with the maintainer ([volunteer guide](web_docs/docs/volunteers.md), or comment on the role issue they point you to).
3. Then follow [AGENTS.md](AGENTS.md) (“Issues first”): every change starts from a logged GitHub issue with the four parts (Problem, Done when, Contract, Read first). Comment on the issue with your branch name before pushing.

Someone with write access will invite you onto an org branch (or confirm your approach) **after** that signup path. Unsolicited fork PRs are closed with a polite pointer back here and to DemocracyLab. We will not squash-merge them.

#### If you already have write access (org member or invited collaborator)

1. **Create a feature branch on this repository** (not a silent fork→merge):
   ```bash
   git checkout -b fix/<issue-number>-short-slug
   ```
   Branch names follow AGENTS.md: `<type>/<issue>-<slug>`.

2. **Make your changes**
   - Follow the existing code style
   - Add tests for new functionality
   - Update documentation as needed

3. **Run tests**
   ```bash
   pytest
   black .
   ruff check .
   ```

4. **Commit your changes** (Conventional Commits)
   ```bash
   git commit -m "fix(scope): description"
   ```

5. **Push and open a pull request** that says `Closes #<issue>`
   ```bash
   git push -u origin fix/<issue-number>-short-slug
   ```

## Code Style

- Follow PEP 8 guidelines
- Use type hints
- Write docstrings for all public functions
- Keep functions focused and single-purpose
- Use meaningful variable names

## Code of Conduct

This project values respectful, inclusive collaboration. We align with the principles of:
- **Open States Code of Conduct**: https://docs.openstates.org/code-of-conduct/
- Be respectful and professional
- Welcome diverse perspectives
- Focus on what's best for the community
- Show empathy towards other contributors

## Contributing to Upstream Projects

We use data and patterns from several open source civic tech projects. When contributing scraper patterns or improvements back to upstream projects like **OpenStates**, please:

1. **Follow their standards**: https://github.com/openstates/openstates-scrapers
2. **Reference their documentation**: https://docs.openstates.org/contributing/local-database/
3. **Respect their Code of Conduct**: https://docs.openstates.org/code-of-conduct/
4. **Test locally** before submitting pull requests
5. **Document data sources** used in scraper development

## Testing

All new features should include tests. Run the test suite with:

```bash
pytest tests/ -v
```

## Documentation

Update relevant documentation when:
- Adding new features
- Changing API endpoints
- Modifying configuration options
- Adding new dependencies

## Questions?

Join via [DemocracyLab](https://www.democracylab.org/projects/1951), open a GitHub issue after you are accepted, or email the maintainers from the contact link on [communityone.com](https://www.communityone.com).

Thank you for helping build transparent local government data.
