"""Build releases/contour-X.zip and latest.json.  python make_release.py out_folder "note" ["note"...]"""
import hashlib, json, os, sys, zipfile
root = os.path.dirname(os.path.abspath(__file__)); app = os.path.join(root, "Contour", "app")
if not os.path.isdir(app): app = os.path.join(root, "app")
out, notes = sys.argv[1], sys.argv[2:]
v = json.load(open(os.path.join(app, "version.json")))["version"]
name = f"releases/contour-{v}.zip"; path = os.path.join(out, name); os.makedirs(os.path.dirname(path), exist_ok=True)
with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
    for d, ds, fs in os.walk(app):
        ds[:] = [x for x in ds if x != "__pycache__"]
        for f in sorted(fs):
            p = os.path.join(d, f); z.write(p, os.path.relpath(p, app).replace(os.sep, "/"))
json.dump({"version": v, "file": name, "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(), "notes": notes},
          open(os.path.join(out, "latest.json"), "w"), indent=1)
print(v, os.path.getsize(path))
