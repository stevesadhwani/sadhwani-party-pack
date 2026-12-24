from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json, secrets, threading, random, os, re, unicodedata, time, base64, math
from pathlib import Path
os.chdir(Path(__file__).parent/'public')
from generate_prompts import bank as BANK
import blackjack as BJ
rooms={}; lock=threading.RLock()
# The audio is stored in compact chunks so it can be deployed with the game.
MUSIC_PARTS=sorted(Path('audio').glob('loop.part*'))
MUSIC_BYTES=b''.join(p.read_bytes() for p in MUSIC_PARTS)
CASINO_MUSIC_PARTS=sorted(Path('audio').glob('casino.part*'))
CASINO_MUSIC_BYTES=b''.join(p.read_bytes() for p in CASINO_MUSIC_PARTS)
HOST_TIMEOUT = 15  # seconds without a player heartbeat
ANSWER_REVEAL_SECONDS = 4
PHOTO_REVEAL_SECONDS = ANSWER_REVEAL_SECONDS
REVEAL_REACTION_DELAY_SECONDS = 1
VOTING_GAMES = frozenset(("picture","answer"))
ROUND_GAMES = VOTING_GAMES
GAMES = frozenset(BANK) | {"blackjack"}
DEFAULT_ROUNDS = 5
MIN_ROUNDS = 1
MAX_ROUNDS = 20
DEFAULT_LIVES = 3
MIN_LIVES = 1
MAX_LIVES = 10
REPEAT_REVEAL_SECONDS = ANSWER_REVEAL_SECONDS
COUNTDOWN_SECONDS = 3
RESULTS_SECONDS = 5
# Master clock durations use the actual deployed audio assets (including their encoded padding).
CUE_SECONDS = json.load(open('audio/cues/durations.json', encoding='utf-8'))
# Brief dispatch lead gives the TV time to receive the state and schedule audio
# before narration starts, preserving the full clip and the requested pauses.
AUDIO_LEAD_SECONDS = .65
TIMED_ANSWER_STAGES = {
 'host_intro': AUDIO_LEAD_SECONDS + CUE_SECONDS['woosh-big'] + CUE_SECONDS['good-answer-host'] + 2,
 'vote_intro': AUDIO_LEAD_SECONDS + CUE_SECONDS['time-to-vote'] + 1,
 'votes_in': AUDIO_LEAD_SECONDS + CUE_SECONDS['votes-are-in'],
 'revealing_answers': 2,
}
VOTE_CUES = ('time-to-vote',) + tuple(f'time-to-vote-{n}' for n in range(2,6))
WINNER_CUES = tuple(f'good-round-{n}' for n in range(1,6))
CHAMPION_CUES = tuple(f'winner-{n}' for n in range(1,6))
REPEAT_CHAMPION_CUES = tuple(f'repeat-winner{n}' for n in range(1,5))
PHOTO_ROUND_CUES = tuple(f'photo-nextround{n}' for n in range(1,5))
SURVIVAL_CUES = ('survived','survived2','survived3')
LOSS_CUES = tuple(f'lost-life{n}' for n in range(1,6))
HOST_INTRO_CUES = {'picture':'picture-this-intro','answer':'good-answer-host','repeat':'dont-repeat-me-intro'}
def next_cue(r,kind,cues):
 # Advance only when the cue is used, and retain the cursor through rematches.
 cursors=r.setdefault('cue_cursors',{})
 index=cursors.get(kind,0)
 cursors[kind]=(index+1)%len(cues)
 return cues[index]
def stage_duration(r):
 if r['phase']=='host_intro':
  return AUDIO_LEAD_SECONDS+CUE_SECONDS['woosh-big']+CUE_SECONDS[HOST_INTRO_CUES[r['game']]]+2
 if r['phase']=='vote_intro':
  return AUDIO_LEAD_SECONDS+CUE_SECONDS[r['vote_cue']]+1
 return TIMED_ANSWER_STAGES[r['phase']]
