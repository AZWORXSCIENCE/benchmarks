"""Correctness-first benchmark checks and deterministic measurement helpers."""
from support import *
import copy,math
CATEGORIES={'algorithmic_complexity','numerical_accuracy','convergence_analysis','conservation_stability','computational_efficiency'}
UNITS={'1','comparisons','probes','operations','elements','steps','s','ms','us','ns','B','KiB','MiB','items/s','steps/s','operations/s','J','m','rad'}
def check_metrics(metrics):
    for m in metrics:
        require(m['unit'] in UNITS,'FAILED_SCHEMA_INVALID')
        if m['kind'] in ('wall_clock_time','cpu_time','memory_peak','throughput'):
            require(m['ci_gating_mode']=='informational' and m['deterministic'] is False,'FAILED_SCHEMA_INVALID')
def check_repeat(repeats,warmup,timed):
    require(type(repeats) is int and (5 if timed else 1)<=repeats<=100 and type(warmup) is int and 0<=warmup<=20,'FAILED_SCHEMA_INVALID')
def sign_case(x):
    x=copy.deepcopy(x);x.pop('case_spec_sha256',None);x['case_spec_sha256']=digest(canonical(x));return x
def validate_case(x):
    schema_validate(x)
    require(x['case_spec_sha256']==sign_case(x)['case_spec_sha256'],'FAILED_SCHEMA_INVALID')
    check_metrics(x['measurement_metrics']);return x
def validate_result(x):
    schema_validate(x)
    if x['execution_status']!='NOT_RUN':
        require(all(x['execution_environment'].get(k) for k in ('cpu_architecture','os_name','python_version','numeric_precision','environment_fingerprint_sha256')),'FAILED_SCHEMA_INVALID')
    if x['comparability_eligible']:
        ref=x.get('validation_result_ref')
        require(ref is None or ref['status']=='PASS','FAILED_CORRECTNESS_GATE')
    return x
def correctness_gate(validation_status,gate_status):
    if validation_status!='PASS' or gate_status!='PASSED':return {'execution_status':'FAILED_CORRECTNESS_GATE','comparability_eligible':False,'timing_measurements_suppressed':True}
    return {'execution_status':'READY','comparability_eligible':False,'timing_measurements_suppressed':False}
def compatible(a,b):
    if a.get('case_spec_sha256')!=b.get('case_spec_sha256') or a.get('input_configuration',{}).get('equivalence_key')!=b.get('input_configuration',{}).get('equivalence_key'):
        return False
    return a.get('execution_environment')==b.get('execution_environment') and bool(a.get('execution_environment'))
def resource_status(limits,*,length=0,elapsed=0,memory=0):
    if length>limits['max_input_size'] or memory>limits['max_memory_mib']:return 'FAILED_RESOURCE_LIMIT'
    if elapsed>limits['timeout_s']:return 'FAILED_TIMEOUT'
    return 'READY'
def numerical_status(actual,expected,tol):
    finite(actual);finite(expected)
    return 'PASSED' if math.isclose(actual,expected,abs_tol=tol['abs_tol'],rel_tol=tol['rel_tol']) else 'FAILED_TOLERANCE'
def validation_reference(raw,expected_sha256):
    """Reference exact bytes; a NOT_RUN or failed producer is never a correctness pass."""
    require(isinstance(raw,bytes) and issha(expected_sha256) and digest(raw)==expected_sha256,'FAILED_SCHEMA_INVALID')
    record=strict_load(raw)
    require(record.get('contract_id')=='validation.result-record.v0.1' and isinstance(record.get('execution_id'),str) and record['execution_id'] and record.get('status') in ('PASS','FAIL','SKIP','ERROR','NOT_RUN'),'FAILED_SCHEMA_INVALID')
    if record['status']=='PASS':
        require(bool(record.get('execution_evidence')) and bool(record.get('executed_at_utc')) and bool(record.get('execution_environment')),'FAILED_SCHEMA_INVALID')
    return {'contract_id':record['contract_id'],'result_id':record['execution_id'],'status':record['status'],'sha256':expected_sha256}

def bounded_measure(call, kwargs, limits, *, input_size, validation_status, gate_status):
    """Measure one trusted workload only; no ranking or correctness claim."""
    from resource_worker import bounded_call
    import time
    if type(input_size) is not int or not 0<=input_size<=limits['max_input_size']:
        return {'execution_status':'FAILED_RESOURCE_LIMIT'}
    gate=correctness_gate(validation_status,gate_status)
    if gate["execution_status"]!="READY":return gate
    start=time.monotonic()
    try:
        value=bounded_call(call,kwargs,timeout_s=limits['timeout_s'],memory_mib=limits['max_memory_mib'])
    except ContractError as e:
        return {'execution_status':'FAILED_TIMEOUT' if e.code=='TIME_LIMIT_EXCEEDED' else 'FAILED_RESOURCE_LIMIT' if e.code.endswith('LIMIT_EXCEEDED') else 'FAILED_EXECUTION','error':e.code}
    return {'execution_status':'MEASURED','value':value,'wall_elapsed_s':time.monotonic()-start,'comparability_eligible':False}
