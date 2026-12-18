import unittest,time
from resource_worker import bounded_call
from support import ContractError

class HardCeilings(unittest.TestCase):
    def test_success(self):
        self.assertEqual(bounded_call(lambda: 42,{},timeout_s=2),42)
    def test_timeout(self):
        start=time.monotonic()
        with self.assertRaisesRegex(ContractError,'TIME_LIMIT_EXCEEDED'):
            bounded_call(lambda: time.sleep(5),{},timeout_s=.15)
        self.assertLess(time.monotonic()-start,2)
    def test_memory(self):
        with self.assertRaisesRegex(ContractError,'MEMORY_LIMIT_EXCEEDED'):
            bounded_call(lambda: len(bytearray(300*1048576)),{},timeout_s=2,memory_mib=256)
    def test_output(self):
        with self.assertRaisesRegex(ContractError,'RESULT_SIZE_LIMIT_EXCEEDED'):
            bounded_call(lambda: 'x'*4096,{},timeout_s=2,output_bytes=1024)

    def test_measure_gate(self):
        from mission09 import bounded_measure
        limits={'max_input_size':10,'timeout_s':.15,'max_memory_mib':256}
        args=dict(input_size=1,validation_status='PASS',gate_status='PASSED')
        self.assertEqual(bounded_measure(lambda: 42,{},limits,**args)['value'],42)
        self.assertEqual(bounded_measure(lambda: time.sleep(5),{},limits,**args)['execution_status'],'FAILED_TIMEOUT')
        args['validation_status']='NOT_RUN'
        self.assertEqual(bounded_measure(lambda: 42,{},limits,**args)['execution_status'],'FAILED_CORRECTNESS_GATE')
