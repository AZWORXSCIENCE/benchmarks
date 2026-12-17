"""Test-only loader of host-provided, hash-pinned domain source; never from a case path."""
import json,os,runpy,hashlib,math,unittest
from pathlib import Path
from support import *
ROOT=Path(__file__).parent
CASES=strict_load((ROOT/'cases.json').read_bytes())
PINS=strict_load((ROOT/'pins.json').read_bytes())
def anchor(repo,slug):
    key=f'{repo}/concepts/{slug}/examples.py';pin=PINS[key]
    p=Path(os.environ['AZWORX_ANCHORS'])/key
    b=p.read_bytes()
    if digest(b)!=pin['sha256']:raise AssertionError('domain source hash mismatch: '+key)
    return runpy.run_path(str(p))
def subset(actual,expected,abs_tol=0,rel_tol=0):
    if isinstance(expected,dict):
        assert isinstance(actual,dict),(actual,expected)
        for k,v in expected.items():
            assert k in actual,k
            subset(actual[k],v,abs_tol,rel_tol)
    elif isinstance(expected,list):
        assert isinstance(actual,(list,tuple)) and len(actual)==len(expected),(actual,expected)
        for a,b in zip(actual,expected):subset(a,b,abs_tol,rel_tol)
    elif type(expected) in (int,float) and type(actual) in (int,float):
        assert math.isclose(actual,expected,abs_tol=abs_tol,rel_tol=rel_tol),(actual,expected)
    else:assert type(actual)==type(expected) and actual==expected,(actual,expected)
def expect_error(code,fn,*a,**kw):
    try:fn(*a,**kw)
    except ContractError as e:
        assert e.code==code,(e.code,code,str(e))
    else:raise AssertionError('missing rejection '+code)
def install(cls,runner):
    for c in CASES:
        def test(self,c=c):runner(c)
        setattr(cls,'test_'+c['id'].replace('-','_'),test)