HOST_ART = {f'/art/{name}.webp':Path(f'art/{name}.webp').read_bytes() for name in ('answer-host','picture-host','repeat-host')}
AUDIO_CUES = {f'/audio/cues/{name}.mp3':Path(f'audio/cues/{name}.mp3').read_bytes() for name in CUE_SECONDS}
CHARACTERS = ("truck","burger","dumbbell","slot","bookworm","buck","trout","bette","mole")
CHARACTER_ART = {f'/art/characters/{c}.webp':Path(f'art/characters/{c}.webp').read_bytes() for c in CHARACTERS}
def token(): return secrets.token_urlsafe(24)
def room_code():
 # Four numeric digits, including leading zeros. Never reuse an active code.
 if len(rooms)>=10000:raise ValueError('All room codes are in use. Try again later.')
 for _ in range(100):
  code=f'{secrets.randbelow(10000):04d}'
  if code not in rooms:return code
 available=[f'{n:04d}' for n in range(10000) if f'{n:04d}' not in rooms]
 return secrets.choice(available)
def reveal_seconds(r):
 return PHOTO_REVEAL_SECONDS if r['game']=='picture' else ANSWER_REVEAL_SECONDS if r['game']=='answer' else REPEAT_REVEAL_SECONDS
def norm(s): return re.sub(r'[^\w]','',unicodedata.normalize('NFKD',s).casefold())
def reset_round(r):
 r['prompt']='';r['winners']=[];r['answers']={};r['votes']={};r['order']=[];r['index']=0;r['marked']=[];r['manual_marks']={};r['life_losses']=[];r['tie']=False
 for field in ('prompt_id','counts','reveal_started','stage_started','closed_early','winner_cue','vote_cue','champion_cue','champion_started','results_started','countdown_started'):
  r.pop(field,None)
def prompt(r):
 if not r['deck']: r['deck']=random.sample(BANK[r['game']],len(BANK[r['game']]))
 reset_round(r)
 r['prompt_id']=secrets.token_hex(8);r['prompt']=r['deck'].pop();r['phase']='submit'
def begin_game(r):
 rematch=r['phase']=='end'
 reset_round(r)
 r['round']=1;r['match_id']=secrets.token_hex(8)
 for player in r['players'].values():
  player['score']=0;player['lives']=r['starting_lives']
 # Keep room code, seats, secrets, characters, settings, prompt deck and cue cursors.
 # Event IDs stay monotonic for existing polling clients.
 if rematch:r['events']=[]
 if r['game']=='blackjack':BJ.initialize(r)
 r['phase']='countdown';r['countdown_started']=time.monotonic()
def answer_stage(r,phase):
 r['phase']=phase;r['stage_started']=time.monotonic()
def reveal(r):
 r['order']=list(r['answers']); random.shuffle(r['order']); r['index']=0
 if r['game'] in VOTING_GAMES:
  # Both voting games announce voting, then reveal the entries with their counts after votes are locked.
  r['vote_cue']='picture-this-time2vote' if r['game']=='picture' else next_cue(r,'vote',VOTE_CUES)
  answer_stage(r,'vote_intro')
  return
 r['phase']='reveal' if r['order'] else 'judge'
 if r['order']:
  r['reveal_started']=time.monotonic()
  r['index']=0
 if r['game']=='repeat':refresh_marks(r)
def refresh_marks(r):
 groups={}
 for p,a in r['answers'].items():groups.setdefault(norm(a),[]).append(p)
 automatic={p for g in groups.values() if len(g)>1 for p in g}
 r['marked']=[p for p in r['answers'] if r.get('manual_marks',{}).get(p,p in automatic)]
def event(r,kind,**data):
 r['event_seq']+=1
 r['events'].append({'id':r['event_seq'],'kind':kind,**data})
 r['events']=r['events'][-64:]
def end_game(r):
 new_end=r['phase']!='end'
 r['phase']='end'
 if r['game'] in VOTING_GAMES:
  high=max((v['score'] for v in r['players'].values()),default=0)
  r['winners']=[k for k,v in r['players'].items() if v['score']==high]
 else:r['winners']=[k for k,v in r['players'].items() if v['lives']>0]
 if new_end and r['winners']:
  if r['game']=='repeat':r['champion_cue']=next_cue(r,'repeat_champion',REPEAT_CHAMPION_CUES)
  elif r['game']=='picture':r['champion_cue']='winner-photo'
  elif r['game']=='answer':r['champion_cue']=secrets.choice(CHAMPION_CUES)
  if r.get('champion_cue'):r['champion_started']=time.monotonic()
 if not r['winners']:r.pop('champion_cue',None);r.pop('champion_started',None)
