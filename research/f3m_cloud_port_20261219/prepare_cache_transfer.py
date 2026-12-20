"""Private Library-to-VPS archive transfer using standard authenticated encryption.
Only the public transfer key and final archive verification are logged.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path('/var/lib/rizan-f3m-preload')
KEY=ROOT/'transfer-key.pem'
AAD=b'F3M-private-preload-v1'

def main(source):
    from cryptography.hazmat.primitives import serialization,hashes
    from cryptography.hazmat.primitives.asymmetric import rsa,padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not KEY.exists():
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        KEY.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        KEY.chmod(0o600)
    key=serialization.load_pem_private_key(KEY.read_bytes(),password=None)
    public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    envelope=source/'research/f3m_cloud_port_20261219/F3M_HISTORY_TRANSFER_ENVELOPE.json'
    if not envelope.exists():
        available=next((line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')),None)
        print('F3M_CACHE_TRANSFER_PUBLIC '+json.dumps({'public_key':base64.b64encode(public).decode(),'available_memory_kib':available}),flush=True)
        return
    data=json.loads(envelope.read_text())
    if data.get('schema')!=1:raise ValueError('TRANSFER_SCHEMA')
    secret=key.decrypt(base64.b64decode(data['key']),padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    body=json.loads(AESGCM(secret).decrypt(base64.b64decode(data['nonce']),base64.b64decode(data['ciphertext']),AAD))
    helpers=ROOT/'transfer-helpers';helpers.mkdir(mode=0o700,exist_ok=True)
    for name in ['library_file_transfer.py','library_hosted_apps.py']:
        content=base64.b64decode(body['helpers'][name]['content'])
        if hashlib.sha256(content).hexdigest()!=body['helpers'][name]['sha256']:raise ValueError('TRANSFER_HELPER_DIGEST')
        (helpers/name).write_bytes(content);(helpers/name).chmod(0o600)
    archives=ROOT/'archives';archives.mkdir(mode=0o700,exist_ok=True)
    verified=[]
    for item in body['files']:
        name=item['name']
        if Path(name).name!=name or not name.endswith('.zip'):raise ValueError('TRANSFER_ARCHIVE_NAME')
        target=archives/name
        if target.exists() and hashlib.file_digest(target.open('rb'),'sha256').hexdigest()==item['sha256']:
            verified.append(name);continue
        transfer=item['transfer']
        if not transfer.get('download_url'):raise ValueError('REMOTE_TRANSFER_REQUIRES_SIGNED_DOWNLOAD')
        done=subprocess.run([sys.executable,str(helpers/'library_file_transfer.py'),'materialize',str(target),'--expected-sha256',item['sha256']],
            input=json.dumps(transfer),capture_output=True,text=True,timeout=240)
        if done.returncode:raise RuntimeError('LIBRARY_TRANSFER_FAILED_'+name)
        if hashlib.file_digest(target.open('rb'),'sha256').hexdigest()!=item['sha256']:raise ValueError('TRANSFER_ARCHIVE_DIGEST')
        target.chmod(0o600);verified.append(name)
    print('F3M_CACHE_ARCHIVES_VERIFIED '+json.dumps({'archives':verified,'broker_orders':0}),flush=True)

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
