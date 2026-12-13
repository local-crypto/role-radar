import unittest
from unittest.mock import patch
from job_policy import annual_ctc_lpa, classify_job

class JobPolicyTests(unittest.TestCase):
    def test_explicit_annual_lpa_meets_cutoff(self):
        self.assertEqual(classify_job({'job_title':'Software Engineer II','location':'Bengaluru, India','salary':'₹60 LPA'})['category'], 'qualified')
    def test_salary_not_disclosed_is_practice_and_unverified(self):
        result = classify_job({'job_title':'SDE 2','location':'India','description':'Build distributed systems'})
        self.assertEqual(result['salary_status'], 'unverified')
        self.assertEqual(result['category'], 'interview_practice')
    def test_below_threshold_is_not_qualified(self):
        self.assertEqual(classify_job({'job_title':'Backend Engineer II','location':'Pune, India','salary':'45 LPA'})['category'], 'interview_practice')
    def test_non_india_and_non_sde2_rejected(self):
        self.assertIsNone(classify_job({'job_title':'SDE 2','location':'Amsterdam, Netherlands','salary':'100 LPA'}))
        self.assertIsNone(classify_job({'job_title':'Engineering Manager','location':'India','salary':'100 LPA'}))
    def test_inr_annual_amount_converted_to_lpa(self):
        self.assertEqual(annual_ctc_lpa({'salary':'₹6,000,000 per annum'}), 60)

    def test_monthly_inr_is_not_misread_as_annual_ctc(self):
        self.assertIsNone(annual_ctc_lpa({'salary':'₹500000 per month'}))

if __name__ == '__main__': unittest.main()
