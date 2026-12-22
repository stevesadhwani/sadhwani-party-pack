from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json, secrets, threading, random, os, re, unicodedata, time
from pathlib import Path
os.chdir(Path(__file__).parent/'public')
BANK=json.load(open('prompts.json', encoding='utf-8')); rooms={}; lock=threading.RLock()
HOST_TIMEOUT = 15  # seconds without a player heartbeat
PHOTO_REVEAL_SECONDS = 4
def token(): return secrets.token_urlsafe(24)
def norm(s): return re.sub(r'[^\w]','',unicodedata.normalize('NFKD',s).casefold())
def prompt(r):
 if not r['deck']: r['deck']=random.sample(BANK[r['game']],len(BANK[r['game']]))
 r['prompt']=r['deck'].pop(); r['answers']={}; r['votes']={}; r['order']=[]; r['index']=0; r['marked']=[]; r['phase']='submit'; r.pop('reveal_started',None)
def reveal(r):
 r['order']=list(r['answers']); random.shuffle(r['order']); r['index']=0; r['phase']='reveal' if r['order'] else 'judge'
 if r['game']=='picture' and r['order']:r['reveal_started']=time.monotonic()
 if r['game']=='repeat':
  groups={}
  for p,a in r['answers'].items(): groups.setdefault(norm(a),[]).append(p)
  r['marked']=[p for g in groups.values() if len(g)>1 for p in g]
def tick_photo_reveal(r):
 # Server-authoritative timeline, independent of the host or client clocks.
 if r['game']!='picture' or r['phase']!='reveal':return
 elapsed=max(0,time.monotonic()-r['reveal_started'])
 r['index']=min(len(r['order']),int(elapsed/PHOTO_REVEAL_SECONDS))
 if r['index']>=len(r['order']):r['phase']='judge'
def finish(r):
 if r['game']=='picture':
  counts={p:0 for p in r['answers']}
  for p in r['votes'].values(): counts[p]+=1
  r['winners']=[p for p,v in counts.items() if v==max(counts.values(),default=0)] if any(counts.values()) else []
  for p in r['winners']: r['players'][p]['score']+=1
  r['counts']=counts
 else:
  alive=[p for p,v in r['players'].items() if v['lives']>0]; marked=set(r['marked']); eliminated=[p for p in alive if p in marked and r['players'][p]['lives']==1]
  r['tie']=len(eliminated)==len(alive)
  if not r['tie']:
   for p in alive:
    if p in marked:r['players'][p]['lives']-=1
  r['winners']=[p for p,v in r['players'].items() if v['lives']>0]
 r['phase']='results'
def online(player, now=None):
 return (time.time() if now is None else now) - player['seen'] < HOST_TIMEOUT

def elect_host(r):
 # Keep the current host while connected. Dict insertion order is join order.
 # Only elect a successor when the current host is unavailable.
 now = time.time()
 if r['host'] in r['players'] and online(r['players'][r['host']], now):
  return
 r['host'] = next((k for k,v in r['players'].items() if online(v, now)), None)

def view(r,p):
 d={k:v for k,v in r.items() if k not in ('deck','screen','answers','votes','players','reveal_started')}; d['players']={k:{**{x:y for x,y in v.items() if x!='secret'},'online':online(v)} for k,v in r['players'].items()}; d['me']=p; d['submitted']=list(r['answers']); d['voted']=list(r['votes']); d['mine']=r['answers'].get(p); d['myvote']=r['votes'].get(p)
 if r['phase']=='reveal' and r['game']=='picture':
  visible=r['order'][r['index']:r['index']+1]
  elapsed=time.monotonic()-r['reveal_started']
  d['reveal_next_in_ms']=max(0,round(((r['index']+1)*PHOTO_REVEAL_SECONDS-elapsed)*1000))
 else:
  visible=r['order'][:r['index']+1] if r['phase']=='reveal' else r['order'] if r['phase'] in ('judge','results','end') else []
 d['answers']={k:r['answers'][k] for k in visible}; return d
