# Contributing to JobAgent

Follow the [local setup instructions](README.md). Keep changes focused and include a test when changing the matcher, data storage or feed parsing.

- Add public employer board identifiers to `COMPANIES` or discovery names to `CANDIDATES` in `boards.py`.
- Implement a feed in `sources.py`. Preserve the posting date, source link, full qualifications and stable job ID. Respect rate limits and attribution. Report incomplete results.
- Keep matching local and consistent across sources. Use the shared matcher for remote eligibility from India, skills, numeric experience and posting age. Preserve explicit workplace and country restrictions. Avoid title, location and category restrictions in fetch requests.
- Keep applications manual. Use public job feeds. Avoid scraping LinkedIn, Naukri and Indeed.
- Keep credentials, databases and resumes out of Git. Use synthetic profiles in tests.
- Keep dependencies light. Prefer the standard library and existing requirements.

Before submitting a change, run `python -m py_compile app.py boards.py matching.py sources.py storage.py sync_jobs.py` and `python -m unittest discover -s tests -v`.
