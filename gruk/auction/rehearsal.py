"""Single-process simulated auction. No auction SQL reads/writes or durability claim.

The lock makes two rehearsal browsers share one state. It is NOT a replacement for
Keenan's SQL transactions. A clock can be injected to exercise boundaries quickly.
"""
from copy import deepcopy
from math import ceil
from random import random, shuffle
from random import random as patron_roll
from threading import RLock
from time import time
from uuid import uuid4
from gruk.auction.audio import reading_ms, unsold_reading_ms
from gruk.auction import npc_policy
from gruk.auction.patron import gift_amount, PITY_BALANCE
from gruk.auction.crowd_throws import plan_throws

from gruk.auction.contracts import (AuctionError, DEFAULT_SETTINGS, MAX_BALANCE,
                                    NPC_RESET_ALLOWANCES, integer, request_identity, validate_settings, patron_probability)

NPC_NAMES = ('Morg', 'Thrak', 'Vesh', 'Durn', 'Nix', 'Karr', 'Zug')
# Authored effect plus closing-line reading time, after Gruk's complete sale.
EFFECT_SECONDS = {'seven-wish-orbs': 15, 'wabbajack': 8, 'unobtainium': 6}
SALE_SECONDS = 3
# Let the unclaimed cue finish (1.83s), including one state-poll interval.
UNSOLD_SECONDS = 3
KARR_ID = 'npc:6'
KARR_CEILING = 150
KARR_DELAY_MS = 4500
KARR_COOLDOWN_MS = 8000


