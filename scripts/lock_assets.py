"""Resolve file-specific identities before publishing an image. Never persist credentials."""
import asyncio
import json
from pathlib import Path
import re
import os
from urllib.parse import urlsplit, parse_qs, unquote
import aiohttp
from setup_models import response, headers_for, pieces

ROOT = Path(__file__).resolve().parents[1]
SOURCE_MANIFEST = Path(os.environ.get('ASSET_SOURCE_MANIFEST', ROOT/'manifest'/'assets.json'))
LOCK_OUTPUT = Path(os.environ.get('ASSET_LOCK_OUTPUT', ROOT/'manifest'/'assets.lock.json'))
NETWORK_ERRORS = (aiohttp.ClientError, OSError, asyncio.IncompleteReadError)

def diagnostic(exc):
    # aiohttp exception messages may contain signed CDN query strings.
    if isinstance(exc, (aiohttp.ClientError, asyncio.IncompleteReadError)):
        return type(exc).__name__
    return str(exc) if isinstance(exc,(ValueError,OSError)) else type(exc).__name__

async def metadata(session, url):
    headers = {**headers_for(url), 'Accept': 'application/json', 'Accept-Encoding':'gzip, deflate'}
    # Only metadata is decompressed. Model ranges must be raw representation bytes.
    async with session.get(url, headers=headers, auto_decompress=True, allow_redirects=False) as reply:
        if reply.status != 200:
            raise ValueError(f"metadata HTTP {reply.status} at {urlsplit(url).hostname}")
        try:
            return await reply.json(content_type=None)
        except (UnicodeError, json.JSONDecodeError):
            raise ValueError(f"non-JSON metadata at {urlsplit(url).hostname}, HTTP {reply.status}") from None

async def hf(session, url):
    repo, tail = urlsplit(url).path.lstrip('/').split('/resolve/', 1)
    rev, path = tail.split('/', 1)
    data = await metadata(session, f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true')
    item = next((x for x in data['siblings'] if x['rfilename'] == unquote(path)),None)
    if item is None:
        raise ValueError('filename absent from HF revision')
    commit = data['sha']
    if not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('missing immutable HF commit')
    return item['lfs']['sha256'], item['size'], f'https://huggingface.co/{repo}/resolve/{commit}/{path}'

async def civ(session, url):
    u = urlsplit(url)
    version = int(u.path.split('/')[-1])
    fid = int(parse_qs(u.query)['fileId'][0])
    failures=[]
    for host in ('civitai.com', 'civitai.red'):
        try:
            data = await metadata(session, f'https://{host}/api/v1/model-versions/{version}')
            if str(data.get('id')) != str(version):
                raise ValueError('version ID mismatch')
            item = next((f for f in data['files'] if str(f.get('id')) == str(fid)),None)
            if not item:
                raise ValueError('requested file ID absent')
            digest=item['hashes']['SHA256'].lower()
            if not re.fullmatch('[0-9a-f]{64}',digest):
                raise ValueError('invalid published SHA-256')
            return digest, item['name']
        except (*NETWORK_ERRORS, ValueError, KeyError, TypeError) as exc:
            failures.append(f'{host}: {diagnostic(exc)}')
    raise ValueError(f'Civitai version {version}, file {fid}: '+ '; '.join(failures))

async def probe(session, url, size):
    async with response(session, url, 1, 1) as r:
        m = re.fullmatch(r'bytes 1-1/(\d+)', r.headers.get('Content-Range',''))
        if not m or len(await r.content.readexactly(1)) != 1:
            raise ValueError('invalid nonzero byte response')
        total = int(m[1])
        if size and size != total:
            raise ValueError('source length mismatch')
        return total

async def lock(session, a):
    name = a['destination']
    try:
        first = a['urls'][0]
        size = a.get('bytes')
        urls = []
        pending = []
        failures = []
        pinned = bool(size and re.fullmatch('[0-9a-f]{64}', a.get('sha256','')))
        if urlsplit(first).hostname == 'huggingface.co':
            for url in a['urls']:
                try:
                    if pinned and re.search(r'/resolve/[0-9a-f]{40}/',urlsplit(url).path):
                        pending.append(url)
                        continue
                    digest, remote_size, resolved = await hf(session,url)
                    if a.get('sha256',digest) != digest or (size and remote_size != size):
                        raise ValueError('HF identity mismatch')
                    a['sha256'], size = digest, remote_size
                    pending.append(resolved)
                except (*NETWORK_ERRORS, ValueError, KeyError) as exc:
                    failures.append('HF metadata: '+diagnostic(exc))
        else:
            if pinned:
                digest=a['sha256']
            else:
                digest, a['provider_filename'] = await civ(session,first)
            if a.get('sha256',digest) != digest:
                raise ValueError('Civitai hash changed')
            a.update(sha256=digest)
            pending.extend(a['urls'])
            if a.get('candidate_hf'):
                try:
                    other, _, pinned = await hf(session,a['candidate_hf'])
                    if other == digest:
                        pending.append(pinned)
                except (*NETWORK_ERRORS, ValueError, KeyError) as exc:
                    failures.append('HF mirror metadata: '+diagnostic(exc))
        for url in pending:
            try:
                size = await probe(session,url,size)
                urls.append(url)
            except (*NETWORK_ERRORS, ValueError) as exc:
                failures.append(f'{urlsplit(url).hostname} range: {diagnostic(exc)}')
        if not urls or not re.fullmatch('[a-f0-9]{64}',a.get('sha256','')):
            raise ValueError('need verified nonzero 206 byte ranges: '+'; '.join(failures))
        a.update(bytes=size,urls=urls)
        print(f"{name}: {size} bytes, {pieces(size)} pieces, sha256={a['sha256']}")
        return a
    except Exception as exc:
        raise RuntimeError(f"{name} (nodes {a['nodes']}): {exc}") from None

async def main():
    records=json.loads(SOURCE_MANIFEST.read_text())
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45),auto_decompress=False,trust_env=True) as session:
        async def retry(record):
            for attempt in range(3):
                try:
                    return await lock(session,dict(record))
                except RuntimeError as exc:
                    print(f'Asset check {attempt+1}/3: {exc}',flush=True)
                    if attempt==2:raise
                    await asyncio.sleep(2**(attempt+1))
        locked=await asyncio.gather(*(retry(a) for a in records),return_exceptions=True)
    failures=[str(r) for r in locked if isinstance(r,Exception)]
    if failures:
        raise SystemExit('\n'.join(failures))
    LOCK_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    LOCK_OUTPUT.write_text(json.dumps(locked,indent=2)+'\n')
    total=sum(a['bytes'] for a in locked)
    peak=total+sum(a['bytes'] for a in locked if pieces(a['bytes'])>1)
    print(f"Verified transfer GB {total/1e9:.3f}; peak staging + final GB {peak/1e9:.3f}; enabled character adds ~0.457 GB transfer / ~0.914 GB peak.")

if __name__=='__main__':
    asyncio.run(main())
