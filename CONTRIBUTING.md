# Contributing to JobAgent

Start with the [local setup instructions](README.md#install-and-run) and the [code of conduct](CODE_OF_CONDUCT.md).

## Report a problem or suggest an improvement

For a security concern, follow the [private reporting instructions](SECURITY.md) before sharing any details.

Search [existing issues](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/issues) first. If you find a related report, add your example there. Otherwise use the [bug report or feature request form](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/issues/new/choose).

For an incorrect match, include the public job URL, source, expected result, selected work arrangements and a fictional profile that reproduces it. Remove private data from logs and screenshots.

## Make a change

[Fork and clone the repository](README.md#option-2--fork-and-clone-with-git). From your clone, create a branch with a descriptive name, for example `git switch -c fix/work-arrangements`. Keep changes focused and include a test when changing the matcher, data storage or feed parsing.

- Add public employer board identifiers to `COMPANIES` or discovery names to `CANDIDATES` in `boards.py`.
- Implement a feed in `sources.py`. Preserve the posting date, source link, full qualifications and stable job ID. Respect rate limits and attribution. Report incomplete results.
- Keep matching local and consistent across sources. Preserve the employer's location and work arrangement. The shared matcher checks remote eligibility from India, Indian on-site and hybrid roles, skills, numeric experience and posting age. Keep location-only postings distinct from confirmed office roles. Avoid title, location and category restrictions in fetch requests.
- Keep applications manual. Use public job feeds. Avoid scraping LinkedIn, Naukri and Indeed.
- Keep credentials, databases and resumes out of Git. Use synthetic profiles in tests.
- Keep dependencies light. Prefer the standard library and existing requirements.

## Run the checks

The tests use temporary databases and sample data. They run without a Telegram bot, an AI key or access to live job boards.

### macOS and Linux

```sh
.venv/bin/python -m unittest discover -s tests -v
```

### Windows

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

If you changed the dashboard, try the affected actions in a browser at desktop and mobile widths. With Node.js installed, you can check JavaScript syntax with `node --check static/app.js`.

## Open a pull request

Review `git status --short` and `git diff`. Stage only the intended files and check `git diff --cached` for personal data. Commit your work and push your branch to your fork with `git push -u origin HEAD`.

Open a pull request against `Iam-NishantChauhan/Job-Agent-CLI` on `main`. Explain the change, link related issues and describe the checks you ran. GitHub Actions runs the offline tests on Linux, macOS and Windows.
