const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const fakeNode=()=>({innerHTML:'',firstChild:null,children:[],replaceChildren(...children){this.children=children;this.firstChild=children[0]||null},querySelector(){return this.frame||(this.frame=fakeNode())}});
const nodes=Object.fromEntries(['app','code','error','host-indicator','manage','sound','music','background-music','player-dialog','manage-list'].map(k=>[k,{innerHTML:'',textContent:'',hidden:false,open:false,setAttribute(){},close(){this.open=false},pause(){},play(){return Promise.resolve()},addEventListener(){}}]));
Object.assign(nodes['background-music'],{src:'/audio/background.mp3',paused:true,plays:[],pause(){this.paused=true},play(){this.paused=false;this.plays.push(this.src);return Promise.resolve()}});
nodes['photo-slot']=fakeNode();
let time=1000;const soundStarts=[];
const duration=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'public/audio/cues/durations.json'),'utf8'));
const stubCtx={state:'running',currentTime:10,destination:{},decodeAudioData:b=>Promise.resolve({name:b.name,duration:duration[b.name]}),createBufferSource(){return{connect(){},stop(){},disconnect(){},start(at,offset){soundStarts.push({name:this.buffer.name,at,offset})}}},createGain(){return{gain:{value:1},connect(){},disconnect(){}}},createAnalyser(){return{fftSize:256,connect(){},disconnect(){}}}};
const html=fs.readFileSync(require('node:path').join(__dirname,'public/index.html'),'utf8');
const js=html.split('<script>')[1].split('</script>')[0],ctx=vm.createContext({document:{addEventListener(){},getElementById:id=>nodes[id]||null,body:{dataset:{},classList:{toggle(){},remove(){}}},createElement:fakeNode,querySelectorAll:()=>[]},window:{addEventListener(){}},localStorage:{getItem(){return null},removeItem(){},setItem(){}},location:{host:'example.com'},setInterval(){},setTimeout(){return 1},clearTimeout(){},performance:{now:()=>time},console,Image:function(){},Object,fetch:url=>Promise.resolve({ok:true,arrayBuffer:()=>Promise.resolve({name:url.split('/').at(-1).replace('.mp3','')})})});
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
 h=await run({...base,phase:'answer_reveal',answers:{b:responses.b},index:1,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:2,reveal_reaction:'good-answer',reveal_reaction_delay_ms:1000,reveal_elapsed_ms:4020,reveal_next_in_ms:3980,reveal_interval_ms:4000});assert(h.includes('Answer 2 of 3'));assert(h.includes('The cake is a lie'));assert.equal(soundStarts.at(-2).name,'woosh-small');assert.equal(soundStarts.at(-1).name,'good-answer');assert(soundStarts.at(-1).at>soundStarts.at(-2).at+.9);assert.equal(soundStarts.length,n+2);
 n=soundStarts.length;
 h=await run({...base,phase:'answer_reveal',answers:{c:responses.c},index:2,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:0,reveal_reaction:'bad-answer1',reveal_reaction_delay_ms:1000,reveal_elapsed_ms:8020,reveal_next_in_ms:3980,reveal_interval_ms:4000});
 assert.equal(soundStarts.at(-1).name,'bad-answer1');assert.equal(soundStarts.length,n+2);
 n=soundStarts.length;
 await run({...base,phase:'answer_reveal',answers:{c:responses.c},index:2,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,revealed_vote_count:0,reveal_reaction:'bad-answer1',reveal_reaction_delay_ms:1000,reveal_elapsed_ms:8400,reveal_next_in_ms:3600,reveal_interval_ms:4000});
 assert.equal(soundStarts.length,n);
 p.b.score=1;h=await run({...base,phase:'results',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,winners:['b'],counts:{a:1,b:2,c:0},winner_cue:'good-round-4',results_elapsed_ms:0,results_next_in_ms:8506,results_duration_ms:8506});assert(h.includes('Round winner!'));assert(h.includes('score-after">1'));assert(!h.includes('reveal-track'));assert.equal(soundStarts.at(-1).name,'good-round-4');
 n=soundStarts.length;await run({...base,phase:'results',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],events:votes,event_seq:6,winners:['b'],counts:{a:1,b:2,c:0},winner_cue:'good-round-4',results_elapsed_ms:250,results_next_in_ms:8256,results_duration_ms:8506});assert.equal(soundStarts.length,n);
 n=soundStarts.length;
 h=await run({...base,phase:'end',round:5,match_id:'match-1',winners:['b'],champion_cue:'winner-3',champion_elapsed_ms:0});
 assert(h.includes('Champion!'));assert(!h.includes('Run it back'));assert.equal(soundStarts.at(-1).name,'winner-3');assert.equal(soundStarts.length,n+1);
 n=soundStarts.length;await run({...base,phase:'end',round:5,match_id:'match-1',winners:['b'],champion_cue:'winner-3',champion_elapsed_ms:300});
 assert.equal(soundStarts.length,n);
 h=await run({...base,phase:'end',round:5,match_id:'match-1',winners:['b'],champion_cue:'winner-3',champion_elapsed_ms:400,me:'a'},false);
 assert(h.includes('Run it back'));assert(h.includes("act('rematch')"));assert.equal(soundStarts.length,n);
 h=await run({...base,phase:'end',round:5,winners:['b'],me:'b'},false);assert(!h.includes('Run it back'));
 h=await run({...base,phase:'vote_intro',prompt_id:'def',match_id:'match-2',vote_cue:'time-to-vote-5'});
 assert.equal(soundStarts.at(-1).name,'time-to-vote-5');
 n=soundStarts.length;h=await run({...base,phase:'host_intro',prompt_id:null},false);assert(h.includes('Watch the TV'));assert(!h.includes('id="host-sprite"'));assert.equal(soundStarts.length,n);
 h=await run({...base,phase:'judge',me:'a',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voter_total:3},false);
 assert.equal((h.match(/<button type="button" class="tile vote-tile answer-vote-card"/g)||[]).length,2);assert(!h.includes('>Vote</button>'));assert(!h.includes('Your entry'));assert(!h.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
 h=await run({...base,phase:'judge',me:'a',myvote:'b',answers:responses,order:['a','b','c'],submitted:['a','b','c'],voted:['a'],voter_total:3},false);
 assert.equal((h.match(/<button type="button" class="tile vote-tile answer-vote-card"/g)||[]).length,0);assert(h.includes('Your vote'));assert.equal((h.match(/is-complete/g)||[]).length,1);assert(!h.includes('Answer submitted'));
 h=await run({...base,game:'picture',phase:'judge',me:'a',answers:{a:'/media/own.png',b:'/media/other.png',c:'/media/third.png'},order:['a','b','c'],submitted:['a','b','c']},false);
 assert(!h.includes('/media/own.png'));assert(h.includes('/media/other.png'));
 // No Repeats has its own host photo, waveform-driven narration and recap audio.
 n=soundStarts.length;
 h=await run({...base,game:'repeat',phase:'host_intro',prompt_id:null});
 assert(h.includes('repeat-host-sprite'));assert(h.includes('id="host-wave"'));assert(h.includes('No Repeats'));
 assert.deepEqual(soundStarts.slice(n).map(x=>x.name),['woosh-big','dont-repeat-me-intro']);
 assert(soundStarts.at(-1).at>soundStarts.at(-2).at+.9);
 n=soundStarts.length;
 await run({...base,game:'repeat',phase:'host_intro',prompt_id:null,stage_elapsed_ms:300});
 assert.equal(soundStarts.length,n);
 h=await run({...base,game:'repeat',phase:'host_intro',prompt_id:null,me:'a'},false);
 assert(h.includes('Watch the TV'));assert(!h.includes('id="host-sprite"'));assert.equal(soundStarts.length,n);
 for(const [i,cue] of ['survived','survived2','lost-life1','survived3','lost-life2','lost-life3','lost-life4','lost-life5','lost-life1'].entries()){
  const loss=cue.startsWith('lost-life'),recap={...base,game:'repeat',phase:'results',prompt_id:'repeat-recap-'+i,answers:{a:'Canada',b:'USA',c:'Mexico'},order:['a','b','c'],winners:['a','b','c'],winner_cue:cue,life_losses:loss?['a']:[],results_elapsed_ms:0,results_next_in_ms:11000};
  n=soundStarts.length;h=await run(recap);
  assert(h.includes(loss?'Survival update':'Everyone survives!'));
  assert.deepEqual(soundStarts.slice(n).map(x=>x.name),[cue]);
  await run({...recap,results_elapsed_ms:200});assert.equal(soundStarts.length,n+1);
  await run({...recap,me:'a'},false);assert.equal(soundStarts.length,n+1);
 }
 // No Repeats champion announcements play once on TV, in each new match.
 for(let i=0;i<5;i++){
  const cue='repeat-winner'+(i%4+1);
  const champion={...base,game:'repeat',phase:'end',match_id:'repeat-win-'+i,round:3,winners:['c'],champion_cue:cue,champion_elapsed_ms:0};
  n=soundStarts.length;h=await run(champion);
  assert(h.includes('Champion!'));assert(h.includes('Jamie'));
  assert.deepEqual(soundStarts.slice(n).map(x=>x.name),[cue]);
  await run({...champion,champion_elapsed_ms:200});assert.equal(soundStarts.length,n+1);
  await run({...champion,me:'a'},false);assert.equal(soundStarts.length,n+1);
 }
 n=soundStarts.length;
 await run({...base,game:'repeat',phase:'end',match_id:'no-winners',winners:[]});
 assert.equal(soundStarts.length,n);
 // No Repeats uses the same cinematic card, four-second audio slots and reaction cues.
 const repeat={...base,game:'repeat',phase:'reveal',prompt_id:'repeat-round',order:['a','b','c'],marked:['a','b'],submitted:['a','b','c'],reveal_interval_ms:4000,reveal_reaction_delay_ms:1000};
 n=soundStarts.length;
 h=await run({...repeat,index:0,answers:{a:'Canada'},reveal_elapsed_ms:20,reveal_next_in_ms:3980,reveal_reaction:'bad-answer1'});
 assert(h.includes('cinematic-answer arriving'));assert(h.includes('Answer 1 of 3'));assert(h.includes('Canada'));assert(h.includes('Exact match'));assert(!h.includes('reveal-track'));
 assert.equal(soundStarts.length,n+2);assert.equal(soundStarts.at(-2).name,'woosh-small');assert.equal(soundStarts.at(-1).name,'bad-answer1');
 n=soundStarts.length;
 await run({...repeat,index:0,answers:{a:'Canada'},reveal_elapsed_ms:300,reveal_next_in_ms:3700,reveal_reaction:'bad-answer1'});
 assert.equal(soundStarts.length,n);
 h=await run({...repeat,index:2,answers:{c:'Mexico'},reveal_elapsed_ms:8020,reveal_next_in_ms:3980,reveal_reaction:'good-answer'});
 assert(h.includes('No exact match'));assert.equal(soundStarts.at(-1).name,'good-answer');
 n=soundStarts.length;await run({...repeat,index:2,answers:{c:'Mexico'},reveal_elapsed_ms:8100,reveal_next_in_ms:3900,reveal_reaction:'good-answer',me:'a'},false);
 assert.equal(soundStarts.length,n);
 // Picture This now uses a narrated introduction and voting announcement,
 // followed by a persistent one-photo clock with authors and locked counts.
 const photo={...base,game:'picture',phase:'answer_reveal',prompt_id:'photo-round',order:['a','b','c'],submitted:['a','b','c'],voted:['a','b','c'],photo_assets:{a:'/media/first',b:'/media/second',c:'/media/third'},photo_reveals:{a:{votes:0,reaction:'bad-answer1'},b:{votes:2,reaction:'good-answer'},c:{votes:1,reaction:null}},reveal_interval_ms:4000};
 n=soundStarts.length;
 h=await run({...photo,phase:'host_intro',prompt_id:null});
 assert(h.includes('picture-host-sprite'));assert(h.includes('Picture This'));
 assert.deepEqual(soundStarts.slice(n).map(x=>x.name),['woosh-big','picture-this-intro']);
 h=await run({...photo,phase:'vote_intro',vote_cue:'picture-this-time2vote'});
 assert(h.includes('Time to vote!'));assert.equal(soundStarts.at(-1).name,'picture-this-time2vote');
 h=await run({...photo,phase:'judge',answers:photo.photo_assets,voted:[]});
 assert(h.includes('/media/first'));assert(!h.includes('answer-reveal-footer'));
 h=await run({...photo,phase:'revealing_answers'});assert(h.includes('Revealing photos...'));assert(h.includes(base.prompt));
 n=soundStarts.length;
 h=await run({...photo,index:0,answers:{a:'/media/first'},reveal_elapsed_ms:0,reveal_next_in_ms:4000});
 assert(h.includes('photo-slot'));assert.equal(soundStarts.length,n+2);
 assert.deepEqual(soundStarts.slice(n).map(x=>x.name),['woosh-small','bad-answer1']);
 assert(vm.runInContext("photoClock.node.innerHTML.includes('cinematic-answer cinematic-photo arriving')",ctx));
 assert(vm.runInContext("photoClock.node.innerHTML.includes('Photo 1 of 3')",ctx));
 assert(vm.runInContext("photoClock.node.innerHTML.includes('<strong>0</strong>')",ctx));
 assert(vm.runInContext("photoClock.node.innerHTML.includes('Steven')",ctx));
 assert(!vm.runInContext("photoClock.node.innerHTML.includes('reveal-track')",ctx));
 assert.equal(vm.runInContext("photoClock.node.frame.firstChild.src",ctx),'/media/first');
 n=soundStarts.length;
 await run({...photo,index:0,answers:{a:'/media/first'},reveal_elapsed_ms:3,reveal_next_in_ms:3997});
 assert.equal(soundStarts.length,n);
 time+=3999;vm.runInContext('renderPhotoFrame()',ctx);await drain();
 assert.equal(soundStarts.length,n);assert.equal(vm.runInContext("photoClock.node.frame.firstChild.src",ctx),'/media/first');
 time+=1;vm.runInContext('renderPhotoFrame()',ctx);await drain();
 assert.deepEqual(soundStarts.slice(n).map(x=>x.name),['woosh-small','good-answer']);
 assert.equal(vm.runInContext("photoClock.node.frame.firstChild.src",ctx),'/media/second');
 assert(vm.runInContext("photoClock.node.innerHTML.includes('<strong>2</strong>')",ctx));
 assert.equal(vm.runInContext("photoClock.node.frame.children.length",ctx),1);
 n=soundStarts.length;
 time+=4000;vm.runInContext('renderPhotoFrame()',ctx);await drain();
 assert.deepEqual(soundStarts.slice(n).map(x=>x.name),['woosh-small']);
 assert.equal(vm.runInContext("photoClock.node.frame.firstChild.src",ctx),'/media/third');
 time+=4000;n=soundStarts.length;
 await run({...photo,phase:'results',winners:['b'],answers:photo.photo_assets,counts:{a:0,b:2,c:1},winner_cue:'photo-nextround1',results_elapsed_ms:0,results_next_in_ms:5890});
 assert.equal(soundStarts.length,n+1);assert.equal(soundStarts.at(-1).name,'photo-nextround1');
 await run({...photo,phase:'results',winners:['b'],answers:photo.photo_assets,counts:{a:0,b:2,c:1},winner_cue:'photo-nextround1',results_elapsed_ms:250,results_next_in_ms:5640});
 assert.equal(soundStarts.length,n+1);
 h=await run({...photo,phase:'end',winners:['b'],champion_cue:'winner-photo',champion_elapsed_ms:0});
 assert(h.includes('Champion!'));assert.equal(soundStarts.at(-1).name,'winner-photo');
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
 // Blackjack: five seats on TV, private phone rendering and valid actions.
 const tablePlayers=Object.fromEntries(Array.from({length:5},(_,i)=>['seat'+i,{name:'Guest '+i,character:Object.keys({truck:1,burger:1,dumbbell:1,slot:1,bookworm:1,buck:1,trout:1,bette:1,mole:1})[i],online:true}]));
 const bjBase={...base,game:'blackjack',players:tablePlayers,host:'seat0',total_rounds:null,max_players:5,round:3,blackjack:null,prompt_id:null};
 h=await run({...bjBase,phase:'lobby'});
 assert.equal((h.match(/data-seat=/g)||[]).length,5);assert(h.includes('Bette’s Blackjack'));assert(h.includes('ROOM')===false);assert(h.includes('1234'));assert(h.includes('bj-table-arc'));assert(h.includes('--seat-x:18.00%'));assert(h.includes('--seat-x:50.00%'));assert(h.includes('--seat-y:85.50%'));assert(h.includes('--seat-x:82.00%'));
 // All seat counts use the same table ellipse: shoulders higher than the middle,
 // symmetric geometry, and no synthetic extra table around the player cards.
 for(let count=1;count<=5;count++){
  const markup=vm.runInContext('bjArcSeats(Array('+count+').fill("seat"))',ctx);
  const coords=[...markup.matchAll(/--seat-x:([\d.]+)%;--seat-y:([\d.]+)%;--seat-width:([\d.]+)%;--seat-angle:([-\d.]+)deg/g)].map(m=>m.slice(1).map(Number));
  assert.equal(coords.length,count);
  for(let j=0;j<count;j++){
   const [x,y,width,angle]=coords[j], opposite=coords[count-j-1];
   assert(Math.abs(x+opposite[0]-100)<.02);
   assert(Math.abs(y-opposite[1])<.02);
   assert(Math.abs(angle+opposite[3])<.02);
   assert(x-width/2>0 && x+width/2<100);
   assert(y>65 && y<93);
  }
  if(count>2)assert(coords[Math.floor(count/2)][1]>coords[0][1]);
  if(count===2)assert(coords[1][0]-coords[0][0]>35);
 }
 h=await run({...bjBase,phase:'lobby',players:{seat0:tablePlayers.seat0}});assert.equal((h.match(/aria-label="Open seat"/g)||[]).length,4);
 h=await run({...bjBase,phase:'lobby',me:'seat0'},false);
 assert(!h.includes('Number of hands'));assert(h.includes('Start blackjack'));assert(!h.includes('Guest 1'));
 const b={hand_id:'bj1',version:1,seats:Object.fromEntries(Object.keys(tablePlayers).map(k=>[k,{chips:1000,status:'pending',hands:[]}])),turn:null,turn_hand:0,dealer:[],dealer_total:null,dealer_hidden:false,moves:[],ready_count:0,bet_count:0,min_bet:10,bet_step:10};
 const privateB={...b,seats:{seat0:b.seats.seat0}};
 h=await run({...bjBase,phase:'bj_bet',blackjack:{...b,next_in_ms:15000,seats:{...b.seats,seat0:{chips:640,status:'ready',hands:[{cards:[],bet:360}]}}}});
 assert(h.includes('>15s</span>'));
 assert(h.includes('aria-label="Bet 360 chips"'));
 assert(h.includes('bj-wager-chip chip-250'));assert(h.includes('bj-wager-chip chip-100'));assert(h.includes('bj-wager-chip chip-10'));
 assert(h.includes('bj-balance-value">640 <small>chips'));
 assert(!h.includes('bj-turn-arrow'));assert(!h.includes('Total bet'));
 h=await run({...bjBase,phase:'bj_bet',me:'seat0',blackjack:privateB},false);
 assert(h.includes('class="bj-mobile-table"'));assert(!h.includes('bj-mobile-panel'));assert(h.includes('class="bj-bet-spot"'));assert(h.includes('class="chip-50" aria-label="Add 50 chips"'));assert(h.includes('Place your bet'));assert(h.includes('placeBjBet(bjDraftAmount)'));assert(h.includes('>Bet</button>'));assert(h.includes('bj-bet-countdown'));assert(h.includes('Sit out'));assert(!h.includes('Guest 1'));
 assert(h.includes('>0</output>'));assert(h.includes('disabled>Reset'));assert(h.includes('disabled>Undo'));assert(h.includes('placeBjBet(bjDraftAmount)" disabled'));
 assert(!h.includes('Increase bet'));assert(!h.includes('Decrease bet'));
 vm.runInContext("editBjDraft('add',50);editBjDraft('add',50);editBjDraft('add',10)",ctx);
 assert(nodes.app.innerHTML.includes('>110</output>'));
 // Polling the same hand preserves both the total and the individual chip history.
 h=await run({...bjBase,phase:'bj_bet',me:'seat0',blackjack:{...privateB,next_in_ms:12000}},false);
 assert(h.includes('>110</output>'));
 vm.runInContext("editBjDraft('undo')",ctx);assert(nodes.app.innerHTML.includes('>100</output>'));
 vm.runInContext("editBjDraft('undo')",ctx);assert(nodes.app.innerHTML.includes('>50</output>'));
 vm.runInContext("editBjDraft('reset');editBjDraft('undo')",ctx);assert(nodes.app.innerHTML.includes('>0</output>'));
 vm.runInContext("editBjDraft('add',250);editBjDraft('add',250);editBjDraft('add',250);editBjDraft('add',250);editBjDraft('add',10)",ctx);
 assert(nodes.app.innerHTML.includes('>1,000</output>'));
 assert(nodes.app.innerHTML.includes("editBjDraft('add',10)\" disabled"));
 vm.runInContext("editBjDraft('undo')",ctx);assert(nodes.app.innerHTML.includes('>750</output>'));
 h=await run({...bjBase,phase:'bj_bet',me:'seat0',blackjack:{...privateB,hand_id:'new-hand'}},false);
 assert(h.includes('>0</output>'));
 const hands=Object.fromEntries(Object.keys(tablePlayers).map((k,i)=>[k,{chips:950,status:'playing',hands:[{cards:i===0?['8S','8H']:['KS','9C'],bet:50,status:'playing',total:i===0?16:19,soft:false,outcome:null,net:null}]}]));
 const playing={...b,seats:hands,dealer:['6D',null],dealer_total:6,dealer_hidden:true,turn:'seat0',turn_hand:0,version:2,ready_count:5,bet_count:5,moves:[]};
 h=await run({...bjBase,phase:'bj_play',blackjack:playing});
 // TV cards lead the transparent seat; identity is the last child.
 const activeTVSeat=h.match(/<article class="bj-seat active" data-seat="seat0">([\s\S]*?)<\/article>/)[1];
 assert(activeTVSeat.indexOf('bj-wager')<activeTVSeat.indexOf('bj-cards'));
 assert(activeTVSeat.indexOf('bj-cards')<activeTVSeat.indexOf('bj-seat-identity'));
 assert(activeTVSeat.includes('bj-wager-chip chip-50'));assert(activeTVSeat.includes('bj-turn-arrow'));
 assert(!activeTVSeat.includes('950 chips'));assert(!activeTVSeat.includes('bj-seat-finances'));
 assert(activeTVSeat.endsWith('Guest 0</strong></div>'));
 // The positioned seat layer must be exactly the art height in Chromium.
 assert(/\.bj-table-arc \.bj-seats\{[^}]*height:100%[^}]*align-self:stretch/.test(html));
 assert(/\.bj-table-arc \.bj-seat\.empty\{[^}]*border:0[^}]*background:transparent[^}]*box-shadow:none/.test(html));
 assert.equal((h.match(/data-seat=/g)||[]).length,5);
 assert.equal((h.match(/class="bj-wager"/g)||[]).length,5);
 assert.equal((h.match(/class="bj-turn-arrow"/g)||[]).length,1);
 assert.equal((h.match(/class="bj-balance-value">950 /g)||[]).length,5);
 assert(h.indexOf('bj-tv-balances')>h.lastIndexOf('</article>'));
 assert(!h.includes('Total bet'));assert(!h.includes('YOUR TURN'));assert(!h.includes('’s turn'));
 assert(h.includes('bj-card back'));assert(h.includes('Guest 4'));assert(!h.includes('bjMove('));
 h=await run({...bjBase,phase:'bj_play',me:'seat0',blackjack:{...playing,seats:{seat0:hands.seat0},moves:['hit','stand','double','split']}},false);
 assert(h.includes('bj-play-actions'));assert(h.includes('6 of diamonds'));assert(h.includes('Face-down card'));assert(h.includes('Your hand'));assert(!h.includes('bj-mobile-panel'));assert(h.includes('Your turn'));assert(h.includes("bjMove('hit')"));assert(h.includes("bjMove('split')"));assert(h.includes('8 of spades'));assert(!h.includes('K of spades'));assert(!h.includes('Guest 4'));
 const splitSeat={chips:850,status:'playing',hands:[{cards:['8S','3H','KC'],bet:100,total:21,status:'stood',soft:false},{cards:['8H','2D'],bet:50,total:10,status:'playing',soft:false}]};
 h=await run({...bjBase,phase:'bj_play',me:'seat0',blackjack:{...playing,turn_hand:1,seats:{seat0:splitSeat},moves:['hit','stand']}},false);
 assert(h.includes('bj-phone-hands is-split'));assert(h.includes('Your turn · Hand 2'));assert(h.includes('H1'));assert(h.includes('H2'));assert(h.includes('disabled onclick="bjMove(\'split\')"'));
 const bustSeat={chips:950,status:'playing',hands:[{cards:['8S','8H','KS'],bet:50,total:26,status:'bust',outcome:'Bust',net:-50}]};
 h=await run({...bjBase,phase:'bj_dealer_wait',me:'seat0',blackjack:{...playing,seats:{seat0:bustSeat},moves:[]}},false);
 assert(h.includes('busted just-busted'));assert(h.includes('bj-chip-flow losing'));assert(h.includes('Bust −50'));assert(h.includes('Face-down card'));
 const resultSeat={chips:1100,status:'settled',hands:[{cards:['AS','KS'],bet:50,total:21,status:'settled',outcome:'Blackjack',net:75}]};
 h=await run({...bjBase,phase:'bj_results',me:'seat0',blackjack:{...playing,dealer:['6D','10C','7H'],dealer_total:23,dealer_hidden:false,turn:null,seats:{seat0:resultSeat},moves:[]}},false);
 assert(h.includes('10 of clubs'));assert(!h.includes('Face-down card'));assert(h.includes('Won 75 chips'));assert(h.includes('Blackjack +75'));assert(h.includes('just-won'));assert(h.includes('bj-chip-flow winning'));assert(h.includes('1,100'));assert(!h.includes('bjMove('));
 h=await run({...bjBase,phase:'end',winners:['seat0'],me:'seat0',blackjack:{...playing,seats:{seat0:resultSeat},moves:[]}},false);assert(h.includes('Table champion!'));assert(h.includes('Run it back'));
 // Landing paths: only Host and Join; host cards create the selected game,
 // and the player form submits only code and nickname.
 vm.runInContext("home()",ctx);h=nodes.app.innerHTML;
 assert(h.includes('/art/party-night.webp'));assert(h.includes('Host Game'));assert(h.includes('Join Game'));assert(!h.includes('class="game-card"'));assert(!h.includes('id="room"'));
 vm.runInContext("showHomePage('host')",ctx);h=nodes.app.innerHTML;
 assert.equal((h.match(/class="game-card"/g)||[]).length,4);assert(h.includes("create('answer')"));assert(h.includes("create('blackjack')"));assert(!h.includes('id="room"'));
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
 assert.equal(nodes['background-music'].plays.at(-1),'/audio/background.mp3');
 vm.runInContext("home();showHomePage('host')",ctx);
 await vm.runInContext("create('blackjack')",ctx);
 assert.equal(vm.runInContext("joinRequests[2][1].game",ctx),'blackjack');
 assert.equal(nodes['background-music'].plays.at(-1),'/audio/casino-background.mp3');
 assert.equal(vm.runInContext("session.game",ctx),'blackjack');
 // Polling the same game doesn't restart the music; older saved sessions
 // learn the actual game on first state, and phones never switch or play it.
 let musicPlays=nodes['background-music'].plays.length;
 vm.runInContext("syncRoomMusic({game:'blackjack'})",ctx);
 assert.equal(nodes['background-music'].plays.length,musicPlays);
 vm.runInContext("session={screen:true};selectMusic('answer');syncRoomMusic({game:'blackjack'})",ctx);
 assert.equal(nodes['background-music'].plays.at(-1),'/audio/casino-background.mp3');
 musicPlays=nodes['background-music'].plays.length;
 vm.runInContext("session={screen:false};syncRoomMusic({game:'answer'})",ctx);
 assert.equal(nodes['background-music'].plays.length,musicPlays);
 vm.runInContext("home();showHomePage('host')",ctx);
 await vm.runInContext("create('repeat')",ctx);
 assert.equal(nodes['background-music'].plays.at(-1),'/audio/background.mp3');
 console.log('PASS: intro host sprite, full ordered cue scheduling, no repeat cues on polls, submission and vote bounce indicators, title cards, per-answer animated reveal & escaping, score increment, winner announcement, tap-to-vote, green completion cards, instant character claim, once-only join whoosh, phone silent, blackjack five-seat TV and felt-overlay controls plus private mobile controls, new game creation.');
})().catch(e=>{console.error(e);process.exitCode=1});
