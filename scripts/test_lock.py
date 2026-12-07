"""Prove a namesake mirror is excluded until its provider hashes agree."""
import unittest
from unittest.mock import AsyncMock,patch
import lock_assets as m

class IdentityLock(unittest.IsolatedAsyncioTestCase):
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
