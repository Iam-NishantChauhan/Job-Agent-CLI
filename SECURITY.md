# Reporting a security concern

Keep security details out of public issues and pull requests. This includes steps that expose private data, real resumes, Telegram tokens, chat IDs, API keys, database files and unredacted logs.

## Request a private conversation

Open [JobAgent's Security tab](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/security). If GitHub offers **Report a vulnerability**, use that private form.

If the form is unavailable, [request a security contact](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/issues/new?title=Security%20contact%20request&body=How%20can%20I%20contact%20the%20maintainer%20privately%3F). This creates a **public** issue. Ask only how to reach the maintainer privately and wait for a private channel before sharing any details. See [GitHub's private reporting guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).

## What to include privately

- The JobAgent release or commit, Python version and operating system.
- The affected feature and what could happen to a user.
- Minimal steps using fictional data on your own local installation.

## Protect your local data

JobAgent is designed for one user on localhost. Keep the server off the public internet. Store `.env`, `agent.db`, backups and resume files privately. If a credential was exposed, revoke it with the provider, replace it in your local configuration and restart JobAgent.
