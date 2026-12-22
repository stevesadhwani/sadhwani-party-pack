const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const nodes=Object.fromEntries(['app','code','error','host-indicator','manage','sound','music','background-music','player-dialog','manage-list'].map(k=>[k,{innerHTML:'',textContent:'',hidden:false,open:false,setAttribute(){},close(){this.open=false},pause(){},play(){return Promise.resolve()},addEventListener(){}}]));
let time=1000;const soundStarts=[];
const duration=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'public/audio/cues/durations.json'),'utf8'));
const stubCtx={state:'running',currentTime:10,destination:{},decodeAudioData:b=>Promise.resolve({name:b.name,duration:duration[b.name]}),createBufferSource(){return{connect(){},stop(){},disconnect(){},start(at,offset){soundStarts.push({name:this.buffer.name,at,offset})}}},createGain(){return{gain:{value:1},connect(){},disconnect(){}}},createAnalyser(){return{fftSize:256,connect(){},disconnect(){}}}};
const js=fs.readFileSync(require('node:path').join(__dirname,'public/index.html'),'utf8').split('<script>')[1].split('</script>')[0],ctx=vm.createContext({document:{addEventListener(){},getElementById:id=>nodes[id]||null,body:{dataset:{},classList:{toggle(){},remove(){}}},createElement:()=>({}),querySelectorAll:()=>[]},window:{addEventListener(){}},localStorage:{getItem(){return null},removeItem(){},setItem(){}},location:{host:'example.com'},setInterval(){},setTimeout(){return 1},clearTimeout(){},performance:{now:()=>time},console,Image:function(){},Object,fetch:url=>Promise.resolve({ok:true,arrayBuffer:()=>Promise.resolve({name:url.split('/').at(-1).replace('.mp3','')})})});
vm.runInContext(js,ctx);ctx.stubCtx=stubCtx;vm.runInContext('session={screen:true};audioContext=stubCtx;soundEnabled=true;eventCursor=0;primeCues()',ctx);
const drain=()=>new Promise(r=>setImmediate(r));
const p={a:{name:'Steven',character:'trout',online:true,lives:3,score:0},b:{name:'Alex',character:'bette',online:true,lives:3,score:0},c:{name:'Jamie',character:'mole',online:true,lives:3,score:0}};
const base={code:'1234',game:'answer',phase:'lobby',players:p,host:'a',me:null,round:1,answers:{},submitted:[],voted:[],order:[],index:0,marked:[],winners:[],starting_lives:3,life_losses:[],events:[],event_seq:0,prompt_id:'abc',prompt:'Something you should not say at a wedding.',cue_seconds:duration,audio_lead_ms:650,stage_duration_ms:5000,stage_elapsed_ms:0,stage_next_in_ms:5000};
async function run(s,screen=true){ctx.snap=s;ctx.isTV=screen;vm.runInContext('session.screen=isTV;show(snap)',ctx);await drain();return nodes.app.innerHTML}
(async()=>{
 await drain();
 let h=await run({...base,phase:'host_intro',prompt_id:null,stage_duration_ms:21996});assert(h.includes('id="host-sprite"'));assert(h.includes('Good Answer!'));assert(!h.includes('reveal-track'));
 assert.deepEqual(soundStarts.map(x=>x.name),['woosh-big','good-answer-host']);assert(soundStarts[1].at>soundStarts[0].at+.9);
 let n=soundStarts.length;await run({...base,phase:'host_intro',prompt_id:null,stage_elapsed_ms:200,stage_next_in_ms:21796,stage_duration_ms:21996});assert.equal(soundStarts.length,n,'no repeat audio on polling');
 h=await run({...base,phase:'submit'});assert(h.includes('0 / 3'));assert(!h.includes('host-sprite'));
 const submitted=[{id:1,kind:'submit',player:'a',prompt_id:'abc'},{id:2,kind:'submit',player:'b',prompt_id:'abc'},{id:3,kind:'submit',player:'c',prompt_id:'abc'}];
 h=await run({...base,phase:'vote_intro',submitted:['a','b','c'],events:submitted,event_seq:3,stage_duration_ms:6450});assert(h.includes('Time to vote!'));assert.equal((h.match(/activity-now/g)||[]).length,3);assert.equal((h.match(/Answer submitted/g)||[]).length,3);assert.equal((h.match(/is-complete/g)||[]).length,3);assert(!h.includes('reveal-track'));assert.equal(soundStarts.filter(x=>x.name==='woosh-big').length,4);assert.equal(soundStarts.at(-1).name,'time-to-vote');
 const responses={a:'<script>alert(1)</script>',b:'The cake is a lie',c:'I forgot my pants'};
 h=await run({...base,phase:'judge',answers:responses,order:['a','b','c'],submitted:['a','b','c'],events:submitted,event_seq:3,voter_total:3});assert(h.includes('Vote for your favorite'));assert(!h.includes('answer-reveal-footer'));assert(!h.includes('Answer submitted'));assert(!h.includes('is-complete'));assert(!h.includes('onclick="act(\'vote\''));
 const votes=submitted.concat([{id:4,kind:'vote',player:'a',prompt_id:'abc'},{id:5,kind:'vote',player:'b',prompt_id:'abc'},{id:6,kind:'vote',player:'c',prompt_id:'abc'}]);
 h=await run({...base,phase:'votes_in',submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6});assert(h.includes('All votes are in!'));assert(!h.includes('Tallying'));assert(!h.includes('reveal-track'));assert.equal((h.match(/Vote submitted/g)||[]).length,3);assert.equal((h.match(/activity-now/g)||[]).length,3);assert.equal((h.match(/is-complete/g)||[]).length,3);assert.equal(soundStarts.at(-1).name,'votes-are-in');
 h=await run({...base,phase:'revealing_answers',submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,stage_duration_ms:2000});assert(h.includes('Revealing answers...'));
 h=await run({...base,phase:'answer_reveal',answers:{a:responses.a},order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:1,reveal_elapsed_ms:20,reveal_next_in_ms:3980,reveal_interval_ms:4000});assert(h.includes('cinematic-answer arriving'));assert(!h.includes('reveal-track'));assert(h.includes('Answer 1 of 3'));assert(h.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));assert(h.includes('answer-reveal-footer'));assert.equal(soundStarts.at(-1).name,'woosh-small');
 n=soundStarts.length;await run({...base,phase:'answer_reveal',answers:{a:responses.a},order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:1,reveal_elapsed_ms:400,reveal_next_in_ms:3600,reveal_interval_ms:4000});assert.equal(soundStarts.length,n);
 h=await run({...base,phase:'answer_reveal',answers:{b:responses.b},index:1,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:2,reveal_elapsed_ms:4020,reveal_next_in_ms:3980,reveal_interval_ms:4000});assert(h.includes('Answer 2 of 3'));assert(h.includes('The cake is a lie'));assert.equal(soundStarts.at(-1).name,'woosh-small');assert.equal(soundStarts.length,n+1);
 p.b.score=1;h=await run({...base,phase:'results',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,winners:['b'],counts:{a:1,b:2,c:0},winner_cue:'good-round-4',results_elapsed_ms:0,results_next_in_ms:8506,results_duration_ms:8506});assert(h.includes('Round winner!'));assert(h.includes('score-after">1'));assert(!h.includes('reveal-track'));assert.equal(soundStarts.at(-1).name,'good-round-4');
 n=soundStarts.length;await run({...base,phase:'results',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,winners:['b'],counts:{a:1,b:2,c:0},winner_cue:'good-round-4',results_elapsed_ms:250,results_next_in_ms:8256,results_duration_ms:8506});assert.equal(soundStarts.length,n);
 n=soundStarts.length;h=await run({...base,phase:'host_intro',prompt_id:null},false);assert(h.includes('Watch the TV'));assert(!h.includes('id="host-sprite"'));assert.equal(soundStarts.length,n);
 h=await run({...base,phase:'judge',me:'a',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voter_total:3},false);
 assert.equal((h.match(/<button type="button" class="tile vote-tile answer-vote-card"/g)||[]).length,2);assert(!h.includes('>Vote</button>'));assert(h.includes('Your entry'));
 h=await run({...base,phase:'judge',me:'a',myvote:'b',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a'],voter_total:3},false);
 assert.equal((h.match(/<button type="button" class="tile vote-tile answer-vote-card"/g)||[]).length,0);assert(h.includes('Your vote'));assert.equal((h.match(/is-complete/g)||[]).length,1);assert(!h.includes('Answer submitted'));
 h=await run({...base,phase:'lobby',me:'a',players:{...p,a:{...p.a,character:null}}},false);
 assert(h.includes('Tap a character to join the lobby.'));assert(!h.includes('>Join lobby</button>'));assert(h.includes("pickCharacter('truck')"));assert(h.includes('taken'));
 // Both voting-game lobbies have host-only round controls and shared round counts.
 for(const game of ['answer','picture']){
  h=await run({...base,game,phase:'lobby',me:'a',total_rounds:5},false);
  assert(h.includes('Number of rounds'));assert(h.includes('adjustRounds(-1)'));assert(h.includes('adjustRounds(1)'));assert(h.includes('>5</output>'));
  h=await run({...base,game,phase:'lobby',me:'a',total_rounds:1},false);
  assert(h.includes('onclick="adjustRounds(-1)" disabled'));
  h=await run({...base,game,phase:'lobby',me:'a',total_rounds:20},false);
  assert(h.includes('onclick="adjustRounds(1)" disabled'));
  h=await run({...base,game,phase:'lobby',me:'b',total_rounds:7},false);
  assert(h.includes('<strong>7</strong> rounds'));assert(!h.includes('adjustRounds('));
  h=await run({...base,game,phase:'lobby',total_rounds:7});
  assert(h.includes('<strong>7</strong> rounds'));assert(!h.includes('adjustRounds('));
  h=await run({...base,game,phase:'submit',round:3,total_rounds:7});
  assert(h.includes('Round 3 / 7'));
  h=await run({...base,game,phase:'results',round:7,total_rounds:7,answers:responses,winners:['b'],counts:{a:1,b:2,c:0},order:['a','b','c']});
  assert(h.includes('Final results in a moment'));
 }
 h=await run({...base,game:'repeat',phase:'lobby',me:'a'},false);
 assert(h.includes('Starting lives per player'));assert(!h.includes('Number of rounds'));
 h=await run({...base,phase:'lobby',me:'a',players:{...p,a:{...p.a,character:null}}},false);
 // A single portrait tap makes the claim immediately, with no confirmation step.
 ctx.lobby={...base,phase:'lobby',me:'a',players:{...p,a:{...p.a,character:'truck'}}};
 vm.runInContext("let claims=[];act=async(a,d)=>{claims.push([a,d]);show(lobby)}",ctx);
 await vm.runInContext("pickCharacter('truck')",ctx);
 assert.equal(vm.runInContext("claims.length",ctx),1);
 assert.equal(vm.runInContext("claims[0][0]",ctx),'choose_character');
 assert.equal(vm.runInContext("claims[0][1].character",ctx),'truck');
 assert(!nodes.app.innerHTML.includes('Choose your character'));
 // Successful character claims have their own once-only TV cue.
 n=soundStarts.length;
 h=await run({...base,phase:'lobby',events:[{id:7,kind:'character_join',player:'a'}],event_seq:7});
 assert.equal(soundStarts.length,n+1);assert.equal(soundStarts.at(-1).name,'woosh-big');
 await run({...base,phase:'lobby',events:[{id:7,kind:'character_join',player:'a'}],event_seq:7});
 assert.equal(soundStarts.length,n+1);
 // Landing paths: only Host and Join; host cards create the selected game,
 // and the player form submits only code and nickname.
 vm.runInContext("home()",ctx);h=nodes.app.innerHTML;
 assert(h.includes('/art/party-night.webp'));assert(h.includes('Host Game'));assert(h.includes('Join Game'));assert(!h.includes('class="game-card"'));assert(!h.includes('id="room"'));
 vm.runInContext("showHomePage('host')",ctx);h=nodes.app.innerHTML;
 assert.equal((h.match(/class="game-card"/g)||[]).length,3);assert(h.includes("create('answer')"));assert(!h.includes('id="room"'));
 vm.runInContext("showHomePage('landing');showHomePage('join')",ctx);h=nodes.app.innerHTML;
 assert(h.includes('id="room"'));assert(h.includes('id="name"'));assert(!h.includes('class="game-card"'));
 nodes.room={value:'0123'};nodes.name={value:' Guest '};
 vm.runInContext("let joinRequests=[];api=async(a,d)=>{joinRequests.push([a,d]);return {code:d.code||'5678',key:'test-key'}};save=v=>{session=v}",ctx);
 await vm.runInContext('join()',ctx);
 assert.equal(vm.runInContext("joinRequests[0][0]",ctx),'join');
 assert.equal(vm.runInContext("joinRequests[0][1].code",ctx),'0123');
 assert.equal(vm.runInContext("joinRequests[0][1].name",ctx),'Guest');
 assert.equal(vm.runInContext("Object.hasOwn(joinRequests[0][1],'game')",ctx),false);
 vm.runInContext("home();showHomePage('host')",ctx);
 await vm.runInContext("create('answer')",ctx);
 assert.equal(vm.runInContext("joinRequests[1][0]",ctx),'create');
 assert.equal(vm.runInContext("joinRequests[1][1].game",ctx),'answer');
 assert.equal(vm.runInContext("session.screen",ctx),true);
 console.log('PASS: intro host sprite, full ordered cue scheduling, no repeat cues on polls, submission and vote bounce indicators, title cards, per-answer animated reveal & escaping, score increment, winner announcement, tap-to-vote, green completion cards, instant character claim, once-only join whoosh, phone silent.');
})().catch(e=>{console.error(e);process.exitCode=1});
