import copy,os,tempfile,unittest
from pathlib import Path
from runner import CASES,run_case,verify_bundle,record_from_evidence
from mission09 import sign_case,validate_result
from support import ContractError,canonical,digest

class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anchors=os.environ['AZWORX_ANCHORS']
        cls.revision='f80e1e41628f4b7ac8cb3dbb09a980a7d9ccb077' # synthetic fixture, not published evidence
        cls.sort,cls.euler=list(CASES.values())
        cls.sr,cls.se=run_case(cls.sort,cls.anchors,harness_revision=cls.revision)
        cls.er,cls.ee=run_case(cls.euler,cls.anchors,harness_revision=cls.revision)
    def test_sort_case(self):
        self.assertEqual(self.sr['execution_status'],'PASSED')
        self.assertEqual(len(self.sr['deterministic_metrics']),20)
        self.assertEqual(sum(len(m['raw_samples']) for m in self.sr['timing_measurements']),100)
        self.assertFalse(self.sr['comparability_eligible'])
        verify_bundle(self.sort,self.sr,self.se)
    def test_euler_case(self):
        self.assertEqual(self.er['execution_status'],'PASSED')
        self.assertEqual(len(self.er['numerical_errors']),2)
        self.assertAlmostEqual(self.er['deterministic_metrics'][0]['value'],1.011815,places=5)
        self.assertNotIn('timing_measurements',self.er)
        verify_bundle(self.euler,self.er,self.ee)
    def test_reject_modified_spec_even_if_resigned(self):
        spec=copy.deepcopy(self.sort);spec['target_implementation']['symbol']='unknown'
        with self.assertRaisesRegex(ContractError,'Only exact approved'):
            run_case(sign_case(spec),self.anchors,harness_revision=self.revision)
    def test_record_tampering(self):
        r=copy.deepcopy(self.sr);r['deterministic_metrics'][0]['value']+=1
        with self.assertRaises(ContractError):verify_bundle(self.sort,r,self.se)
    def test_sidecar_tampering(self):
        e=copy.deepcopy(self.se);e['runs'][0]['count_samples'][0]+=1
        with self.assertRaises(ContractError):verify_bundle(self.sort,self.sr,e)
    def test_rehashed_invalid_samples(self):
        e=copy.deepcopy(self.se);e['runs'][0]['count_samples']=[0]*5
        ev=self.sr['execution_evidence']
        r=record_from_evidence(self.sort,e,self.sr['execution_environment'],self.revision,ev['started_utc'],ev['finished_utc'],self.sr['result_id'])
        with self.assertRaises(ContractError):verify_bundle(self.sort,r,e)
    def test_rehashed_bad_convergence(self):
        e=copy.deepcopy(self.ee);e['observed_convergence_order']=9
        ev=self.er['execution_evidence']
        r=record_from_evidence(self.euler,e,self.er['execution_environment'],self.revision,ev['started_utc'],ev['finished_utc'],self.er['result_id'])
        with self.assertRaises(ContractError):verify_bundle(self.euler,r,e)
    def test_pin_error_suppresses_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'computer-science/concepts/search-sort/examples.py';p.parent.mkdir(parents=True);p.write_text('raise AssertionError("must not run")')
            r,e=run_case(self.sort,tmp,harness_revision=self.revision)
            self.assertEqual(r['execution_status'],'FAILED_RUNTIME_ERROR')
            self.assertEqual(e['failure_reason'],'SOURCE_PIN_MISMATCH')
            self.assertEqual(e['runs'],[]);self.assertNotIn('timing_measurements',r)
            verify_bundle(self.sort,r,e)
    def test_invalid_harness_revision(self):
        with self.assertRaises(ContractError):run_case(self.sort,self.anchors,harness_revision='main')
