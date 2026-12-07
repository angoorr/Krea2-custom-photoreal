# Krea 2 phone portrait · RunPod GPU Pod

Deploy the digest printed by a successful build of **this** repository. The ZIP is build source. Model files are installed on the container disk at startup. A fresh Pod's ten-minute target depends on the host image pull and sustained provider throughput.

## Build once

1. Extract the ZIP. Put its **contents** at the root of a GitHub repository, including `.github/workflows/build.yml`, `.dockerignore` and `.gitattributes`. A git push from the extracted root preserves the dotfiles. Use branch `main` or run the workflow manually. Keep GitHub Packages write permission enabled.
2. If Civitai requires authentication for the supplied file IDs, add a **GitHub Actions secret** named `CIVITAI_TOKEN` for the metadata/range check. Its value is used by the validation process only. RunPod credentials are configured separately. The private character is resolved only on your Pod.
3. CI validates the graph and runs transfer tests. It reuses six recorded size and SHA-256 pins, resolves the remaining two Civitai version/file IDs from provider metadata, and verifies mutable HF mirror identities. CI requests byte **1** from each admitted candidate. It retries failed checks three times. For HTTP 401/403 on Civitai, check the GitHub Actions CIVITAI_TOKEN secret and its access to that file. A mirror enters the release ledger only after identity and range checks. Download the **verified-weight-ledger** Actions artifact for the exact release inventory. A failed lock names the affected file. Never deploy a failed build.
4. CI builds linux/amd64, checks the reconstructed venv (files, hashes, modes, symlinks), installs pinned ComfyUI and its frontend, runs the CPU JPEG, node, Jupyter and Chromium checks, then pushes GHCR. Allow substantial free space on the build runner. Repository variable `BUILD_RUNNER` can select your larger Linux x64 runner. This variable belongs to GitHub.
5. Open **Actions → successful build → Summary**. Copy the full `ghcr.io/<lowercase-owner>/krea2-4090-phone@sha256:<digest>`. The commit tag is `sha-<full git commit>`. Make the package public if desired, or configure RunPod registry credentials with read access. Use the digest for repeat deployments. The summary reports compressed amd64 bytes, largest blob and layer count. A local Linux build requires Python 3.12, aiohttp, safetensors and NumPy: run `python scripts/validate_project.py`, `python scripts/test_transfer.py`, `python scripts/lock_assets.py`, then `docker buildx build --platform linux/amd64 -t krea2-phone:local --load .`.

## RunPod template

Create a **GPU Pod** template. Use these exact entries.

| Field | Entry |
|---|---|
| Name | Krea2 4090 Phone |
| Container image | Paste the digest reference from the build summary |
| Container Registry Credentials | Blank for public GHCR. For private GHCR select a saved read credential |
| Container Start Command / Docker Command | **Blank**. The image ENTRYPOINT starts the supervisor |
| HTTP ports | `8188,8888` |
| TCP / UDP ports | Blank |
| Container disk | **100 GB** |
| Pod volume disk | **0 GB** |
| Network volume | **None** |
| Volume mount path | Blank if editable. An unused UI default can stay. All app data goes under `/opt/ComfyUI` |
| Deployment type / GPU | On-demand, 1 × NVIDIA RTX 4090 (24 GB), host driver compatible with CUDA 13.0; aim for at least 48 GB system RAM |
| Description, icon, README URL | Optional, blank |
| Public template | Your choice. Use secret references for all credentials |

| Environment key | Enter in RunPod |
|---|---|
| `JUPYTER_PASSWORD` | **Required**. Create a strong private secret named `jupyter_password`; select it with the key icon, or enter `{{ RUNPOD_SECRET_jupyter_password }}`. Lab receives this exact value as its token |
| `CHARACTER_LORA_URL` | Optional. For your character enter `https://huggingface.co/angoorr/character-loras/resolve/main/mila-volkov.safetensors`. Omit or leave empty to skip |
| `HF_TOKEN` | For a private character, create a read-scoped secret named `hf_read` and enter `{{ RUNPOD_SECRET_hf_read }}`. The URL plus this key suffice |
| `CIVITAI_TOKEN` | If a Civitai file requires it, bind `{{ RUNPOD_SECRET_civitai_read }}`. The key is optional for anonymous downloads |
| `CHARACTER_LORA_FILENAME` | Leave unset. Derived from the decoded URL basename |
| `CHARACTER_LORA_SHA256` | Leave unset for Hugging Face; the downloader resolves the LFS hash. Required for a non-HF direct HTTPS URL |
| `MODEL_TRANSFER_TIMEOUT` | Leave unset for 3600 seconds overall, or enter a positive integer in seconds |
| `JUPYTER_TOKEN` | Leave unset. Legacy manual-login fallback only |
| Other environment entries | Leave blank. The image sets its own paths. Automatic concurrency uses eight fixed model jobs and one additional job when the character is enabled. Piece counts are automatic |

