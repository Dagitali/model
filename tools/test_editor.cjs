const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
exports.run = async function () {
  const {workspace,window,commands,Position}=vscode;
  const dir=workspace.workspaceFolders[0].uri.fsPath;
  const doc=await workspace.openTextDocument(vscode.Uri.file(path.join(dir,'squares.model')));
  await window.showTextDocument(doc);
  assert.equal(doc.languageId,'model-lang');
  const ext=vscode.extensions.getExtension('dagitali.model-language');
  await ext.activate();
  const query=(method,...args)=>commands.executeCommand('vscode.execute'+method+'Provider',doc.uri,...args);
  const pos=new Position(12,17);
  let lenses=[];
  for(let n=0;n<30&&!lenses.length;n++){
    lenses=await query('CodeLens',10);
    if(!lenses.length)await new Promise(r=>setTimeout(r,200));
  }
  assert(lenses.some(l=>l.command?.title.includes('PROVED')));
  const defs=await query('Definition',pos);
  assert.equal(defs[0].range.start.line,3);
  const refs=await query('Reference',pos);
  assert(refs.length>=3);
  const hover=await query('Hover',pos);
  assert(hover.length);
  const completion=await query('CompletionItem',pos);
  assert(completion.items.some(item=>item.label==='Square'));
  const edits=await commands.executeCommand('vscode.executeDocumentRenameProvider',doc.uri,pos,'Tile');
  assert(edits.get(doc.uri).length>=3);
  const bad=new vscode.WorkspaceEdit();
  bad.insert(doc.uri,new Position(0,0),'bogus: value\n');
  await workspace.applyEdit(bad);
  for(let n=0;n<30&&!vscode.languages.getDiagnostics(doc.uri).length;n++)await new Promise(r=>setTimeout(r,100));
  assert(vscode.languages.getDiagnostics(doc.uri).some(x=>x.severity===0));
  await commands.executeCommand('workbench.action.revertAndCloseActiveEditor');
  fs.writeFileSync(path.join(dir,'result.txt'),'Proof lens, definition, references, hover, completion, rename, live diagnostics passed\n');
};