class RehearsalRoom:
    def __init__(self, items, clock=None):
        if not items:
            raise ValueError('Rehearsal requires an enabled catalogue')
        self.clock = clock or (lambda: time() * 1000)
        self.lock = RLock()
        self.items = deepcopy(items)
        self.deed_namespace = uuid4().hex[:12].upper()
        self.appearance_seed = uuid4().hex
        self.settings = DEFAULT_SETTINGS.copy()
        self.settings_revision = 1
        self.generation, self.revision = 1, 1
        self.phase, self.deadline, self.paused = 'waiting', None, False
        self.empty_deadline, self.idle_settings = None, None
        self.position, self.sequence, self.round = 0, 0, None
        self.has_started = False
        self.people, self.leases, self.requests = {}, {}, {}
        self.pending, self.adjustments, self.results, self.bids = [], [], [], []
        self.settlement_fault = False
        self.juice = dict(level=0, available=False)
        self.dialogue_pools = {}  # Preserve unused idle lines across lineup cycles/resets.
        self.karr_ready_at = 0
        self.clutter_previous, self.clutter_current = [], []
        self.completed_rounds = 0
        self.patron_history = {}  # Survives room/dialogue resets, never tied to tabs.
        for index, name in enumerate(NPC_NAMES):
            self.people[f'npc:{index + 1}'] = dict(
                id=f'npc:{index + 1}', name=name, kind='npc', seat=index,
                balance=100, starting_ears=100, eligible=True, is_admin=False)

    def _changed(self):
        self.revision += 1

    def _present(self, now):
        return {actor for (actor, _, _), expiry in self.leases.items() if expiry > now
                and actor in self.people and self.people[actor]['eligible']}

    def _person(self, actor):
        person = self.people.get(actor['id'])
        if not person:
            if len(self.people) >= 207:
                raise AuctionError('room_full', 'The rehearsal participant limit has been reached.')
            person = dict(id=actor['id'], name=actor['name'],
                          kind='admin' if actor['is_admin'] else 'customer',
                          seat=-1 if actor['is_admin'] else len(self.people),
                          balance=actor['balance'], starting_ears=actor['starting_ears'],
                          eligible=True, is_admin=actor['is_admin'])
            self.people[actor['id']] = person
        # Authentication always comes from current SQL account state, not simulation.
        person.update(name=actor['name'], is_admin=actor['is_admin'], race=actor.get('race'))
        return person

    def update_presence(self, actor, data, session_id):
        tab = request_identity(data.get('tab_id'))
        visible = data.get('visible')
        if type(visible) is not bool:
            raise AuctionError('invalid_input', 'Presence must specify visible true or false.', 422)
        with self.lock:
            if type(data.get('generation')) is not int or data['generation'] != self.generation:
                raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
            person = self._person(actor)
            key = (actor['id'], session_id, tab)
            now = self.clock()
            self.leases = {k: expiry for k, expiry in self.leases.items() if expiry > now}
            if visible and person['eligible']:
                if key not in self.leases and len(self.leases) >= 512:
                    raise AuctionError('too_many_tabs', 'Close unused auction tabs.', 429, 15)
                self.leases[key] = now + 15000
            else:
                self.leases.pop(key, None)
            self._arrival(now)
            self._changed()
            return self.get_room_state(actor)

    def _arrival(self, now):
        if not self._present(now):
            return
        self.empty_deadline = None
        self.idle_settings = None
        if self.paused:
            return
        if self.phase == 'sleeping':
            self.phase, self.deadline = 'gathering', now + 3000
            self._changed()
        elif self.phase == 'waiting' and self.settings['auto_start']:
            if self.has_started:
                self._new_round(now)
            else:
                self.phase, self.deadline = 'gathering', now + self.settings['gathering_seconds'] * 1000
            self._changed()

    def _new_round(self, now):
        self.clutter_previous, self.clutter_current = self.clutter_current, []
        self.has_started = True
        self.sequence += 1
        item = deepcopy(self.items[self.position])
        settings = self.settings.copy()
        interest = npc_policy.policy(item.get('npc_interest', 'low'), settings['difficulty'])
        ceiling, offers = interest['npc_ceiling'], interest['npc_budget']
        present = self._present(now)
        npc_ids = [p['id'] for p in self.people.values() if p['kind'] == 'npc' and p['eligible']]
        outnumbered = len(npc_ids) > len(present)
        count = sum(self.people[p]['kind'] == 'customer' and
                    self.people[p]['balance'] >= settings['opening'] for p in present)
        # The host can rehearse alone without changing crowd scaling for customers.
        if not count and any(self.people[p]['kind'] == 'admin' for p in present):
            count = 1
        policy = 'full difficulty'
        if not count:
            offers, policy = 0, 'no customer bidders or host'
        elif settings['crowd_scaling']:
            if count >= 6 and not outnumbered:
                if interest['npc_interest'] == 'highest':
                    offers, policy = min(offers, 4), 'limited Grail counters'
                else:
                    offers, ceiling, policy = min(offers, 1), min(ceiling, 10), 'opening offers only'
            elif count >= 2:
                offers, policy = max(0, offers - 1), 'reduced offers'
        self.round = dict(id=self.sequence, item=item, settings=settings,
                          opening=settings['opening'], increment=settings['increment'],
                          leader=None, amount=0, result=None, bid_deadline=None,
                          intro_started_at=now, bid_started_at=None, hard_deadline=None,
                          dialogue=None, dialogue_next_at=None, dialogue_count=0,
                          reply_pending=next((i for i, line in enumerate(item.get('lines', []))
                                              if line['cue'] == 'reply'), None),
                          idle_spoken=0, idle_indices_spoken=[],
                          bid_reaction_pending=False, bid_reaction_done=False,
                          effect_deadline=None, npc_ceiling=ceiling, npc_budget=offers,
                          npc_policy=policy, npc_attempts=0, last_bid_at=None,
                          karr_ceiling=KARR_CEILING if settings['difficulty'] == 'hard' and count else 0,
                          karr_budget=(1 if settings['crowd_scaling'] and count >= 6 else 2)
                                      if settings['difficulty'] == 'hard' and count else 0,
                          karr_counters=0, karr_pending=None,
                          npc_next_at=None)
        self.round.update({key: value for key, value in interest.items()
                           if key not in ('npc_ceiling', 'npc_budget')})
        self.round['npc_limits'] = npc_policy.spending_limits(npc_ids, ceiling if offers else 0,
                                                            interest['npc_interest'])
        if settings['npc_round_funding']:
            self._fund_npcs(now)
        self.phase, self.deadline = 'introduction', now + settings['intro_seconds'] * 1000
        if self.juice['available']:
            self.juice['level'] += 1
            if self.juice['level'] > 3:
                self.juice = dict(level=0, available=False)

    def _fund_npcs(self, now):
        """Top up only to this round's caps, once at round creation; never accumulate."""
        round_ = self.round
        changes = []
        for person in self.people.values():
            if person['kind'] != 'npc' or not person['eligible']:
                continue
            target = max(round_['npc_limits'].get(person['id'], 0),
                         round_['karr_ceiling'] if person['id'] == KARR_ID else 0)
            if person['balance'] < target:
                changes.append(dict(actor_id=person['id'], before=person['balance'], after=target))
                person['balance'] = target
        if changes:
            self.adjustments.append(dict(request_id=f'npc-funding-{self.generation}-{round_["id"]}',
                                         admin_id=None, reason='Automatic NPC round funding',
                                         mode='npc_round_funding', time=now, round_id=round_['id'],
                                         changes=changes))

    def _bid(self, person, amount, now, request_id):
        round_ = self.round
        if self.phase != 'bidding' or not round_ or now >= round_['bid_deadline']:
            raise AuctionError('round_closed', 'Bidding has closed for this item.')
        if not person['eligible']:
            raise AuctionError('restricted', 'The host has disabled bidding for your account.', 403)
        if round_['leader'] and round_['leader']['id'] == person['id']:
            raise AuctionError('already_leading', 'You are already leading.')
        minimum = round_['amount'] + round_['increment'] if round_['leader'] else round_['opening']
        if amount < minimum:
            raise AuctionError('too_low', f'The next bid is at least {minimum} ears.')
        if amount > person['balance']:
            raise AuctionError('insufficient_funds', 'You do not have enough ears for that bid.')
        previous_amount = round_['amount'] if round_['leader'] else 0
        round_['karr_pending'] = None  # Any new accepted bid supersedes a queued response.
        round_['leader'] = dict(id=person['id'], name=person['name'])
        round_['amount'], round_['last_bid_at'] = amount, now
        if person['kind'] != 'npc':
            round_['bid_deadline'] = min(round_['hard_deadline'], max(round_['bid_deadline'],
                now + round_['settings']['bid_extension_seconds'] * 1000))
            self.deadline = round_['bid_deadline']
        if not round_['bid_reaction_done']:
            round_['bid_reaction_pending'] = True
        self.bids.append(dict(id=len(self.bids) + 1, round_id=round_['id'], actor_id=person['id'],
                              amount=amount, time=now, request_id=request_id))
        if (person['kind'] != 'npc' and previous_amount > 0 and
                amount - previous_amount >= max(20, previous_amount * .5)):
            self._plan_karr(now)
        self._changed()

    def _plan_karr(self, now):
        """One server-side coin flip for this accepted human bid, never on polls/retries."""
        round_ = self.round
        if (not round_['karr_ceiling'] or now < self.karr_ready_at or
                round_['karr_counters'] >= round_['karr_budget']):
            return
        # Minimum qualifying surprise, rounded up to a five-ear amount. Respect
        # the room's configured minimum raise too; never inflate to match wealth.
        amount = ceil((round_['amount'] + max(20, round_['amount'] * .5, round_['increment'])) / 5) * 5
        karr = self.people[KARR_ID]
        due = now + KARR_DELAY_MS
        if (not karr['eligible'] or amount > min(round_['karr_ceiling'], karr['balance']) or
                due >= round_['bid_deadline'] - round_['npc_quiet_ms']):
            return
        if random() < round_['karr_chance']:
            round_['karr_pending'] = dict(bid_id=self.bids[-1]['id'], amount=amount, due=due)

    def _dialogue(self, now):
        """Publish one room-wide speaking turn; never consume skipped/unstarted lines."""
        round_ = self.round
        if (not self._present(now) or now < round_['dialogue_next_at']
                or now >= round_['bid_deadline'] - 5000):
            return
        item, index, kind = round_['item'], round_['reply_pending'], 'reply'
        lines = item.get('lines', [])
        idle = [i for i, line in enumerate(lines) if line['cue'] == 'idle']
        if index is None:
            if round_['bid_reaction_pending'] and (round_['idle_spoken'] or not idle):
                index = next((i for i, line in enumerate(lines) if line['cue'] == 'bid'), None)
                kind = 'bid'
            if index is None and idle:
                signature = [(i, lines[i]['text']) for i in idle]
                pool = self.dialogue_pools.get(item['slug'])
                if not pool or pool['signature'] != signature:
                    pool = dict(signature=signature, remaining=[], last=None)
                    self.dialogue_pools[item['slug']] = pool
                if not pool['remaining']:
                    pool['remaining'] = idle.copy()
                    shuffle(pool['remaining'])
                    if len(idle) > 1 and pool['remaining'][0] == pool['last']:
                        pool['remaining'][0], pool['remaining'][1] = pool['remaining'][1], pool['remaining'][0]
                index, kind = pool['remaining'][0], 'idle'
                if index in round_['idle_indices_spoken']:
                    return  # Leave this line for the next appearance, never repeat this round.
        if index is None:
            return
        line = lines[index]
        duration = reading_ms(line['text'])
        # Leave room for one poll before reading; never extend bidding for speech.
        if now + duration + 1000 > round_['bid_deadline']:
            return
        if kind == 'reply':
            round_['reply_pending'] = None
        elif kind == 'idle':
            pool['remaining'].pop(0)
            pool['last'] = index
            round_['idle_spoken'] += 1
            round_['idle_indices_spoken'].append(index)
        else:
            round_['bid_reaction_pending'] = False
            round_['bid_reaction_done'] = True
        round_['dialogue_count'] += 1
        round_['dialogue'] = dict(id=f"{self.generation}:{round_['id']}:line:{round_['dialogue_count']}",
                                 kind=kind, line_index=index, text=line['text'],
                                 speaker=item.get('speaker', 'Gruk'), starts_at=now,
                                 ends_at=now + duration + 1000, duration_ms=duration)
        round_['dialogue_next_at'] = now + max(5000, duration + 1000)
        self._changed()

    def _npc(self, now):
        round_ = self.round
        if not self._present(now):
            round_['karr_pending'] = None
            return
        if now >= round_['bid_deadline'] - round_['npc_quiet_ms']:
            round_['karr_pending'] = None
            return
        npc_ids = [p['id'] for p in self.people.values() if p['kind'] == 'npc' and p['eligible']]
        if (round_['leader'] and self.people[round_['leader']['id']]['kind'] == 'npc'
                and len(npc_ids) <= len(self._present(now))):
            return
        pending = round_['karr_pending']
        if pending:
            if now < pending['due']:
                return  # Keep the other NPCs from immediately stealing his response.
            round_['karr_pending'] = None
            karr = self.people[KARR_ID]
            if (self.bids[-1]['id'] == pending['bid_id'] and karr['eligible'] and
                    now >= self.karr_ready_at and round_['karr_counters'] < round_['karr_budget'] and
                    pending['amount'] <= min(round_['karr_ceiling'], karr['balance'])):
                round_['karr_counters'] += 1
                round_['npc_next_at'] = now + round_['npc_delay_ms']
                self.karr_ready_at = now + KARR_COOLDOWN_MS
                self._bid(karr, pending['amount'], now, f'karr-{round_["id"]}-{pending["bid_id"]}')
                return
        if round_['npc_attempts'] >= round_['npc_budget'] or now < round_['npc_next_at']:
            return
        if round_['npc_policy'] == 'opening offers only' and round_['leader']:
            return
        delay = round_['npc_delay_ms']
        if round_['last_bid_at'] is not None and now - round_['last_bid_at'] < delay:
            return
        # One opportunity per scheduler step; never catch up missed offers in a burst.
        offset = (round_['id'] + round_['npc_attempts'] - 1) % len(NPC_NAMES)
        round_['npc_attempts'] += 1
        round_['npc_next_at'] = now + delay
        amount = round_['amount'] + round_['increment'] if round_['leader'] else round_['opening']
        order = [f'npc:{(offset + step) % len(NPC_NAMES) + 1}' for step in range(len(NPC_NAMES))]
        person = next((self.people[id_] for id_ in order
                       if self.people[id_]['eligible'] and
                       id_ != (round_['leader'] or {}).get('id') and
                       amount <= min(round_['npc_limits'].get(id_, 0), self.people[id_]['balance'])), None)
        if person:
            ceiling = min(round_['npc_limits'][person['id']], person['balance'])
            if npc_policy.accepts_offer(amount, ceiling, round_['npc_chances']):
                amount = npc_policy.raise_amount(amount, round_['increment'], ceiling,
                    round_['npc_interest'], bool(round_['leader']), round_['settings']['difficulty'])
                self._bid(person, amount, now, f'npc-{round_["id"]}-{round_["npc_attempts"]}')

    def _settle(self, now):
        if self.settlement_fault:
            return
        round_ = self.round
        if round_['result'] is not None:
            return
        leader = round_['leader']
        outcome = 'unsold' if not leader else 'vanished' if round_['item']['slug'] == 'unobtainium' else 'sold'
        charge = round_['amount'] if outcome == 'sold' else 0
        if leader and self.people[leader['id']]['balance'] < charge:
            return  # Hold recovery, never silently select a different winner.
        result = dict(round_id=round_['id'], item=deepcopy(round_['item']), outcome=outcome,
                      bidder_ids=sorted({bid['actor_id'] for bid in self.bids if bid['round_id'] == round_['id']}),
                      winner_id=leader['id'] if leader else None,
                      winner_name=leader['name'] if leader else None,
                      offer=round_['amount'], charge=charge, settled_at=now,
                      post_sale_at=now + SALE_SECONDS * 1000 if leader else None,
                      cue_id=f'{self.generation}:{round_["id"]}:settled')
        result['crowd_throws'] = plan_throws(self.people, self._present(now),
                                           result['bidder_ids'], result['winner_id'],
                                           round_['settings']['crowd_throws'], result['cue_id'])
        self.clutter_current = [dict(deepcopy(entry['residue']),
                                     visible_at=now + 550 + entry['delay_ms'] + entry['flight_ms'] + 300)
                                for entry in result['crowd_throws']]
        if outcome == 'unsold' and round_['item'].get('unsold_comment'):
            result['unsold_comment_at'] = now + UNSOLD_SECONDS * 1000
            result['unsold_comment_ms'] = unsold_reading_ms(round_['item']['unsold_comment'])
        if outcome == 'sold' and round_['item'].get('deed'):
            result['deed_id'] = f'REH-{self.deed_namespace}-{round_["id"]:04d}'
        if leader:
            self.people[leader['id']]['balance'] -= charge
        round_['result'] = result
        self.results.append(deepcopy(result))
        closing_line = next((line['text'] for line in round_['item'].get('lines', [])
                             if line['cue'] == 'sold'), 'Sold. Good purchase. No refunds.')
        # Allow one state-poll interval and pose completion before reading starts.
        closing_buffer = 1.5 if round_['item']['slug'] == 'ronni-the-witch' else 2
        reading_seconds = ceil(reading_ms(closing_line) / 1000) + closing_buffer
        duration = (SALE_SECONDS + max(round_['settings']['celebration_seconds'],
                                      EFFECT_SECONDS.get(round_['item']['slug'], reading_seconds))
                    if leader else UNSOLD_SECONDS + ceil(result.get('unsold_comment_ms', 0) / 1000))
        self.phase, self.deadline = 'celebration', now + duration * 1000
        round_['effect_deadline'] = self.deadline
        if outcome == 'sold' and round_['item']['slug'] == 'seven-wish-orbs':
            self.juice = dict(level=0, available=True)
        self._changed()

    def _plan_patron(self, now):
        """One private decision per eligible account at the start of intermission."""
        self.completed_rounds += 1
        round_, result = self.round, self.round['result']
        settings = round_['settings']
        round_['patron_events'] = {}
        for id_ in self._present(now):
            person = self.people[id_]
            test = person.get('patron_test', False)
            if person['kind'] == 'npc' or result['outcome'] == 'sold' and result['winner_id'] == id_:
                continue
            history = self.patron_history.setdefault(id_, dict(misses=0, last=-100))
            if person['balance'] > PITY_BALANCE:
                history['misses'] = 0
            if not test and (not settings['patron_enabled'] or not settings['patron_chance'] or
                             person['balance'] >= settings['patron_threshold'] or
                             self.completed_rounds - history['last'] < settings['patron_cooldown']):
                continue
            if not test and history['misses'] < 2 and patron_roll() >= patron_probability(person['balance'], settings):
                if person['balance'] <= PITY_BALANCE:
                    history['misses'] += 1
                continue
            person.pop('patron_test', None)
            amount = gift_amount(settings['patron_min'], settings['patron_max'])
            round_['patron_events'][id_] = dict(
                id=f'{self.generation}:{round_["id"]}:patron:{id_}', status='scheduled',
                amount=amount, starts_at=now + settings['result_seconds'] * 500,
                ends_at=self.deadline, test=test)

    def _deliver_patron(self, now):
        """The scheduler credits once under the room lock, never the browser animation."""
        if not self.round or self.phase != 'results':
            return
        for id_, event in self.round.get('patron_events', {}).items():
            if event['status'] != 'scheduled' or now < event['starts_at']:
                continue
            person = self.people[id_]
            if (now >= event['ends_at'] or id_ not in self._present(now) or
                    not event['test'] and person['balance'] >= self.round['settings']['patron_threshold'] or
                    person['balance'] + event['amount'] > MAX_BALANCE):
                event['status'] = 'cancelled'
            else:
                before = person['balance']
                person['balance'] += event['amount']
                event.update(status='granted', before=before, after=person['balance'], granted_at=now)
                self.patron_history[id_].update(misses=0, last=self.completed_rounds)
                self.adjustments.append(dict(request_id=event['id'], admin_id=None,
                    mode='patron_gift', reason='A private patron gift', time=now,
                    round_id=self.round['id'], changes=[dict(actor_id=id_, before=before, after=person['balance'])]))
            self._changed()

    def _reset_room(self, now):
        self.clutter_previous, self.clutter_current = [], []
        self.generation += 1
        self.position, self.round = 0, None
        self.has_started = False
        self.juice = dict(level=0, available=False)
        self.empty_deadline, self.idle_settings = None, None
        self.phase, self.deadline = 'waiting', None
        # Keep live leases, seats, funds, settings, results, and request receipts.
        self._arrival(now)

    def _apply_pending(self, now):
        for entry in self.pending:
            if entry['status'] != 'queued':
                continue
            if entry['action'] == 'reset_room':
                self._reset_room(now)
            elif entry['action'] == 'adjust_balances':
                updates = []
                for person_id in entry['recipients']:
                    person = self.people[person_id]
                    value = (person['balance'] + entry['amount'] if entry['mode'] == 'grant'
                             else entry['allowance'] if entry['mode'] == 'npc_refill'
                             else person['starting_ears'])
                    if not 0 <= value <= MAX_BALANCE:
                        entry.update(status='failed', error='The adjustment exceeds a balance limit.')
                        break
                    updates.append(dict(actor_id=person_id, before=person['balance'], after=value))
                else:
                    for row in updates:
                        self.people[row['actor_id']]['balance'] = row['after']
                    self.adjustments.append(dict(request_id=entry['request_id'], admin_id=entry['admin_id'],
                                                 reason=entry['reason'], mode=entry['mode'], time=now,
                                                 changes=updates))
            if entry['status'] == 'queued':
                entry['status'] = 'applied'
            self._changed()

    def tick(self):
        """Scheduler mutation, never called from a state GET."""
        with self.lock:
            now = self.clock()
            present = self._present(now)
            self.leases = {key: expiry for key, expiry in self.leases.items() if expiry > now}
            self._deliver_patron(now)
            if present:
                self._arrival(now)
            elif self.phase not in ('waiting', 'sleeping') and self.empty_deadline is None:
                self.idle_settings = self.settings.copy()
                self.empty_deadline = now + self.idle_settings['grace_seconds'] * 1000
                self._changed()
            if self.phase == 'bidding':
                if now >= self.deadline:
                    self.phase, self.deadline = 'settlement_pending', None
                    self._changed()
                else:
                    self._npc(now)
                    self._dialogue(now)
            if self.phase == 'settlement_pending':
                self._settle(now)
            elif self.phase == 'celebration' and now >= self.deadline:
                self.phase = 'results'
                self.deadline = now + self.round['settings']['result_seconds'] * 1000
                self._plan_patron(now)
                self._changed()
            elif self.phase == 'results' and now >= self.deadline:
                self.position = (self.position + 1) % len(self.items)
                self.round = None
                self.phase, self.deadline = 'waiting', None
                self._apply_pending(now)
                if present and not self.paused and self.phase == 'waiting':
                    self._new_round(now)
                self._changed()
            elif self.phase == 'gathering' and now >= self.deadline and present and not self.paused:
                self._new_round(now)
                self._changed()
            elif self.phase == 'introduction' and now >= self.deadline and present and not self.paused:
                self.phase = 'bidding'
                self.deadline = now + self.round['settings']['bid_seconds'] * 1000
                self.round.update(bid_started_at=now, bid_deadline=self.deadline,
                                  hard_deadline=now + self.round['settings']['bid_max_seconds'] * 1000,
                                  npc_next_at=now + self.round['npc_delay_ms'],
                                  dialogue_next_at=max(now + 6000,
                                      self.round['intro_started_at'] + 3500
                                      + reading_ms(self.round['item'].get('introduction', ''))
                                      + reading_ms(self.round['item'].get('sales_pitch', ''))))
                self._changed()
            elif self.phase == 'sleeping' and now >= self.deadline:
                self._reset_room(now)
                self._changed()
            # Never freeze or cancel an open round to meet the empty timer.
            if (not present and self.empty_deadline is not None and now >= self.empty_deadline
                    and self.phase in ('waiting', 'gathering', 'introduction')):
                self.phase = 'sleeping'
                self.deadline = now + self.idle_settings['sleep_seconds'] * 1000
                self.round = None
                self.empty_deadline = None
                self._changed()

    def perform_action(self, actor, data):
        with self.lock:
            person = self._person(actor)
            request_id = request_identity(data.get('request_id'))
            key = (actor['id'], request_id)
            # Saved request includes exact payload; accepted retries survive resets.
            if key in self.requests:
                saved = self.requests[key]
                if saved['payload'] != data:
                    raise AuctionError('request_conflict', 'This request ID was already used for another action.')
                return self._reply(actor, saved['receipt'])
            if len(self.requests) >= 10000:
                raise AuctionError('rehearsal_full', 'Restart the disposable rehearsal to clear its history.', 503)
            if type(data.get('generation')) is not int or data['generation'] != self.generation:
                raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
            action, now = data.get('action'), self.clock()
            receipt = dict(request_id=request_id, status='applied')
            if action == 'bid':
                if (not self.round or type(data.get('round_id')) is not int
                        or data['round_id'] != self.round['id']):
                    raise AuctionError('stale_round', 'That item is no longer accepting bids.')
                if actor['id'] not in self._present(now):
                    raise AuctionError('not_present', 'Reconnect to the auction before bidding.')
                amount = integer(data.get('amount'), 5, MAX_BALANCE, 'Bid')
                self._bid(person, amount, now, request_id)
                receipt.update(status='accepted', bid_id=self.bids[-1]['id'])
            else:
                if not actor['is_admin']:
                    raise AuctionError('forbidden', 'Administrator access is required.', 403)
                self._admin(action, actor, data, receipt, now)
            self.requests[key] = dict(payload=deepcopy(data), receipt=receipt)
            self._changed()
            return self._reply(actor, receipt)

    def _reply(self, actor, receipt):
        result = deepcopy(receipt)
        operation = next((p for p in self.pending if p['request_id'] == receipt.get('operation_id')), None)
        if operation:
            result['status'] = operation['status']
        return dict(ok=True, **result, state=self.get_room_state(actor))

    def _admin(self, action, actor, data, receipt, now):
        busy = self.phase in ('bidding', 'settlement_pending', 'celebration', 'results')
        if action == 'pause':
            self.paused = True
            if not busy:
                self.phase, self.deadline, self.round = 'waiting', None, None
        elif action == 'resume':
            self.paused = False
            if not busy:
                self.phase, self.deadline = 'gathering', now + self.settings['gathering_seconds'] * 1000
        elif action == 'settings':
            if type(data.get('settings_revision')) is not int or data['settings_revision'] != self.settings_revision:
                raise AuctionError('stale_settings', 'Settings changed in another tab. Review them again.')
            self.settings = validate_settings(self.settings, data.get('settings'))
            self.settings_revision += 1
        elif action in ('reset_room', 'adjust_balances'):
            entry = dict(request_id=receipt['request_id'], action=action, status='queued', admin_id=actor['id'])
            if action == 'adjust_balances':
                mode, scope = data.get('mode'), data.get('scope')
                if mode not in ('grant', 'reset', 'npc_refill') or scope not in ('customers', 'npcs', 'all'):
                    raise AuctionError('invalid_input', 'Choose a balance action and recipient group.', 422)
                if type(data.get('include_admin', False)) is not bool:
                    raise AuctionError('invalid_input', 'Choose whether to include Gruk.', 422)
                if mode == 'npc_refill' and (scope != 'npcs' or data.get('include_admin')):
                    raise AuctionError('invalid_input', 'Difficulty refills apply only to NPCs.', 422)
                reason = data.get('reason', '')
                if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 160:
                    raise AuctionError('invalid_input', 'Supply a short reason for this adjustment.', 422)
                amount = integer(data.get('amount'), 1, 100000, 'Grant') if mode == 'grant' else 0
                recipients = [p['id'] for p in self.people.values()
                              if (p['kind'] == 'customer' and scope in ('customers', 'all'))
                              or (p['kind'] == 'npc' and scope in ('npcs', 'all'))
                              or (p['kind'] == 'admin' and data.get('include_admin', False))]
                if not recipients:
                    raise AuctionError('no_recipients', 'No participants match that selection.', 422)
                allowance = NPC_RESET_ALLOWANCES[self.settings['difficulty']]
                if mode == 'npc_refill' and not allowance:
                    raise AuctionError('invalid_input', 'Select an enabled difficulty before refilling NPCs.', 422)
                entry.update(mode=mode, recipients=recipients, amount=amount,
                             reason=reason.strip(), allowance=allowance)
            self.pending.append(entry)
            receipt.update(status='queued', operation_id=entry['request_id'])
            if not busy:
                self._apply_pending(now)
                receipt['status'] = entry['status']
        elif action == 'patron_test':
            self.people[actor['id']]['patron_test'] = True
            receipt['status'] = 'queued for your next non-winning intermission'
        elif action == 'restrict':
            target = self.people.get(data.get('actor_id')) if isinstance(data.get('actor_id'), str) else None
            if not target or target['kind'] != 'customer' or type(data.get('restricted')) is not bool:
                raise AuctionError('invalid_input', 'Choose a customer and restriction state.', 422)
            target['eligible'] = not data['restricted']
        elif action == 'select_item':
            if busy or not self.paused:
                raise AuctionError('not_paused', 'Pause between rounds before selecting an item.')
            index = next((i for i, item in enumerate(self.items) if item['slug'] == data.get('slug')), None)
            if index is None:
                raise AuctionError('invalid_input', 'Choose an enabled catalogue item.', 422)
            self.position, self.round = index, None
        elif action == 'grant_item':
            item = next((item for item in self.items if item['slug'] == data.get('slug')), None)
            if item is None:
                raise AuctionError('invalid_input', 'Choose an enabled catalogue item.', 422)
            if item['slug'] == 'unobtainium':
                raise AuctionError('not_collectible', 'Unobtainium vanishes and cannot be granted.', 422)
            # Reserve a unique award identity without touching the active round or funds.
            # The actor-bound request receipt makes concurrent/retried grants one award.
            self.sequence += 1
            award = dict(round_id=self.sequence, item=deepcopy(item), outcome='sold',
                         source='admin_grant', admin_id=actor['id'], request_id=receipt['request_id'],
                         winner_id=actor['id'], winner_name=actor['name'], offer=0, charge=0,
                         settled_at=now, post_sale_at=None, cue_id=None)
            if item.get('deed'):
                award['deed_id'] = f'REH-{self.deed_namespace}-{self.sequence:04d}'
            self.results.append(award)
            receipt['award'] = deepcopy(award)
        elif action == 'fault':
            if type(data.get('enabled')) is not bool:
                raise AuctionError('invalid_input', 'Choose whether to hold settlement.', 422)
            self.settlement_fault = data['enabled']
        else:
            raise AuctionError('invalid_action', 'Choose a supported auction action.', 422)

    def get_room_state(self, actor):
        with self.lock:
            now = self.clock()
            present = self._present(now)
            me = self.people.get(actor['id'], dict(actor, eligible=True))
            round_ = deepcopy(self.round)
            if round_:
                for key in ('patron_events', 'npc_next_at', 'npc_attempts', 'npc_limits', 'npc_chances', 'karr_chance', 'karr_pending', 'dialogue_next_at', 'dialogue_count',
                            'reply_pending', 'idle_spoken', 'idle_indices_spoken',
                            'bid_reaction_pending', 'bid_reaction_done'):
                    round_.pop(key, None)
            state = dict(simulation=True, server_time=now, generation=self.generation,
                         revision=self.revision, phase=self.phase, deadline=self.deadline,
                         paused=self.paused, empty_deadline=self.empty_deadline, round=round_,
                         result=deepcopy(self.round['result']) if self.round else None,
                         settings=self.settings.copy(), settings_revision=self.settings_revision,
                         me={k: me[k] for k in ('id', 'name', 'balance', 'eligible', 'is_admin')},
                         roster=[], juice=self.juice.copy(), bids=deepcopy(self.bids[-10:]),
                         stage_clutter=deepcopy(self.clutter_previous + self.clutter_current),
                         appearance_seed=self.appearance_seed)
            state['patron'] = deepcopy(self.round.get('patron_events', {}).get(actor['id'])) if self.round else None
            for person in self.people.values():
                row = {k: person[k] for k in ('id', 'name', 'kind', 'seat')}
                row.update(race=person.get('race'), present=person['kind'] == 'npc' or person['id'] in present,
                           leading=bool(self.round and self.round['leader'] and
                                        self.round['leader']['id'] == person['id']))
                if actor['is_admin']:
                    row.update(balance=person['balance'], eligible=person['eligible'])
                state['roster'].append(row)
            if actor['is_admin']:
                state['admin'] = dict(pending_actions=deepcopy(self.pending[-30:]),
                                     adjustments=deepcopy(self.adjustments[-10:]),
                                     settlement_fault=self.settlement_fault)
            return state

    def get_loot_notice(self, actor):
        with self.lock:
            return dict(actor_id=actor['id'], scope=self.deed_namespace,
                        latest=max((result['round_id'] for result in self.results
                                    if result['winner_id'] == actor['id'] and result['outcome'] == 'sold'), default=0))

    def get_winnings(self, actor):
        with self.lock:
            return [deepcopy(result) for result in self.results
                    if result['winner_id'] == actor['id']][-100:]

    def owned_image(self, actor, round_id):
        with self.lock:
            result = next((r for r in self.results if r['round_id'] == round_id
                           and r['winner_id'] == actor['id'] and r['outcome'] == 'sold'), None)
            if not result:
                raise AuctionError('not_owned', 'No owned image exists for that round.', 404)
            return deepcopy(result['item'])

    def owned_deed(self, actor, round_id):
        with self.lock:
            result = next((r for r in self.results if r['round_id'] == round_id
                           and r['winner_id'] == actor['id'] and r['outcome'] == 'sold'
                           and r.get('deed_id') and r['item'].get('deed')), None)
            if not result:
                raise AuctionError('not_owned', 'No owned deed exists for that round.', 404)
            return deepcopy(result)
