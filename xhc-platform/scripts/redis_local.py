"""Project-owned Redis-compatible Windows instance; never operate the existing system service."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import redis

def runtime(root):
    path=Path(os.environ.get('XHC_REDIS_EXECUTABLE',r'C:\Program Files\Memurai\memurai.exe')).resolve()
    if not path.is_file():raise RuntimeError('Install Memurai on Windows or set XHC_REDIS_EXECUTABLE. See docs/redis-implementation.md.')
    version=subprocess.run([str(path),'--version'],capture_output=True,text=True,timeout=10,check=True).stdout.strip()
    (root/'.local/redis-runtime.json').write_text(json.dumps({'executable':str(path),'version':version,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},indent=2),encoding='utf-8')
    return path

def client(password):
    return redis.Redis(host='127.0.0.1',port=16379,password=password,socket_connect_timeout=2,socket_timeout=2,decode_responses=True)

def start(root,password,launch,alive,state,port_open):
    info=state().get('redis')
    if alive(info):
        client(password).ping();print('redis: already running',flush=True);return
    if port_open(16379):raise RuntimeError('Port 16379 belongs to an unowned process; refusing to connect or stop it')
    exe=runtime(root);data=root/'.local/redis-data';data.mkdir(parents=True,exist_ok=True)
    config=root/'.local/redis.conf'
    config.write_text('\n'.join([
        'bind 127.0.0.1','port 16379','protected-mode yes','daemonize no',
        'requirepass '+password,'databases 16','timeout 0','tcp-keepalive 60',
        # Launch cwd is the project root. Relative ASCII avoids Memurai's config path encoding issue.
        'dir .local/redis-data','dbfilename dump.rdb','appendonly yes','appendfsync everysec',
        'save 900 1','save 300 10','maxmemory 128mb','maxmemory-policy noeviction',
        'loglevel notice','logfile ""',''
    ]),encoding='utf-8')
    launch('redis',[exe,config],16379)
    for _ in range(40):
        try:
            if client(password).ping():print('redis: ready on 127.0.0.1:16379 (authenticated)',flush=True);return
        except redis.RedisError:pass
        if not alive(state().get('redis')):raise RuntimeError('Project Redis exited; inspect .local/redis.log')
        time.sleep(.25)
    raise RuntimeError('Project Redis startup timeout; inspect .local/redis.log')

def stop(password):
    connection=redis.Redis(host='127.0.0.1',port=16379,password=password,socket_connect_timeout=2,socket_timeout=20)
    connection.shutdown(save=True)

def healthy(password):
    try:return bool(client(password).ping())
    except redis.RedisError:return False
