import readline from 'node:readline';
const [plugin, revision] = process.argv.slice(2);
console.log(JSON.stringify({ready:plugin,revision,language:"javascript"}));
const rl=readline.createInterface({input:process.stdin});
for await (const line of rl) {
  let req=JSON.parse(line);
  if(req.op==="ping") console.log(JSON.stringify({plugin,revision}));
  else if(req.op==="stop"){
    console.log(JSON.stringify({stopped:plugin}));
    rl.close();break;
  }
}
