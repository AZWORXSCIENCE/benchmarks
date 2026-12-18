"""Contract grade bounded runner for the two approved M09 educational cases.

Only exact signed case fixtures and byte-pinned domain implementations are executable.
No dynamic user code, network, dataset downloads, or performance ranking.
"""
import argparse, math, os, platform, random, statistics, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from mission09 import sign_case, validate_case, validate_result
from resource_worker import bounded_call
from support import *

ROOT=Path(__file__).parent
PROFILE='bounded-runner-v1'
CASES={c['input']['benchmark_id']:sign_case(c['input']) for c in strict_load((ROOT/'cases.json').read_bytes())[:2]}
PINS=strict_load((ROOT/'pins.json').read_bytes())
def now():return datetime.now(timezone.utc).isoformat()
def interleave(a):
    return a if len(a)<=1 else interleave(a[::2])+interleave(a[1::2])

def sorting_inputs(spec):
    for p in spec['workload']['parameters']:
        n=p['n'];rng=random.Random(spec['random_seed']['seed']);r=list(range(n));rng.shuffle(r)
        for label,a in [('sorted',list(range(n))),('reverse',list(reversed(range(n)))),('seeded',r),('interleaved',interleave(list(range(n))))]:
            yield n,label,a

def source(spec,anchors):
    t=spec['target_implementation'];key=t['repository']+'/'+t['path']
    pin=PINS[key]; require(pin['revision']==spec['implementation_revision'],'SOURCE_PIN_MISMATCH')
    raw=(Path(anchors)/key).read_bytes()
    require(digest(raw)==pin['sha256'],'SOURCE_PIN_MISMATCH')
    # Execute the exact verified bytes rather than re-opening a mutable source path.
    ns={'__name__':'_azworx_pinned_domain'};exec(compile(raw,key,'exec'),ns)
    return ns,pin

def environment():
    env={'cpu_architecture':platform.machine(),'os_name':platform.system(),'python_version':platform.python_version(),
         'numeric_precision':'IEEE-754-binary64','os_release':platform.release(),'python_implementation':platform.python_implementation(),
         'execution_profile':PROFILE,'gc_policy':'enabled','host_controlled':False,'python_hash_seed':os.environ.get('PYTHONHASHSEED'),'hash_randomization':bool(sys.flags.hash_randomization)}
    env['environment_fingerprint_sha256']=digest(canonical(env))
    return env

