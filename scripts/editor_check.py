"""Import into two independent real editor sessions. Fail the checked build on data loss."""
import hashlib
import json
from pathlib import Path
from importlib.metadata import distribution
from playwright.sync_api import sync_playwright
from urllib.parse import urlencode, urlsplit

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
    # The editor recomputes each root node's derived order value from the live graph.
    # Keep the field and its integer type, but compare every other original value exactly.
    if isinstance(expected, dict):
        for key,value in expected.items():
            # LiteGraph may omit widgets_values when a node has no widgets.
            # Missing and [] are equivalent only for an originally empty list.
            if (key=='widgets_values' and value==[] and path.startswith('workflow.nodes[')
                    and path.count('.')==1):
                assert actual.get(key,[])==[],(f'{path}.widgets_values',actual.get(key))
                continue
            assert key in actual, f'{path}.{key} disappeared'
            if key=='order' and path.startswith('workflow.nodes[') and path.count('.')==1:
                assert isinstance(actual[key],int) and not isinstance(actual[key],bool),(f'{path}.order',actual[key])
                continue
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
    stage='editor initialization'
    page_errors=[]
    console_errors=[]
    page.on('pageerror',lambda e: page_errors.append(str(e.stack or e)))
    page.on('console',lambda msg: console_errors.append((stage,msg.location,msg.text)) if msg.type=='error' else None)
    page.add_init_script("window.rejections=[]; addEventListener('unhandledrejection', e=>rejections.push(String(e.reason?.stack||e.reason)))")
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
        rejections=page.evaluate('window.rejections')
        unexpected_console=[]
        for phase,location,message in console_errors:
            url=location.get('url','') if isinstance(location,dict) else ''
            parsed=urlsplit(url)
            # A fresh ComfyUI profile has no user.css, no subgraphs directory and no
            # saved template index. The frontend probes each once and handles the 404.
            # Match exact paths so any other failed resource still fails the build.
            startup_404=(phase=='editor initialization' and '404 (Not Found)' in message and (
                parsed.path in ('/user.css','/api/userdata/user.css','/api/userdata/comfy.templates.json')
                or (parsed.path=='/api/userdata' and 'dir=subgraphs' in parsed.query)))
            startup_graph_probe=(phase=='editor initialization' and
                message=='ComfyApp graph accessed before initialization' and 'settingStore-' in url)
            if startup_404 or startup_graph_probe:
                print('Known non-fatal startup diagnostic:',phase,url,message,flush=True)
            else:
                unexpected_console.append(f'{phase} {location}: {message}')
        errors=page_errors+rejections+unexpected_console
        assert not errors,errors[0] if errors else ''
        return live['workflow']
    except Exception:
        diagnostics=page_errors+[f'{phase} {location}: {message}' for phase,location,message in console_errors]
        print(stage,'errors:',diagnostics[:4], 'state:',page.evaluate("({title:document.title,canvas:!!window.app?.canvas,active:window.app?.extensionManager?.workflow?.activeWorkflow?.path})"),flush=True)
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
