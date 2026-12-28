# Builds ../MOT-Flora.html, one offline file, from index.html and src/. First run: npm install
set -e
node_modules/.bin/esbuild src/app.js --bundle --minify --format=iife --legal-comments=none --outfile=flora.js
node_modules/.bin/esbuild src/worker.js --bundle --minify --format=iife --legal-comments=none --outfile=worker.js
python3 - <<'PY'
from pathlib import Path
import base64,gzip,json,re
bundle=Path('flora.js').read_text(encoding='utf-8').replace('</script','<\\/script')
html=Path('index.html').read_text(encoding='utf-8')
html=re.sub(r'<script type="importmap">.*?</script>\s*','',html,flags=re.S)
tag='<script type="module" src="src/app.js"></script>'
assert html.count(tag)==1
html=re.sub(r'<link rel="stylesheet" href="https://fonts[^>]*>\s*','',html)
worker=json.dumps(Path('worker.js').read_text(encoding='utf-8')).replace('</','<\\/')
plants=base64.b64encode(gzip.compress(Path('plants.csv').read_bytes(),9,mtime=0)).decode()
tex=json.dumps({f.stem:'data:image/webp;base64,'+base64.b64encode(f.read_bytes()).decode() for f in sorted(Path('tex').glob('*.webp'))}|{'env':'data:application/octet-stream;base64,'+base64.b64encode(Path('tex/env.bin').read_bytes()).decode(),'stump':'data:application/octet-stream;base64,'+base64.b64encode(Path('tex/stump.bin').read_bytes()).decode()})
leaf=json.dumps({f.stem:'data:image/webp;base64,'+base64.b64encode(f.read_bytes()).decode() for f in sorted(Path('leaves').glob('*.webp'))},separators=(',',':'))
html=html.replace(tag,'<script type="application/json" id="motleaf">'+leaf+'</script>\n<script>self.MOT_WORKER='+worker+';self.MOT_PLANTS="'+plants+'";self.MOT_TEX='+tex+'</script>\n<script>'+bundle+'</script>')
Path('../MOT-Flora.html').write_text(html+'\n<!--\n'+Path('node_modules/three/LICENSE').read_text(encoding='utf-8')+'\n\nthree-mesh-bvh\n'+Path('node_modules/three-mesh-bvh/LICENSE').read_text(encoding='utf-8')+'\n\n'+Path('CREDITS.md').read_text(encoding='utf-8')+'\n-->\n',encoding='utf-8',newline='\n')
PY
rm flora.js worker.js
