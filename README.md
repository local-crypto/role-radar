# Role Radar — India SDE2 fork

This fork is being prepared for India-based SDE2 / Software Engineer II searches. It separates roles with explicitly disclosed annual CTC of at least ₹60 LPA (qualified) from relevant practice roles with lower or undisclosed compensation (interview_practice). Undisclosed salary is never treated as meeting the threshold.

## Safety / activation status

Scheduled runs are intentionally disabled. Do not enable a schedule until the owner's profile and dashboard destination are configured and a manual run has verified email delivery and data publication. This fork currently has no candidate resume/skills, no confirmed Pages destination, and no verified workflow run. The workflow no longer deploys to the upstream owner's dashboard.

## Email configuration

Set repository Actions secrets SENDER_EMAIL and GMAIL_APP_PASSWORD; set NOTIFY_EMAILS to a comma-separated list (currently defaults to vanshrana2012@gmail.com). The recipient parser trims duplicates. A valid sender account is still required to deliver mail.

## Local checks

    python3 -m unittest discover -s tests -v

Job discovery uses LinkedIn/Indeed via JobSpy with India location. Salary is inferred only from explicit INR/LPA/lakh/crore annual compensation in listing text; ambiguous or missing salary is classified as unverified and practice-only.
