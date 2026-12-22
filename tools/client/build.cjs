const fs = require('node:fs');
const path = require('node:path');
const here = __dirname;
const editor = path.resolve(here,'../../editors/vscode');
const modules = process.env.MODEL_BUILD_MODULES || path.join(here,'node_modules');
const esbuild = require(path.join(modules,'esbuild'));
esbuild.buildSync({entryPoints: [path.join(editor,'client.js')], bundle:true, platform:'node',
  target:'node18', external:['vscode'], nodePaths:[modules], minify:true,
  outfile:path.join(editor,'extension.js')});
const notices = [];
for (const dep of fs.readdirSync(modules).sort()) {
  if (dep.startsWith('.') || dep.startsWith('@') || dep==='esbuild') continue;
  const dir = path.join(modules,dep);
  const license = fs.readdirSync(dir).find(f=>/^license(\.md|\.txt)?$/i.test(f));
  if (!license) throw new Error('Missing license for '+dep);
  const meta = JSON.parse(fs.readFileSync(path.join(dir,'package.json'),'utf8'));
  notices.push('## `'+dep+'` '+meta.version+'\n\n'+fs.readFileSync(path.join(dir,license),'utf8'));
}
fs.writeFileSync(path.join(editor,'THIRD_PARTY.md'),'# Bundled Client Licenses\n\n'+notices.join('\n\n'));
