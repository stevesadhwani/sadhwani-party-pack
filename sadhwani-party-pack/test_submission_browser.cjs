// Optional Chromium regression test for the persistent mobile submission editor.
// Run: node test_submission_browser.cjs (requires Playwright + Chromium).
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync(require('node:path').join(__dirname,'public/index.html'),'utf8');
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a5F0AAAAASUVORK5CYII=','base64');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  const player=(name,character)=>({name,character,online:true,lives:3,score:0});
  const initial={code:'1234',game:'answer',phase:'submit',players:{a:player('Alice','truck'),b:player('Ben','mole'),c:player('Chris','trout')},host:'a',me:'a',round:1,answers:{},submitted:[],voted:[],order:[],index:0,marked:[],winners:[],starting_lives:3,life_losses:[],events:[],event_seq:0,prompt_id:'text-1',match_id:'match',prompt:'A funny prompt'};
  let snap=initial,received,respond,failNext=false;
  await page.addInitScript(()=>localStorage.setItem('partySession',JSON.stringify({code:'1234',key:'test',screen:false})));
  await page.route('http://party.test/**',async route=>{
   const path=new URL(route.request().url()).pathname;
   if(path==='/')return route.fulfill({contentType:'text/html',body:html});
   if(path==='/api/state')return route.fulfill({json:snap});
   if(path==='/api/submit'){
    received=route.request().postDataJSON();
    await new Promise(r=>{respond=r});
    if(failNext){failNext=false;return route.fulfill({status:400,json:{error:'Temporary upload failure'}})}
    snap={...snap,submitted:[...snap.submitted,'a']};
    return route.fulfill({json:snap});
   }
   return route.fulfill({status:200,contentType:'image/png',body:png});
  });
  await page.goto('http://party.test/');
  await page.locator('#textanswer').fill('The keyboard must stay open.');
  await page.locator('#textanswer').focus();
  await page.locator('#textanswer').evaluate(e=>{window.savedEditor=e;e.setSelectionRange(4,11)});
  snap={...snap,submitted:['b'],event_seq:1,events:[{id:1,kind:'submit',player:'b',prompt_id:snap.prompt_id}]};
  await page.waitForFunction(()=>document.querySelector('.progress strong')?.textContent==='1 / 3');
  assert(await page.evaluate(()=>document.activeElement===savedEditor&&document.querySelector('#textanswer')===savedEditor&&savedEditor.value==='The keyboard must stay open.'&&savedEditor.selectionStart===4&&savedEditor.selectionEnd===11));
  // The same DOM preservation holds while a gallery photo is still decoding.
  snap={...initial,game:'picture',prompt_id:'photo-1',prompt:'Find a picture',submitted:[]};
  await page.locator('#file').waitFor();
  await page.locator('#file').evaluate(e=>{window.savedPicker=e;window.createImageBitmap=()=>new Promise((_,reject)=>setTimeout(()=>reject(Error('Safari fallback')),1800))});
  await page.locator('#file').setInputFiles({name:'gallery.png',mimeType:'image/png',buffer:png});
  await page.waitForFunction(()=>document.querySelector('#photo-upload-status')?.textContent.startsWith('Preparing'));
  assert(await page.locator('#photo-upload-progress').evaluate(e=>!e.hidden&&!e.hasAttribute('value')));
  snap={...snap,submitted:['b']};
  await page.waitForFunction(()=>document.querySelector('.progress strong')?.textContent==='1 / 3');
  assert(await page.evaluate(()=>document.querySelector('#file')===savedPicker&&savedPicker.files[0].name==='gallery.png'));
  await page.waitForFunction(()=>document.querySelector('#photo-upload-status')?.textContent.includes('ready to submit'));
  assert(await page.locator('#photo-submit').isEnabled());
  // Measured network progress; a failure keeps the prepared file and supports retry.
  failNext=true;
  await page.locator('#photo-submit').click();
  await page.waitForFunction(()=>document.querySelector('#photo-upload-status')?.textContent.includes('Waiting for confirmation'));
  assert.equal(await page.locator('#photo-upload-progress').evaluate(e=>e.value),100);
  assert.equal(received.prompt_id,'photo-1');
  assert(received.value.startsWith('data:image/jpeg;base64,'));
  while(!respond)await new Promise(r=>setTimeout(r,10));respond();respond=null;
  await page.waitForFunction(()=>document.querySelector('#photo-upload-status')?.textContent.includes('Temporary upload failure'));
  assert(await page.locator('#photo-submit').isEnabled());
  assert(await page.evaluate(()=>document.querySelector('#file')===savedPicker));
  await page.locator('#photo-submit').click();
  await page.waitForFunction(()=>document.querySelector('#photo-upload-status')?.textContent.includes('Waiting for confirmation'));
  while(!respond)await new Promise(r=>setTimeout(r,10));respond();respond=null;
  await page.getByText('Submission locked in!',{exact:true}).waitFor();
  // New prompt really does clear the old picker and any late decode.
  snap={...initial,game:'picture',prompt_id:'photo-2',prompt:'New prompt'};
  await page.locator('#file').waitFor();
  assert(await page.evaluate(()=>document.querySelector('#file')!==savedPicker&&document.querySelector('#file').files.length===0));
  await page.locator('#file').setInputFiles({name:'old-round.png',mimeType:'image/png',buffer:png});
  snap={...snap,prompt_id:'photo-3',prompt:'Another new prompt'};
  await page.waitForFunction(()=>document.querySelector('.prompt')?.textContent==='Another new prompt');
  await page.waitForTimeout(1900);
  assert(await page.locator('#photo-submit').isDisabled());
  assert(await page.locator('#photo-upload-status').textContent()==='Select a photo from your library.');
  console.log('PASS: mobile textarea focus/caret retained; gallery picker identity and file retained while decoding; native image fallback; measured upload progress; retry; stale photo discarded.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
