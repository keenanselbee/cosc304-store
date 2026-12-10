from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json
from unittest.mock import patch
from flask import session
from app import app
from gruk.security.guests import choices, register_guest, claim_guest, generated_name, signer, RACES
from gruk.security.registration import RegistrationError
from gruk.security.passwords import hash_password
from gruk.routes.validate_login import authenticate
from support import DatabaseTest, read_rows, TrackedConnection
from gruk.database.connection import get_connection


class QuickAccountTests(DatabaseTest):
    def choose(self, browser, action, **values):
        with browser.session_transaction() as state:
            csrf = state['auction_csrf']
        return browser.post('/auction/entry', json=dict(action=action, **values), headers={'X-CSRF-Token': csrf})

    def offers(self, browser):
        browser.get('/')
        self.choose(browser, 'start')
        self.choose(browser, 'elf', answer='no')
        return self.choose(browser, 'count', answer='hundreds').json['choices']

    def join(self, browser=None, race=0):
        browser = browser or self.client
        offer = self.offers(browser)[race]
        for _ in range(4):
            response = self.choose(browser, 'name', mode='guest', choice=offer['token'])
            if response.status_code == 200:
                break
            offer = self.choose(browser, 'suggest').json['choices'][race]
        self.assertEqual(response.status_code, 200, response.text)
        with browser.session_transaction() as state:
            identity = state['customer_id']
        self.customer_ids.append(identity)
        return identity, offer, response.json

    def test_guest_claim_preserves_identity_and_allowance_and_requires_owned_session(self):
        identity, offer, reply = self.join()
        before = read_rows('SELECT startingEars,balance FROM auction_participant WHERE customerId=?', [identity])
        self.assertIsNone(authenticate(offer['name'], 'club'))
        self.assertEqual(self.client.get('/admin').status_code, 403)
        self.assertEqual(self.client.post('/customer/keep', data={'password':'club','confirmation':'club'}).status_code,403)
        self.assertEqual(self.post_form('/customer/keep', {'password':'club','confirmation':'different'}).status_code,422)
        self.assertEqual(self.post_form('/customer/keep', {'password':'club','confirmation':'club','customer_id':self.customer_id}).status_code,303)
        with self.client.session_transaction() as state:
            self.assertEqual(state['customer_id'],identity)
        self.assertEqual(authenticate(offer['name'],'club')[0],identity)
        self.assertEqual(read_rows('SELECT isGuest,characterRace,guestKey FROM customer WHERE customerId=?',[identity]),[(False,offer['race'],None)])
        self.assertEqual(read_rows('SELECT startingEars,balance FROM auction_participant WHERE customerId=?',[identity]),before)
        self.client.get('/')  # A fresh shop document issues the rotated entrance token.
        self.assertEqual(self.choose(self.client,'start').json['starting_ears'],reply['starting_ears'])

    def test_offers_are_browser_bound_and_tampering_is_rejected(self):
        offer = self.offers(self.client)[0]
        other = app.test_client(); self.offers(other)
        for token in (offer['token'], offer['token']+'x', None):
            rejected = self.choose(other,'name',mode='guest',choice=token)
            self.assertEqual(rejected.status_code,422)
            self.assertNotIn('choices', rejected.json)
            self.assertNotIn('code', rejected.json)
        with other.session_transaction() as state:
            self.assertNotIn('customer_id',state)

    def test_shared_unclaimed_placeholder_cannot_authenticate_or_merge_customers(self):
        # Even knowing the placeholder's test-only plaintext cannot log in a guest.
        placeholder = hash_password('known-placeholder-for-this-test')
        with patch('gruk.security.guests._UNCLAIMED_PASSWORD_HASH', placeholder), \
                patch('gruk.security.guests.hash_password', side_effect=AssertionError('Signup must not hash')):
            first, offer, _ = self.join()
            second, other_offer, _ = self.join(app.test_client(), race=1)
        self.assertNotEqual(first, second)
        self.assertEqual(read_rows('SELECT password FROM customer WHERE customerId IN (?,?)', [first,second]),
                         [(placeholder,), (placeholder,)])
        for name in (offer['name'], other_offer['name']):
            self.assertIsNone(authenticate(name, 'known-placeholder-for-this-test'))
        self.assertEqual(claim_guest(first, 'owned-password', 'owned-password')[0], first)
        claimed = read_rows('SELECT password FROM customer WHERE customerId=?', [first])[0][0]
        self.assertTrue(claimed.startswith('$argon2id$v=19$m=65536,t=3,p=4$'))
        self.assertNotEqual(claimed, placeholder)
        self.assertEqual(authenticate(offer['name'], 'owned-password')[0], first)
        self.assertIsNone(authenticate(other_offer['name'], 'owned-password'))
        self.assertEqual(read_rows('SELECT isGuest,password FROM customer WHERE customerId=?', [second]),
                         [(True, placeholder)])

    def test_signup_retries_create_one_customer_and_claim_is_atomic(self):
        with app.test_request_context('/'):
            offer = choices()[0]; nonce = session['quick_signup']
        def signup(_):
            with app.test_request_context('/'):
                session['quick_signup'] = nonce
                return register_guest(offer['token'])[0]
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = set(pool.map(signup,range(4)))
        self.customer_ids.extend(ids); self.assertEqual(len(ids),1)
        identity = ids.pop()
        with patch('gruk.security.guests.hash_password') as hashing:
            self.assertEqual(signup(None), identity)
            hashing.assert_not_called()
        def claim(_):
            try:
                return claim_guest(identity,'club','club')[0]
            except RegistrationError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(claim,range(4)))
        self.assertEqual(results.count(identity),1)
        self.assertEqual(read_rows('SELECT authVersion FROM customer WHERE customerId=?',[identity]),[(2,)])

    def test_known_name_conflict_never_hashes_or_recovers_another_account(self):
        identity, offer, _ = self.join()
        with app.test_request_context('/'):
            session['quick_signup'] = 'another-browser'
            token = signer().dumps(dict(nonce='another-browser', name=offer['name'], race=offer['race']))
            with patch('gruk.security.guests.hash_password') as hashing:
                with self.assertRaisesRegex(RegistrationError, 'name was just taken'):
                    register_guest(token)
                hashing.assert_not_called()
        self.assertEqual(read_rows('SELECT COUNT(*) FROM customer WHERE userid=?',[offer['name']]),[(1,)])
        self.assertEqual(read_rows('SELECT isGuest FROM customer WHERE customerId=?',[identity]),[(True,)])

    def test_concurrent_name_collision_offers_owned_recovery_without_merging_accounts(self):
        browsers = [app.test_client(), app.test_client()]
        names = [f'Race {self.token} {i}' for i in range(6)]
        # Distinct signed visits deliberately receive the same unreserved names.
        with patch('gruk.security.guests.generated_name', side_effect=names * 2):
            offers = [self.offers(browser)[2] for browser in browsers]
        self.assertEqual(offers[0]['name'], offers[1]['name'])
        barrier = Barrier(2)
        def submit(index):
            barrier.wait(timeout=10)
            return self.choose(browsers[index], 'name', mode='guest', choice=offers[index]['token'])
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(submit, range(2)))
        for browser in browsers:
            with browser.session_transaction() as state:
                if 'customer_id' in state:
                    self.customer_ids.append(state['customer_id'])
        self.assertEqual(sorted(reply.status_code for reply in replies), [200, 422])
        winner = next(i for i, reply in enumerate(replies) if reply.status_code == 200)
        loser = 1 - winner
        with browsers[winner].session_transaction() as state:
            first_id = state['customer_id']
        before = read_rows('SELECT startingEars,balance FROM auction_participant WHERE customerId=?', [first_id])
        rejected = replies[loser].json
        self.assertEqual(rejected.get('code'), 'quick_name_taken')
        self.assertEqual(rejected['preferred_race'], offers[loser]['race'])
        self.assertEqual(len(rejected['choices']), 6)
        self.assertNotIn(offers[winner]['name'], [offer['name'] for offer in rejected['choices']])
        with browsers[loser].session_transaction() as state:
            self.assertNotIn('customer_id', state)
            self.assertEqual(state['auction_stage'], 'name')
            self.assertEqual(state['auction_count'], 'hundreds')
        replacement = next(offer for offer in rejected['choices'] if offer['race'] == rejected['preferred_race'])
        stranger = app.test_client(); self.offers(stranger)
        self.assertEqual(self.choose(stranger, 'name', mode='guest', choice=replacement['token']).status_code, 422)
        recovered = self.choose(browsers[loser], 'name', mode='guest', choice=replacement['token'])
        self.assertEqual(recovered.status_code, 200, recovered.text)
        with browsers[loser].session_transaction() as state:
            second_id = state['customer_id']
        self.customer_ids.append(second_id)
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(recovered.json['name'], replacement['name'])
        self.assertEqual(read_rows('SELECT characterRace FROM customer WHERE customerId=?', [second_id]), [(offers[loser]['race'],)])
        self.assertEqual(read_rows('SELECT COUNT(*) FROM customer WHERE userid=?', [offers[winner]['name']]), [(1,)])
        self.assertEqual(read_rows('SELECT startingEars,balance FROM auction_participant WHERE customerId=?', [first_id]), before)
        self.assertEqual(self.choose(browsers[loser], 'start').json['starting_ears'], recovered.json['starting_ears'])

    def test_collision_keeps_manual_recovery_when_fresh_generation_is_exhausted(self):
        _, offer, _ = self.join()
        other = app.test_client(); self.offers(other)
        with other.session_transaction() as state:
            nonce = state['quick_signup']
        with app.app_context():
            token = signer().dumps(dict(nonce=nonce, name=offer['name'], race=offer['race']))
        with patch('gruk.routes.auction.choices', side_effect=RegistrationError('No fresh names')):
            reply = self.choose(other, 'name', mode='guest', choice=token)
        self.assertEqual(reply.status_code, 422)
        self.assertEqual(reply.json['code'], 'quick_name_taken')
        self.assertEqual(reply.json['choices'], [])
        self.assertIn('Roll new names', reply.json['field_error'])
        with other.session_transaction() as state:
            self.assertNotIn('customer_id', state)
        self.assertEqual(len(self.choose(other, 'suggest').json['choices']), 6)

    def test_offers_skip_existing_names_without_reserving_accounts(self):
        taken = read_rows('SELECT userid FROM customer WHERE customerId=?',[self.customer_id])[0][0]
        before = read_rows('SELECT COUNT(*) FROM customer')
        candidates = [taken] + [f'Offer {self.token} {i}' for i in range(6)]
        with app.test_request_context('/'):
            with patch('gruk.security.guests.generated_name',side_effect=candidates):
                offered = choices()
            self.assertEqual([offer['race'] for offer in offered],list(RACES))
            self.assertNotIn(taken,[offer['name'] for offer in offered])
            for offer in offered:
                decoded = signer().loads(offer['token'])
                self.assertEqual(decoded['nonce'],session['quick_signup'])
                self.assertEqual(decoded['name'],offer['name'])
        self.assertEqual(read_rows('SELECT COUNT(*) FROM customer'),before)

    def test_name_generation_is_bounded_when_every_candidate_is_rejected(self):
        with patch('gruk.security.guests.validate_name',return_value=('',None,True)) as validate:
            with self.assertRaises(RegistrationError):
                generated_name('goblin',set())
            self.assertEqual(validate.call_count,64)

    def test_claim_failure_rolls_back_and_logout_warns_then_revokes_guest(self):
        identity, _, _ = self.join()
        connection = TrackedConnection([], 'customer', fail_commit=True)
        with patch('gruk.security.guests.get_connection',return_value=connection):
            with self.assertRaises(RuntimeError):
                claim_guest(identity,'club','club')
        self.assertTrue(connection.rolled_back)
        self.assertEqual(read_rows('SELECT isGuest FROM customer WHERE customerId=?',[identity]),[(True,)])
        self.assertIn('Leave this quick account?',self.post_form('/logout').text)
        self.assertEqual(self.client.get('/auction').status_code,200)
        self.assertEqual(self.post_form('/logout',{'discard':'yes'}).status_code,302)
        self.assertEqual(self.client.get('/auction').status_code,302)
        self.assertEqual(read_rows('SELECT guestKey,authVersion FROM customer WHERE customerId=?',[identity]),[(None,2)])

    def set_class_mode(self, *, queued=False, active=False):
        with get_connection() as connection:
            row = connection.execute('SELECT eventId,settings,presentationState FROM auction_room WHERE eventId=(SELECT eventId FROM auction_event WHERE isOpen=1)').fetchone()
            settings = json.loads(row[1]); settings['demo_mode'] = active
            presentation = json.loads(row[2] or '{}'); presentation['class_demo_queued'] = queued
            connection.execute('UPDATE auction_room SET settings=?,presentationState=? WHERE eventId=?',
                               json.dumps(settings), json.dumps(presentation), row[0])
        def restore():
            with get_connection() as connection:
                connection.execute('UPDATE auction_room SET settings=?,presentationState=? WHERE eventId=?', row[1], row[2], row[0])
        self.addCleanup(restore)

    def test_running_demo_triples_quick_allowance_and_reentry_does_not_refund_spending(self):
        self.set_class_mode(active=True)
        identity, _, reply = self.join()
        base, bonus, balance = read_rows('SELECT startingEars,classDemoBonus,balance FROM auction_participant WHERE customerId=?', [identity])[0]
        self.assertEqual((bonus, balance, reply['starting_ears'], reply['balance']), (base * 2, base * 3, base * 3, base * 3))
        with get_connection() as connection:
            connection.execute('UPDATE auction_participant SET balance=balance-25 WHERE customerId=?', identity)
        again = self.choose(self.client, 'start').json
        self.assertEqual(again['balance'], base * 3 - 25)
        self.assertEqual(again['class_demo_bonus'], base * 2)

    def test_existing_double_allowance_is_topped_up_only_in_queued_or_active_demo(self):
        identity, _, reply = self.join()
        base = reply['starting_ears']
        with get_connection() as connection:
            connection.execute('UPDATE auction_participant SET balance=17,classDemoBonus=startingEars WHERE customerId=?', identity)
        self.assertEqual(self.choose(self.client, 'start').json['balance'], 17)
        self.set_class_mode(queued=True)
        again = self.choose(self.client, 'start').json
        self.assertEqual((again['balance'], again['starting_ears'], again['class_demo_bonus']),
                         (17 + base, base * 3, base * 2))
        self.assertEqual(self.choose(self.client, 'start').json['balance'], 17 + base)

    def test_35_queued_demo_guests_get_owned_bonus_once_through_claim_and_reconnect(self):
        self.set_class_mode(queued=True)
        self.shared_guest_visits(expect_bonus=True)

    def test_35_guest_browsers_share_network_keep_individual_ownership_and_claim(self):
        self.shared_guest_visits()

    def shared_guest_visits(self, expect_bonus=False):
        with patch.dict(app.config,RATE_LIMIT_ENABLED=True):
            def visit(number):
                browser = app.test_client()
                # Each scenario represents its own shared classroom network.
                browser.environ_base['REMOTE_ADDR'] = '198.51.100.212' if expect_bonus else '198.51.100.211'
                identity, offer, reply = self.join(browser,number % 6)
                base, bonus, balance = read_rows('SELECT startingEars,classDemoBonus,balance FROM auction_participant WHERE customerId=?', [identity])[0]
                self.assertEqual(bonus, base * 2 if expect_bonus else 0)
                self.assertEqual(reply['starting_ears'], base + bonus)
                self.assertEqual(balance, base + bonus)
                self.assertEqual(browser.get('/auction').status_code,200)
                self.assertEqual(browser.get('/admin').status_code,403)
                self.assertEqual(self.choose(browser,'start').json['starting_ears'],reply['starting_ears'])
                browser.get('/customer/keep')
                with browser.session_transaction() as state:
                    csrf=state['csrf_token']
                response=browser.post('/customer/keep',data={'csrf_token':csrf,'password':'club','confirmation':'club'})
                self.assertEqual(response.status_code,303,response.text)
                reconnect=app.test_client()
                self.post_login(offer['name'],'club',reconnect)
                with reconnect.session_transaction() as state:
                    self.assertEqual(state['customer_id'],identity)
                return identity
            with ThreadPoolExecutor(max_workers=8) as pool:
                identities=set(pool.map(visit,range(35)))
            self.assertEqual(len(identities),35)
