"""Import into two independent real editor sessions. Fail the checked build on data loss."""
import hashlib
import json
from pathlib import Path
from importlib.metadata import distribution
from playwright.sync_api import sync_playwright

source=Path('/opt/ComfyUI/user/default/workflows/Original.json')
expected='417b2567cdba7464d2a795d4e8105cea0c0fbce140a228981367b0d29aa191d8'
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
frontend=distribution('comfyui-frontend-package')
assert frontend.version=='1.53.6'
root=Path(frontend.locate_file('comfyui_frontend_package/static'))
for entry in sorted((root/'assets').glob('index-*.js')):
    print('Frontend', frontend.version, entry.name, hashlib.sha256(entry.read_bytes()).hexdigest(),flush=True)
ready="""() => !!window.graph && window.app?.rootGraph === window.graph
 && typeof app.canvas?.setGraph === 'function' && typeof app.loadGraphData === 'function'
 && !!window.LiteGraph?.registered_node_types?.KreaPhoneJPEG"""
def preserved(expected, actual, path='workflow'):
    # Extensions may add serialization metadata. Every original field and array element must survive.
    if isinstance(expected, dict):
        for key,value in expected.items():
            assert key in actual, f'{path}.{key} disappeared'
            preserved(value,actual[key],f'{path}.{key}')
    elif isinstance(expected,list):
        assert isinstance(actual,list) and len(actual)==len(expected),path
        for i,(a,b) in enumerate(zip(expected,actual)):
            preserved(a,b,f'{path}[{i}]')
    else:
        assert actual==expected,(path,expected,actual)

def exercise(browser,file):
    ctx=browser.new_context()
    page=ctx.new_page()
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e.stack or e)))
    page.on('console',lambda msg: errors.append(f'{msg.location}: {msg.text}') if msg.type=='error' else None)
    page.add_init_script("window.rejections=[]; addEventListener('unhandledrejection', e=>rejections.push(String(e.reason?.stack||e.reason)))")
    stage='editor initialization'
    try:
        page.goto('http://127.0.0.1:8188/')
        page.wait_for_function(ready,timeout=120000)
        stage='open '+file.name
        graph=json.loads(file.read_bytes())
        ok=page.evaluate("""async ([g,name])=>await app.loadGraphData(g,true,true,name)""",[graph,file.stem])
        assert ok is not False,'loadGraphData returned false'
        page.wait_for_function("""name=>app.canvas.graph===app.rootGraph &&
          app.rootGraph._nodes.length===18 && app.rootGraph.getNodeById(16)?.type==='KreaPhoneJPEG' &&
          (app.extensionManager?.workflow?.activeWorkflow?.path?.includes(name) ||
           document.title.includes(name) || Array.from(document.querySelectorAll('[role=tab], [data-testid*=tab]')).some(t=>t.textContent.includes(name) && (t.ariaSelected==='true'||t.className.toString().includes('active'))))""",arg=file.stem,timeout=30000)
        stage='export '+file.name
        live=page.evaluate("""async()=>{const {workflow,output}=await app.graphToPrompt();
          const invalid=app.rootGraph._nodes.filter(n=>!LiteGraph.registered_node_types[n.type]||n.has_errors);
          return {workflow,output,invalid:invalid.map(n=>n.id)}}""")
        assert not live['invalid'],live['invalid']
        assert set(live['output'])=={str(n['id']) for n in graph['nodes']}
        assert not page.get_by_text('Missing Node Types',exact=True).is_visible()
        preserved(graph,live['workflow'])
        errors.extend(page.evaluate('window.rejections'))
        assert not errors,errors[0] if errors else ''
        return live['workflow']
    except Exception:
        print(stage,'errors:',errors[:4], 'state:',page.evaluate("({title:document.title,canvas:!!window.app?.canvas,active:window.app?.extensionManager?.workflow?.activeWorkflow?.path})"),flush=True)
        raise
    finally:
        ctx.close()

with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--no-sandbox','--disable-dev-shm-usage'])
    exported=Path('/tmp/Phone-roundtrip.json')
    exported.write_text(json.dumps(exercise(browser,source)))
    exercise(browser,exported)
    browser.close()
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