def next_round(r):
 done=len(r['players'])<2 or (r['round']>=r['total_rounds'] if r['game'] in VOTING_GAMES else sum(v['lives']>0 for v in r['players'].values())<=1)
 if done:end_game(r)
 else:r['round']+=1;prompt(r)
def results_duration(r):
 cue=r.get('winner_cue')
 if r['game']=='repeat' and cue:
  return max(RESULTS_SECONDS,AUDIO_LEAD_SECONDS+CUE_SECONDS[cue]+2)
 return AUDIO_LEAD_SECONDS + CUE_SECONDS[cue] + 2 if r['game'] in VOTING_GAMES and cue else RESULTS_SECONDS
def tick(r):
 now=time.monotonic()
 if r['phase']=='countdown' and now>=r['countdown_started']+COUNTDOWN_SECONDS:
  if r['game'] in HOST_INTRO_CUES:answer_stage(r,'host_intro')
  elif r['game']=='blackjack':BJ.start_hand(r);event(r,'kickoff')
  else:prompt(r);event(r,'kickoff')
 elif r['game']=='blackjack' and r['phase'].startswith('bj_'):
  BJ.tick(r)
 elif r['phase'] in TIMED_ANSWER_STAGES and now>=r['stage_started']+stage_duration(r):
  phase=r['phase']
  if phase=='host_intro':prompt(r)
  elif phase=='vote_intro':r['phase']='judge'
  elif phase=='votes_in':answer_stage(r,'revealing_answers')
  elif phase=='revealing_answers':
   if r['order']:
    r['phase']='answer_reveal';r['reveal_started']=now;r['index']=0
   else:finish(r)
 elif r['phase']=='results' and now>=r['results_started']+results_duration(r):next_round(r)
 tick_reveal(r)
 maybe_finish_voting(r)
def kick(r,target):
 r['kicked_keys'].add(r['players'][target]['secret'])
 del r['players'][target]
 if r['game']=='blackjack':
  BJ.kick(r,target)
  return
 r['answers'].pop(target,None)
 r['votes']={k:v for k,v in r['votes'].items() if k!=target and v!=target}
 r.get('manual_marks',{}).pop(target,None)
 if target in r['order']:
  pos=r['order'].index(target);r['order'].remove(target)
  if r['phase'] in ('reveal','answer_reveal'):
   if pos<r['index']:
    r['reveal_started']+=reveal_seconds(r);r['index']-=1
   elif pos==r['index']:
    r['reveal_started']=time.monotonic()-r['index']*reveal_seconds(r)
   if not r['order'] or r['index']>=len(r['order']):
    if r['phase']=='answer_reveal':finish(r)
    else:r['phase']='judge'
 for field in ('winners','marked','life_losses'):
  r[field]=[k for k in r.get(field,[]) if k!=target]
 r.get('counts',{}).pop(target,None)
 if r['game']=='repeat' and r['phase'] in ('reveal','judge'):refresh_marks(r)
 if r['phase'] in ('countdown','host_intro') and len(r['players'])<2:r['phase']='lobby'
 elif r['phase'] not in ('lobby','countdown','host_intro','results','end'):
  if len(r['players'])<2:end_game(r)
  elif r['game']=='repeat' and sum(v['lives']>0 for v in r['players'].values())<=1:end_game(r)
  elif r['phase']=='submit' and len(r['answers'])==len(r['players']):reveal(r)
 elif r['phase']=='end':end_game(r)
 maybe_finish_voting(r)
def tick_reveal(r):
 # Server-authoritative timeline, independent of the host or client clocks.
 if r['phase'] not in ('reveal','answer_reveal'):return
 elapsed=time.monotonic()-r['reveal_started']
 r['index']=min(len(r['order']),max(-1,math.floor(elapsed/reveal_seconds(r))))
 if r['index']>=len(r['order']):
  if r['phase']=='answer_reveal':finish(r)
  else:r['phase']='judge'
def count_votes(r):
 counts={p:0 for p in r['answers']}
 for p in r['votes'].values():
  if p in counts:counts[p]+=1
 return counts
def vote_reaction(count,top):
 return 'bad-answer1' if count==0 else 'good-answer' if count==top else None
def close_voting(r,early=False):
 if r['game'] in VOTING_GAMES:
  r['closed_early']=early
  answer_stage(r,'revealing_answers' if r['game']=='picture' else 'votes_in')
 else:finish(r)
