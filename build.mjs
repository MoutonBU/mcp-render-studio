import { build } from 'esbuild';
import { cpSync, mkdirSync } from 'fs';

mkdirSync('dist', { recursive: true });
await build({ entryPoints: ['src/main/main.ts'], bundle: true, platform: 'node', format: 'cjs', outfile: 'dist/main.js', external: ['electron'], target: 'node20' });
await build({ entryPoints: ['src/preload.ts'], bundle: true, platform: 'node', format: 'cjs', outfile: 'dist/preload.js', external: ['electron'], target: 'node20' });
await build({ entryPoints: ['src/renderer/renderer.ts'], bundle: true, platform: 'browser', format: 'iife', outfile: 'dist/renderer.js', target: 'chrome120' });
cpSync('src/renderer/index.html', 'dist/index.html');
cpSync('src/renderer/styles.css', 'dist/styles.css');
console.log('built');
