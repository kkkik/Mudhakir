import { cp, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { zipSync } from 'fflate';

const web = 'src/mudhakir/web';
const font = 'node_modules/@fontsource/ibm-plex-sans-arabic';
for (const [name, weight] of [
  ['regular', 400],
  ['bold', 700],
]) {
  await cp(
    font + '/files/ibm-plex-sans-arabic-arabic-' + weight + '-normal.woff2',
    web + '/' + name + '.woff2',
  );
}
await cp(font + '/LICENSE', web + '/OFL.txt');
await cp('examples/water.md', web + '/example.md');
await rm('dist/site', { force: true, recursive: true });
await mkdir('dist/site', { recursive: true });
await cp(web, 'dist/site', { recursive: true });
for (const [from, to] of [
  ['pdfjs-dist/build/pdf.min.mjs', 'pdf.mjs'],
  ['pdfjs-dist/build/pdf.worker.min.mjs', 'pdf.worker.mjs'],
  ['pdfjs-dist/LICENSE', 'PDFJS-LICENSE.txt'],
  ['fflate/esm/browser.js', 'fflate.mjs'],
  ['fflate/LICENSE', 'FFLATE-LICENSE.txt'],
])
  await cp('node_modules/' + from, 'dist/site/' + to);
await cp('LICENSE', 'dist/site/LICENSE.txt');
const content = {};
for (const file of (await readdir('dist/site')).sort()) {
  content[file] = new Uint8Array(await readFile('dist/site/' + file));
}
// ZIP stores a local wall time without a zone. Use the same fields on every builder.
await writeFile('dist/mudhakir-web.zip', zipSync(content, { mtime: new Date(2025, 0, 1) }));
console.log('Static site ready in dist/site and dist/mudhakir-web.zip');
