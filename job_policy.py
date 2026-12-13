"""Fail-closed job policy for India SDE2 and global small-company practice roles."""
import re

QUALIFIED_MIN_LPA = 60.0
PRACTICE_MIN_LPA = 30.0
PRACTICE_MAX_LPA = 60.0
SMALL_COMPANY_MAX_EMPLOYEES = 500
INDIA_TERMS = (
    "india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai",
    "gurugram", "gurgaon", "noida", "delhi", "chennai", "kolkata", "remote, india",
)
SDE2_TITLE = re.compile(
    r"\b(sde\s*(?:ii|2)|software development engineer\s*(?:ii|2)|"
    r"software engineer\s*(?:ii|2)|backend engineer\s*(?:ii|2)|"
    r"mid[- ]level software engineer|senior software engineer)\b", re.I
)

ANNUAL_MULTIPLIERS = {
    "year": 1, "yearly": 1, "annual": 1, "annually": 1, "per year": 1,
    "month": 12, "monthly": 12, "per month": 12,
    "week": 52, "weekly": 52, "per week": 52,
}


def is_india_job(job):
    location = str(job.get("location", "")).lower()
    return any(term in location for term in INDIA_TERMS)


def _number(value):
    try:
        if value is None or str(value).strip() == "":
            return None
        number = float(str(value).replace(",", "").replace("₹", "").strip())
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def company_employee_count(value):
    """Use the upper end of a reported range; return None when size is unknown."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).lower().replace(",", "")
    nums = [int(n) for n in re.findall(r"\d+", text)]
    if not nums:
        return None
    if re.search(r"\b(?:employees?|people|staff)\b", text) and len(nums) == 1:
        return nums[0]
    if len(nums) >= 2:
        return max(nums[:2])
    return nums[0]


def is_small_company(job):
    """Require size evidence: <=500 employees, or an explicit startup-stage profile."""
    count = company_employee_count(job.get("company_num_employees"))
    if count is not None:
        return count <= SMALL_COMPANY_MAX_EMPLOYEES
    profile = " ".join(str(job.get(k, "")) for k in ("company_description", "company_industry")).lower()
    return bool(re.search(r"\b(start[- ]?up|seed[- ]stage|series\s+[a-c]\b|early[- ]stage)\b", profile))


def annual_salary_range_lpa(job, rates_to_inr=None):
    """Return an annualized INR-LPA range, or None if salary/currency cannot be verified."""
    rates = {"INR": 1.0, **(rates_to_inr or {})}
    low = _number(job.get("min_amount"))
    high = _number(job.get("max_amount"))
    currency = str(job.get("currency") or "").upper().strip()
    interval = str(job.get("interval") or job.get("salary_interval") or "yearly").lower().strip()
    multiplier = ANNUAL_MULTIPLIERS.get(interval)
    if low is not None or high is not None:
        if multiplier is None or currency not in rates:
            return None
        low = high if low is None else low
        high = low if high is None else high
        rate = rates[currency]
        return (min(low, high) * multiplier * rate / 100000,
                max(low, high) * multiplier * rate / 100000)

    # Listings that explicitly state INR LPA/lakh/crore can be parsed without an FX rate.
    text = " ".join(str(job.get(k, "")) for k in ("salary", "compensation", "description", "notes"))
    lowered = text.lower().replace(",", "")
    if not re.search(r"(?:₹|\binr\b|\brupees?\b|\blpa\b|\blakh(?:s)?\b|\bcrore(?:s)?\b|\bcr\b)", lowered):
        return None
    matches = []
    range_pattern = re.compile(
        r"(?:₹|inr\s*)?\s*(\d+(?:\.\d+)?)\s*(?:-|to)\s*"
        r"(\d+(?:\.\d+)?)\s*(lpa|lakhs?|lakh|crores?|cr)\b", re.I
    )
    for match in range_pattern.finditer(lowered):
        multiplier = 100 if match.group(3).lower().startswith(("crore", "cr")) else 1
        matches.extend((float(match.group(1)) * multiplier, float(match.group(2)) * multiplier))
    pattern = re.compile(r"(?:₹|inr\s*)?\s*(\d+(?:\.\d+)?)\s*(lpa|lakhs?|lakh|crores?|cr)\b", re.I)
    if not matches:
        for match in pattern.finditer(lowered):
            value = float(match.group(1))
            unit = match.group(2).lower()
            matches.append(value * (100 if unit.startswith(("crore", "cr")) else 1))
    if matches:
        return min(matches), max(matches)
    # Explicit rupee annual amounts (₹12,000,000 per annum) are INR/year, not LPA.
    for match in re.finditer(r"(?:₹|inr\s*)\s*(\d+(?:\.\d+)?)\s*(?:per annum|annually|/\s*annum|pa)\b", lowered):
        amount = float(match.group(1))
        matches.append(amount / 100000)
    return (min(matches), max(matches)) if matches else None


def classify_job(job, rates_to_inr=None):
    """Qualified: India SDE2 with disclosed minimum >=60 LPA.
    Practice: SDE2 at an evidenced small/startup company with salary overlapping 30-60 LPA worldwide.
    """
    if not SDE2_TITLE.search(str(job.get("job_title", ""))):
        return None
    salary = annual_salary_range_lpa(job, rates_to_inr)
    if not salary:
        return None
    low, high = salary
    base = {"ctc_min_lpa": round(low, 2), "ctc_max_lpa": round(high, 2)}
    if is_india_job(job) and low >= QUALIFIED_MIN_LPA:
        return {"category": "qualified", "salary_status": "minimum_meets_60_lpa", **base}
    if is_small_company(job) and high >= PRACTICE_MIN_LPA and low <= PRACTICE_MAX_LPA:
        return {"category": "interview_practice", "salary_status": "overlaps_30_to_60_lpa", **base}
    return None
