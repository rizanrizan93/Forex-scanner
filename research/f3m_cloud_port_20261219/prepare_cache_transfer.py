"""Receive a private research price cache; no broker/session operations."""
import base64,hashlib,json,os,re,sqlite3,sys,uuid
from pathlib import Path
ROOT=Path('/var/lib/rizan-f3m-preload')
KEY=ROOT/'transfer-key.pem'
AAD=b'F3M-private-preload-v1'
def main(source):
    from cryptography.hazmat.primitives import serialization,hashes
    from cryptography.hazmat.primitives.asymmetric import rsa,padding
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not KEY.exists():
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        KEY.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));KEY.chmod(0o600)
    key=serialization.load_pem_private_key(KEY.read_bytes(),password=None)
    public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    folder=source/'research/f3m_cloud_port_20261219'
    envelope=folder/'F3M_HISTORY_TRANSFER_ENVELOPE.json'
    if not envelope.exists():
        available=next((line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')),None)
        print('F3M_CACHE_TRANSFER_PUBLIC '+json.dumps({'public_key':base64.b64encode(public).decode(),'available_memory_kib':available}),flush=True);return
    data=json.loads(envelope.read_text())
    if data.get('schema')!=2 or len(data['parts'])>512:raise ValueError('TRANSFER_SCHEMA')
    secret=key.decrypt(base64.b64decode(data['key']),padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    decoder=Cipher(algorithms.AES(secret),modes.GCM(base64.b64decode(data['nonce']),base64.b64decode(data['tag']))).decryptor()
    decoder.authenticate_additional_data(AAD)
    stage=ROOT/('received-'+uuid.uuid4().hex+'.sqlite3');digest=hashlib.sha256();count=0
    try:
        with stage.open('wb') as output:
            stage.chmod(0o600)
            for part in data['parts']:
                if not re.fullmatch(r'part[0-9]{4}\.bin',part['file']):raise ValueError('TRANSFER_PART_NAME')
                body=(folder/'encrypted_price_cache'/part['file']).read_bytes();count+=len(body)
                if count>512*1024*1024 or len(body)!=part['bytes'] or hashlib.sha256(body).hexdigest()!=part['sha256']:raise ValueError('TRANSFER_PART_DIGEST')
                decoded=decoder.update(body);digest.update(decoded);output.write(decoded)
            final=decoder.finalize();digest.update(final);output.write(final);output.flush();os.fsync(output.fileno())
        if digest.hexdigest()!=data['database_sha256']:raise ValueError('TRANSFER_DATABASE_DIGEST')
        from price_cache import PriceCache
        manifest=PriceCache(stage).manifest()
        if not manifest['ready'] or manifest['dataset_id']!=data['dataset_id']:raise ValueError('TRANSFER_DATASET_IDENTITY')
        with sqlite3.connect(stage.as_uri()+'?mode=ro',uri=True) as db:
            if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('TRANSFER_DATABASE_CHECK')
        destination=Path('/var/lib/rizan-f3m-bridge')
        if not destination.is_dir():raise ValueError('BRIDGE_STATE_DIRECTORY_MISSING')
        temporary=destination/('cache-install-'+uuid.uuid4().hex+'.tmp')
        try:
            import shutil
            with stage.open('rb') as inp,temporary.open('wb') as out:
                shutil.copyfileobj(inp,out,1024*1024);out.flush();os.fsync(out.fileno())
            owner=destination.stat();os.chown(temporary,owner.st_uid,owner.st_gid);temporary.chmod(0o600)
            os.replace(temporary,destination/'frozen-price-cache.sqlite3')
            fd=os.open(destination,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:temporary.unlink(missing_ok=True)
        print('F3M_PRICE_CACHE_INSTALLED '+json.dumps({'dataset_id':manifest['dataset_id'],'from':manifest['from'],'through':manifest['through'],
              'symbols':manifest['symbols'],'database_sha256':digest.hexdigest(),'broker_orders':0,'service_restarted':False}),flush=True)
    finally:stage.unlink(missing_ok=True)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
