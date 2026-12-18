"""Bounded sequential informational timing and separate memory pass for trusted models."""
import resource, statistics, time
from support import require, ContractError, canonical
from resource_worker import bounded_call
from mission09 import validation_reference, correctness_gate, check_repeat

def measure(call, kwargs, *, expected, producer_bytes, producer_sha256, limits, input_size, repeats=5, warmup=1):
    """No hardware ranking, no cross-run comparability claim. Linux ru_maxrss is KiB."""
    ref=validation_reference(producer_bytes,producer_sha256)
    if correctness_gate(ref['status'],'PASSED')['execution_status']!='READY':
        return {'execution_status':'FAILED_CORRECTNESS_GATE','comparability_eligible':False}
    check_repeat(repeats,warmup,True)
    require(type(input_size) is int and input_size>=0,'FAILED_SCHEMA_INVALID')
    if input_size>limits['max_input_size']:return {'execution_status':'FAILED_RESOURCE_LIMIT','comparability_eligible':False}
    deadline=time.monotonic()+120
    def worker(mode):
        start=time.perf_counter_ns()
        result=call(**kwargs)
        elapsed=time.perf_counter_ns()-start
        return {'value':result,'measurement':elapsed if mode=='timing' else resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    samples=[]
    try:
        for i in range(warmup+repeats+1):
            mode='memory' if i==warmup+repeats else 'timing'
            data=bounded_call(worker,{'mode':mode},timeout_s=min(deadline-time.monotonic(),limits['timeout_s']),memory_mib=limits['max_memory_mib'])
            if canonical(data['value'])!=canonical(expected):
                return {'execution_status':'FAILED_CORRECTNESS_GATE','comparability_eligible':False}
            if mode=='memory':peak=data['measurement']
            elif i>=warmup:samples.append(data['measurement'])
    except ContractError as e:
        return {'execution_status':'FAILED_TIMEOUT' if e.code=='TIME_LIMIT_EXCEEDED' else 'FAILED_RESOURCE_LIMIT' if e.code.endswith('LIMIT_EXCEEDED') else 'FAILED_RUNTIME_ERROR','comparability_eligible':False,'error':e.code}
    return {'execution_status':'PASSED','comparability_eligible':False,'timing_measurements':{'unit':'ns','ci_gating_mode':'informational','raw_samples':samples,'median':statistics.median(samples),'min':min(samples),'max':max(samples)},'resource_consumption':{'unit':'B','peak_worker_rss_bytes':peak,'measurement_scope':'separate Linux worker lifetime including inherited process state'},'validation_result_ref':ref}
