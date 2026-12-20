# JobAgent

[![Tests](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/actions/workflows/tests.yml)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](#install-and-run)
[![MIT license](https://img.shields.io/badge/license-MIT-247460)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/Iam-NishantChauhan/Job-Agent-CLI?label=release)](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/releases/latest)

**Find on-site and hybrid jobs in India, plus remote jobs you can do from India.** JobAgent checks public job boards, ranks openings by your skills and tracks the jobs you've reviewed. It runs on your computer and opens in your browser. You submit applications on the employer's site.

[Download ZIP](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/archive/refs/heads/main.zip) · [Install and run](#install-and-run) · [Fork on GitHub](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/fork) · [Troubleshooting](#troubleshooting) · [Contribute](CONTRIBUTING.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/dashboard.png">
  <img src="docs/jobagent.gif" alt="A job seeker reviews remote, hybrid and on-site listings in India, then skips and restores a match.">
</picture>

*Demo with fictional jobs and skills. [View a still screenshot](docs/dashboard.png).*

- Enter your skills or import a resume. Choose [work arrangements](#work-arrangements), your experience and how far back to search.
- Check new matches on demand or once a day. Telegram notifications are optional.
- Review each source's results and see why listings were excluded.

## 🚀 Introducing JobAgent Pro

JobAgent Pro is now live on the Agensi marketplace and **free during the launch period**.

Ask your AI agent to find jobs that match your resume. JobAgent Pro ranks openings by shared skills, highlights skill gaps for each role and lets you track applications locally.

[![Try JobAgent Pro on Agensi](https://img.shields.io/badge/Agensi-Try_JobAgent_Pro-247460?style=for-the-badge&labelColor=183A35)](https://agensi.io/skills/jobagent-pro-india-job-search-resume-matching)

The original **JobAgent CLI** remains free and open-source under the [MIT License](LICENSE).

## Get a copy

Choose **one** of the following paths. Both give you the same dashboard. We recommend [Python 3.12 or newer](https://www.python.org/downloads/). You also need a browser and internet access to install packages and fetch jobs. Telegram and AI features are optional.

### Option 1 · Download and extract the ZIP

Use this path to run JobAgent without installing Git.

1. [Download the main branch](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/archive/refs/heads/main.zip) or open the [repository](https://github.com/Iam-NishantChauhan/Job-Agent-CLI) and choose **Code → Download ZIP**. For a specific version, choose **Source code (zip)** under [Releases](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/releases).
2. On **Windows**, right-click the ZIP and select **Extract All**. On **macOS**, double-click the ZIP. On **Linux**, open it in your archive manager and select **Extract**.
3. Open the extracted folder. GitHub usually calls it `Job-Agent-CLI-main`. If someone sent you `JobAgent.zip`, look for the `JobAgent` folder. Go inside until you see `app.py` and `requirements.txt` together.
4. Open a terminal in that folder. On Windows you can type `powershell` in the File Explorer address bar and press Enter. On macOS or Linux, open Terminal, type `cd ` with a space, drag the folder into the terminal and press Enter.
5. Continue to [Install and run](#install-and-run). Keep the extracted folder between sessions.

### Option 2 · Fork and clone with Git

Choose this path to keep your own copy on GitHub, make changes or contribute. You'll need a GitHub account and [Git](https://git-scm.com/downloads).

1. Sign in and [fork JobAgent](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/fork). Choose your account as the owner, keep the repository name and select **Create fork**. See [GitHub's fork guide](https://docs.github.com/en/pull-requests/how-tos/work-with-forks/fork-a-repo) for the full workflow.
2. Open a terminal and replace `YOUR-USERNAME` below with your GitHub username. If you renamed your fork, use its new name in the first two commands.

```sh
git clone https://github.com/YOUR-USERNAME/Job-Agent-CLI.git
cd Job-Agent-CLI
git remote add upstream https://github.com/Iam-NishantChauhan/Job-Agent-CLI.git
```

`origin` points to your fork. `upstream` points to the original project so you can [get updates later](#update-your-copy). Run the following setup in the same terminal.

## Install and run

Use the commands for your operating system in the folder containing `app.py`. Run each line separately. These commands use the virtual environment directly, so you can skip activation.

### macOS and Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

### Windows PowerShell or Command Prompt

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### Open the dashboard

Visit **[http://localhost:5001](http://localhost:5001)** in your browser on the same computer. Keep the terminal open while JobAgent runs. Each installation creates its own `agent.db` with one local profile.

Press **Ctrl+C** in the terminal to stop the server. Next time, open a terminal in the same folder and run just the last command for your system. If you already have an activated environment with the dependencies installed, `python app.py` also works.

## Find jobs

1. Open **Profile**. Enter skills separated by commas or upload a text-based PDF, DOCX or TXT. Review the detected skills and years before saving. You can add any skill manually.
2. Enter your experience and how many days of postings to include. Leave **All of the above** selected or choose any combination of work arrangements. **Save & fetch jobs** recalculates existing matches and starts a background fetch.
3. **Matches** ranks postings by the number of distinct skills in common, then by posting time. **Newest first** changes only the order. Search covers all pages of each tab.
4. **View job** opens the original listing. **Applied** records an application you've already submitted. **Skip** moves a listing to **Skipped**. **Restore** returns it to the matches list if it still qualifies. Reviewed jobs stay in their tabs even after the posting window ends.
5. Open **Sources** for a breakdown of completed, incomplete and unavailable sources. Add a supported board by name or careers URL. **Discover companies** looks for more boards using a built-in list of names and can take several minutes.

Use the pause button in the lower-right corner of the landscape to stop the animation. The browser remembers this choice. JobAgent also respects your device's **Reduce Motion** preference.

### Work arrangements

Open **Profile → Work arrangements** to choose one or more options. The same choices apply to Matches, manual and scheduled fetches, page refreshes and Telegram alerts.

| Option | Which jobs appear |
| --- | --- |
| Remote worldwide | Remote roles open worldwide with no restriction excluding India. |
| Remote in India | Remote roles that explicitly include India, an Indian location or India in a list of eligible countries. |
| On-site in India | Jobs requiring office attendance at an Indian location, such as an on-site role in Hyderabad. |
| Hybrid in India | Jobs combining remote work and office attendance in India, such as a hybrid role in Bengaluru. |
| **All of the above** | All four options, plus jobs with a clear Indian location and no stated arrangement. These are labeled **Work mode unspecified**. |

**Upgrading from v1.0.0?** Existing profiles start with all modes enabled. For the previous remote-only search, select just **Remote worldwide** and **Remote in India**, then save. Applied and skipped jobs keep their history when preferences change.

### Matching

- A job needs **one skill** from your profile in its title, description or supplied skill tags. Manual entries and resume imports treat Node, Node.js, NodeJS and Node JS as one skill, including in combinations like Node+React.
- A numeric minimum above your experience excludes a job. A range such as 3–5 years uses 3 as the minimum. Missing experience requirements pass. Numeric extraction is heuristic and primarily handles English.
- The publication or creation date must fall within the last N × 24 hours. Some boards supply only an update time or a calendar date. Missing dates are reported separately. Expired posts and unusable links are excluded.
- A bare “Remote” or “APAC” label is insufficient. JobAgent checks the listing for evidence that you can work from India. Overseas-only offices and remote roles with restrictions excluding India are hidden. Job titles, company type and salary do not filter out roles.
- Pakistan listings are hidden across all tabs, including multi-country postings that list Pakistan. Other application history stays available. Existing matches are checked again when the updated app starts.
- The matcher uses the published location, title and English description. Job boards sometimes omit restrictions or use ambiguous language. Verify the original listing before applying.

### Refresh

- **Fetch jobs** starts a run immediately. Tabs share a running fetch.
- Opening or refreshing the page starts a fetch when the previous results are at least 15 minutes old.
- While `python app.py` runs, the scheduler checks once daily at 07:00 local time by default. If started later, it catches up. A recent or active run counts for that day.
- Results appear as boards respond. The first run can take several minutes. Some boards need a separate request per job. Details are cached locally for 24 hours and the Remotive feed for six hours. We Work Remotely uses the feed’s cache interval.

## Coverage and limitations

Company integrations include Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Rippling, Gem, Workable, Recruitee and Kula. A Workday careers link identifies the correct tenant and site.

Shared feeds include [JobsForce India](https://jobsforceindia.com/developers), [Hacker News hiring threads](https://news.ycombinator.com/submitted?id=whoishiring), [We Work Remotely](https://weworkremotely.com/remote-job-rss-feed), [Remotive](https://github.com/remotive-com/remote-jobs-api), [Remote OK](https://remoteok.com/api), [Jobicy](https://jobicy.com/jobs-rss-feed), [Himalayas](https://himalayas.app/api) and [Arbeitnow](https://www.arbeitnow.com/api/job-board-api).

Coverage depends on tracked employers and public feeds. There is no universal job index. Some services delay publication, limit pages or block requests. JobsForce India exposes up to 200 results for an unfiltered query. A failed source does not erase previously cached matches from that source. The same vacancy can appear under different IDs on different boards. LinkedIn, Naukri, Indeed and private or unsupported careers sites are outside current coverage.

## Optional settings

The default dashboard works without a configuration file. To change settings, make a copy of `.env.example` named `.env` beside `app.py`. If you already have a `.env`, edit that file directly. Restart JobAgent after saving changes.

| Terminal | Create the file once |
| --- | --- |
| macOS or Linux | `cp .env.example .env` |
| Windows PowerShell | `Copy-Item .env.example .env` |
| Windows Command Prompt | `copy .env.example .env` |

### Set up your own Telegram alerts

Each person uses their own bot and chat. Leave the two Telegram fields empty to keep notifications off.

1. Follow [Telegram's bot setup guide](https://core.telegram.org/bots/tutorial) to create a bot with **@BotFather** using `/newbot`. Save its token as `TELEGRAM_TOKEN` in your private `.env`.
2. Open a private chat with your new bot and send `/start`.
3. Get the numeric `message.chat.id` for your message from the bot's [getUpdates](https://core.telegram.org/bots/api#getupdates) response. Set `TELEGRAM_CHAT` to that number. Keep your token and chat ID out of screenshots and shared files.
4. Restart JobAgent. Click the bell, then **Test Telegram**. Confirm the test reached your own chat. Future fetches send up to ten of the strongest new matches.

### Schedule and resume tailoring

- Set `DAILY_HOUR` to a local clock hour from 0 to 23. The computer must be awake with the app running for scheduled checks.
- **Tailor resume** generates a local prompt you can copy. If you configure `ANTHROPIC_API_KEY`, the dashboard asks before sending the resume and posting to Anthropic. You can set `CLAUDE_MODEL` to a model available to your account.

## Privacy and sharing

JobAgent is a single-user app with no login. Keep it on localhost. Job searches match skills locally. Opening an external listing takes you to the provider. Your profile, extracted resume text and job history live in `agent.db`. You can set `JOBAGENT_DB` in your shell before starting the app to select another database.

Share the repository link or GitHub's **Download ZIP** link. Zipping your working folder by hand can include personal data. The project [ignores](https://docs.github.com/en/get-started/git-basics/ignoring-files) `.env`, `agent.db` and the virtual environments. Keep `.env.example` blank for credentials, store resume files outside the project and review `git status --short` before committing.

## Update your copy

First stop the server with **Ctrl+C**. Back up `agent.db` and your private `.env` outside the project. JobAgent upgrades the database on startup.

- **ZIP users** can [download the latest version](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/archive/refs/heads/main.zip), extract it into a new folder and copy the backed-up `agent.db` and `.env` beside the new `app.py`. Repeat [Install and run](#install-and-run) to create a fresh environment.
- **Fork users** can save any local changes, then run the following commands from their clone. If Git reports that the branches have diverged, review your changes before merging. After syncing, repeat the install and start commands for your system using your existing environment.

```sh
git switch main
git fetch upstream
git merge --ff-only upstream/main
git push origin main
```

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `python: command not found` | Use `python3` on macOS or Linux and `py` on Windows to create the environment. Run the app with the full command from [Install and run](#install-and-run). |
| Missing module or missing virtual environment | Check that you're in the folder containing `requirements.txt`. Run the setup commands there. Recreate the environment if you moved the folder. |
| Port 5001 is in use | Check [localhost:5001](http://localhost:5001). If an old copy is running, stop it with **Ctrl+C** in its terminal before starting the new version. |
| The old dashboard still appears | Restart the server from the updated folder, then hard-refresh with **Cmd+Shift+R** on macOS or **Ctrl+Shift+R** on Windows and Linux. |
| No jobs appear | Save at least one skill, give the fetch time to finish and open **Sources** for errors. Check work arrangements, experience and the posting window. |

## Roadmap

These are ideas for future releases. [Suggest a feature](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/issues/new?template=feature_request.yml) or share a public example to help prioritize them.

- Group duplicate openings from different boards while keeping every source link.
- Show which phrase in the listing identified the work arrangement and eligible location.
- Expand coverage with additional public startup career boards.
- Let users export their application history as a CSV file.

## Development

The Flask routes are in `app.py`, the dashboard in `templates/` and `static/`, the matching rules in `matching.py` and `eligibility.py`, and the job sources in `boards.py` and `sources.py`. Background runs live in `sync_jobs.py` and database operations in `storage.py`.

[Report a bug](https://github.com/Iam-NishantChauhan/Job-Agent-CLI/issues/new?template=bug_report.yml) or read [Contributing](CONTRIBUTING.md) to run the offline tests and add a source. Use fictional examples in public reports and follow the [code of conduct](CODE_OF_CONDUCT.md).

## License

JobAgent is available under the [MIT License](LICENSE). Copyright © 2026 Nishant Chauhan.
