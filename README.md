# Role Radar — India SDE2 fork

This fork is being prepared for India-based SDE2 / Software Engineer II searches. It separates roles with explicitly disclosed annual CTC of at least ₹60 LPA (qualified) from relevant practice roles with lower or undisclosed compensation (interview_practice). Undisclosed salary is never treated as meeting the threshold.

## Safety / activation status

Scheduled runs are intentionally disabled until a manual run verifies email delivery. This workflow does not publish or rebuild a dashboard. Job data files are committed to this public repository, so assume collected job data is public.

## Email configuration

Set repository Actions secrets SENDER_EMAIL, GMAIL_APP_PASSWORD, and NOTIFY_EMAILS. Use `vanshrana2012@gmail.com` as the initial NOTIFY_EMAILS value; additional recipients can be comma-separated later. The recipient parser trims duplicates. AI provider keys are optional; scoring falls back to rule-based scoring when no provider key is configured.

## Local checks

    python3 -m unittest discover -s tests -v

Job discovery uses LinkedIn/Indeed via JobSpy with India location. Salary is inferred only from explicit INR/LPA/lakh/crore annual compensation in listing text; ambiguous or missing salary is classified as unverified and practice-only.