class Handler(SimpleHTTPRequestHandler):
 def guess_type(self, path):
  kind = super().guess_type(path)
  if kind in ('text/html', 'text/css', 'text/javascript', 'application/javascript', 'application/json'):
   return kind + '; charset=utf-8'
  return kind
 def end_headers(self):
  # Always fetch current game HTML/API state after a deployment.
  self.send_header('Cache-Control','no-store')
  super().end_headers()
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert n<9_000_000,'Upload too large'; a=json.loads(self.rfile.read(n)); action=self.path.split('/')[-1]
   with lock:
    if action=='create':
     game=a['game']; assert game in BANK; code=''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789',k=5))
     while code in rooms:code=''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789',k=5))
     r=rooms[code]={'code':code,'game':game,'screen':token(),'players':{},'host':None,'phase':'lobby','round':1,'deck':random.sample(BANK[game],len(BANK[game])),'answers':{},'votes':{},'order':[],'index':0,'marked':[],'prompt':'','winners':[]}; out={'code':code,'key':r['screen']}
    else:
     r=rooms.get(a.get('code','').upper()); assert r,'Room not found'; key=a.get('key'); screen=key==r['screen']; p=next((k for k,v in r['players'].items() if v['secret']==key),None)
     if action=='join':
      assert r['phase']=='lobby','Game already started; use your original device to reconnect'; assert a.get('game')==r['game'],'Wrong game'; name=a['name'].strip()[:30]; assert name,'Enter a name'; assert not any(v['name'].casefold()==name.casefold() for v in r['players'].values()),'Name already taken'; p=secrets.token_hex(8); secret=token(); r['players'][p]={'secret':secret,'name':name,'score':0,'lives':3,'seen':time.time()}; elect_host(r); out={'key':secret,'code':r['code']}
     else:
      assert screen or p in r['players'],'Reconnect using your original browser'; tick_photo_reveal(r); phase=r['phase'];
      # Elect before refreshing a returning former host, so it cannot
      # invalidate an already-due handover to another connected player.
      elect_host(r)
      if not screen:
       r['players'][p]['seen']=0 if action=='leave' else time.time()
      elect_host(r)
      host=p is not None and p==r['host']
      if action in ('state','leave'):pass
      elif action=='start':
       assert host and phase=='lobby' and sum(online(v) for v in r['players'].values())>=2,'At least two connected players are needed to start'; prompt(r)
      elif action=='skip':
       assert host and phase=='submit'; prompt(r)
      elif action=='submit':
       assert not screen and phase=='submit'; value=a['value']; assert isinstance(value,str) and value.strip(); assert (value.startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,')) and len(value)<8_000_000) if r['game']=='picture' else len(value)<=150,'Invalid submission'; r['answers'][p]=value
       if len(r['answers'])==len(r['players']):reveal(r)
      elif action=='force':
       assert host and phase=='submit'; reveal(r)
      elif action=='advance':
       assert host and phase=='reveal' and r['game']=='repeat','Photo reveals advance automatically'; r['index']+=1
       if r['index']>=len(r['order']):r['phase']='judge'
      elif action=='vote':
       assert not screen and phase=='judge' and r['game']=='picture'; target=a['target']; assert target in r['answers'] and target!=p; r['votes'][p]=target
       eligible=[k for k in r['players'] if any(t!=k for t in r['answers'])]
       if all(k in r['votes'] for k in eligible):finish(r)
      elif action=='mark':
       assert host and phase=='judge' and r['game']=='repeat'; target=a['target']; assert target in r['answers']; r['marked']=list(set(r['marked'])^{target})
      elif action=='finish':
       assert host and phase=='judge'; finish(r)
      elif action=='next':
       assert host and phase=='results'; done=r['round']>=10 if r['game']=='picture' else len(r['winners'])<=1
       if done:
        r['phase']='end'
        if r['game']=='picture':r['winners']=[k for k,v in r['players'].items() if v['score']==max(x['score'] for x in r['players'].values())]
       else:r['round']+=1; prompt(r)
      else:raise ValueError('Unknown action')
      out=view(r,p)
   self.send_response(200)
  except Exception as e:out={'error':str(e) or 'Action not allowed'}; self.send_response(400)
  self.send_header('Content-Type','application/json; charset=utf-8'); self.end_headers(); self.wfile.write(json.dumps(out, ensure_ascii=False).encode('utf-8'))
if __name__=='__main__':
 port=int(os.environ.get('PORT','8080'))
 print(f'Sadhwani Party Pack listening on port {port}',flush=True)
 ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
