"""Server-authoritative play-money blackjack; no real-money or redemption functionality."""
import secrets
import time

MAX_PLAYERS = 5
STARTING_CHIPS = 1000
MIN_BET = 10
BET_STEP = 10
BET_SECONDS = 15
DEAL_SECONDS = 0.65
DEALER_SECONDS = 1.0
RESULT_SECONDS = 5
RANKS = ('A','2','3','4','5','6','7','8','9','10','J','Q','K')
SUITS = ('S','H','D','C')
RNG = secrets.SystemRandom()


def hand_value(cards):
    values = [11 if card[:-1] == 'A' else 10 if card[:-1] in ('J','Q','K') else int(card[:-1]) for card in cards]
    total, aces = sum(values), sum(card[:-1] == 'A' for card in cards)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, bool(aces)


def natural(hand):
    return not hand.get('split') and len(hand['cards']) == 2 and hand_value(hand['cards'])[0] == 21


def deck():
    shoe = [rank+suit for _ in range(6) for rank in RANKS for suit in SUITS]
    RNG.shuffle(shoe)
    return shoe


def draw(b):
    if not b['shoe']:
        raise RuntimeError('Blackjack shoe exhausted')
    return b['shoe'].pop()


def sound(room, kind):
    # Use the same monotonic event stream as the other party games.
    room['event_seq'] += 1
    room['events'].append(dict(id=room['event_seq'], kind=kind))
    room['events'] = room['events'][-64:]


def deal_one(room):
    b=room['blackjack']
    while b['deal_queue']:
        p,index=b['deal_queue'].pop(0)
        if p is None:
            b['dealer'].append(draw(b))
        elif p in b['seats']:
            b['seats'][p]['hands'][index]['cards'].append(draw(b))
        else:
            continue
        sound(room,'bj_card')
        b['stage_started']=time.monotonic()
        return True
    return False


def fresh_hand(bet, cards=None, split=False):
    return dict(bet=bet, cards=cards or [], split=split, status='playing', outcome=None, net=None)


def initialize(room):
    room['blackjack'] = dict(seats={p:dict(chips=STARTING_CHIPS, status='pending',hands=[]) for p in room['players']}, dealer=[], turn=None, turn_hand=0, version=0, hand_id=None, shoe=[])


def start_hand(room):
    b = room['blackjack']
    b.update(dealer=[], turn=None, turn_hand=0, version=b['version']+1, hand_id=secrets.token_hex(8), shoe=deck(), deal_queue=[], stage_started=time.monotonic())
    for seat in b['seats'].values():
        seat['hands'] = []
        seat['status'] = 'pending' if seat['chips'] > 0 else 'broke'
    room['phase']='bj_bet'
    if not any(s['status']=='pending' for s in b['seats'].values()):
        end(room)


def end(room):
    b=room['blackjack']
    room['phase']='end'
    b['turn']=None
    high=max((s['chips'] for s in b['seats'].values()),default=0)
    room['winners']=[p for p,s in b['seats'].items() if s['chips']==high]


def lock_bet(room, p, amount, hand_id):
    b=room['blackjack']
    assert room['phase']=='bj_bet' and hand_id==b['hand_id'], 'This betting round has ended'
    seat=b['seats'][p]
    assert seat['status']=='pending', 'Your bet is already locked'
    assert type(amount) is int and (amount==0 or 0 < amount <= seat['chips'] and (amount==seat['chips'] or amount>=MIN_BET and amount % BET_STEP==0)), 'Choose a valid chip amount'
    if amount:
        seat['chips']-=amount
        seat['hands']=[fresh_hand(amount)]
        seat['status']='ready'
    else:
        seat['status']='sitting'
    maybe_deal(room)


