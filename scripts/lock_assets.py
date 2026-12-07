"""Resolve file-specific identities before publishing an image. Never persist credentials."""
import asyncio
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, parse_qs, unquote
import aiohttp
from setup_models import response, headers_for, pieces

ROOT = Path(__file__).resolve().parents[1]
async def metadata(session, url):
    async with session.get(url, headers=headers_for(url), allow_redirects=False) as reply:
        if reply.status != 200:
            raise ValueError(f"metadata HTTP {reply.status} at {urlsplit(url).hostname}")
        return await reply.json(content_type=None)

async def hf(session, url):
    repo, tail = urlsplit(url).path.lstrip('/').split('/resolve/', 1)
    rev, path = tail.split('/', 1)
    data = await metadata(session, f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true')
    item = next(x for x in data['siblings'] if x['rfilename'] == unquote(path))
    commit = data['sha']
    assert re.fullmatch('[0-9a-f]{40}', commit)
    return item['lfs']['sha256'], item['size'], f'https://huggingface.co/{repo}/resolve/{commit}/{path}'

async def civ(session, url):
    u = urlsplit(url)
    version = int(u.path.split('/')[-1])
    fid = int(parse_qs(u.query)['fileId'][0])
    for host in ('civitai.com', 'civitai.red'):
        try:
            data = await metadata(session, f'https://{host}/api/v1/model-versions/{version}')
            assert data['id'] == version
            item = next(f for f in data['files'] if f['id'] == fid)
            return item['hashes']['SHA256'].lower(), item['name']
        except (aiohttp.ClientError, OSError, ValueError, StopIteration, KeyError):
            continue
    raise ValueError(f'Supply Civitai version {version}, file {fid} metadata with published SHA-256, or a verified same-file HF resolve URL')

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
        if urlsplit(first).hostname == 'huggingface.co':
            for url in a['urls']:
                try:
                    digest, remote_size, pinned = await hf(session,url)
                    if a.get('sha256',digest) != digest or (size and remote_size != size):
                        raise ValueError('HF identity mismatch')
                    a['sha256'], size = digest, remote_size
                    pending.append(pinned)
                except (OSError, ValueError, aiohttp.ClientError, KeyError):
                    continue
        else:
            digest, provider_name = await civ(session,first)
            if a.get('sha256',digest) != digest:
                raise ValueError('Civitai hash changed')
            a.update(sha256=digest, provider_filename=provider_name)
            pending.extend(a['urls'])
            if a.get('candidate_hf'):
                try:
                    other, _, pinned = await hf(session,a['candidate_hf'])
                    if other == digest:
                        pending.append(pinned)
                except (OSError, ValueError, aiohttp.ClientError, KeyError):
                    pass
        for url in pending:
            try:
                size = await probe(session,url,size)
                urls.append(url)
            except (aiohttp.ClientError, OSError, ValueError):
                continue
        if not urls or not re.fullmatch('[a-f0-9]{64}',a.get('sha256','')):
            raise ValueError('need a direct same-SHA-256 URL that serves nonzero 206 byte ranges')
        a.update(bytes=size,urls=urls)
        print(f"{name}: {size} bytes, {pieces(size)} pieces, sha256={a['sha256']}")
        return a
    except Exception as exc:
        raise RuntimeError(f"{name} (nodes {a['nodes']}): {exc}") from None

async def main():
    records=json.loads((ROOT/'manifest/assets.json').read_text())
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45),auto_decompress=False) as session:
        locked=await asyncio.gather(*(lock(session,a) for a in records),return_exceptions=True)
    failures=[str(r) for r in locked if isinstance(r,Exception)]
    if failures:
        raise SystemExit('\n'.join(failures))
    (ROOT/'manifest/assets.lock.json').write_text(json.dumps(locked,indent=2)+'\n')
    total=sum(a['bytes'] for a in locked)
    peak=total+sum(a['bytes'] for a in locked if pieces(a['bytes'])>1)
    print(f"Verified transfer GB {total/1e9:.3f}; peak staging + final GB {peak/1e9:.3f}; enabled character adds ~0.457 GB transfer / ~0.914 GB peak.")

if __name__=='__main__':
    asyncio.run(main())
