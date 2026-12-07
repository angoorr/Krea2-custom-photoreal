"""Prove a namesake mirror is excluded until its provider hashes agree."""
import unittest
import gzip
import json
import aiohttp
from aiohttp import web
from unittest.mock import AsyncMock,patch
import lock_assets as m

class IdentityLock(unittest.IsolatedAsyncioTestCase):
    async def test_compressed_metadata_and_raw_range_share_session(self):
        payload={'id':3145550,'files':[{'id':3026008,'name':'KRASTINT8.safetensors','hashes':{'SHA256':'a'*64}}]}
        async def metadata(request):
            return web.Response(body=gzip.compress(json.dumps(payload).encode()),
                headers={'Content-Type':'application/json','Content-Encoding':'gzip'})
        async def weight(request):
            self.assertEqual(request.headers['Range'],'bytes=1-1')
            self.assertEqual(request.headers['Accept-Encoding'],'identity')
            return web.Response(status=206,body=b'x',headers={'Content-Range':'bytes 1-1/123'})
        app=web.Application()
        app.router.add_get('/metadata',metadata)
        app.router.add_get('/weight',weight)
        from aiohttp.test_utils import TestServer
        async with TestServer(app) as server, aiohttp.ClientSession(auto_decompress=False) as session:
            self.assertEqual(await m.metadata(session,str(server.make_url('/metadata'))),payload)
            self.assertEqual(await m.probe(session,str(server.make_url('/weight')),123),123)

    async def test_pinned_record_still_requires_real_probe(self):
        row=dict(destination='loras/test.safetensors',nodes=[2],sha256='a'*64,bytes=123,
                 urls=['https://huggingface.co/test/repo/resolve/'+'1'*40+'/test.safetensors'])
        with patch.object(m,'hf',AsyncMock()) as lookup,patch.object(m,'probe',AsyncMock(side_effect=OSError('HTTP 403'))):
            with self.assertRaisesRegex(RuntimeError,'HTTP 403'):
                await m.lock(None,row)
            lookup.assert_not_awaited()

    async def test_candidate_digest_gate(self):
        for matches in (True,False):
            with self.subTest(matches=matches):
                primary='https://civitai.red/api/download/models/3145550?fileId=3026008'
                mirror='https://huggingface.co/test/repo/resolve/revision/model.safetensors'
                row=dict(destination='diffusion_models/KRASTINT8.safetensors',nodes=[1],urls=[primary],candidate_hf=mirror)
                with patch.object(m,'civ',AsyncMock(return_value=('a'*64,'provider.safetensors'))),patch.object(m,'hf',AsyncMock(return_value=(('a' if matches else 'b')*64,123,mirror))),patch.object(m,'probe',AsyncMock(return_value=123)):
                    locked=await m.lock(None,row)
                self.assertEqual(mirror in locked['urls'],matches)
                self.assertEqual(locked['bytes'],123)
    async def test_unresumable_sources(self):
        row=dict(destination='loras/adapter.safetensors',nodes=[2],urls=['https://huggingface.co/test/repo/resolve/main/adapter.safetensors'])
        with patch.object(m,'hf',AsyncMock(return_value=('c'*64,123,'https://huggingface.co/test/repo/resolve/revision/adapter.safetensors'))),patch.object(m,'probe',AsyncMock(side_effect=ValueError('HTTP 200'))), self.assertRaisesRegex(RuntimeError,'nonzero 206'):
            await m.lock(None,row)

if __name__=='__main__':unittest.main(verbosity=2)
