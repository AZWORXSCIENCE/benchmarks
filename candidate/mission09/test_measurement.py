import unittest
from measurement import measure
from support import canonical,digest

class Measurements(unittest.TestCase):
    def params(self,status='PASS'):
        raw=canonical({'contract_id':'validation.result-record.v0.1','execution_id':'synthetic-test','status':status,'execution_evidence':{'test_fixture':True},'executed_at_utc':'test-fixture','execution_environment':{'test_fixture':True}})
        return dict(expected=42,producer_bytes=raw,producer_sha256=digest(raw),limits={'max_input_size':10,'max_memory_mib':256,'timeout_s':2},input_size=1,repeats=5,warmup=1)
    def test_separate_measurements(self):
        result=measure(lambda:42,{},**self.params())
        self.assertEqual(result['execution_status'],'PASSED')
        self.assertEqual(len(result['timing_measurements']['raw_samples']),5)
        self.assertGreater(result['resource_consumption']['peak_worker_rss_bytes'],0)
        self.assertFalse(result['comparability_eligible'])
    def test_mismatch_suppresses_measurement(self):
        result=measure(lambda:43,{},**self.params())
        self.assertEqual(result['execution_status'],'FAILED_CORRECTNESS_GATE')
        self.assertNotIn('timing_measurements',result)
    def test_not_run_suppresses_execution(self):
        result=measure(lambda: self.fail('must not execute'),{},**self.params('NOT_RUN'))
        self.assertEqual(result['execution_status'],'FAILED_CORRECTNESS_GATE')
