# Role Radar — India SDE2 + Global Practice Alerts

Role Radar sends two distinct email streams:

- **Qualified India SDE2 roles:** software/SDE2-title jobs in India with disclosed compensation whose minimum is at least ₹60 LPA annualized.
- **Interview practice roles:** SDE2-title jobs anywhere worldwide at a company with evidence of startup/early-stage status or at most 500 employees, whose disclosed annualized INR-equivalent salary range overlaps ₹30–60 LPA.

Foreign compensation is converted using Frankfurter daily reference FX rates. If salary, currency conversion, or company-size evidence is missing, the listing is excluded rather than guessed. The worldwide search currently uses JobSpy's LinkedIn search endpoint with a Worldwide location query; availability and source coverage can vary or be rate-limited. FX conversions are estimates, not an employer's guaranteed CTC.

## Private runtime data

Code remains in the public `local-crypto/role-radar` repository. Job listings, the personalized candidate profile, email-seen state, scoring caches, and crawl caches are stored only in the separate private repository [local-crypto/role-radar-data](https://github.com/local-crypto/role-radar-data). The workflow restores state from that private repository and writes it back there; it no longer commits job data to the public code repository or generates a dashboard.

To grant the public workflow access, create a fine-grained PAT with access limited to `local-crypto/role-radar-data` and **Contents: Read and write**, then add it as the `PRIVATE_DATA_REPO_TOKEN` Actions secret in `local-crypto/role-radar`. Never commit or paste the token. The sender secrets remain `SENDER_EMAIL`, `GMAIL_APP_PASSWORD`, and `NOTIFY_EMAILS`; the initial recipient is `vanshrana2012@gmail.com`.

The scheduled trigger is paused until the private token is installed and a manual workflow run succeeds. Then enable the schedule in `.github/workflows/crawl.yml`.

## Privacy caveat

Removing data from the latest public commit does **not** erase prior public Git history, existing clones, or copies. Previously committed listing snapshots and generated dashboard data remain visible in older public commits unless Git history is deliberately rewritten; history rewriting is a separate disruptive operation and cannot revoke copies already made.

## Checks

Run unit tests with:

    python3 -m unittest discover -s tests -v
