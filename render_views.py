"""Render saved model views. Usage:
blender -b penguin_girl.blend --python render_views.py -- --views front,side,back
        --resx 760 --resy 1180 --samples 40 --prefix render
"""
import bpy
import os
import sys
import time


def argval(args, flag, default=None):
    if flag in args:
        return args[args.index(flag) + 1]
    return default


argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
views = argval(argv, "--views", "front,side,back").split(",")
resx = int(argval(argv, "--resx", "760"))
resy = int(argval(argv, "--resy", "1180"))
samples = int(argval(argv, "--samples", "40"))
prefix = argval(argv, "--prefix", "render")
engine = argval(argv, "--engine", "CYCLES")
outdir = argval(argv, "--outdir", os.path.join(os.path.dirname(bpy.data.filepath), "renders"))
os.makedirs(outdir, exist_ok=True)

scene = bpy.context.scene
scene.render.engine = engine
scene.render.resolution_x = resx
scene.render.resolution_y = resy
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 20
if engine == "CYCLES":
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03 if samples >= 32 else 0.07
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass

names = {
    "front": "CAM_Front",
    "side": "CAM_Side_LeftProfile",
    "back": "CAM_Back",
    "beauty": "CAM_Beauty_ThreeQuarter",
}

for view in views:
    cam_name = names[view]
    cam = bpy.data.objects.get(cam_name)
    if cam is None:
        print("MISSING CAMERA", cam_name)
        continue
    scene.camera = cam
    if view == "beauty":
        # portrait composition for the 3/4 hero render
        scene.render.resolution_x = resx
        scene.render.resolution_y = int(resy * 1.15)
    elif view in ("front", "side", "back"):
        scene.render.resolution_x = resx
        scene.render.resolution_y = resy
    scene.render.filepath = os.path.join(outdir, f"{prefix}_{view}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {view} -> {scene.render.filepath} in {time.time() - t:.1f}s")