def finish(r):
 if r['game'] in VOTING_GAMES:
  counts=count_votes(r)
  top_votes=max(counts.values(),default=0)
  r['winners']=[p for p,v in counts.items() if top_votes>0 and v==top_votes]
  for p in r['winners']: r['players'][p]['score']+=1
  r['counts']=counts
  if r['game']=='picture':r['winner_cue']=next_cue(r,'photo_round',PHOTO_ROUND_CUES)
  elif r['winners']:r['winner_cue']=next_cue(r,'round_winner',WINNER_CUES)
 else:
  alive=[p for p,v in r['players'].items() if v['lives']>0]; marked=set(r['marked']); eliminated=[p for p in alive if p in marked and r['players'][p]['lives']==1]
  r['tie']=len(eliminated)==len(alive)
  r['life_losses']=[p for p in alive if p in marked] if not r['tie'] else []
  for p in r['life_losses']:r['players'][p]['lives']-=1
  # Select the recap from actual deductions, not tentative duplicate marks.
  r['winner_cue']=next_cue(r,'life_loss',LOSS_CUES) if r['life_losses'] else next_cue(r,'survival',SURVIVAL_CUES)
  r['winners']=[p for p,v in r['players'].items() if v['lives']>0]
 r['phase']='results';r['results_started']=time.monotonic()
def online(player, now=None):
 return (time.time() if now is None else now) - player['seen'] < HOST_TIMEOUT

def eligible_voters(r):
 # Disconnected players retain their seats and obligations until explicitly kicked.
 return [k for k in r['players'] if any(t!=k for t in r['answers'])]
def maybe_finish_voting(r):
 if r['game'] in VOTING_GAMES and r['phase']=='judge' and all(k in r['votes'] for k in eligible_voters(r)):
  close_voting(r)
def elect_host(r):
 # Keep the current host while connected. Dict insertion order is join order.
 # Only elect a successor when the current host is unavailable.
 now = time.time()
 if r['host'] in r['players'] and online(r['players'][r['host']], now):
  return
 r['host'] = next((k for k,v in r['players'].items() if online(v, now)), None)

def view(r,p):
 d={k:v for k,v in r.items() if k not in ('deck','screen','answers','votes','players','reveal_started','countdown_started','results_started','stage_started','champion_started','cue_cursors','kicked_keys','manual_marks','blackjack')}; d['players']={k:{**{x:y for x,y in v.items() if x!='secret'},'online':online(v)} for k,v in r['players'].items()}; d['me']=p; d['submitted']=list(r['answers']); d['voted']=list(r['votes']); d['mine']=None if r['game']=='picture' else r['answers'].get(p); d['myvote']=r['votes'].get(p)
 if r['game']=='blackjack':d['blackjack']=BJ.snapshot(r,p);d['max_players']=BJ.MAX_PLAYERS
 if r['phase']=='countdown':
  remaining=max(0,COUNTDOWN_SECONDS-(time.monotonic()-r['countdown_started']))
  d['countdown']=max(1,math.ceil(remaining))
  d['countdown_next_in_ms']=max(0,round((remaining-(d['countdown']-1))*1000))
 if r['phase'] in TIMED_ANSWER_STAGES:
  elapsed=max(0,time.monotonic()-r['stage_started']);duration=stage_duration(r)
  d['stage_elapsed_ms']=round(elapsed*1000);d['stage_duration_ms']=round(duration*1000)
  d['stage_next_in_ms']=max(0,round((duration-elapsed)*1000));d['cue_seconds']=CUE_SECONDS;d['audio_lead_ms']=round(AUDIO_LEAD_SECONDS*1000)
 if r['phase']=='results':
  elapsed=max(0,time.monotonic()-r['results_started']);duration=results_duration(r)
  d['results_elapsed_ms']=round(elapsed*1000);d['results_duration_ms']=round(duration*1000);d['results_next_in_ms']=max(0,round((duration-elapsed)*1000))
  if r.get('winner_cue'):d['cue_seconds']=CUE_SECONDS;d['audio_lead_ms']=round(AUDIO_LEAD_SECONDS*1000)
 if r['phase']=='end' and r.get('champion_cue'):
  d['champion_elapsed_ms']=round(max(0,time.monotonic()-r['champion_started'])*1000)
  d['cue_seconds']=CUE_SECONDS;d['audio_lead_ms']=round(AUDIO_LEAD_SECONDS*1000)
 if r['game'] in VOTING_GAMES and r['phase']=='judge':d['voter_total']=len(eligible_voters(r))
 if r['phase'] in ('reveal','answer_reveal'):
  visible=r['order'][r['index']:r['index']+1] if r['index']>=0 else []
  elapsed=time.monotonic()-r['reveal_started']
  d['reveal_next_in_ms']=max(0,round(((r['index']+1)*reveal_seconds(r)-elapsed)*1000))
  d['reveal_elapsed_ms']=round(elapsed*1000)
  d['reveal_interval_ms']=reveal_seconds(r)*1000
  if r['phase']=='answer_reveal':
   counts=count_votes(r);count=counts.get(visible[0],0) if visible else 0
   d['revealed_vote_count']=count
   if visible:
    d['reveal_reaction']=vote_reaction(count,max(counts.values(),default=0))
    d['reveal_reaction_delay_ms']=round(REVEAL_REACTION_DELAY_SECONDS*1000)
  if r['game']=='repeat' and visible:
   d['reveal_reaction']='bad-answer1' if visible[0] in r['marked'] else 'good-answer'
   d['reveal_reaction_delay_ms']=round(REVEAL_REACTION_DELAY_SECONDS*1000)
 else:
  visible=r['order'] if r['phase'] in ('judge','results','end') else []
 # Preload after voting is locked; the picture clock consumes these results
 # one at a time without depending on a polling response for every frame.
 if r['game']=='picture' and r['phase'] in ('revealing_answers','answer_reveal'):
  counts=count_votes(r);top=max(counts.values(),default=0)
  d['photo_assets']={k:photo_url(r,k) for k in r['order']}
  d['photo_reveals']={k:{'votes':counts[k],'reaction':vote_reaction(counts[k],top)} for k in r['order']}
 d['answers']={k:(photo_url(r,k) if r['game']=='picture' else r['answers'][k]) for k in visible if k in r['answers']}; return d
