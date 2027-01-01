// Minimal independent JS client. Run: node examples/client.mjs examples/local.json
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const target=JSON.parse(readFileSync(process.argv[2],'utf8'));
const binary=fileURLToPath(new URL('../bin/ominus',import.meta.url));
const result=spawnSync(binary,['request'],{input:JSON.stringify({version:1,id:'js-example',op:'compose',target,previous:null}),encoding:'utf8'});
if(result.status!==0)throw new Error(result.stderr);
const reply=JSON.parse(result.stdout);
console.log(JSON.stringify(reply,null,2));
if(!reply.ok)process.exitCode=1;
