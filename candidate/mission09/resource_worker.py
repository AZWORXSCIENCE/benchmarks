"""Linux-only hard ceilings for trusted educational model calls; not a security sandbox."""
import os
import signal
import tempfile
import time
import resource
from support import canonical, strict_load, require, ContractError

def bounded_call(call, kwargs, *, timeout_s, memory_mib=256, output_bytes=8*1024*1024):
    require(type(memory_mib) is int and 1 <= memory_mib <= 512, 'MEMORY_LIMIT_EXCEEDED')
    require(0 < timeout_s <= 120, 'TIME_LIMIT_EXCEEDED')
    require(type(output_bytes) is int and 1024 <= output_bytes <= 8*1024*1024, 'RESULT_SIZE_LIMIT_EXCEEDED')
    with tempfile.TemporaryFile() as f:
        pid = os.fork()
        if pid == 0:
            try:
                resource.setrlimit(resource.RLIMIT_AS, (memory_mib*1048576,)*2)
                resource.setrlimit(resource.RLIMIT_FSIZE, (output_bytes,)*2)
                resource.setrlimit(resource.RLIMIT_CORE, (0,0))
                try:
                    result = {'value': call(**kwargs)}
                except MemoryError:
                    result = {'error':'MEMORY_LIMIT_EXCEEDED'}
                except (ValueError, TypeError, OverflowError) as exc:
                    result = {'error':'NUMERICAL_OVERFLOW' if isinstance(exc, OverflowError) or 'overflow' in str(exc).lower() else 'DOMAIN_CONSTRAINT_VIOLATION'}
                data = canonical(result)
                if len(data) > output_bytes:
                    data = canonical({'error':'RESULT_SIZE_LIMIT_EXCEEDED'})
                f.write(data)
                f.flush()
                os._exit(0)
            except MemoryError:
                os._exit(71)
            except BaseException:
                os._exit(72)
        deadline = time.monotonic() + timeout_s
        reaped = False
        try:
            while True:
                done, status = os.waitpid(pid, os.WNOHANG)
                if done:
                    reaped = True
                    break
                if time.monotonic() >= deadline:
                    raise ContractError('TIME_LIMIT_EXCEEDED')
                time.sleep(min(.005, max(0, deadline-time.monotonic())))
            require(time.monotonic() <= deadline, 'TIME_LIMIT_EXCEEDED')
            require(os.WIFEXITED(status) and os.WEXITSTATUS(status) != 71, 'MEMORY_LIMIT_EXCEEDED' if os.WIFEXITED(status) else 'WORKER_ERROR')
            require(os.WEXITSTATUS(status)==0,'WORKER_ERROR')
            f.seek(0)
            payload = strict_load(f.read(output_bytes+1))
            if 'error' in payload:
                raise ContractError(payload['error'])
            return payload['value']
        finally:
            if not reaped:
                try: os.kill(pid, signal.SIGKILL)
                except ProcessLookupError: pass
                os.waitpid(pid,0)
