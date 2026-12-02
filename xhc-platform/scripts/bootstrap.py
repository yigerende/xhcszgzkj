"""Install project-local development tools. Does not change system PATH or services."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / '.tools'
LOCAL = ROOT / '.local'

def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()

def install(name, url, checksum, algorithm, directory):
    target = TOOLS / directory
    if target.exists():
        print(f'{name}: available', flush=True)
        return str(target)
    archive = TOOLS / (name + '.zip')
    if not archive.exists():
        print(f'{name}: downloading', flush=True)
        with urllib.request.urlopen(url, timeout=90) as response, archive.open('wb') as file:
            while block := response.read(1024 * 1024): file.write(block)
    digest = hashlib.new(algorithm, archive.read_bytes()).hexdigest()
    if digest.lower() != checksum.lower():
        raise RuntimeError(f'{name}: checksum mismatch; remove {archive} and retry')
    with zipfile.ZipFile(archive) as file: file.extractall(TOOLS)
    if not target.exists(): raise RuntimeError(f'{name}: unexpected archive structure')
    print(f'{name}: installed', flush=True)
    return str(target)

def main():
    TOOLS.mkdir(exist_ok=True)
    LOCAL.mkdir(exist_ok=True)
    node_version = '24.22.0'
    node_file = f'node-v{node_version}-win-x64.zip'
    node_sha = next(line.split()[0] for line in fetch(f'https://nodejs.org/dist/v{node_version}/SHASUMS256.txt').decode().splitlines() if line.endswith('  ' + node_file))
    maven_version = '3.9.11'
    maven_url = f'https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/{maven_version}/apache-maven-{maven_version}-bin.zip'
    maven_sha = fetch(maven_url + '.sha512').decode().split()[0]
    specs = [
        ('java', 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.12.1%2B1/OpenJDK21U-jdk_x64_windows_hotspot_21.0.12.1_1.zip', 'f9d6e191ab098c0d416e7d588a24420a8621cd2f4720dab2459b8b7b2d2d8b4e', 'sha256', 'jdk-21.0.12.1+1'),
        ('node', f'https://nodejs.org/dist/v{node_version}/{node_file}', node_sha, 'sha256', f'node-v{node_version}-win-x64'),
        ('maven', maven_url, maven_sha, 'sha512', f'apache-maven-{maven_version}')
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        paths = list(executor.map(lambda spec: install(*spec), specs))
    config = dict(zip(['java','node','maven'], paths))
    pg = os.environ.get('XHC_PG_BIN', 'C:/Program Files/PostgreSQL/18/bin')
    if not Path(pg, 'initdb.exe').exists(): raise RuntimeError('Set XHC_PG_BIN to PostgreSQL 18 bin directory')
    config['postgres'] = pg
    (LOCAL/'tools.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
    (ROOT/'docs'/'tool-checksums.json').parent.mkdir(exist_ok=True)
    (ROOT/'docs'/'tool-checksums.json').write_text(json.dumps([{'name':s[0],'url':s[1],'checksum':s[2],'algorithm':s[3]} for s in specs], indent=2), encoding='utf-8')
    print('Project-local toolchain ready.', flush=True)

if __name__ == '__main__': main()