def run_case(spec,anchors,*,harness_revision):
    validate_case(spec)
    require(spec==CASES.get(spec['benchmark_id']),'UNSUPPORTED_CASE','Only exact approved fixture cases are executable')
    require(issha(harness_revision,40),'FAILED_SCHEMA_INVALID')
    require(sys.platform=='linux' and sys.version_info>=(3,11) and sys.float_info.mant_dig==53,'UNSUPPORTED_ENVIRONMENT')
    if spec['benchmark_id'].startswith('cs.'):
        require(os.environ.get('PYTHONHASHSEED')=='0' and not sys.flags.hash_randomization,'UNSUPPORTED_ENVIRONMENT','Start Python with PYTHONHASHSEED=0')
    from gc import isenabled
    require(isenabled(),'UNSUPPORTED_ENVIRONMENT','GC must remain enabled')
    limits=spec['resource_limits'];require(limits['max_cpu_threads']==1 and not limits['allow_network'] and not limits['allow_filesystem_write'],'UNSUPPORTED_ENVIRONMENT')
    begin=now(); env=environment(); end=time.monotonic()+120
    evidence={'profile':PROFILE,'case_spec_sha256':spec['case_spec_sha256'],'source_sha256':PINS[spec['target_implementation']['repository']+'/'+spec['target_implementation']['path']]['sha256'],
              'environment_fingerprint_sha256':env['environment_fingerprint_sha256'],'runs':[], 'checks':[], 'failure_reason':None}
    # The executor only sees trusted pinned source; enforce address space, per-call and whole-case deadlines.
    def worker(fn,kw):
        left=end-time.monotonic()
        return bounded_call(fn,kw,timeout_s=min(spec['timeout_s'],left),memory_mib=limits['max_memory_mib'])
    status='PASSED'
    try:
        ns,pin=source(spec,anchors)
        if spec['benchmark_id'].startswith('cs.'):
            sort=ns['merge_sort']
            def stable_probe():
                a=[[2,0],[1,1],[2,2],[1,3]]
                return sort(a,key=lambda x:x[0])[0]
            require(worker(stable_probe,{})==[[1,1],[1,3],[2,0],[2,2]],'CORRECTNESS_FAILED')
            evidence['checks'].append('equal_key_stability')
            def task(a):
                start=time.perf_counter_ns();out,stat=sort(a);elapsed=time.perf_counter_ns()-start
                return {'output':out,'count':stat['comparisons'],'elapsed_ns':elapsed}
            for p in spec['workload']['parameters']:
                n=p['n']; require(1<=n<=spec['workload']['max_input_size'],'INPUT_LIMIT_EXCEEDED')
                rng=random.Random(spec['random_seed']['seed']);r=list(range(n));rng.shuffle(r)
                for label,a in [('sorted',list(range(n))),('reverse',list(reversed(range(n)))),('seeded',r),('interleaved',interleave(list(range(n))))]:
                    counts=[];samples=[]
                    for i in range(spec['warmup_count']+spec['repeat_count']):
                        v=worker(task,{'a':a})
                        require(v['output']==sorted(a),'CORRECTNESS_FAILED')
                        c=v['count']; lo=n*(n.bit_length()-1)//2; hi=n*(n.bit_length()-1)-n+1
                        require(type(c) is int and lo<=c<=hi,'CORRECTNESS_FAILED')
                        if label in ('sorted','reverse'): require(c==lo,'CORRECTNESS_FAILED')
                        if label=='interleaved':require(c==hi,'CORRECTNESS_FAILED')
                        if i>=spec['warmup_count']:counts.append(c);samples.append(v['elapsed_ns']/1e9)
                    require(len(set(counts))==1,'CORRECTNESS_FAILED')
                    evidence['runs'].append({'workload_key':f'{n}:{label}','input_sha256':digest(canonical(a)),'count_samples':counts,'wall_seconds':samples})
            evidence['checks']+=['permutation_equality','is_non_decreasing','count_bounds_and_repeatability']
        else:
            exact=ns['continuous_first_order_exact']; euler=ns['continuous_first_order_euler']
            def task(p):
                # Independent closed form for this scalar constant-input educational model.
                x0,u,k,tau=p['x0'],p['u_const'],p['gain_k'],p['tau_s']; horizon=p['dt_s']*p['steps']
                oracle=lambda t:k*u+(x0-k*u)*math.exp(-t/tau)
                boundary=all(math.isclose(exact(x0,u,tau,k,t),oracle(t),rel_tol=1e-12,abs_tol=1e-12) for t in (0.,tau,horizon))
                values=euler(**p);finite(values)
                return {'boundary':boundary,'terminal':values[-1],'expected':oracle(horizon),'size':len(values)}
            for p in spec['workload']['parameters']:
                require(p['steps']<=spec['workload']['max_input_size'],'INPUT_LIMIT_EXCEEDED')
                v=worker(task,{'p':p}); require(v['boundary'] and v['size']==p['steps']+1,'CORRECTNESS_FAILED')
                evidence['runs'].append({'workload_key':str(p['dt_s']),'input_sha256':digest(canonical(p)),'dt_s':p['dt_s'],'terminal':v['terminal'],'expected':v['expected'],'abs_error':abs(v['terminal']-v['expected'])})
            evidence['checks']+=['exact_oracle_boundary_t0_and_tau','all_outputs_finite_binary64']
            coarse,fine=evidence['runs']; tol=spec['numerical_tolerances']
            order=math.log(coarse['abs_error']/fine['abs_error'])/math.log(coarse['dt_s']/fine['dt_s'])
            evidence['observed_convergence_order']=order
            require(tol['expected_order_range'][0]<=order<=tol['expected_order_range'][1],'TOLERANCE_FAILED')
            require(math.isclose(fine['terminal'],fine['expected'],abs_tol=tol['abs_tol'],rel_tol=tol['rel_tol']),'TOLERANCE_FAILED')
            evidence['checks'].append('fine_step_tolerance_and_observed_order')
        require(set(spec['correctness_prerequisites']['required_checks'])<=set(evidence['checks']),'CORRECTNESS_FAILED')
    except ContractError as e:
        status={'CORRECTNESS_FAILED':'FAILED_CORRECTNESS_GATE','TOLERANCE_FAILED':'FAILED_TOLERANCE','TIME_LIMIT_EXCEEDED':'FAILED_TIMEOUT','NONFINITE_VALUE_REJECTED':'FAILED_NON_FINITE'}.get(e.code,'FAILED_RESOURCE_LIMIT' if e.code.endswith('LIMIT_EXCEEDED') else 'FAILED_RUNTIME_ERROR')
        evidence['failure_reason']=e.code
    except (OSError,ValueError,KeyError,ArithmeticError,TypeError):
        status='FAILED_RUNTIME_ERROR';evidence['failure_reason']='RUNNER_EXCEPTION'
    evidence['status']=status
    # Suppress all published measurement samples after a failed gate. Sidecar does not retain partial measurements.
    if status!='PASSED':evidence['runs']=[];evidence.pop('observed_convergence_order',None)
    record=record_from_evidence(spec,evidence,env,harness_revision,begin,now(),str(uuid.uuid4()))
    verify_bundle(spec,record,evidence)
    return record,evidence

