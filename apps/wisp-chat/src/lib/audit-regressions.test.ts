import { readFileSync } from "node:fs";
import { transpileModule, ScriptTarget } from "typescript";
import { expect, test } from "vitest";
const app = readFileSync("src/App.svelte", "utf8");

test("Retry cannot send an old message into a newly selected chat", async () => {
  const body = app.slice(app.indexOf("  async function undoLast(again: boolean)"), app.indexOf("  // Which messages offer them:"));
  const source = `
let chatId='A', openSeq=1, turns=[{id:1,role:'user',text:'A message',items:[],previews:{}},{id:2,role:'will'}];
let current=false,opening=false,undoing=false,scheduled=false,items=[],previews={};
let resolve; const undoLastTurn=()=>new Promise(r=>resolve=r);
const problem=()=>{},asEngineError=e=>({message:String(e)}),tick=async()=>{};
let sent=[];const deliver=async text=>sent.push({chat:chatId,text});const composer={setText:()=>{},focus:()=>{}};
${body}
return {undoLast, switchChat:()=>{chatId='B';openSeq++;turns=[{id:10,role:'user',text:'B message'}]},finish:()=>resolve('A message'),state:()=>({turns,sent})};`;
  const h = new Function(transpileModule(source, { compilerOptions: { target: ScriptTarget.ES2022 } }).outputText)();
  const pending = h.undoLast(true); h.switchChat(); h.finish(); await pending;
  expect(h.state().sent).toEqual([]);
  expect(h.state().turns[0].text).toBe("B message");
});

test("Close listener has permission for Tauri's final destroy operation", () => {
  const capability = JSON.parse(readFileSync("src-tauri/capabilities/default.json", "utf8"));
  expect(capability.permissions).toContain("core:window:allow-destroy");
  expect(app).toContain("await handOverRuns().catch(() => {})");
});

test("Completion repairs a streamed prefix using the full final answer", () => {
  const begin = app.indexOf('        const output = typeof e.output');
  const end = app.indexOf('        turn.status = "done";', begin);
  const branch = app.slice(begin,end);
  const source = `const turn={parts:[{kind:'text',text:'Answer begins here.'}],breakNext:false};
const e={output:'Answer begins here. Final paragraph.'};
const willText=t=>t.parts.map(p=>p.text||'').join('');const addWillText=(t,s)=>t.parts.push({kind:'text',text:s});
${branch}
return willText(turn);`;
  expect(new Function(transpileModule(source,{compilerOptions:{target:ScriptTarget.ES2022}}).outputText)()).toBe('Answer begins here. Final paragraph.');
});
