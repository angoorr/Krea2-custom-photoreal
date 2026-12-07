import ast
import hashlib
import json
from pathlib import Path
import re

root=Path(__file__).resolve().parents[1]
def content(p):return (root/p).read_bytes()
def data(p):return json.loads(content(p))
assert hashlib.sha256(content('workflows/Original.json')).hexdigest()=='417b2567cdba7464d2a795d4e8105cea0c0fbce140a228981367b0d29aa191d8'
assert hashlib.sha256(content('custom_nodes/krea_phone_jpeg.py')).hexdigest()=='ec4b350e3037fca24c7d9565b30509f4a547ea49bb72045cbb52c53a160bed7f'
g=data('workflows/Original.json')
by_id={n['id']:n for n in g['nodes']}
assert len(by_id)==18
incoming={}
for link,src,slot,dst,inp,typ in g['links']:
    assert by_id[dst]['inputs'][inp]['link']==link
    assert link in by_id[src]['outputs'][slot]['links']
    assert by_id[src]['outputs'][slot]['type']==typ==by_id[dst]['inputs'][inp]['type']
    incoming[dst,by_id[dst]['inputs'][inp]['name']]=src
for n,src in [(2,1),(3,2),(4,3),(10,4),(17,1),(18,17),(14,18)]:
    assert incoming[n,'model']==src
assert incoming[16,'images']==15
nodes=data('manifest/nodes.json')
assert {n['id']:n['type'] for n in nodes}=={i:n['type'] for i,n in by_id.items()}
assets=data('manifest/assets.json')
assert len({a['destination'] for a in assets})==len(assets)==8
for a in assets:
    for i in a['nodes']:
        m=by_id[i]['properties']['models'][0]
        assert a['destination']==m['directory']+'/'+by_id[i]['widgets_values'][0]
    assert all(s.startswith('https://') for s in a['urls'])
assert {i for a in assets for i in a['nodes']}=={1,2,3,4,5,6,17,18}
for p in root.rglob('*.py'):ast.parse(p.read_bytes())
for l in content('Dockerfile').decode().splitlines():
    if l.startswith('COPY ') and '--from=' not in l:
        p=l.split()[-2]
        assert p=='manifest/assets.lock.json' or (root/p).is_file(),p
    for p in re.findall(r'source=((?:scripts|manifest)/[^, ]+)',l):assert (root/p).is_file(),p
assert b'workflows/Original.json -text' in content('.gitattributes')
assert b'\r' not in content('start.sh')
assert 'compression=gzip,compression-level=9,force-compression=false' in content('.github/workflows/build.yml').decode()
print('PASS original bytes, node bytes, 18 node IDs, typed links, both model branches, eight asset mappings, source syntax and build references')
