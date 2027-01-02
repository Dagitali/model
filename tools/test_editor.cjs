const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const squarePositions = require('./squares.cjs');

async function checkDictionaries(dir) {
  const {workspace,window,commands,Position,Uri,languages}=vscode;
  const fixtures=fs.mkdtempSync(path.join(dir,'dictionary-'));
  const source=path.resolve(__dirname,'..');
  for(const name of ['jerry','rodents','fauna']){
    fs.cpSync(path.join(source,'projects',name),path.join(fixtures,name),{
      recursive:true,filter:file=>!['.model','dist','artifacts'].includes(path.basename(file))
    });
  }
  const project=path.join(fixtures,'jerry');
  require('node:child_process').execFileSync('model',['sync',project,'--offline','--frozen']);
  fs.renameSync(path.join(fixtures,'rodents'),path.join(fixtures,'unavailable'));
  const lock=JSON.parse(fs.readFileSync(path.join(project,'model.lock'),'utf8'));
  const expected=path.join(project,'.model','packages',lock.packages.rodents.sha256,'src','main.model');
  const lesson=await workspace.openTextDocument(Uri.file(path.join(project,'src/main.model')));
  await window.showTextDocument(lesson);
  const row=lesson.getText().split(/\r?\n/).indexOf('  Jerry: r.Mouse');
  assert(row>=0);
  const defs=await commands.executeCommand('vscode.executeDefinitionProvider',lesson.uri,new Position(row,13));
  assert.equal(defs.length,1);
  assert.equal(fs.realpathSync(defs[0].uri.fsPath),fs.realpathSync(expected));
  assert.equal(defs[0].range.start.line,3);
  const change=new vscode.WorkspaceEdit();
  change.replace(lesson.uri,new vscode.Range(row,9,row,16),'mice');
  await workspace.applyEdit(change);
  const completions=await commands.executeCommand('vscode.executeCompletionItemProvider',lesson.uri,new Position(row,13));
  assert(completions.items.some(item=>item.label==='r.Mouse'&&item.detail.includes('field-club')));
  await commands.executeCommand('workbench.action.revertAndCloseActiveEditor');

  const cells=path.join(fixtures,'cells');
  fs.cpSync(path.join(source,'examples/language/cells'),cells,{recursive:true});
  const file=path.join(cells,'workspace.model');
  fs.appendFileSync(file,'\nfacts:\n  - Sample is_a Cell\n');
  const sample=await workspace.openTextDocument(Uri.file(file));
  await window.showTextDocument(sample);
  const finding=()=>languages.getDiagnostics(sample.uri).find(d=>d.message.includes("ambiguous class 'Cell'"));
  for(let n=0;n<50&&!finding();n++)await new Promise(r=>setTimeout(r,100));
  assert.equal(finding()?.relatedInformation?.length,2,'Expected both dictionary declarations');
  await commands.executeCommand('workbench.action.closeActiveEditor');
  console.log('Locked dictionary navigation, completion and ambiguity diagnostics passed');
}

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
  await checkDictionaries(dir);
  fs.writeFileSync(path.join(dir,'result.txt'),'Proof lens, definition, references, hover, completion, rename, live diagnostics passed\n');
};
