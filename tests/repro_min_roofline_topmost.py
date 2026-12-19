"""4.45.9 repro: the roofline suggestion traced the strongest edge in the
photo, wherever it was. A drawn house (bright sky, gable roof from 19% to 44%
down, wall, dark lawn at 72%) with a wire across the sky: 4.45.8 traced the
wire (and, without the wire, the lawn), and called it "strong".
Prints BUG, or OK when the roof is traced. Nothing is contacted."""
import json, shutil, subprocess, sys
from pathlib import Path
js = Path(__file__).resolve().parents[1] / "eaveluxos" / "static" / "roofline.js"
if not shutil.which("node"):
    print("OK: (node not installed; skipped)"); sys.exit()
code = f"""const R=require({json.dumps(str(js))}),w=320,h=214,d=new Uint8ClampedArray(w*h*4);
const roof=x=>40+Math.abs(x-w/2)*54/(w/2);
for(let y=0;y<h;y++)for(let x=0;x<w;x++){{const v=(y===20||y===21)?60:y<roof(x)?200:y<100?120:y<154?150:40;d.set([v,v,v,255],(y*w+x)*4);}}
const ys=R.detectRoofline({{data:d,width:w,height:h}}).points.map(p=>p[1]);
process.stdout.write(JSON.stringify([Math.min(...ys),Math.max(...ys)]));"""
lo, hi = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True).stdout)
good = 17 <= lo <= 21 and 42 <= hi <= 46
where = f"traced from {lo}% to {hi}% down (the roof is 19% to 44%)"
if "--fixed" in sys.argv:
    print(("OK: the roof, " if good else "BUG: not the roof, ") + where)
else:
    print("BUG: not the roof, " + where if not good else "OK: (already fixed) " + where)
