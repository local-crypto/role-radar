import unittest

from job_policy import annual_salary_range_lpa, classify_job, company_employee_count


class JobPolicyTests(unittest.TestCase):
    def test_india_sde2_with_minimum_at_sixty_is_qualified(self):
        job = {
            "job_title": "Software Engineer II", "location": "Bengaluru, India",
            "min_amount": 6000000, "max_amount": 8000000, "currency": "INR", "interval": "yearly",
        }
        self.assertEqual(classify_job(job)["category"], "qualified")

    def test_explicit_inr_lpa_range_is_parsed_without_guessing(self):
        job = {"job_title": "SDE II", "location": "India", "salary": "₹60-70 LPA"}
        result = classify_job(job)
        self.assertEqual((result["ctc_min_lpa"], result["ctc_max_lpa"]), (60, 70))
        self.assertEqual(result["category"], "qualified")

    def test_unverified_hourly_amount_is_not_assumed_to_be_annual_ctc(self):
        job = {"min_amount": 25, "max_amount": 30, "currency": "USD", "interval": "hourly"}
        self.assertIsNone(classify_job({
            **job, "job_title": "SDE 2", "location": "Remote",
            "company_num_employees": "11-50 employees",
        }, {"USD": 83}))

    def test_sde2_in_india_below_60_needs_small_company_and_practice_range(self):
        job = {
            "job_title": "Backend Engineer II", "location": "Pune, India",
            "min_amount": 4000000, "max_amount": 5500000, "currency": "INR",
            "interval": "yearly", "company_num_employees": "51-200 employees",
        }
        result = classify_job(job)
        self.assertEqual(result["category"], "interview_practice")
        self.assertEqual(result["ctc_min_lpa"], 40)

    def test_global_startup_usd_salary_converts_to_practice_range(self):
        job = {
            "job_title": "Software Engineer II", "location": "London, UK",
            "min_amount": 40000, "max_amount": 60000, "currency": "USD", "interval": "yearly",
            "company_num_employees": "11-50 employees",
        }
        result = classify_job(job, {"USD": 83})
        self.assertEqual(result["category"], "interview_practice")
        self.assertEqual(result["ctc_min_lpa"], 33.2)
        self.assertEqual(result["ctc_max_lpa"], 49.8)

    def test_unknown_company_size_fails_closed_unless_startup_evidence_exists(self):
        base = {
            "job_title": "SDE 2", "location": "Remote",
            "min_amount": 4000000, "max_amount": 5000000, "currency": "INR", "interval": "yearly",
        }
        self.assertIsNone(classify_job(base))
        startup = {**base, "company_description": "Early-stage startup building developer tools"}
        self.assertEqual(classify_job(startup)["category"], "interview_practice")

    def test_large_company_and_unknown_salary_are_not_practice_jobs(self):
        large = {
            "job_title": "Software Engineer II", "location": "Berlin, Germany",
            "min_amount": 40000, "max_amount": 60000, "currency": "USD", "interval": "yearly",
            "company_num_employees": "1001-5000 employees",
        }
        self.assertIsNone(classify_job(large, {"USD": 83}))
        self.assertIsNone(classify_job({"job_title": "SDE 2", "location": "India"}))

    def test_salary_interval_annualization_and_foreign_exchange(self):
        job = {"min_amount": 5000, "max_amount": 6000, "currency": "EUR", "interval": "monthly"}
        self.assertEqual(
            annual_salary_range_lpa(job, {"EUR": 90}),
            (54.0, 64.8),
        )

    def test_company_employee_range_uses_upper_bound(self):
        self.assertEqual(company_employee_count("201-500 employees"), 500)
        self.assertEqual(company_employee_count("501-1,000 employees"), 1000)
        self.assertIsNone(company_employee_count("company size undisclosed"))


if __name__ == "__main__":
    unittest.main()
