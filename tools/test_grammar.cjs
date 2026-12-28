const fs = require('node:fs');
const assert = require('node:assert/strict');
const tm = require('vscode-textmate');
const onig = require('vscode-oniguruma');
(async () => {
  const file = 'editors/vscode/syntaxes/model.tmLanguage.json';
  const wasm = fs.readFileSync(require.resolve('vscode-oniguruma/release/onig.wasm'));
  await onig.loadWASM(wasm.buffer.slice(wasm.byteOffset,wasm.byteOffset+wasm.byteLength));
  const registry = new tm.Registry({
    onigLib: Promise.resolve({createOnigScanner: p=>new onig.OnigScanner(p),createOnigString: s=>new onig.OnigString(s)}),
    loadGrammar: async () => tm.parseRawGrammar(fs.readFileSync(file,'utf8'), file)
  });
  const grammar = await registry.loadGrammar('source.model');
  for (const word of ['automatic', 'probability', 'posterior', 'necessarily', 'possibly', 'contingently', 'actually', 'impossibly', 'disjoint_with', 'instance_of', 'equivalent_to', 'part_of', 'depends_on']) {
    const tokens=grammar.tokenizeLine('    '+word+' Shape',tm.INITIAL).tokens;
    assert(tokens.some(t=>t.scopes.includes('keyword.control.model')),word);
  }
  function checkScope(line, text, scope) {
    const tokens = grammar.tokenizeLine(line, tm.INITIAL).tokens;
    assert(tokens.some(token =>
      line.slice(token.startIndex, token.endIndex) === text &&
      token.scopes.includes(scope + '.model')
    ), text + ' should have scope ' + scope);
  }
  const standard = fs.readdirSync('modellang_core/stdlib')
    .filter(name => name.endsWith('.model')).map(name => name.slice(0, -6)).sort();
  const snippets = JSON.parse(fs.readFileSync('editors/vscode/snippets.json', 'utf8'));
  const snippet = Object.values(snippets).find(item => item.prefix === 'stdimport');
  const choices = snippet.body.join('\n').match(/std\.\$\{\d+\|([^|]+)\|\}/);
  assert.deepEqual(choices[1].split(',').sort(), standard);
  for (const name of standard) {
    checkScope('  lib: std.' + name, 'std.' + name, 'entity.name.namespace');
  }
  checkScope('propositions:', 'propositions', 'keyword.control.section');
  for (const word of ['xor', 'XOR', 'equivalent']) {
    checkScope('  claim: P ' + word + ' Q', word, 'keyword.control');
  }
  checkScope('  claim: P ⊕ Q', '⊕', 'keyword.operator');
  const scopes=new Set();
  for (const line of ['theorems:', '  example: ∀ ?n: Natural. divides(2, ?n) # comment','  geo: std.geometry','    - apply: rule_one','    - qed','  p: std.statistics','  check: 2 ∣ 6']) {
    for (const token of grammar.tokenizeLine(line,tm.INITIAL).tokens) {
      for (const scope of token.scopes) scopes.add(scope);
    }
  }
  for (const prefix of ['keyword.control','keyword.control.section','variable.parameter','support.type','keyword.operator','constant.numeric','entity.name.function','comment.line.number-sign','entity.name.namespace']) {
    assert(scopes.has(prefix+'.model'),prefix);
  }
  console.log('TextMate scopes and ' + standard.length + ' standard imports passed');
})().catch(e=>{console.error(e);process.exitCode=1});
