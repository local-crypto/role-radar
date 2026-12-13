# Role Radar — India SDE2 + Global Interview-Practice Alerts

Role Radar is a scheduled GitHub Actions job crawler that sends two separate Gmail alert streams:

1. **India SDE2 opportunities:** SDE2 / Software Engineer II / related mid-level or senior software-engineering titles located in India, with a disclosed salary whose **minimum** is at least ₹60 lakh per year (₹60 LPA).
2. **Global interview-practice opportunities:** relevant software-engineering roles worldwide at a company with evidence of startup/early-stage status or no more than 500 employees, where the disclosed annualized salary range overlaps ₹30–60 LPA.

The second stream is for interview practice; it is not evidence that a role meets the India ₹60 LPA target. Salary that is missing, unparseable, or cannot be converted is excluded rather than guessed. Foreign salaries are annualized and converted to INR using Frankfurter's latest daily reference rates. Those conversions are estimates, not an employer's guaranteed Indian CTC.

## How collection and classification work

- The workflow searches **LinkedIn and Indeed** for India queries (`SDE 2`, `Software Engineer II`, `Software Development Engineer II`, and `Backend Engineer II`). It searches **LinkedIn and Glassdoor** for worldwide practice roles (`SDE 2`, `Software Engineer II`, and `Backend Engineer II`). JobSpy requests up to 50 results per query from the last 168 hours. Search coverage varies; providers can rate-limit or change their interfaces.
- Listings need a usable job URL and a relevant engineering title; internships, working-student and thesis roles are excluded.
- The policy classifies a role as `qualified` only when the location is recognized as India and the disclosed annualized minimum is at least ₹60 LPA.
- A role is `interview_practice` when its salary range overlaps ₹30–60 LPA and the listing provides evidence of a small/startup company: reported employee count at most 500, or an explicit startup/seed/Series A–C/early-stage description. Unknown salary, unknown currency/FX, or unknown company-size evidence fails closed and is not included.
- Qualified and practice roles are emailed separately. Hourly alerts send only newly seen listings after successful email delivery. Daily reports summarize the respective category's jobs from the previous 24 hours.

## Email setup and filtering

Email is sent over Gmail SMTP SSL (`smtp.gmail.com:465`) by the account in `SENDER_EMAIL`. Use that account's Google App Password as `GMAIL_APP_PASSWORD`; never commit either secret. The required GitHub Actions repository secrets are:

| Secret | Value |
| --- | --- |
| `SENDER_EMAIL` | Gmail address used to send the alerts |
| `GMAIL_APP_PASSWORD` | App Password for that sender account |
| `NOTIFY_EMAILS` | Comma-separated recipient addresses; currently `vanshrana2012@gmail.com` |

The `NOTIFY_EMAILS` secret accepts multiple addresses separated by commas. Optional `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, and `GROQ_API_KEY` enable LLM fit scoring; they are not required to send email, and the code falls back to rule-based scoring when no provider is available. A missing or invalid Gmail sender/password prevents delivery; check the Actions log for the actual result.

For a Gmail filter, replace `your-sender@gmail.com` with the value of `SENDER_EMAIL`, then search:

```text
from:your-sender@gmail.com to:vanshrana2012@gmail.com {subject:"new India SDE2 jobs" subject:"new interview practice roles 30-60 LPA" subject:"Daily India SDE2 report" subject:"Daily interview practice report"}
```

Choose **Show search options → Create filter** and apply a label such as **Role Radar**. If recipients change, update the `to:` search term accordingly.

## Private runtime data

The code is in the public [`local-crypto/role-radar`](https://github.com/local-crypto/role-radar) repository. Runtime listings, the candidate profile, seen-email state, score data, and crawl/description caches are restored from and saved to the separate private [`local-crypto/role-radar-data`](https://github.com/local-crypto/role-radar-data) repository. The workflow does not commit these runtime JSON files to the public code repository and does not publish a dashboard.

The public workflow needs a fine-grained GitHub PAT limited to `local-crypto/role-radar-data` with **Contents: Read and write**. Store it as the `PRIVATE_DATA_REPO_TOKEN` Actions secret in `local-crypto/role-radar`. The workflow fails early if it is absent or cannot check out the private repository. Do not paste the token into chat or commit it.

Runtime files include `crawled_jobs.json`, `linkedin_jobs.json`, `seen_jobs.json`, `practice_seen.json`, `candidate_profile.json`, `score_cache.json`, `score_notes.json`, `daily_sent.json`, `crawl_cache.json`, and `description_cache.json`. These are ignored by `.gitignore` in this public code checkout.

**History caveat:** moving current runtime state to a private repository does not erase data committed in older public commits, clones, or third-party copies. Rewriting public Git history is a separate disruptive operation and cannot revoke copies already made.

## Schedule and operation

The schedule in `.github/workflows/crawl.yml` is enabled and runs at minute 19 UTC during hours 06–19, plus 22 UTC (15 scheduled runs per day; GitHub cron uses UTC and does not adjust for daylight saving time). A separate daily-if-due check aims to send daily summaries at **20:30 Europe/Amsterdam**; the actual run can be later depending on the UTC schedule and daylight-saving offset.

A manual check can be started from **GitHub → `local-crypto/role-radar` → Actions → “Role Radar India SDE2 + Global Practice Alerts” → Run workflow**. The optional `daily` input sends daily summaries immediately when set to `true`. Review the run's crawl, email, and private-data persistence steps. Do not treat a completed crawl as proof of email delivery unless the logs confirm `Email sent`.

## Candidate profile and ranking

Fit scoring uses `candidate_profile.json` restored from the private data repository. If that file has no profile, the code uses a generic backend/SDE2 profile. LLM scoring is optional; without a working provider it uses its rule-based fallback. Review the private profile contents if accurate personalization matters; the code repository does not contain that private file.

## Tests

Run unit tests from the repository root:

```sh
python3 -m unittest discover -s tests -v
```