def record_from_evidence(spec,e,env,revision,begin,finish,result_id):
    passed=e['status']=='PASSED'
    r={'contract_id':'benchmarks.result-record.v0.1','benchmark_id':spec['benchmark_id'],'case_spec_sha256':spec['case_spec_sha256'],
       'implementation_revision':spec['implementation_revision'],'known_limitations':spec['known_limitations']+['Trusted educational inputs only; no hostile-code sandbox or external scientific certification. Timing is informational and not comparable across hardware.'],
       'result_id':result_id,'case_spec_version':spec['spec_version'],'execution_status':e['status'],'comparability_eligible':False,
       'correctness_gate_result':{'status':'PASSED' if passed else 'FAILED','checks_evaluated':e['checks'],'failure_reason':e['failure_reason']},
       'input_configuration':{'profile':PROFILE,'workload_id':spec['workload']['workload_id'],'equivalence_key':spec['workload']['equivalence_key'],'source_sha256':e['source_sha256']},
       'execution_environment':env,'deterministic_metrics':[],'warnings':[],
       'execution_evidence':{'command':'python -B runner.py --case '+spec['benchmark_id'],'started_utc':begin,'finished_utc':finish,'harness_revision':revision,'artifact_sha256':digest(canonical(e))},
       'reproducibility_metadata':{'validation_level':'L0','license_status':'NOASSERTION','acm_claim_scope':'repeatability_only','ai_assisted_generation':True,'human_reviewer':None}}
    if passed and spec['benchmark_id'].startswith('cs.'):
        r['deterministic_metrics']=[{'metric_id':'merge_comparisons','unit':'comparisons','workload_key':x['workload_key'],'value':x['count_samples'][0]} for x in e['runs']]
        r['timing_measurements']=[{'metric_id':'wall_clock_duration','unit':'s','ci_gating_mode':'informational','workload_key':x['workload_key'],'raw_samples':x['wall_seconds'],'median':statistics.median(x['wall_seconds']),'min':min(x['wall_seconds']),'max':max(x['wall_seconds'])} for x in e['runs']]
    elif passed:
        r['numerical_errors']=[{'metric_id':'terminal_abs_error','unit':'1','workload_key':x['workload_key'],'value':x['abs_error']} for x in e['runs']]
        r['deterministic_metrics']=[{'metric_id':'observed_convergence_order','unit':'1','workload_key':'coarse-to-fine','value':e['observed_convergence_order']}]
    return r