After Deploy, open both HTTP links in Connect. The first ComfyUI cross-site link may show **Open ComfyUI**. For Lab, follow the landing page and enter the Jupyter secret if asked. Wait for **TEMPLATE READY (inside Pod)** and refresh model lists before opening **Workflows → Original**. Container storage is ephemeral. Export images, edits and notebooks before ending a Pod or any operation that discards its writable layer.

## Workflow and model ledger

The source graph has 18 active nodes and 23 links. The canonical copy at `/usr/local/share/runpod/Original.json` and the initially installed editor copy come from the same 18,623 bytes. SHA-256: `417b2567cdba7464d2a795d4e8105cea0c0fbce140a228981367b0d29aa191d8`. Save experiments under another workflow name.

| Asset / source identity | Destination under /opt/ComfyUI/models | Decimal size | Node selection |
|---|---|---:|---|
| KRAST INT8 · Civitai 3145550 / 3026008 | diffusion_models/KRASTINT8.safetensors | Exact size from CI | #1 UNETLoader, both passes, weight dtype default |
| Badaramoni Fusion rank 128 FP16 · HF publisher LFS | loras/badaramoni_krea2_realism_fusion_r128_fp16.safetensors | 936,944,330 B | #2 at 0.85; #17 at 0.65 |
| SeedraAI REAL · Civitai 3470538 / 3374662 | loras/SeedraAI REAL - Natural Photography V2.safetensors | 234,680,592 B | #3 and #18 at 0.55 |
| Unposed · Civitai 3481276 / 3387976 | loras/SEEDRAAI-UNPOSED-KREA2TURBO-v1.0.safetensors | 234,680,592 B | #4 at 0.40, first pass |
| Comfy-Org/Krea-2 · HF LFS SHA-256 beginning 54bd5144 | text_encoders/qwen3vl_4b_fp8_scaled.safetensors | 5,242,467,968 B | #5 CLIPLoader, krea2, default device |
| Comfy-Org/Krea-2 · HF LFS SHA-256 beginning a70580f0 | vae/qwen_image_vae.safetensors | 253,806,246 B | #6 VAELoader → #11, #13, #15 |
| User alias Verité · Civitai 3431552 / 3327545. Provider filename LoRA_3327545.safetensors, provider model name Krea 2 NSFW V5, BF16 | loras/Verite_realism_useful.safetensors | 457,111,960 B | Available in LoraLoaderModelOnly. No original slot selects it |
| Realistic Snapshot V2 · Civitai 3371723 / 3260432 | loras/RealisticSnapshotKrea2V2.safetensors | Exact size from CI. Candidate mirror 1,562,410,304 B | Available in LoraLoaderModelOnly. No original slot selects it |
| Optional private character · pinned HF revision and LFS SHA resolved at launch | loras/character/mila-volkov.safetensors | User estimate 457 MB; runtime reads exact bytes | Add LoraLoaderModelOnly and select character/mila-volkov.safetensors |

Every public source URL and known full digest is in `manifest/assets.json`. CI supplies the remaining values in `manifest/assets.lock.json` and embeds only this verified ledger in the image. The two Civitai domains use identical version/file IDs. The KRAST and Snapshot HF candidates have different evidence quality; CI compares their LFS hash against the specific Civitai file before using either. A filename or approximate size alone cannot qualify a mirror. Verité is your destination alias for the specified ID. To use a different Verité weight, supply its exact direct file URL and update the identity before building.

**Pass 1.** #1 → #2 → #3 → #4 feeds #10. #5 → #7 supplies the prompt and #8 zeroes its conditioning for the negative branch. #9 creates a 1152 × 2048 batch of one. #10 uses 10 steps, CFG 1, er_sde/simple, denoise 1. #11 performs tiled VAE decoding.

**Refinement.** #12 resizes to 1440 × 2560 with Lanczos, #13 re-encodes with the same VAE. The model branch starts again at #1 → #17 → #18 → #14. #14 uses 6 steps and denoise 0.27; #15 decodes, #16 writes an sRGB JPEG with grain. There is one diffusion weight, one encoder, one VAE and no learned upscaler. To activate the two additional style adapters **together with the original three**, insert two model-only LoRA loaders between #4 and #10 in an editor copy. To use them on refinement too, insert loaders between #18 and #14. To apply a character to both passes, insert its loader just after #1 and feed its output to both #2 and #17. These optional connections and their strengths are editorial choices.

