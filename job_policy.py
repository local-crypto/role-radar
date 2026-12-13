"""Local policy for India SDE2 roles; undisclosed compensation is never assumed."""
import re

MIN_CTC_LPA = 60
INDIA_TERMS = ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai",
               "gurugram", "gurgaon", "noida", "delhi", "chennai", "kolkata", "remote, india")
SDE2_TITLE = re.compile(
    r"\b(sde\s*(?:ii|2)|software development engineer\s*(?:ii|2)|"
    r"software engineer\s*(?:ii|2)|backend engineer\s*(?:ii|2)|"
    r"mid[- ]level software engineer|senior software engineer)\b", re.I)


def is_india_job(job):
    location = str(job.get("location", "")).lower()
    return any(term in location for term in INDIA_TERMS)


def annual_ctc_lpa(job):
    """Return annual INR-lakh estimate only for explicit INR compensation."""
    text = " ".join(str(job.get(k, "")) for k in ("salary", "compensation", "description", "notes"))
    text = text.lower().replace(",", "")
    if not re.search(r"(?:₹|\binr\b|\brupees?\b|\blpa\b|\blakh(?:s)?\b|\bcrore(?:s)?\b|\bcr\b)", text):
        return None
    vals = []
    for m in re.finditer(r"(?:₹|inr\s*)?\s*(\d+(?:\.\d+)?)\s*(lpa|lakhs?|lakh|crores?|cr)\b", text):
        vals.append(float(m.group(1)) * (100 if m.group(2).startswith(("crore", "cr")) else 1))
    for m in re.finditer(r"(?:₹|inr\s*)\s*(\d+(?:\.\d+)?)\s*(?:lakh|lac|lpa|crore|cr)?\s*(?:per annum|annually|/\s*annum|pa)\b", text):
        value = float(m.group(1))
        vals.append(value / 100000 if value >= 100000 else value)
    return max(vals) if vals else None


def classify_job(job):
    """Salary-unknown and below-threshold roles are practice listings, not qualified."""
    if not is_india_job(job) or not SDE2_TITLE.search(str(job.get("job_title", ""))):
        return None
    ctc = annual_ctc_lpa(job)
    if ctc is not None and ctc >= MIN_CTC_LPA:
        return {"category": "qualified", "salary_status": "meets_minimum", "ctc_lpa": ctc}
    if ctc is not None:
        return {"category": "interview_practice", "salary_status": "below_minimum", "ctc_lpa": ctc}
    return {"category": "interview_practice", "salary_status": "unverified", "ctc_lpa": None}
