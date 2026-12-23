const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const squarePositions = require('./squares.cjs');

exports.run = async function () {
  console.log('Testing MODEL on VS Code', vscode.version);
  const {workspace,window,commands,Position}=vscode;
  const dir=workspace.workspaceFolders[0].uri.fsPath;
  const doc=await workspace.openTextDocument(vscode.Uri.file(path.join(dir,'squares.model')));
  await window.showTextDocument(doc);
  assert.equal(doc.languageId,'model-lang');
  const ext=vscode.extensions.getExtension('dagitali.model-language');
  assert(ext, 'MODEL was not registered');
  await ext.activate();
  console.log('MODEL extension activated');
  const query=(method,...args)=>commands.executeCommand('vscode.execute'+method+'Provider',doc.uri,...args);
  const {declaration, position} = squarePositions(doc.getText());
  const pos = new Position(position.line, position.character);
  let lenses=[];
  for(let n=0;n<60&&!lenses.some(l=>l.command?.title.includes('PROVED'));n++){
    lenses=await query('CodeLens',10);
    if(!lenses.some(l=>l.command?.title.includes('PROVED')))await new Promise(r=>setTimeout(r,200));
  }
  assert(lenses.some(l=>l.command?.title.includes('PROVED')), 'Expected a PROVED code lens');
  console.log('Proof lens ready');
  const defs=await query('Definition',pos);
  assert(defs?.length, `No definition for Square on line ${pos.line + 1}`);
  assert.equal(defs[0].uri.toString(), doc.uri.toString(), 'Square should resolve in this document');
  assert(defs[0].range.start.isEqual(new Position(declaration.line, declaration.character)), 'Expected the Square class declaration');
  const refs=await query('Reference',pos);
  assert(refs?.length >= 3, 'Expected at least three references to Square');
  const hover=await query('Hover',pos);
  assert(hover?.length, 'Expected hover information for Square');
  const completion=await query('CompletionItem',pos);
  assert(completion?.items.some(item=>item.label==='Square'), 'Expected a Square completion');
  const edits=await commands.executeCommand('vscode.executeDocumentRenameProvider',doc.uri,pos,'Tile');
  assert(edits?.get(doc.uri)?.length >= 3, 'Expected at least three edits when renaming Square');
  const bad=new vscode.WorkspaceEdit();
  bad.insert(doc.uri,new Position(0,0),'bogus: value\n');
  await workspace.applyEdit(bad);
  for(let n=0;n<30&&!vscode.languages.getDiagnostics(doc.uri).length;n++)await new Promise(r=>setTimeout(r,100));
  assert(vscode.languages.getDiagnostics(doc.uri).some(x=>x.severity===0), 'Expected an error for the invalid header');
  await commands.executeCommand('workbench.action.revertAndCloseActiveEditor');
  fs.writeFileSync(path.join(dir,'result.txt'),'Proof lens, definition, references, hover, completion, rename, live diagnostics passed\n');
};