def photo_url(r,k):
 # Random prompt/player IDs are capability URLs; no submissions are exposed before revelation.
 return f"/media/{r['code']}/{r['prompt_id']}/{k}" 
class Handler(SimpleHTTPRequestHandler):
 def guess_type(self, path):
  kind = super().guess_type(path)
  if kind in ('text/html', 'text/css', 'text/javascript', 'application/javascript', 'application/json'):
   return kind + '; charset=utf-8'
  return kind
 def end_headers(self):
  # API and HTML are always fresh; immutable assets can be cached privately.
  if not getattr(self,'asset_cache',False):self.send_header('Cache-Control','no-store')
  super().end_headers()
 def serve_asset(self,data,kind,head=False,cache='private, max-age=300',ranges=False):
  size=len(data);start=0;end=size-1
  request=self.headers.get('Range') if ranges else None
  if request:
   m=re.fullmatch(r'bytes=(\d*)-(\d*)',request)
   if m and (m[1] or m[2]):
    if m[1]:
     start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
    else:start=max(0,size-int(m[2]))
   else:start=size
   if start>end or start>=size:
    self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.send_header('Content-Length','0');self.end_headers();return
  self.send_response(206 if request else 200)
  self.send_header('Content-Type',kind);self.send_header('Content-Length',str(end-start+1))
  if ranges:self.send_header('Accept-Ranges','bytes')
  if request:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  self.asset_cache=True;self.send_header('Cache-Control',cache);self.end_headers()
  if not head:self.wfile.write(data[start:end+1])
 def handle_asset(self,head=False):
  path=self.path.split('?',1)[0]
  if path in HOST_ART:
   self.serve_asset(HOST_ART[path],'image/webp',head,'public, max-age=86400');return True
  if path in AUDIO_CUES:
   self.serve_asset(AUDIO_CUES[path],'audio/mpeg',head,'public, max-age=86400',True);return True
  if path in CHARACTER_ART:
   self.serve_asset(CHARACTER_ART[path],'image/webp',head,'public, max-age=86400');return True
  if path=='/audio/background.mp3':
   if not MUSIC_BYTES:self.send_error(404);return True
   self.serve_asset(MUSIC_BYTES,'audio/mpeg',head,'public, max-age=86400',True);return True
  if path=='/audio/casino-background.mp3':
   if not CASINO_MUSIC_BYTES:self.send_error(404);return True
   self.serve_asset(CASINO_MUSIC_BYTES,'audio/mpeg',head,'public, max-age=86400',True);return True
  if not path.startswith('/media/'):return False
  try:
   _,_,code,prompt_id,player=path.split('/')
   with lock:
    r=rooms.get(code)
    if not r or r['game']!='picture' or r.get('prompt_id')!=prompt_id or r['phase'] not in ('judge','revealing_answers','answer_reveal','results','end'):raise ValueError()
    value=r['answers'][player]
    kind,encoded=value.split(',',1);kind=kind.removeprefix('data:').removesuffix(';base64')
   if kind not in ('image/jpeg','image/png','image/webp'):raise ValueError()
   data=base64.b64decode(encoded,validate=True)
   if not data:raise ValueError()
  except Exception:
   self.send_error(404);return True
  self.serve_asset(data,kind,head);return True
 def do_GET(self):
  if not self.handle_asset():super().do_GET()
 def do_HEAD(self):
  if not self.handle_asset(True):super().do_HEAD()
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert n<9_000_000,'Upload too large'; a=json.loads(self.rfile.read(n)); action=self.path.split('/')[-1]
   with lock:
    if action=='create':
     game=a['game']; assert game in GAMES,'Unknown game'; code=room_code()
     r=rooms[code]={'code':code,'game':game,'screen':token(),'players':{},'host':None,'phase':'lobby','round':1,'total_rounds':None if game=='blackjack' else DEFAULT_ROUNDS,'starting_lives':DEFAULT_LIVES,'deck':random.sample(BANK[game],len(BANK[game])) if game in BANK else [],'answers':{},'votes':{},'order':[],'index':0,'marked':[],'prompt':'','winners':[],'events':[],'event_seq':0,'kicked_keys':set(),'life_losses':[],'manual_marks':{}}; out={'code':code,'key':r['screen']}
    else:
     r=rooms.get(a.get('code','').upper()); assert r,'Room not found'; key=a.get('key'); screen=key==r['screen']; p=next((k for k,v in r['players'].items() if v['secret']==key),None)
     if action=='join':
      assert r['phase']=='lobby','Game already started; use your original device to reconnect'; name=a['name'].strip()[:30]; assert name,'Enter a name'; assert not any(v['name'].casefold()==name.casefold() for v in r['players'].values()),'Name already taken'; capacity=BJ.MAX_PLAYERS if r['game']=='blackjack' else len(CHARACTERS); assert len(r['players'])<capacity,f'Room is full ({capacity} players maximum)'; p=secrets.token_hex(8); secret=token(); r['players'][p]={'secret':secret,'name':name,'score':0,'lives':r['starting_lives'],'seen':time.time(),'character':None}; elect_host(r); event(r,'join',variant=secrets.randbelow(6),player=p); out={'key':secret,'code':r['code']}
     else:
      assert key not in r['kicked_keys'],'You were removed from this room.'; assert screen or p in r['players'],'Reconnect using your original browser'; tick(r); phase=r['phase'];
      # Elect before refreshing a returning former host, so it cannot
      # invalidate an already-due handover to another connected player.
      elect_host(r)
      if not screen:
       r['players'][p]['seen']=0 if action=='leave' else time.time()
      elect_host(r)
      host=p is not None and p==r['host']
      if action in ('state','leave'):pass
      elif action=='choose_character':
       assert not screen and phase=='lobby','Characters can only be selected in the lobby'
       choice=a.get('character'); assert isinstance(choice,str) and choice in CHARACTERS,'Choose an available character'
       current=r['players'][p]['character']
       assert current is None or current==choice,'Your character is already locked in'
       assert not any(k!=p and v['character']==choice for k,v in r['players'].items()),'That character has just been taken. Choose another.'
       r['players'][p]['character']=choice
       if current is None:event(r,'character_join',player=p)
      elif action=='set_rounds':
       assert host and phase=='lobby' and r['game'] in ROUND_GAMES,'Only the host may change rounds before starting a round-based game'
       rounds=a.get('rounds');assert type(rounds) is int and MIN_ROUNDS<=rounds<=MAX_ROUNDS,f'Rounds must be between {MIN_ROUNDS} and {MAX_ROUNDS}'
       r['total_rounds']=rounds
      elif action=='set_lives':
       assert host and phase=='lobby' and r['game']=='repeat','Only the host may change lives before starting'
       lives=a.get('lives');assert type(lives) is int and MIN_LIVES<=lives<=MAX_LIVES,'Starting lives must be between 1 and 10'
       r['starting_lives']=lives
       for player in r['players'].values():player['lives']=lives
      elif action=='start':
       assert host and phase=='lobby' and len(r['players'])>=(1 if r['game']=='blackjack' else 2),'At least one player is needed to start' if r['game']=='blackjack' else 'At least two players are needed to start'; assert all(v['character'] is not None for v in r['players'].values()),'Everyone must choose a character before starting'; begin_game(r)
      elif action=='rematch':
       assert host and phase=='end','Only the host can start a rematch after the game ends'; assert len(r['players'])>=(1 if r['game']=='blackjack' else 2),'At least one player is needed to play again' if r['game']=='blackjack' else 'At least two players are needed to play again'; assert all(v['character'] is not None for v in r['players'].values()),'Everyone must choose a character before starting'; begin_game(r)
      elif action=='bj_quit':
       assert r['game']=='blackjack' and not screen,'Only players can leave their seats'
       kick(r,p);elect_host(r)
      elif action=='bj_bet':
       assert r['game']=='blackjack' and not screen,'Players place their own bets'
       BJ.lock_bet(r,p,a.get('amount'),a.get('hand_id'))
      elif action=='bj_deal':
       assert r['game']=='blackjack' and host,'Only the host may deal early'
       BJ.force_deal(r,a.get('hand_id'))
      elif action=='bj_move':
       assert r['game']=='blackjack' and not screen,'Players control their own hands'
       BJ.action(r,p,a.get('move'),a.get('hand_id'),a.get('version'))
      elif action=='kick':
       target=a.get('target');assert host and target in r['players'] and target!=p,'Only the host can remove another player.'
       kick(r,target)
      elif action=='skip':
       assert host and phase=='submit'; prompt(r)
      elif action=='submit':
       assert not screen and phase=='submit','This round has ended'; assert a.get('prompt_id',r['prompt_id'])==r['prompt_id'],'This prompt has changed. Please answer the new prompt.'; assert p not in r['answers'],'Submission already locked in'; value=a['value']; assert isinstance(value,str) and value.strip(); assert (value.startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,')) and len(value)<8_000_000) if r['game']=='picture' else len(value)<= (240 if r['game']=='answer' else 150),'Invalid submission'; r['answers'][p]=value;event(r,'submit',player=p,prompt_id=r['prompt_id'])
       if len(r['answers'])==len(r['players']):reveal(r)
      elif action=='force':
       assert host and phase=='submit'; reveal(r)
      elif action=='advance':
       raise ValueError('Reveals advance automatically')
      elif action=='vote':
       assert not screen and phase=='judge' and r['game'] in VOTING_GAMES; target=a['target']; assert target in r['answers'] and target!=p,'Choose another player’s entry'; assert p not in r['votes'],'Your vote is already locked in'; r['votes'][p]=target;event(r,'vote',player=p,prompt_id=r['prompt_id'])
      elif action=='mark':
       assert host and phase=='judge' and r['game']=='repeat'; target=a['target']; assert target in r['answers']; r['manual_marks'][target]=target not in r['marked'];refresh_marks(r)
      elif action=='finish':
       assert host and phase=='judge'; close_voting(r,early=not all(k in r['votes'] for k in eligible_voters(r))) if r['game'] in VOTING_GAMES else finish(r)
      elif action=='next':
       raise ValueError('Rounds advance automatically')
      else:raise ValueError('Unknown action')
      maybe_finish_voting(r)
      out=view(r,p)
    payload=json.dumps(out,ensure_ascii=False).encode('utf-8')
   self.send_response(200)
  except Exception as e:payload=json.dumps({'error':str(e) or 'Action not allowed'},ensure_ascii=False).encode('utf-8'); self.send_response(400)
  self.send_header('Content-Type','application/json; charset=utf-8'); self.end_headers(); self.wfile.write(payload)
def run_clock():
 while True:
  time.sleep(.08)
  with lock:
   for r in rooms.values():
    elect_host(r);tick(r)
if __name__=='__main__':
 port=int(os.environ.get('PORT','8080'))
 print(f'Sadhwani Party Pack listening on port {port}',flush=True)
 threading.Thread(target=run_clock,daemon=True).start()
 ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
