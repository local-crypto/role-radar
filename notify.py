#!/usr/bin/env python3
"""
Score jobs via an LLM (llm_score.py: Claude if funded, else free Gemini/Groq), detect new ones, send emails.

Modes:
  python notify.py            -- email new jobs found since last run (runs every hour)
  python notify.py --daily    -- email full 24h summary report now (manual)
  python notify.py --daily-if-due -- send the 24h report once a day at 20:30 Amsterdam time:
                                     a run between 19:45 and 20:30 waits for 20:30, a later run
                                     the same evening sends it if it has not gone out yet
"""
import html, json, os, sys, smtplib, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
JOBS_FILE     = os.path.join(BASE_DIR, 'crawled_jobs.json')
LINKEDIN_FILE = os.path.join(BASE_DIR, 'linkedin_jobs.json')
SEEN_FILE     = os.path.join(BASE_DIR, 'seen_jobs.json')
SCORE_FILE    = os.path.join(BASE_DIR, 'score_cache.json')
NOTES_FILE    = os.path.join(BASE_DIR, 'score_notes.json')   # url -> {fit, gap, by}; marks AI-scored jobs
DAILY_FILE     = os.path.join(BASE_DIR, 'daily_sent.json')
PRACTICE_SEEN_FILE = os.path.join(BASE_DIR, 'practice_seen.json')   # {last: YYYY-MM-DD, Amsterdam date}
DAILY_AT       = (20, 30)                                    # Amsterdam local time, DST-aware
BACKFILL_LIMIT = int(os.environ.get('BACKFILL_LIMIT', '20'))
BACKFILL_SECONDS = 240

sys.path.insert(0, BASE_DIR)
import llm_score
from job_policy import classify_job

SENDER_EMAIL  = os.environ.get('SENDER_EMAIL', '').strip()
# Comma-separated so additional inboxes can be added later. Never fall back to the original owner's inbox.
def parse_recipients(value):
    """Parse a comma-separated inbox list, trimming blanks and duplicates."""
    return list(dict.fromkeys(e.strip() for e in value.split(',') if e.strip()))


# An empty GitHub Actions secret is still present in the environment; treat it as unset.
NOTIFY_EMAILS = os.environ.get('NOTIFY_EMAILS', '').strip()
if not NOTIFY_EMAILS:
    # Keep legacy secrets usable during migration; the plural setting wins when populated.
    NOTIFY_EMAILS = ','.join(filter(None, [
        os.environ.get('NOTIFY_EMAIL', ''), os.environ.get('NOTIFY_EMAIL_EXTRA', '')
    ])) or 'vanshrana2012@gmail.com'
RECIPIENTS = parse_recipients(NOTIFY_EMAILS)
GMAIL_PASS    = os.environ.get('GMAIL_APP_PASSWORD', '')
DASHBOARD_URL = os.environ.get('DASHBOARD_URL', '').strip()
ANTHROPIC_KEY = os.environ.get('ANTHROPIC_API_KEY', '')

# ── Score cache ────────────────────────────────────────────────────────────────

_score_cache: dict = {}
_score_notes: dict = {}
_score_cache_lock = threading.Lock()

def _load_json(path):
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def _load_score_cache():
    global _score_cache, _score_notes
    _score_cache = _load_json(SCORE_FILE)
    _score_notes = _load_json(NOTES_FILE)

def _save_score_cache():
    with _score_cache_lock:
        with open(SCORE_FILE, 'w') as f:
            json.dump(_score_cache, f, indent=2)
        with open(NOTES_FILE, 'w') as f:
            json.dump(_score_notes, f, indent=1, ensure_ascii=False)

# ── Rule-based fallback ────────────────────────────────────────────────────────

CANDIDATE_SKILLS = []  # Populate only after the candidate shares their skills/resume.

ROLE_MAP = {
    'senior software engineer': 30,
    'senior java':              30,
    'senior backend engineer':  28,
    'senior platform engineer': 28,
    'ai engineer':              26,
    'java engineer':            22,
    'software engineer':        20,
    'backend engineer':         18,
    'platform engineer':        18,
}

