from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from flask import session
from app import app
from gruk.security.guests import choices, register_guest, claim_guest
from gruk.security.registration import RegistrationError
from gruk.routes.validate_login import authenticate
from support import DatabaseTest, read_rows, TrackedConnection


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
            self.assertEqual(self.choose(other,'name',mode='guest',choice=token).status_code,422)
        with other.session_transaction() as state:
            self.assertNotIn('customer_id',state)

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
        def claim(_):
            try:
                return claim_guest(identity,'club','club')[0]
            except RegistrationError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(claim,range(4)))
        self.assertEqual(results.count(identity),1)
        self.assertEqual(read_rows('SELECT authVersion FROM customer WHERE customerId=?',[identity]),[(2,)])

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

    def test_35_guest_browsers_share_network_keep_individual_ownership_and_claim(self):
        with patch.dict(app.config,RATE_LIMIT_ENABLED=True):
            def visit(number):
                browser = app.test_client()
                browser.environ_base['REMOTE_ADDR'] = '198.51.100.211'
                identity, offer, reply = self.join(browser,number % 6)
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
