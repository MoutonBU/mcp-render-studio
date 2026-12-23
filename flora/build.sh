set -e
node_modules/.bin/esbuild main.js --bundle --minify --outfile=flora.js
python - <<'PY'
from pathlib import Path
bundle=Path('flora.js').read_text().replace('</script','<\\/script')
html=Path('shell.html').read_text().replace('/*BUNDLE*/',bundle)
Path('../MOT-Flora.html').write_text(html+'\n<!--\n'+Path('node_modules/three/LICENSE').read_text()+'\n-->')
PY
