"""Small offline contract primitives; draft L0 / NOASSERTION."""
import hashlib,json,math,re
from pathlib import Path
from jsonschema import Draft202012Validator

class ContractError(ValueError):
    def __init__(self,code,detail=''):
        self.code=code
        super().__init__(detail or code)

def require(condition,code,detail=''):
    if not condition: raise ContractError(code,detail)

def finite(x,depth=0):
    require(depth<=40,'NONFINITE_VALUE_REJECTED','nesting limit')
    if type(x) is float: require(math.isfinite(x),'NONFINITE_VALUE_REJECTED')
    elif isinstance(x,dict):
        require(all(type(k) is str for k in x),'INVALID_JSON_KEY')
        for v in x.values(): finite(v,depth+1)
    elif isinstance(x,(list,tuple)):
        for v in x: finite(v,depth+1)
    else: require(type(x) in (str,int,bool,type(None)),'INVALID_JSON_TYPE')
    return x

def strict_load(raw):
    def pairs(seq):
        result={}
        for k,v in seq:
            require(k not in result,'DUPLICATE_JSON_KEY')
            result[k]=v
        return result
    def reject(_):raise ContractError('NONFINITE_VALUE_REJECTED')
    require(len(raw)<=8_388_608,'INPUT_SIZE_LIMIT')
    return finite(json.loads(raw,object_pairs_hook=pairs,parse_constant=reject))

def canonical(x):
    finite(x)
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def digest(x):return hashlib.sha256(x).hexdigest()
def issha(x,n=64):return isinstance(x,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',x) is not None

def schema_validate(x):
    finite(x)
    cid=x.get('contract_id') if isinstance(x,dict) else None
    require(isinstance(cid,str) and bool(re.fullmatch(r'[a-z-]+\.[a-z-]+\.v0\.1',cid)),'SCHEMA_INVALID')
    p=Path(__file__).parent/'contracts'/(cid+'.schema.json')
    require(p.is_file(),'SCHEMA_INVALID','unknown local contract')
    errors=list(Draft202012Validator(strict_load(p.read_bytes())).iter_errors(x))
    require(not errors,'SCHEMA_INVALID', '; '.join(e.message for e in errors[:3]))
    return x