def verify_bundle(spec,r,e):
    validate_case(spec);validate_result(r)
    require(spec==CASES.get(spec['benchmark_id']),'UNSUPPORTED_CASE')
    env=r['execution_environment'];fp=env['environment_fingerprint_sha256'];body=dict(env);body.pop('environment_fingerprint_sha256')
    require(fp==digest(canonical(body))==e['environment_fingerprint_sha256'],'ENVIRONMENT_DIGEST_MISMATCH')
    require(e['profile']==PROFILE and e['case_spec_sha256']==spec['case_spec_sha256'],'CASE_DIGEST_MISMATCH')
    key=spec['target_implementation']['repository']+'/'+spec['target_implementation']['path']
    require(e['source_sha256']==PINS[key]['sha256'],'SOURCE_PIN_MISMATCH')
    ev=r['execution_evidence']
    require(r==record_from_evidence(spec,e,env,ev['harness_revision'],ev['started_utc'],ev['finished_utc'],r['result_id']),'BUNDLE_MISMATCH')
    require((e['status']=='PASSED' and e['failure_reason'] is None) or (e['status']!='PASSED' and e['failure_reason'] and not e['runs']),'INVALID_EVIDENCE')
    require(datetime.fromisoformat(ev['started_utc'])<=datetime.fromisoformat(ev['finished_utc']),'INVALID_EVIDENCE')
    if e['status']=='PASSED':
        require(set(spec['correctness_prerequisites']['required_checks'])<=set(e['checks']),'INVALID_EVIDENCE')
        if spec['benchmark_id'].startswith('cs.'):
            keys={f"{p['n']}:{d}" for p in spec['workload']['parameters'] for d in ['sorted','reverse','seeded','interleaved']}
            require(len(e['runs'])==len(keys) and {x['workload_key'] for x in e['runs']}==keys,'INVALID_EVIDENCE')
            inputs={f'{n}:{label}':(n,label,a) for n,label,a in sorting_inputs(spec)}
            for x in e['runs']:
                n,label,a=inputs[x['workload_key']];lo=n*(n.bit_length()-1)//2;hi=n*(n.bit_length()-1)-n+1
                require(x['input_sha256']==digest(canonical(a)),'INVALID_EVIDENCE')
                require(issha(x['input_sha256']) and len(x['count_samples'])==len(x['wall_seconds'])==spec['repeat_count'] and len(set(x['count_samples']))==1 and all(type(y) is int and lo<=y<=hi and (label not in ('sorted','reverse') or y==lo) and (label!='interleaved' or y==hi) for y in x['count_samples']) and all(type(y) in (int,float) and y>=0 for y in x['wall_seconds']),'INVALID_EVIDENCE')
        else:
            require(len(e['runs'])==len(spec['workload']['parameters']),'INVALID_EVIDENCE')
            for x,p in zip(e['runs'],spec['workload']['parameters']):
                k=p['gain_k'];u=p['u_const'];expected=k*u+(p['x0']-k*u)*math.exp(-p['dt_s']*p['steps']/p['tau_s'])
                require(x['input_sha256']==digest(canonical(p)) and x['dt_s']==p['dt_s'] and x['expected']==expected and x['abs_error']==abs(x['terminal']-expected) and x['abs_error']>0,'INVALID_EVIDENCE')
            coarse,fine=e['runs'];tol=spec['numerical_tolerances']
            order=math.log(coarse['abs_error']/fine['abs_error'])/math.log(coarse['dt_s']/fine['dt_s'])
            require(order==e['observed_convergence_order'] and tol['expected_order_range'][0]<=order<=tol['expected_order_range'][1] and math.isclose(fine['terminal'],fine['expected'],abs_tol=tol['abs_tol'],rel_tol=tol['rel_tol']),'INVALID_EVIDENCE')
    return r

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',choices=CASES,required=True);parser.add_argument('--anchors',default=os.environ.get('AZWORX_ANCHORS'));parser.add_argument('--harness-revision',required=True)
    args=parser.parse_args();require(args.anchors,'MISSING_ANCHORS')
    r,e=run_case(CASES[args.case],args.anchors,harness_revision=args.harness_revision)
    sys.stdout.buffer.write(canonical({'result':r,'evidence':e})+b'\n')
    return 0 if r['execution_status']=='PASSED' else 1
if __name__=='__main__':sys.exit(main())