def _rule_score(job) -> int:
    title = ((job.get('job_title') or '') + ' ' +
             (job.get('notes') or '') + ' ' +
             (job.get('company') or '')).lower()
    desc  = (job.get('description') or '').lower()
    text  = title + ' ' + desc
    score = 0
    role_score = 0
    for role, pts in ROLE_MAP.items():
        if role in title:
            role_score = max(role_score, pts)
    score += role_score
    seen_skills = set()
    skill_pts = 0
    for s in CANDIDATE_SKILLS:
        if s not in seen_skills and s in text:
            skill_pts += 3
            seen_skills.add(s)
    score += min(skill_pts, 70)
    if 'staff ' in title or ' staff' in title or 'principal' in title:
        score -= 20
    if job.get('visa_support') is False:
        score -= 20
    if job.get('relocation_support') is False:
        score -= 10
    if any(p in text for p in ['dutch speaking', 'dutch language', 'dutch required']):
        score -= 30
    return min(max(score, 0), 99)

# ── AI scorer ──────────────────────────────────────────────────────────────────

PROFILE_FILE = os.path.join(BASE_DIR, 'candidate_profile.json')
_profile_state = _load_json(PROFILE_FILE)
_saved_profile = _profile_state.get('profile', '') if isinstance(_profile_state, dict) else ''
CANDIDATE_PROFILE = str(_saved_profile).strip() or (
    "Software engineering candidate seeking backend/SDE2 roles. Prefer roles with "
    "distributed systems, cloud, platform, and backend engineering responsibilities."
)



def _ai_score(job):
    """Return (score 0-99, notes dict) from the LLM chain, or (None, None) if no provider answered."""
    title    = job.get('job_title') or ''
    company  = job.get('company') or ''
    location = job.get('location') or ''
    desc     = (job.get('description') or '')[:2000]

    prompt = f"""Score this job opportunity for the candidate on a scale of 0-100.

Job title: {title}
Company: {company}
Location: {location}
Description: {desc or '(no description available)'}

Respond with only a JSON object:
{{"score": <integer 0-100>, "fit": "<why it matches, max 8 words>", "gap": "<why it may not match, max 8 words, or 'none'>"}}"""

    data, by = llm_score.ask_json(CANDIDATE_PROFILE, prompt)
    if not data:
        return None, None
    try:
        score = max(0, min(99, int(data['score'])))
    except (KeyError, TypeError, ValueError):
        return None, None
    notes = {'fit': llm_score.short(data.get('fit')), 'gap': llm_score.short(data.get('gap')), 'by': by}
    return score, notes

def calc_match(job) -> int:
    url = job.get('job_url') or job.get('url') or ''
    with _score_cache_lock:
        if url and url in _score_cache and url in _score_notes:
            return _score_cache[url]

    score, notes = _ai_score(job) if llm_score.available() else (None, None)
    if score is None:
        # Rule scores are a stopgap and are not cached, so the job is rescored by AI
        # once a provider answers. Keep an older cached score if there is one.
        with _score_cache_lock:
            if url and url in _score_cache:
                return _score_cache[url]
        return _rule_score(job)

    if url:
        with _score_cache_lock:
            _score_cache[url] = score
            _score_notes[url] = notes
    return score

def score_jobs_parallel(jobs: list) -> list[tuple]:
    results = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        future_to_job = {executor.submit(calc_match, j): j for j in jobs}
        for future in as_completed(future_to_job):
            job = future_to_job[future]
            try:
                score = future.result()
            except Exception as e:
                print(f'  ⚠ Score error: {e}')
                score = _rule_score(job)
            results.append((job, score))
    return sorted(results, key=lambda x: x[1], reverse=True)

# ── Seen-jobs store ────────────────────────────────────────────────────────────

def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return json.load(f)
    return {}

def save_seen(seen: dict):
    with open(SEEN_FILE, 'w') as f:
        json.dump(seen, f, indent=2)

def load_all_jobs():
    jobs = []
    for path in [JOBS_FILE, LINKEDIN_FILE]:
        if os.path.exists(path):
            with open(path) as f:
                jobs.extend(json.load(f))
    return jobs

# ── Email builder ──────────────────────────────────────────────────────────────

def match_color(pct):
    if pct >= 75: return '#22c55e'
    if pct >= 55: return '#f59e0b'
    return '#94a3b8'

