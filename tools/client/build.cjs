const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const editor = path.resolve(__dirname, '../../editors/vscode');
const modules = process.env.MODEL_BUILD_MODULES || path.join(__dirname, 'node_modules');
const esbuild = require(path.join(modules, 'esbuild'));
const manifest = require(path.join(editor, 'package.json'));
const client = require(path.join(modules, 'vscode-languageclient/package.json'));
assert.equal(manifest.engines.vscode, client.engines.vscode,
  'Align the extension and language client VS Code requirements');

esbuild.buildSync({
  entryPoints: [path.join(editor, 'client.js')],
  bundle: true,
  platform: 'node',
  target: 'node18',
  // Escape multiline strings so whitespace checks cannot alter their values.
  supported: {'template-literal': false},
  external: ['vscode'],
  nodePaths: [modules],
  minify: true,
  outfile: path.join(editor, 'extension.js')
});

// Include scoped and prebundled dependencies, excluding the build tools.
const dependencies = new Set([client.name]);
for (const name of dependencies) {
  const meta = require(path.join(modules, name, 'package.json'));
  for (const dep of Object.keys(meta.dependencies || {})) dependencies.add(dep);
}

const contents = [];
const notices = [];
for (const name of [...dependencies].sort()) {
  const dir = path.join(modules, name);
  const license = fs.readdirSync(dir).find(f => /^license(\.md|\.txt)?$/i.test(f));
  if (!license) throw new Error('Missing license for ' + name);
  const {version} = require(path.join(dir, 'package.json'));
  const title = '`' + name + '` ' + version;
  const anchor = title.toLowerCase().replace(/[^a-z0-9 -]/g, '').replaceAll(' ', '-');
  contents.push('- [' + title + '](#' + anchor + ')');
  const text = fs.readFileSync(path.join(dir, license), 'utf8').trimEnd();
  notices.push('## ' + title + '\n\n```text\n' + text + '\n```');
}
fs.writeFileSync(path.join(editor, 'THIRD_PARTY.md'),
  '# Bundled Client Licenses\n\n' + contents.join('\n') + '\n\n' + notices.join('\n\n') + '\n');
