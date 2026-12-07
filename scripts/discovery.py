import json
import os
from pathlib import Path

SLOTS = {
    'diffusion_models': ('UNETLoader','unet_name'),
    'text_encoders': ('CLIPLoader','clip_name'),
    'vae': ('VAELoader','vae_name'),
    'loras': ('LoraLoaderModelOnly','lora_name')
}

def check(nodes):
    assets=json.loads(Path('/usr/local/share/runpod/assets.source.json').read_text())
    paths=[a['destination'] for a in assets]
    character=Path(os.environ['COMFYUI_ROOT'])/'.model-staging/character-selection.json'
    if character.exists():
        paths.append(json.loads(character.read_text()))
    for destination in paths:
        folder, name=destination.split('/',1)
        cls,slot=SLOTS[folder]
        spec=nodes[cls]['input']['required'][slot]
        options=spec[0] if isinstance(spec[0],list) else spec[1]['options']
        if name not in options:
            print(f'Waiting for {cls}.{slot} to list {name}',flush=True)
            return False
    return True
