from test_support import *
from mission09 import *
eng=anchor('engineering','system-modeling');phy=anchor('physics','simple-pendulum');sort=anchor('computer-science','search-sort');dup=anchor('computer-science','complexity')
def interleave(xs):
    if len(xs)<=1:return xs
    return interleave(xs[::2])+interleave(xs[1::2])
def check(c):
    i=c['input'];e=c['expected_outcome'];n=int(c['id'][-3:])
    if n in (1,2):validate_case(sign_case(i));return
    if n in (3,5):expect_error('SCHEMA_INVALID',validate_case,i);return
    if n in (4,16):expect_error('FAILED_SCHEMA_INVALID',check_metrics,i['measurement_metrics']);return
    if n==6:
        for v in i['test_variants']:
            try:(eng|phy)[v['target']](**v['params'])
            except ValueError:pass
            else:raise AssertionError('invalid workload executed')
        return
    if n==7:
        for raw in i['raw_json_text_invalid_samples']:expect_error('NONFINITE_VALUE_REJECTED',strict_load,raw)
        expect_error('NONFINITE_VALUE_REJECTED',finite,float('nan'));return
    if n==8:
        for v in i['invalid_configurations']:expect_error('FAILED_SCHEMA_INVALID',check_repeat,v['repeat_count'],v['warmup_count'],v['has_timing_metric'])
        return
    if n==9:
        observed=[resource_status(i['declared_limits'],length=v.get('requested_input_length',0),elapsed=v.get('simulated_elapsed_s',0),memory=v.get('observed_peak_rss_mib',0)) for v in i['violation_scenarios']]
        assert observed==e['expected_statuses'];return
    if n==10:subset(correctness_gate(i['validation_result_ref']['status'],i['correctness_gate_result']['status']),e);return
    if n in (11,14):expect_error('SCHEMA_INVALID',validate_result,i);return
    if n==12:assert compatible(i['record_a'],i['record_b'])==e['comparison_allowed'];return
    if n==13:
        p=i['params'];actual=eng[i['target_symbol']](**p)[-1];exact=eng['continuous_first_order_exact'](p['x0'],p['u_const'],p['tau_s'],p['gain_k'],p['dt_s']*p['steps'])
        assert numerical_status(actual,exact,i['declared_tolerances'])==e['execution_status'];return
    if n==15:
        vals={}
        for w in i['workloads']:
            x=list(range(w['n']))
            if w['distribution']=='worst_case_interleaved':x=interleave(x)
            runs=[(sort|dup)[w['symbol']](x) for _ in range(w['repeats'])]
            assert all(v==runs[0] for v in runs)
            z=runs[0]
            if w['symbol']=='merge_sort':
                assert z[0]==sorted(x)
                key='merge_sort_worst_n1024_comparisons' if w['distribution']=='worst_case_interleaved' else 'merge_sort_sorted_n1024_comparisons';vals[key]=z[1]['comparisons']
            elif 'hashset' in w['symbol']:
                assert z[0] is False;vals.update(hashset_distinct_n2000_probes=z[1],hashset_distinct_n2000_aux_elements=z[2])
            else:assert z[0] is False;vals['quadratic_distinct_n2000_comparisons']=z[1]
        assert vals==e['expected_exact_counts'],vals;return
    raise AssertionError(n)
class Acceptance(unittest.TestCase):pass
install(Acceptance,check)
class SchemaRepair(unittest.TestCase):
    def example(self):
        spec=sign_case(CASES[0]['input'])
        return {'contract_id':'benchmarks.result-record.v0.1','benchmark_id':spec['benchmark_id'],'case_spec_sha256':spec['case_spec_sha256'],'implementation_revision':spec['implementation_revision'],'known_limitations':['Synthetic structural test; not a measurement.'],'result_id':'structural-example','case_spec_version':'0.1.0','execution_status':'NOT_RUN','comparability_eligible':False,'correctness_gate_result':{'status':'NOT_RUN','checks_evaluated':[],'failure_reason':None},'input_configuration':{'workload_id':spec['workload']['workload_id'],'equivalence_key':spec['workload']['equivalence_key']},'deterministic_metrics':[],'warnings':[],'reproducibility_metadata':{'validation_level':'L0','license_status':'NOASSERTION','acm_claim_scope':'not_executed','ai_assisted_generation':True,'human_reviewer':None}}
    def test_not_run_record_and_producer_mapping(self):
        x=self.example();validate_result(x)
        x['validation_result_ref']={'contract_id':'validation.result-record.v0.1','result_id':'synthetic-not-run','status':'NOT_RUN','sha256':digest(b'example')}
        validate_result(x)
        x['validation_result_ref']['status']='FAILED'
        expect_error('SCHEMA_INVALID',validate_result,x)
    def test_no_fabricated_evidence(self):
        x=self.example();x['execution_status']='PASSED'
        expect_error('SCHEMA_INVALID',validate_result,x)
    def test_no_unrun_samples(self):
        x=self.example();x['deterministic_metrics']=[{'value':42}]
        expect_error('SCHEMA_INVALID',validate_result,x)
    def test_raw_producer_reference(self):
        raw=canonical({'contract_id':'validation.result-record.v0.1','execution_id':'not-executed-research-proposal','status':'NOT_RUN'})
        ref=validation_reference(raw,digest(raw))
        assert ref['result_id']=='not-executed-research-proposal'
        assert correctness_gate(ref['status'],'PASSED')['execution_status']=='FAILED_CORRECTNESS_GATE'
        expect_error('FAILED_SCHEMA_INVALID',validation_reference,raw+b' ',digest(raw))
        bad=canonical({'contract_id':'validation.result-record.v0.1','execution_id':'no-evidence','status':'PASS'})
        expect_error('FAILED_SCHEMA_INVALID',validation_reference,bad,digest(bad))
