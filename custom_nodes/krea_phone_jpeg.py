"""CPU finishing node for display-referred ComfyUI RGB images."""
from pathlib import Path
import zlib

import folder_paths
import numpy as np
from PIL import Image, ImageCms


class KreaPhoneJPEG:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "images": ("IMAGE",),
            "filename_prefix": ("STRING", {"default": "Krea2/Portrait_1440p"}),
            "quality": ("INT", {"default": 90, "min": 1, "max": 100}),
            "grain_seed": ("INT", {"default": 91027, "min": 0, "max": 2**32 - 1}),
        }}

    RETURN_TYPES = ()
    FUNCTION = "save"
    CATEGORY = "image"
    OUTPUT_NODE = True

    def save(self, images, filename_prefix, quality, grain_seed):
        height, width = images.shape[1:3]
        folder, stem, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, folder_paths.get_output_directory(), width, height
        )
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        previews = []
        for index, tensor in enumerate(images):
            rgb = tensor.detach().cpu().float().numpy()[:, :, :3]
            luma = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
            pixel_checksum = zlib.crc32(np.ascontiguousarray(rgb).view(np.uint8))
            rng = np.random.default_rng(np.random.SeedSequence([grain_seed, index, pixel_checksum]))
            fine = rng.standard_normal((height, width), dtype=np.float32)
            coarse = rng.standard_normal(((height + 1) // 2, (width + 1) // 2), dtype=np.float32)
            soft = Image.fromarray(coarse).resize((width, height), Image.Resampling.BILINEAR)
            grain = (0.55 * fine + 0.8 * np.asarray(soft)) * (1.65 + 3.45 * (1 - luma.clip(0, 1))**2)
            pixels = np.rint(rgb * 255 + grain[:, :, None]).clip(0, 255).astype(np.uint8)
            photo = Image.fromarray(pixels)
            while True:
                name = f"{stem.replace('%batch_num%', str(index))}_{counter:05}_.jpg"
                path = Path(folder) / name
                counter += 1
                try:
                    output = path.open("xb")
                except FileExistsError:
                    continue
                try:
                    with output:
                        photo.save(output, "JPEG", quality=quality, subsampling=0, icc_profile=profile)
                except Exception:
                    path.unlink(missing_ok=True)
                    raise
                break
            previews.append({"filename": name, "subfolder": subfolder, "type": "output"})
        return {"ui": {"images": previews}}


NODE_CLASS_MAPPINGS = {"KreaPhoneJPEG": KreaPhoneJPEG}
NODE_DISPLAY_NAME_MAPPINGS = {"KreaPhoneJPEG": "Phone Grain and sRGB JPEG"}
