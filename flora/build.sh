# Builds ../MOT-Flora.html, one offline file, from index.html and src/. First run: npm install
set -e
node_modules/.bin/esbuild src/app.js --bundle --minify --format=iife --legal-comments=none --outfile=flora.js
python3 - <<'PY'
from pathlib import Path
import re
bundle=Path('flora.js').read_text(encoding='utf-8').replace('</script','<\\/script')
html=Path('index.html').read_text(encoding='utf-8')
html=re.sub(r'<script type="importmap">.*?</script>\s*','',html,flags=re.S)
tag='<script type="module" src="src/app.js"></script>'
assert html.count(tag)==1
html=html.replace(tag,'<script>'+bundle+'</script>')
Path('../MOT-Flora.html').write_text(html+'\n<!--\n'+Path('node_modules/three/LICENSE').read_text(encoding='utf-8')+'\n-->\n',encoding='utf-8',newline='\n')
PY
rm flora.js
