// Real stdio transport and client commands with an in-memory editor UI.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const {spawn} = require('node:child_process');
const {createMessageConnection,StreamMessageReader,StreamMessageWriter} = require('vscode-jsonrpc/node');
const squarePositions = require('../squares.cjs');
const file = path.resolve(__dirname,'../../examples/proofs/squares.model');
const uri = pathToFileURL(file).href;
const text = fs.readFileSync(file,'utf8');
const {declaration, position, goal} = squarePositions(text);
let command, connection, processHandle, preview;
const choices=[],commands={};
const cells=path.resolve(__dirname,'../../examples/language/cells/workspace.model');
const cellsUri=pathToFileURL(cells).href;
let cellDiagnostics;
let terminal,webview;
const proofFile=path.join(require('node:os').tmpdir(),'model-test-'+process.pid+'.modelproof');
const editor = {
  Uri:{parse:url=>url}, ViewColumn:{Beside:2},
  workspace:{
    getConfiguration:()=>({get:()=>process.env.MODEL_BIN||'model'}),
    onDidChangeTextDocument:()=>({dispose(){}}),onDidCloseTextDocument:()=>({dispose(){}}),
    createFileSystemWatcher:()=>({}),
    openTextDocument:async value=>value.content ? value : {fileName:file,version:1,lineAt:n=>({text:text.split('\n')[n],range:n})}
  },
  commands:{registerCommand:(name,cb)=>{commands[name]=cb;if(name==='model.explore')command=cb;}},
  window:{
    activeTextEditor:{document:{languageId:'model-lang',version:1,uri:{toString:()=>uri,scheme:'file',fsPath:file}}},
    createTerminal:opts=>({show(){terminal=opts}}),
    createWebviewPanel:()=>({webview:webview={},onDidDispose(){}}),
    showSaveDialog:async()=>({fsPath:proofFile,scheme:'file'}),
    showInformationMessage:()=>{},
    showQuickPick:async items=>{const choice=choices.shift();if(!choice)return;return items.find(i=>i.action===choice)||items[0];},
    showTextDocument:async (doc,options)=>{preview=doc.content||options.selection;},
    showErrorMessage:msg=>{throw Error(msg)}
  }
};
class TestClient {
  constructor(id,title,server,options) {this.server=server;}
  isRunning(){return true;}
  async start(){
    const {command,args}=this.server;
    processHandle=spawn(command,args,{stdio:['pipe','pipe','inherit']});
    processHandle.on("error",error=>{console.error(error);process.exitCode=1;});
    processHandle.on("exit",code=>{if(code!==0)process.exitCode=1;});
    connection=createMessageConnection(new StreamMessageReader(processHandle.stdout),new StreamMessageWriter(processHandle.stdin));
    connection.onNotification('textDocument/publishDiagnostics',event=>{
      if(event.uri===cellsUri)cellDiagnostics=event.diagnostics;
      else assert.deepEqual(event.diagnostics,[]);
    });
    connection.listen();
    const reply=await connection.sendRequest('initialize',{capabilities:{},rootUri:pathToFileURL(path.dirname(file)).href});
    assert.equal(reply.capabilities.positionEncoding,'utf-16');
    await connection.sendNotification('initialized',{});
    await connection.sendNotification('textDocument/didOpen',{textDocument:{uri,text,version:1,languageId:'model-lang'}});
  }
  sendRequest(method,params){return connection.sendRequest(method,params);}
  async stop(){await connection.sendRequest('shutdown');await connection.sendNotification('exit');connection.dispose();}
}
const src=fs.readFileSync(path.resolve(__dirname,'../../editors/vscode/client.js'),'utf8');
const ext={exports:{}};
require('node:vm').runInNewContext(src,{module:ext,clearTimeout,setTimeout,require:id=>id==='vscode'?editor:id.startsWith('node:')?require(id):{LanguageClient:TestClient}});
(async()=>{
  await ext.exports.activate({subscriptions:[]});
  const query=(name,extra={})=>connection.sendRequest('textDocument/'+name,{textDocument:{uri},position,...extra});
  const definition = await query('definition');
  assert(definition, `No definition for Square on line ${position.line + 1}`);
  assert.equal(definition.uri, uri, 'Square should resolve in this document');
  assert.deepEqual(definition.range.start, declaration, 'Expected the Square class declaration');
  assert((await query('hover')).contents.value.includes('Square'));
  assert((await query('completion')).some(x=>x.label==='Square'));
  assert.equal((await query('references',{context:{includeDeclaration:true}})).length,3);
  assert.equal((await query('rename',{newName:'Tile'})).changes[uri].length,3);
  const source=fs.readFileSync(cells,'utf8').trimEnd()+'\nfacts:\n  - Sample is_a Cell # choose a dictionary';
  const cell={textDocument:{uri:cellsUri},position:{line:source.split('\n').length-1,character:18}};
  await connection.sendNotification('textDocument/didOpen',{textDocument:{uri:cellsUri,text:source,version:1,languageId:'model-lang'}});
  const options=await query('completion',cell);
  const definitions=await query('definition',cell);
  assert.deepEqual(options.filter(o=>o.label.endsWith('.Cell')).map(o=>o.label),['Biology.Cell','Spreadsheet.Cell']);
  assert.equal(cellDiagnostics.length,1);
  assert.match(cellDiagnostics[0].message,/ambiguous class 'Cell'/);
  assert.equal(cellDiagnostics[0].range.end.character,20);
  assert.deepEqual(definitions,cellDiagnostics[0].relatedInformation.map(item=>item.location));
  assert.equal(definitions.length,2);
  await connection.sendNotification('textDocument/didClose',{textDocument:cell.textDocument});
  console.log('Dictionary completion, ambiguity diagnostics and definition choices passed');
  const lens=(await query('codeLens'))[0];
  assert(lens.command.title.startsWith('PROVED'));
  choices.push('detail');
  await command(...lens.command.arguments);
  assert(preview.includes('Every rectangle is a quadrilateral'));
  choices.push('goal');
  await command(...lens.command.arguments);
  assert.equal(preview, goal, 'Expected navigation to the theorem');
  await commands['model.graph']();
  assert(webview.html.includes('Directed knowledge graph'));
  assert(webview.html.includes('square_is_quadrilateral'));
  await commands['model.repl']();
  assert.equal(terminal.shellArgs.join('|'),'repl|'+file);
  choices.push('hint','apply','undo','apply','apply','export');
  await commands['model.construct']();
  try {
    const proof=JSON.parse(fs.readFileSync(proofFile,'utf8'));
    assert.equal(proof.payload.claims[0].steps.length,2);
    assert.equal(choices.length,0);
  } finally { fs.rmSync(proofFile,{force:true}); }
  console.log('Graph rendering request, REPL launch, guided proof and export passed');
  await ext.exports.deactivate();
  console.log('Stdio, navigation, completion, rename, proof lens, preview and goal selection passed');
})().catch(e=>{console.error(e);process.exitCode=1;if(processHandle)processHandle.kill();});
