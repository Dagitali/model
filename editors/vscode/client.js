// MODEL VS Code client. The bundled dependency licenses accompany the VSIX.
const vscode = require('vscode');
const {LanguageClient} = require('vscode-languageclient/node');
let client;

async function activate(context) {
  const selector = [{scheme: 'file', language: 'model-lang'}];
  const executable = vscode.workspace.getConfiguration('model').get('serverPath', 'model');
  const watcher = vscode.workspace.createFileSystemWatcher('**/*.{model,toml,lock}');
  context.subscriptions.push(watcher);
  client = new LanguageClient('modelLanguageServer', 'MODEL',
    {command: executable, args: ['lsp'], options: {shell: false}},
    {documentSelector: selector, synchronize: {fileEvents: watcher}});
  context.subscriptions.push(vscode.commands.registerCommand('model.explore', async (uri, line) => {
    const active = vscode.window.activeTextEditor;
    if (!uri && (!active || active.document.languageId !== 'model-lang')) {
      return vscode.window.showInformationMessage('Open a MODEL ontology first.');
    }
    const source = uri ? vscode.Uri.parse(uri) : active.document.uri;
    const document = await vscode.workspace.openTextDocument(source);
    const version = document.version;
    const rows = await client.sendRequest('model/proofs', {textDocument: {uri: source.toString()}});
    if (document.version !== version) return vscode.window.showInformationMessage('The ontology changed. Reopen the proof.');
    if (!rows.length) return vscode.window.showInformationMessage('No proof results. Check diagnostics or add a goal.');
    let selected = rows.find(row => row.line === line);
    while (true) {
      if (!selected) {
        const item = await vscode.window.showQuickPick(rows.map(row => ({
          label: row.status + ' · ' + row.goal, description: 'Line ' + (row.line + 1), row
        })), {title: 'MODEL proofs', matchOnDescription: true});
        if (!item) return;
        selected = item.row;
      }
      const choice = await vscode.window.showQuickPick([
        {label: '$(open-preview) Open complete derivation', action: 'detail'},
        {label: '$(go-to-file) Go to goal', action: 'goal'},
        {label: '$(list-tree) All goals', action: 'list'},
        ...selected.detail.split('\n').filter(s => s.trim()).map(s => ({label: s.trim(), action: 'detail'}))
      ], {title: selected.status + ' · ' + selected.goal, placeHolder: 'Inspect evidence or select another goal'});
      if (!choice) return;
      if (choice.action === 'list') { selected = undefined; continue; }
      if (choice.action === 'goal') {
        const range = document.lineAt(selected.line).range;
        await vscode.window.showTextDocument(document, {selection: range});
      } else {
        const text = [document.fileName + ' · line ' + (selected.line+1), document.lineAt(selected.line).text.trim(), '', selected.detail].join('\n');
        const preview = await vscode.workspace.openTextDocument({content: text, language: 'plaintext'});
        await vscode.window.showTextDocument(preview, {viewColumn: vscode.ViewColumn.Beside, preview:true});
      }
      return;
    }
  }));
  const ui = vscode.window;
  function register(name, handler) {
    context.subscriptions.push(vscode.commands.registerCommand('model.' + name, async () => {
      const doc = ui.activeTextEditor?.document;
      const active = doc?.languageId === 'model-lang' && doc.uri.scheme === 'file' ? doc : undefined;
      if (!active && name !== 'repl') return ui.showInformationMessage('Open a MODEL file first.');
      try { await handler(active); }
      catch (error) { ui.showErrorMessage('MODEL · ' + error.message); }
    }));
  }
  const reference = doc => ({uri: doc.uri.toString(), version: doc.version});
  register('repl', async doc => {
    if (doc?.isDirty) {
      const answer = await ui.showInformationMessage('The REPL reads a saved file. Save your changes first?', 'Save and start', 'Start empty');
      if (answer === 'Start empty') doc = undefined;
      else if (answer !== 'Save and start' || !(await doc.save())) return;
    }
    const terminal = ui.createTerminal({
      name: 'MODEL REPL', shellPath: executable,
      shellArgs: doc ? ['repl', doc.uri.fsPath] : ['repl'],
      cwd: doc ? require('node:path').dirname(doc.uri.fsPath) : undefined
    });
    terminal.show();
  });
  register('graph', async doc => {
    const panel = ui.createWebviewPanel('model.knowledgeGraph','MODEL · Knowledge graph',
      vscode.ViewColumn.Beside,{enableScripts:true,localResourceRoots:[]});
    let generation = 0, timer, closed = false;
    async function refresh() {
      const id = ++generation;
      const textDocument = reference(doc);
      try {
        const html = await client.sendRequest('model/graph',{textDocument});
        if (!closed && generation === id && doc.version === textDocument.version) panel.webview.html = html;
      } catch (err) {
        if (!closed && generation === id) {
          panel.webview.html = '<p>Graph unavailable. Check the MODEL diagnostics or add a relationship.</p>';
          ui.showErrorMessage('MODEL · ' + err.message);
        }
      }
    }
    const change = vscode.workspace.onDidChangeTextDocument(e => {
      if (e.document.languageId !== 'model-lang') return;
      ++generation;
      clearTimeout(timer);
      timer = setTimeout(refresh,350);
    });
    const close = vscode.workspace.onDidCloseTextDocument(d => { if (doc === d) panel.dispose(); });
    panel.onDidDispose(() => {closed=true; clearTimeout(timer); change.dispose(); close.dispose();});
    context.subscriptions.push(panel);
    await refresh();
  });
  register('construct', async doc => {
    const textDocument = reference(doc);
    let state;
    const request = async (action,number) => {
      if (doc.isClosed || doc.version !== textDocument.version) throw new Error('Source changed. Reopen Construct Proof.');
      return client.sendRequest('model/construct',{textDocument, action, number, revision:state?.revision});
    };
    state = await request('open');
    while (true) {
      const goal = state.goals[state.current-1];
      const items = [];
      if (state.complete) items.push({label:'$(save) Export verified certificate',action:'export'});
      if (!goal.done) items.push({label:'$(lightbulb) Suggest a verified step',action:'hint'});
      for (const c of state.choices) items.push({
        label: c.rule, description:'Rows '+c.rows.join(', '), detail:'Derive '+c.conclusion,
        action:'apply',number:c.number
      });
      if (goal.steps) items.push({label:'$(discard) Undo last step',action:'undo'},{label:'Reset this goal',action:'reset'});
      for (const g of state.goals) items.push({label:(g.done?'PROVED':'OPEN')+' · '+g.name,detail:g.goal,action:'focus',number:g.number});
      for (const r of state.context) items.push({label:r.row+'. '+r.statement,description:r.source,action:'context'});
      const picked = await ui.showQuickPick(items,{
        title: (state.complete?'Verified · ':'Construct · ')+goal.name+' · '+state.goals.filter(g=>!g.done).length+' open',
        placeHolder:goal.goal,matchOnDetail:true,matchOnDescription:true
      });
      if (!picked) return;
      if (picked.action === 'context') continue;
      if (picked.action === 'export') {
        const dest = await ui.showSaveDialog({filters:{'MODEL proof':['modelproof']}});
        if (!dest) continue;
        if (dest.scheme !== 'file' || !dest.fsPath.endsWith('.modelproof')) throw new Error('Choose a new local .modelproof file.');
        const proof = await request('export');
        await require('node:fs/promises').writeFile(dest.fsPath,JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
        ui.showInformationMessage('MODEL proof exported.');
        return;
      }
      state = await request(picked.action,picked.number);
      if (picked.action === 'hint') {
        const h = state.hint;
        if (!h) {ui.showInformationMessage('No proof in positive Horn closure.');continue;}
        const choice = await ui.showQuickPick([{label:'Apply '+h.rule,detail:h.conclusion,action:'apply'},{label:'Keep exploring',action:'back'}],
          {title:'Verified path · '+h.remaining+' step(s) remaining'});
        if (choice?.action === 'apply') state = await request('apply',h.number);
      }
    }
  });
  try { await client.start(); }
  catch (err) {
    vscode.window.showErrorMessage('MODEL could not start. Install dagitali-model and set model.serverPath to its model executable, then reload the window.');
    throw err;
  }
}
async function deactivate() { if (client && client.isRunning()) await client.stop(); }
module.exports = {activate, deactivate};