def build_rows(scored):
    rows = ''
    for job, pct in scored:
        url   = html.escape(str(job.get('job_url') or job.get('url') or job.get('careers_url') or '#'), quote=True)
        title = html.escape(str(job.get('job_title') or 'Unknown'))
        co    = html.escape(str(job.get('company') or ''))
        loc   = html.escape(str(job.get('location') or ''))
        date  = html.escape(str(job.get('date_posted') or ''))
        category = job.get('category', 'interview_practice')
        ctc_min = job.get('ctc_min_lpa')
        ctc_max = job.get('ctc_max_lpa')
        if ctc_min is not None and ctc_max is not None:
            compensation = f'₹{ctc_min:g}–{ctc_max:g} LPA'
        else:
            compensation = 'CTC unverified'
        category_label = 'India SDE2 · ≥₹60 LPA' if category == 'qualified' else 'Small-company practice · ₹30–60 LPA'
        color = match_color(pct)
        notes = _score_notes.get(job.get('job_url') or job.get('url') or '')
        if notes:
            gap = notes.get('gap') or ''
            why = (f'<span style="color:#16a34a">✓ {html.escape(notes.get("fit") or "")}</span>'
                   + (f' &nbsp;<span style="color:#dc2626">✗ {html.escape(gap)}</span>'
                      if gap and gap.lower() not in ('none', 'n/a', '-') else ''))
        else:
            why = '<span style="color:#94a3b8">Keyword score (AI scoring unavailable)</span>'
        rows += (
            f'<tr>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;text-align:center">'
            f'<span style="background:{color};color:#fff;border-radius:12px;padding:3px 9px;font-weight:600;font-size:13px">{pct}%</span></td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0">'
            f'<a href="{url}" style="color:#2E74B5;text-decoration:none;font-weight:600">{title}</a>'
            f'<div style="font-size:12px;margin-top:3px">{why}</div></td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#475569">{co}</td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#64748b;font-size:12px">{loc}</td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#475569;font-size:12px">{html.escape(compensation)}<br>{html.escape(category_label)}</td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#94a3b8;font-size:12px">{date}</td>'
            f'<td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;text-align:center">'
            f'<a href="{url}" style="background:#2E74B5;color:#fff;padding:4px 12px;border-radius:6px;text-decoration:none;font-size:12px;white-space:nowrap">Apply</a></td>'
            f'</tr>'
        )
    return rows

SOURCE_ORDER = ['LinkedIn', 'Glassdoor', 'Indeed', 'Company career pages']

def job_source(job) -> str:
    url = (job.get('job_url') or job.get('url') or '').lower()
    src = (job.get('source') or '').lower()
    if 'linkedin.com' in url or src == 'linkedin':
        return 'LinkedIn'
    if 'indeed.' in url or src == 'indeed':
        return 'Indeed'
    if 'glassdoor.' in url or src == 'glassdoor':
        return 'Glassdoor'
    return 'Company career pages'

def group_by_source(scored):
    """[(section name, [(job, score), ...] sorted by score desc), ...], empty sections skipped."""
    groups = {name: [] for name in SOURCE_ORDER}
    for job, pct in scored:
        groups[job_source(job)].append((job, pct))
    return [(name, sorted(g, key=lambda x: x[1], reverse=True)) for name, g in groups.items() if g]

def build_email(heading, subheading, scored):
    def _table(group):
        rows = build_rows(group)
        return f'''      <table style="width:100%;border-collapse:collapse">
        <thead>
          <tr style="background:#f1f5f9">
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Match</th>
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Role</th>
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Company</th>
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Location</th>
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Compensation / category</th>
            <th style="padding:9px 8px;text-align:left;font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase">Posted</th>
            <th></th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>'''
    sections = ''.join(
        f'<h2 style="margin:22px 0 8px;font-size:16px;color:#2E74B5">{name} '
        f'<span style="color:#94a3b8;font-weight:400">({len(g)})</span></h2>' + _table(g)
        for name, g in group_by_source(scored)
    )
    header_col = '#2E74B5'
    return f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;background:#f8fafc;margin:0;padding:20px">
  <div style="max-width:840px;margin:0 auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08)">
    <div style="background:{header_col};padding:22px 28px">
      <h1 style="margin:0;color:#fff;font-size:20px">{heading}</h1>
      <p style="margin:5px 0 0;color:#dbeafe;font-size:13px">{subheading}</p>
    </div>
    <div style="padding:20px 28px">
      {f'<a href="{html.escape(DASHBOARD_URL, quote=True)}" style="display:inline-block;background:{header_col};color:#fff;padding:8px 20px;border-radius:8px;text-decoration:none;font-weight:600;margin-bottom:20px">Open Dashboard</a>' if DASHBOARD_URL else ''}
{sections}
    </div>
  </div>