**Custom code.** All 17 other node instances are core classes. The bundled implementation is the installation source for class `KreaPhoneJPEG`, node #16, destination `custom_nodes/krea_phone_jpeg.py`, SHA-256 `ec4b350e3037fca24c7d9565b30509f4a547ea49bb72045cbb52c53a160bed7f`. Its nonstandard imports are ComfyUI's `folder_paths`, NumPy, Pillow Image and ImageCms (LittleCMS). Its tensor input uses torch; pathlib and zlib are standard-library modules. No extra node pack or auxiliary weights are needed by this class. The supplied HF mirror is https://huggingface.co/angoorr/custom_node/resolve/main/krea_phone_jpeg.py . The build uses the vendored bytes directly. A separate small custom middleware supplies the Connect landing page. Complete per-node widgets, inputs and outputs are in `manifest/nodes.json`.

## Disk and time budget

In decimal GB the six independently sized weights total **7.359692**. Write K for exact KRAST GB and S for exact Snapshot GB. Fixed downloads = **7.359692 + K + S**. Character adds about **0.457**. For budgeting only, K = 12.8 and S = 1.56241 give **21.722 GB** or **22.179 GB**.

Segmented files use one staging piece per connection plus a temporary assembled file. Single-piece files publish by rename. With simultaneous assembly, the illustrative fresh peak for weights is **42.721 GB**, or **43.635 GB** with the character. Add a conservative **25 GB** allowance for expanded software and **15 GB** for outputs, logs and working space: **82.721 GB** or **83.635 GB**. The recommended **100 GB** leaves room for variance. These software and checkpoint figures are estimates. CI prints exact model arithmetic. An existing old model, retained failed staging directory or large output history can add further usage.

| From clicking Deploy | Illustrative budget | Observation |
|---|---:|---|
| Scheduling and host allocation | 30 s | RunPod status / System logs |
| Cold image pull and extraction | 150 s | System logs, layer digests, retries and extraction |
| Concurrent UI startup, provider probes and model transfer | 330 s | Container logs. At 22.179 GB, 300 seconds for payload needs ≥74 MB/s aggregate and about 43 MB/s for a 12.8 GB checkpoint |
| Final verification / discovery allowance | 60 s | SHA-256, Safetensors and actual loader dropdown checks |
| Public proxy and opening both tabs | 30 s | Open both Connect URLs and confirm real editor and authenticated Lab |
| **Total target** | **600 s** | First completed generation is a separate milestone |

Model traffic starts after image extraction. GPU choice cannot improve a host's registry pull speed. System logs describe host-controlled image layers; Python download tuning affects Container logs only. Large files are split into 2 streams above 400 MB through 1 GB, 3 through 8 GB, and 4 above 8 GB. A 457 MB character uses two. Logs print filename, written/total MB and interval MB/s every five seconds. A slow stream reconnects at its next unwritten offset once a 25-second window falls below 2 MB/s. Other pieces continue. The process checks HTTP 206, exact Content-Range, identity encoding and strong validators where available. A same-hash compatible source can continue a piece. If all fail, staged data remain and the interfaces stay available for diagnosis; the Pod cannot report model readiness. Restart the installer in the same container to reuse those bytes. Recreating a Pod discards local state.

## Validation and remaining evidence

Locally exercised: archive byte comparison with the available source bundle, graph links/roles, source-level core class lookup, JPEG encode/ICC profile with an array fixture, authenticated Jupyter HTTP endpoints, slow/stalled and interrupted local transfers, fallback offsets, hash rejection, retained pieces, character metadata mocks and supervisor behavior. Model bytes and public provider speeds were not measured locally. CI uses synthetic model filenames only inside its disposable browser-test layer to check editor import without downloading weights; production discovery checks the verified real files.

The build pins ComfyUI v0.38.0 at `6b747c0428c343e1417219641db93a4fb7cb69ae`, frontend 1.53.6, PyTorch 2.9.1 / CUDA 13.0, JupyterLab 4.6.5 and Jupyter Server 2.21.1. The test stage opens the graph, inspects live nodes and prompt IDs, exports and opens it in a fresh context, and fails on lost original fields or reported editor exceptions. CI must pass before a registry digest exists. If strict round-trip validation reports a discrepancy, keep the first failing field and browser stack; compare the pinned editor serialization before changing the test.

External outstanding checks: CI build, full downloads and real source hashes on a Pod, 4090 generation/peak VRAM and public-proxy browser timing. If the image pulls slowly, record first/last System log times. If weights stall, record the file, offset and MB/s. If 8888 stays initializing, confirm the binding to JUPYTER_PASSWORD. For an identity or range error, use the filename, node and version/file IDs in the ledger to obtain the exact SHA-256 or an HTTPS same-byte mirror accepting nonzero ranges. Keep token values private.
