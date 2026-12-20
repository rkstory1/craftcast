"""stills.py: render stills of scene.blend at given seconds (the check before any render).
blender -b scene.blend -P stills.py -- out/stills 0.5 2.5 4.5 ...   [env SCALE=50 SAMPLES=16]"""
import bpy, sys, os, time
a = sys.argv[sys.argv.index('--') + 1:]
out, times = a[0], [float(x) for x in a[1:]]
s = bpy.context.scene
s.render.resolution_percentage = int(os.environ.get('SCALE', 50))
s.eevee.taa_render_samples = int(os.environ.get('SAMPLES', 16))
os.makedirs(out, exist_ok=True)
for t in times:
    fr = int(round(t * s.render.fps)) + 1
    s.frame_set(fr); s.render.filepath = os.path.join(out, f't{t:07.2f}.jpg')
    s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 92
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print('still', t, fr, f'{time.time() - t0:.1f}s')