def maybe_deal(room):
    b=room['blackjack']
    if room['phase']!='bj_bet' or any(s['status']=='pending' for s in b['seats'].values()):
        return
    active=[p for p,s in b['seats'].items() if s['status']=='ready']
    if not active:
        room['phase']='bj_results';b['stage_started']=time.monotonic()
        return
    b['deal_queue']=([(p,0) for p in active]+[(None,0)])*2
    for p in active:
        b['seats'][p]['status']='playing'
    room['phase']='bj_deal';b['stage_started']=time.monotonic()
    deal_one(room)


def force_deal(room,hand_id):
    b=room['blackjack']
    assert room['phase']=='bj_bet' and b['hand_id']==hand_id,'This betting round has ended'
    assert any(s['status']=='ready' for s in b['seats'].values()), 'At least one player must place a bet'
    for s in b['seats'].values():
        if s['status']=='pending':s['status']='sitting'
    maybe_deal(room)


def advance(room):
    b=room['blackjack']
    for p,s in b['seats'].items():
        for index,h in enumerate(s['hands']):
            if h['status']=='playing':
                b['turn']=p;b['turn_hand']=index;b['version']+=1;room['phase']='bj_play';return
    dealer_turn(room)


def dealer_turn(room):
    b=room['blackjack']
    b['turn']=None;room['phase']='bj_dealer_wait';b['stage_started']=time.monotonic()


def allowed(room,p):
    b=room['blackjack']
    if room['phase']!='bj_play' or p!=b['turn']:return []
    s=b['seats'][p];h=s['hands'][b['turn_hand']]
    cards=h['cards']
    result=['hit','stand']
    if len(cards)==2 and s['chips']>=h['bet']:
        result.append('double')
        if len(s['hands'])==1 and cards[0][:-1]==cards[1][:-1]:
            result.append('split')
    return result


def action(room,p,move,hand_id,version):
    b=room['blackjack']
    assert hand_id==b['hand_id'] and version==b['version'], 'The table has changed; try again'
    assert move in allowed(room,p), 'That move is not available right now'
    s=b['seats'][p];index=b['turn_hand'];h=s['hands'][index]
    if move=='split':
        a,c=h['cards'];s['chips']-=h['bet']
        left=fresh_hand(h['bet'],[a],True);right=fresh_hand(h['bet'],[c],True)
        s['hands']=[left,right]
        b['deal_queue']=[(p,0),(p,1)];b['version']+=1
        room['phase']='bj_split';deal_one(room);return
    elif move=='stand':
        h['status']='stood'
    else:
        if move=='double':
            s['chips']-=h['bet'];h['bet']*=2
        h['cards'].append(draw(b));sound(room,'bj_card')
        total=hand_value(h['cards'])[0]
        if total>21:h.update(status='bust',outcome='Bust',net=-h['bet'])
        elif total==21 or move=='double':h['status']='stood'
    advance(room)


