"""Render one diagram spec to a preview PNG:  python tools/preview_diagram.py <spec_file.json> <key> <out.png>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imagekit as ik  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
spec_file, key, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
spec = json.loads(Path(spec_file).read_text(encoding="utf-8"))[key]
entry = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))[key]
ik.diagram(out, spec, category=entry.get("category", ""), footer="Wayne's World After Dark  •  Original instructional diagram  •  Reviewed Dec 2026")
print(out)