</body></html>'''

def scored_by(scored) -> str:
    """'Scored by gemini-3.5-flash' style label from the providers that scored these jobs."""
    used = {}
    for j, _ in scored:
        n = _score_notes.get(j.get('job_url') or j.get('url') or '')
        if n:
            used[n.get('by') or 'AI'] = used.get(n.get('by') or 'AI', 0) + 1
    if not used:
        return 'Keyword scores (AI unavailable)'
    return 'Scored by ' + ', '.join(sorted(used, key=used.get, reverse=True))

def hourly_email_subject(count, now_str):
    return f'{count} new India SDE2 jobs | {now_str} UTC'


def practice_email_subject(count, now_str):
    return f'{count} new interview practice roles 30-60 LPA | {now_str} UTC'


def send_email(subject, html_body):
    if not GMAIL_PASS:
        print('GMAIL_APP_PASSWORD not set, skipping email')
        return False
    if not SENDER_EMAIL:
        print('SENDER_EMAIL not set, skipping email')
        return False
    if not RECIPIENTS:
        print('No email recipients configured, skipping email')
        return False
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From']    = SENDER_EMAIL
    msg['To']      = ', '.join(RECIPIENTS)
    msg.attach(MIMEText(html_body, 'html'))
    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login(SENDER_EMAIL, GMAIL_PASS)
        smtp.sendmail(SENDER_EMAIL, RECIPIENTS, msg.as_string())
    print(f'Email sent: {subject}')
    return True

# ── Modes ──────────────────────────────────────────────────────────────────────

def _send_category(category_jobs, subject, heading, now_str):
    if not category_jobs:
        return False, []
    scored = score_jobs_parallel(category_jobs)
    if not scored:
        return False, []
    body = build_email(
        heading,
        f'{scored_by(scored)} · Crawled at {now_str} UTC',
        scored,
    )
    return send_email(subject, body), scored


def _load_practice_seen():
    return _load_json(PRACTICE_SEEN_FILE)


def _save_practice_seen(seen):
    with open(PRACTICE_SEEN_FILE, 'w') as f:
        json.dump(seen, f, indent=2)


def run_hourly(all_jobs, seen, practice_seen=None):
    practice_seen = practice_seen if practice_seen is not None else _load_practice_seen()
    now_iso = datetime.now(timezone.utc).isoformat()
    now_str = datetime.now(timezone.utc).strftime('%b %d %H:%M')
    qualified = [j for j in all_jobs if j.get('category') == 'qualified']
    practice = [j for j in all_jobs if j.get('category') == 'interview_practice']
    new_qualified = [j for j in qualified if (j.get('job_url') or j.get('url')) and
                     (j.get('job_url') or j.get('url')) not in seen]
    new_practice = [j for j in practice if (j.get('job_url') or j.get('url')) and
                    (j.get('job_url') or j.get('url')) not in practice_seen]

    if not new_qualified and not new_practice:
        print(f'No new qualifying or practice jobs (tracking {len(seen)} qualified, {len(practice_seen)} practice)')
        return seen, practice_seen

    if new_qualified:
        print(f'Scoring {len(new_qualified)} new qualified jobs...')
        sent, scored = _send_category(
            new_qualified, hourly_email_subject(len(new_qualified), now_str),
            f'{len(new_qualified)} new India SDE2 roles ≥₹60 LPA', now_str,
        )
        if sent:
            for job, _ in scored:
                url = job.get('job_url') or job.get('url')
                if url:
                    seen[url] = now_iso
        else:
            print('Qualified jobs remain unseen because delivery was not confirmed')

    if new_practice:
        print(f'Scoring {len(new_practice)} new practice jobs...')
        sent, scored = _send_category(
            new_practice, practice_email_subject(len(new_practice), now_str),
            f'{len(new_practice)} new global interview-practice roles at small companies', now_str,
        )
        if sent:
            for job, _ in scored:
                url = job.get('job_url') or job.get('url')
                if url:
                    practice_seen[url] = now_iso
        else:
            print('Practice jobs remain unseen because delivery was not confirmed')

    _save_score_cache()
    return seen, practice_seen


def _recently_seen(jobs, seen, cutoff):
    result = []
    for job in jobs:
        url = job.get('job_url') or job.get('url')
        if not url or url not in seen:
            continue
        try:
            stamped = datetime.fromisoformat(seen[url]).replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            continue
        if stamped >= cutoff:
            result.append(job)
    return result


def run_daily(all_jobs, seen, practice_seen=None):
    practice_seen = practice_seen if practice_seen is not None else _load_practice_seen()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    now_str = datetime.now(timezone.utc).strftime('%b %d, %Y')
    success = True
    for category, store, subject_prefix, heading_prefix in (
        ('qualified', seen, 'Daily India SDE2 report', 'Daily India SDE2 roles ≥₹60 LPA'),
        ('interview_practice', practice_seen, 'Daily interview practice report', 'Daily global small-company practice roles 30–60 LPA'),
    ):
        jobs = _recently_seen([j for j in all_jobs if j.get('category') == category], store, cutoff)
        if not jobs:
            continue
        scored = score_jobs_parallel(jobs)
        body = build_email(
            f'{heading_prefix}: {len(scored)}',
            f'{now_str} | {scored_by(scored)} | Sorted by match',
            scored,
        )
        if not send_email(f'{subject_prefix} | {len(scored)} jobs | {now_str}', body):
            success = False
    _save_score_cache()
    return success


def backfill_scores(all_jobs):
    """AI-score up to BACKFILL_LIMIT listed jobs that have no AI score yet (rule-scored while AI was down)."""
    if not llm_score.available():
        return
    todo, urls = [], set()
    for j in all_jobs:
        url = j.get('job_url') or j.get('url')
        if url and url not in _score_notes and url not in urls:
            urls.add(url)
            todo.append(j)
    if not todo:
        return
    print(f'Backfilling AI scores: {min(len(todo), BACKFILL_LIMIT)} of {len(todo)} jobs without one...')
    llm_score.stop_after(BACKFILL_SECONDS)   # keep the hourly run short; the rest waits for the next run
    score_jobs_parallel(todo[:BACKFILL_LIMIT])
    _save_score_cache()

def daily_if_due(all_jobs, seen):
    """Send the daily report once per Amsterdam day at DAILY_AT (or the first run after it)."""
    import time
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo('Europe/Amsterdam'))
    today = now.date().isoformat()
    if _load_json(DAILY_FILE).get('last') == today:
        print(f'Daily report already sent today ({today})')
        return
    target = now.replace(hour=DAILY_AT[0], minute=DAILY_AT[1], second=0, microsecond=0)
    if now < target - timedelta(minutes=45):
        print(f'Daily report not due yet (due {target:%H:%M} Amsterdam, now {now:%H:%M})')
        return
    if now < target:
        wait = (target - now).total_seconds()
        print(f'Waiting {wait / 60:.0f} min to send the daily report at {target:%H:%M} Amsterdam')
        time.sleep(wait)
    if run_daily(all_jobs, seen):
        with open(DAILY_FILE, 'w') as f:
            json.dump({'last': today, 'sent_at': datetime.now(timezone.utc).isoformat()}, f)

# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    daily_mode = '--daily' in sys.argv or '--daily-if-due' in sys.argv
    _load_score_cache()
    llm_score.stop_after(300)
    all_jobs = []
    for job in load_all_jobs():
        policy = classify_job(job)
        if policy:
            job.update(policy)
            all_jobs.append(job)
    if not all_jobs:
        print('No qualified India SDE2 or eligible small-company practice jobs')
        return

    seen = load_seen()
    practice_seen = _load_practice_seen()
    if '--daily-if-due' in sys.argv:
        daily_if_due(all_jobs, seen)
    elif daily_mode:
        run_daily(all_jobs, seen, practice_seen)
    else:
        seen, practice_seen = run_hourly(all_jobs, seen, practice_seen)
        save_seen(seen)
        _save_practice_seen(practice_seen)
        backfill_scores(all_jobs)

if __name__ == '__main__':
    main()
