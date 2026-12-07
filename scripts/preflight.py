"""Exercise the two browser interfaces during the Docker build, without a GPU."""
import json
import runpy
from pathlib import Path
import os
import secrets
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def denied(url,headers):
    try:
        with build_opener(NoRedirect).open(Request(url,headers=headers),timeout=4): pass
    except HTTPError as exc:
        assert exc.code in (302,303,401,403),exc.code
        return
    raise ValueError("Unexpected authorized response")
import subprocess
import sys
import time
from contextlib import ExitStack
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Exercise the exact import used by lock-assets.py before the image can publish.
sys.path.insert(0, '/usr/local/bin')
runpy.run_path('/usr/local/bin/lock-assets.py', run_name='preflight_lock_import')


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


with ExitStack() as stack:
    # Test the same persisted workflow directory that the final image ships.
    workflow_dir=Path('/opt/ComfyUI/user/default/workflows')
    workflow_dir.mkdir(parents=True,exist_ok=True)
    Path('/opt/ComfyUI/user/default/user.css').touch(exist_ok=True)
    (Path('/opt/ComfyUI/user/default')/'subgraphs').mkdir(parents=True,exist_ok=True)
    token = secrets.token_urlsafe(32) + "+&/="
    # Discovery-only filenames exist solely in this disposable build stage.
    for asset in json.loads(Path('/usr/local/share/runpod/assets.source.json').read_text()):
        target=Path.cwd()/'models'/asset['destination']
        target.parent.mkdir(parents=True,exist_ok=True)
        target.touch(exist_ok=False)
    processes = []
    for command in (
        [sys.executable, "main.py", "--cpu", "--listen", "0.0.0.0", "--port", "8188"],
        runpy.run_path("/usr/local/bin/start-services.py")["jupyter_command"](Path.cwd()),
    ):
        process = subprocess.Popen(command, env={**os.environ, "JUPYTER_TOKEN": token})
        stack.callback(stop, process)
        processes.append(process)
    deadline = time.monotonic() + 480
    while True:
        if any(process.poll() is not None for process in processes):
            raise SystemExit("A preflight service exited during startup")
        try:
            for port, path in ((8188, "/"), (8888, "/"), (8888, "/login"), (8888, "/lab")):
                headers = {"Sec-Fetch-Site": "none", "Host": f"preflight-{port}.proxy.runpod.net"}
                if path == "/lab":
                    headers["Authorization"] = f"token {token}"
                request = Request(f"http://127.0.0.1:{port}{path}", headers=headers)
                with urlopen(request, timeout=5) as page:
                    if page.status != 200 or page.headers.get_content_type() != "text/html" or page.geturl() != request.full_url:
                        raise ValueError(f"Unexpected browser response for {path}")
                    if port == 8888 and path == "/" and b"Open JupyterLab" not in page.read():
                        raise ValueError("JupyterLab entry page missing")
                    if path == "/lab" and b"jupyter-config-data" not in page.read():
                        raise ValueError("Authenticated Lab application document missing")
            # RunPod Connect polls this authenticated URL for port 8888.
            status_url = "http://127.0.0.1:8888/api/status?" + urlencode({"token": token})
            with urlopen(Request(status_url,headers={"Host":"preflight-8888.proxy.runpod.net","X-Forwarded-Proto":"https"}), timeout=2) as status:
                assert status.geturl() == status_url and "kernels" in json.load(status)
            with urlopen(Request("http://127.0.0.1:8888/", method="HEAD"), timeout=2) as head:
                assert head.geturl().endswith(":8888/") and head.status == 200
            with urlopen("http://127.0.0.1:8888/lab", timeout=2) as anonymous:
                assert "/login" in anonymous.geturl(), "Lab must require authentication"
            navigation = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate",
                          "Sec-Fetch-Dest": "document"}
            with urlopen(Request("http://127.0.0.1:8188/", headers=navigation), timeout=2) as landing:
                if b"Open ComfyUI" not in landing.read():
                    raise ValueError("ComfyUI Connect landing page missing")
            with urlopen("http://127.0.0.1:8188/object_info", timeout=10) as response:
                nodes = json.load(response)
            workflow_url="http://127.0.0.1:8188/api/userdata?dir=workflows&recurse=true&split=false&full_info=true"
            with urlopen(workflow_url,timeout=5) as response:
                workflow_files=json.load(response)
            if not any(item.get('path')=='Original.json' for item in workflow_files):
                raise ValueError("ComfyUI userdata API did not list the packaged Original.json workflow")
            with urlopen("http://127.0.0.1:8188/api/userdata/user.css",timeout=5) as response:
                if response.status!=200:
                    raise ValueError("ComfyUI userdata API could not serve the default user.css")
            for name in set(row['type'] for row in json.loads(Path('/usr/local/share/runpod/nodes.json').read_text()) if row['kind']=='backend'):
                if name not in nodes:
                    raise SystemExit(f"Missing workflow node: {name}")
            denied("http://127.0.0.1:8888/api/status?token=invalid",{"Host":"preflight-8888.proxy.runpod.net","X-Forwarded-Proto":"https"})
            denied("http://127.0.0.1:8188/object_info",{"Sec-Fetch-Site":"cross-site"})
            for row in json.loads(Path('/usr/local/share/runpod/nodes.json').read_text()):
                if row['kind']!='backend':continue
                info=nodes[row['type']]
                slots=set(info['input'].get('required',{}))|set(info['input'].get('optional',{}))
                assert set(row['inputs'])<=slots,(row['id'],slots)
                assert list(info['output'])==row['outputs'],row['id']
            assert 'krea2' in nodes['CLIPLoader']['input']['required']['type'][0]
            assert nodes['KreaPhoneJPEG']['python_module'].endswith('krea_phone_jpeg')
            assert 'er_sde' in nodes['KSampler']['input']['required']['sampler_name'][0]
            import sys as _sys
            _sys.path.insert(0,str(Path.cwd()))
            import torch, importlib.util
            spec=importlib.util.spec_from_file_location('phone','custom_nodes/krea_phone_jpeg.py')
            phone=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(phone)
            record=phone.KreaPhoneJPEG().save(torch.zeros(1,7,11,3),'preflight/sample',90,1)
            assert record['ui']['images'][0]['filename'].endswith('.jpg')
            import subprocess
            subprocess.run([sys.executable,"/tmp/editor_check.py"],check=True)
            break
        except (OSError, ValueError) as error:
            if time.monotonic() >= deadline:
                raise SystemExit(f"Browser preflight failed: {error}")
            time.sleep(1)
print("PASS: ComfyUI homepage, workflow nodes, Jupyter login and authenticated Lab page")