def settle(room):
    b=room['blackjack'];dealer_total=hand_value(b['dealer'])[0];dealer_natural=len(b['dealer'])==2 and dealer_total==21
    won=False
    for s in b['seats'].values():
        for h in s['hands']:
            bet=h['bet'];total=hand_value(h['cards'])[0]
            if total>21:out,pay='Bust',0
            elif natural(h):
                out,pay=('Push',bet) if dealer_natural else ('Blackjack',bet+bet*3//2)
            elif dealer_natural:out,pay='Dealer blackjack',0
            elif dealer_total>21 or total>dealer_total:out,pay='Win',2*bet
            elif total==dealer_total:out,pay='Push',bet
            else:out,pay='Loss',0
            s['chips']+=pay;h.update(outcome=out,net=pay-bet,status='settled')
            won=won or pay>bet
        if s['hands']:s['status']='settled'
    if won:sound(room,'bj_win')
    room['phase']='bj_results';b['stage_started']=time.monotonic()


def tick(room):
    b=room['blackjack'];phase=room['phase'];now=time.monotonic()
    if phase=='bj_bet' and now-b['stage_started']>=BET_SECONDS:
        for s in b['seats'].values():
            if s['status']=='pending':s['status']='sitting'
        maybe_deal(room)
    elif phase in ('bj_deal','bj_split') and now-b['stage_started']>=DEAL_SECONDS:
        if deal_one(room):return
        if phase=='bj_deal':
            for s in b['seats'].values():
                for h in s['hands']:
                    if natural(h):h['status']='blackjack'
            if len(b['dealer'])==2 and hand_value(b['dealer'])[0]==21:
                dealer_turn(room);return
        else:
            for s in b['seats'].values():
                for h in s['hands']:
                    if h['split'] and (h['cards'][0][:-1]=='A' or hand_value(h['cards'])[0]>=21):
                        h['status']='stood'
        advance(room)
    elif phase=='bj_dealer_wait' and now-b['stage_started']>=DEAL_SECONDS:
        room['phase']='bj_dealer';b['stage_started']=now
        if len(b['dealer'])>=2:sound(room,'bj_card')
    elif phase=='bj_dealer' and now-b['stage_started']>=DEALER_SECONDS:
        # Do not draw just to compare against busts or natural blackjacks.
        live=any(hand_value(h['cards'])[0]<=21 and not natural(h) for s in b['seats'].values() for h in s['hands'])
        if live and hand_value(b['dealer'])[0]<17:
            b['dealer'].append(draw(b));sound(room,'bj_card');b['stage_started']=now
        else:settle(room)
    elif phase=='bj_results' and now-b['stage_started']>=RESULT_SECONDS:
        if not any(s['chips']>0 for s in b['seats'].values()):end(room)
        else:room['round']+=1;start_hand(room)


def kick(room,p):
    b=room.get('blackjack')
    if not b:return
    b['seats'].pop(p,None)
    if not b['seats']:
        end(room);return
    if room['phase']=='bj_bet':maybe_deal(room)
    elif room['phase']=='bj_play' and b['turn']==p:advance(room)
    elif room['phase']=='bj_split' and b['turn']==p:
        b['deal_queue']=[];advance(room)
    elif room['phase']=='end':end(room)


def snapshot(room,p):
    b=room.get('blackjack')
    if not b:return None
    hidden=room['phase'] in ('bj_deal','bj_split','bj_play','bj_dealer_wait')
    dealer=b['dealer'][:1]+([None] if len(b['dealer'])>=2 else []) if hidden else b['dealer'][:]
    dealer_total=hand_value([c for c in dealer if c])[0] if dealer else None
    seats={}
    for k,s in b['seats'].items():
        if p is not None and p!=k:continue
        seats[k]=dict(chips=s['chips'],status=s['status'],hands=[dict(cards=h['cards'][:],bet=h['bet'],status=h['status'],total=hand_value(h['cards'])[0] if h['cards'] else None,soft=hand_value(h['cards'])[1] if h['cards'] else False,outcome=h['outcome'],net=h['net']) for h in s['hands']])
    data=dict(seats=seats,dealer=dealer,dealer_total=dealer_total,dealer_hidden=hidden,turn=b['turn'],turn_hand=b['turn_hand'],hand_id=b['hand_id'],version=b['version'],moves=allowed(room,p),ready_count=sum(s['status']!='pending' for s in b['seats'].values()),bet_count=sum(bool(s['hands']) for s in b['seats'].values()),min_bet=MIN_BET,bet_step=BET_STEP,starting_chips=STARTING_CHIPS)
    duration={'bj_bet':BET_SECONDS,'bj_deal':DEAL_SECONDS,'bj_split':DEAL_SECONDS,'bj_dealer_wait':DEAL_SECONDS,'bj_dealer':DEALER_SECONDS,'bj_results':RESULT_SECONDS}.get(room['phase'])
    if duration is not None:data['next_in_ms']=max(0,round((b['stage_started']+duration-time.monotonic())*1000))
    return data
