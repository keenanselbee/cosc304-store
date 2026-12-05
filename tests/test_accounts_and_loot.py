"""Account ownership, concurrent registration/entry and protected artwork previews."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4
from app import app
from gruk.database.connection import get_connection
from gruk.database.auction import join_event
from gruk.security.registration import register_customer, RegistrationError
from gruk.security.passwords import verify_password
from gruk.deployment import grant_runtime_permissions
from support import DatabaseTest, read_rows, TrackedConnection


class AccountsAndLootTests(DatabaseTest):
    def choose(self, action, client=None, **values):
        client = client or self.client
        with client.session_transaction() as state:
            token = state['auction_csrf']
        response = client.post('/auction/entry', json={'action': action, **values}, headers={'X-CSRF-Token': token})
        return response

    def entrance(self, client=None, count='dozens'):
        client = client or self.client
        client.get('/')
        self.choose('start', client)
        self.choose('elf', client, answer='no')
        return self.choose('count', client, answer=count)

    def register(self, name=None, password='club', client=None):
        client = client or self.client
        name = name or 'Visitor ' + self.token
        client.get('/register')
        with client.session_transaction() as state:
            token = state['csrf_token']
        result = client.post('/register', data={'csrf_token': token,'username':name,'password':password,'isAdmin':'1'})
        if result.status_code == 303:
            with client.session_transaction() as state:
                self.customer_ids.append(state['customer_id'])
        return result

    def test_registration_role_password_and_case_insensitive_uniqueness(self):
        name = 'Visitor ' + self.token
        self.assertEqual(self.register(name).status_code, 303)
        row = read_rows('SELECT password,isAdmin,address FROM customer WHERE userid=?',[name])[0]
        self.assertTrue(verify_password(row[0], 'club'))
        self.assertEqual(row[1:], (False,None))
        self.assertEqual(self.client.get('/admin').status_code,403)
        other = app.test_client()
        self.assertEqual(self.register(name.upper(),client=other).status_code,422)
        self.assertEqual(self.post_login(name.upper(),'club',other).status_code,302)
        self.assertEqual(other.get('/listorder').status_code,200)

    def test_registration_requires_csrf_bounds_and_appropriate_name(self):
        self.assertEqual(self.client.post('/register',data={'username':'someone','password':'club'}).status_code,403)
        for name, password in [('A','club'),('fackface','club'),('Valid','abc'),('Valid','x'*129)]:
            self.assertEqual(self.register(name,password).status_code,422)

    def test_concurrent_registration_has_one_owner(self):
        name = 'Race ' + self.token
        def attempt(_):
            try:
                return register_customer(name,'club')[0]
            except RegistrationError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = [value for value in pool.map(attempt,range(4)) if value]
        self.customer_ids.extend(ids)
        self.assertEqual(len(ids),1)

    def test_popup_registration_resumes_and_signed_in_skips_name(self):
        self.assertEqual(self.entrance().json['stage'],'name')
        result = self.choose('name',name='Popup '+self.token,password='club')
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json['stage'],'accepted')
        with self.client.session_transaction() as state:
            self.customer_ids.append(state['customer_id'])
            self.assertNotIn('auction_guest',state)
        self.assertEqual(self.client.get('/auction').status_code,200)
        self.login_client()
        self.assertEqual(self.entrance().json['stage'],'accepted')

    def test_popup_login_resumes_existing_account(self):
        name = read_rows('SELECT userid FROM customer WHERE customerId=?',[self.customer_id])[0][0]
        self.entrance()
        self.assertEqual(self.choose('name',mode='login',name=name,password='wrong').status_code,422)
        result = self.choose('name',mode='login',name=name,password=self.password)
        self.assertEqual(result.json['stage'],'accepted')
        self.assertEqual(result.json['name'],name)

    def test_admin_hosts_as_gruk_without_changing_participation(self):
        self.login_client()
        welcome = 'Gruk knows Gruk. No questions. Come around back.'
        entry = self.entrance().json
        self.assertEqual(entry['speech'], welcome)
        self.assertEqual(entry['starting_ears'], 56723)
        before = read_rows('SELECT * FROM auction_participant WHERE customerId=?', [self.customer_id])
        page = self.client.get('/auction').text
        self.assertIn('data-auction-host="true"', page)
        self.assertIn('class="audience-name auction-host-name">Gruk</span>', page)
        returning = self.choose('start').json
        self.assertEqual(returning['speech'], welcome)
        self.assertTrue(returning['enter'])
        # A changed SQL role applies immediately, even to the same signed session.
        connection = get_connection()
        try:
            connection.execute('UPDATE customer SET isAdmin=0 WHERE customerId=?', self.customer_id)
            connection.commit()
        finally:
            connection.close()
        page = self.client.get('/auction').text
        self.assertIn('data-auction-host="false"', page)
        self.assertNotIn('auction-host-name', page)
        self.assertEqual(self.choose('start').json['speech'], 'Gruk remembers you. Come around back.')
        self.assertEqual(read_rows('SELECT * FROM auction_participant WHERE customerId=?', [self.customer_id]), before)

    def test_customer_keeps_personal_welcome_and_audience_identity(self):
        customer = self.create_customer()
        name, _ = self.login_client(customer)
        reply = self.entrance().json
        self.assertEqual(reply['speech'], f'Hmm. {name}. You look a trustable sort. Come around back.')
        page = self.client.get('/auction').text
        self.assertIn('data-auction-host="false"', page)
        self.assertIn(f'data-guest-name="{name}"', page)
        self.assertNotIn('auction-host-name', page)

    def test_returning_customer_enters_automatically_without_new_allowance(self):
        customer = self.create_customer()
        self.login_client(customer)
        self.assertTrue(self.entrance().json['enter'])
        before = read_rows('SELECT * FROM auction_participant WHERE customerId=?', [customer])
        self.client.get('/')
        returning = self.choose('start').json
        self.assertEqual(returning['speech'], 'Gruk remembers you. Come around back.')
        self.assertTrue(returning['enter'])
        self.assertEqual(self.client.get('/auction').status_code, 200)
        self.assertEqual(read_rows('SELECT * FROM auction_participant WHERE customerId=?', [customer]), before)

    def test_allowance_is_once_per_event_even_with_concurrent_entry(self):
        user = {'id':self.customer_id,'username':'Concurrent','is_admin':False}
        def enter(_):
            with app.test_request_context('/'):
                return join_event('hundreds')['starting_ears']
        with patch('gruk.database.auction.current_user',return_value=user), ThreadPoolExecutor(max_workers=8) as pool:
            amounts = list(pool.map(enter,range(12)))
        self.assertEqual(len(set(amounts)),1)
        self.assertTrue(200 <= amounts[0] <= 400)
        self.assertEqual(read_rows('SELECT COUNT(*) FROM auction_participant WHERE customerId=?',[self.customer_id]),[(1,)])

    def test_ranges_use_inclusive_limits(self):
        self.login_client(self.create_customer())
        with self.client.session_transaction() as state:
            customer_id = state['customer_id']
        for count,low,high in [('dozens',40,60),('hundreds',200,400),('lost-count',400,1000)]:
            for offset,expected in [(0,low),(high-low,high)]:
                connection=get_connection()
                connection.execute('DELETE FROM auction_participant WHERE customerId=?',customer_id)
                connection.commit(); connection.close()
                with patch('gruk.database.auction.secrets.randbelow',return_value=offset):
                    result=self.entrance(count=count)
                self.assertEqual(result.json['starting_ears'],expected)

    def test_admin_allowance_is_not_replenished_by_rejoining(self):
        self.login_client()
        self.entrance()
        connection = get_connection()
        try:
            connection.execute('UPDATE auction_participant SET balance=56000 WHERE customerId=?', self.customer_id)
            connection.commit()
        finally:
            connection.close()
        user = {'id':self.customer_id, 'username':'gruk', 'is_admin':True}
        with app.test_request_context('/'), patch('gruk.database.auction.current_user', return_value=user):
            self.assertEqual(join_event('lost-count')['balance'], 56000)
        self.assertEqual(read_rows('SELECT startingEars,balance FROM auction_participant WHERE customerId=?',
                                  [self.customer_id]), [(56723, 56000)])

    def test_reset_logout_and_account_switch_do_not_transfer_or_refill(self):
        self.login_client()
        amount = self.entrance().json['starting_ears']
        self.client.get('/')
        with self.client.session_transaction() as state:
            tools_token=state['tools_csrf']
        self.client.post('/tools/reset-gruk',data={'csrf_token':tools_token})
        self.assertEqual(self.client.get('/auction').status_code,200)
        self.assertEqual(self.client.post('/auction/entry',json={'action':'start'},headers={'X-CSRF-Token':'old'}).status_code,403)
        self.assertEqual(self.post_form('/logout').status_code,302)
        self.assertEqual(self.client.get('/auction').status_code,302)
        other_id=self.create_customer()
        self.login_client(other_id)
        self.assertEqual(self.client.get('/auction').status_code,302)
        self.login_client()
        self.assertEqual(self.client.get('/auction').status_code,200)
        self.assertEqual(read_rows('SELECT startingEars FROM auction_participant WHERE customerId=?',[self.customer_id]),[(amount,)])

    def test_legacy_guest_cookie_never_grants_access(self):
        with self.client.session_transaction() as state:
            state['auction_guest']={'id':'old','name':'Gruk','starting_ears':9999}
        self.assertEqual(self.client.get('/auction').status_code,302)

    def test_preview_ownership_safe_paths_and_retired_download(self):
        self.authenticate_session()
        self.create_order([(1,1,Decimal('40'))])
        page=self.client.get('/listorder')
        self.assertIn('Loot',page.text)
        self.assertNotIn('Download image',page.text)
        self.assertIn('class="loot-thumbnail"',page.text)
        self.assertIn('Auction winnings',page.text)
        self.assertEqual(self.client.get('/loot/items/1/download').status_code,410)
        result=self.client.get('/loot/items/1/image')
        self.assertEqual(result.status_code,200)
        self.assertTrue(result.data.startswith(b'\x89PNG'))
        self.assertIn('inline;',result.headers['Content-Disposition'])
        self.assertEqual(result.headers['Cache-Control'],'private, no-store')
        other_id=self.create_customer()
        self.login_client(other_id)
        self.assertEqual(self.client.get('/loot/items/1/image').status_code,404)
        self.login_client()
        product_id,_,_=self.create_product('unsafe',Decimal('1'))
        self.create_order([(product_id,1,Decimal('1'))])
        connection=get_connection()
        connection.execute('UPDATE product SET productImageURL=? WHERE productId=?','images/../../.env',product_id)
        connection.commit(); connection.close()
        self.assertEqual(self.client.get(f'/loot/items/{product_id}/image').status_code,404)

    def test_new_customer_can_supply_shipping_at_checkout(self):
        self.register()
        self.assertIn('Shipping details',self.client.get('/checkout').text)
        self.assertEqual(self.post_form('/checkout/address',{'address':'1 Demo Lane','city':'Demo','state':'BC','postalCode':'V1V 1V1','country':'Canada'}).status_code,303)
        self.assertIn('Place Order',self.client.get('/checkout').text)

    def test_retired_grog_cannot_login(self):
        self.assertEqual(self.post_login('grog','ale').location,'/login')

    def test_registration_and_allowance_roll_back_on_failed_commit(self):
        connection=TrackedConnection([], 'customer', fail_commit=True)
        with patch('gruk.security.registration.get_connection',return_value=connection):
            with self.assertRaises(RuntimeError):
                register_customer('Rollback '+self.token,'club')
        self.assertTrue(connection.rolled_back and connection.closed)
        self.assertEqual(read_rows('SELECT customerId FROM customer WHERE userid=?',['Rollback '+self.token]),[])
        connection=TrackedConnection([], 'auction_participant', fail_commit=True)
        user={'id':self.customer_id,'username':'Rollback','is_admin':False}
        with app.test_request_context('/'), patch('gruk.database.auction.current_user',return_value=user), \
                patch('gruk.database.auction.get_connection',return_value=connection):
            with self.assertRaises(RuntimeError):
                join_event('dozens')
        self.assertTrue(connection.rolled_back and connection.closed)
        self.assertEqual(read_rows('SELECT customerId FROM auction_participant WHERE customerId=?',[self.customer_id]),[])

    def test_runtime_sql_permissions_support_registration_entry_and_shipping(self):
        connection=get_connection()
        connection.execute("IF USER_ID('gruk_app') IS NULL CREATE USER gruk_app WITHOUT LOGIN")
        grant_runtime_permissions(connection.cursor())
        connection.commit(); connection.close()
        class RestrictedConnection:
            # This fixture impersonates a database user on an admin connection.
            # Real production connects as gruk_app. Undo fixture impersonation
            # before returning its underlying session to unixODBC's pool.
            def __init__(self, connection):
                self.connection = connection

            def __getattr__(self, name):
                return getattr(self.connection, name)

            def close(self):
                try:
                    self.connection.rollback()
                    self.connection.execute('REVERT')
                    self.connection.commit()
                finally:
                    self.connection.close()

        def restricted_connection(*args,**kwargs):
            connection=get_connection(*args,**kwargs)
            connection.execute("EXECUTE AS USER='gruk_app'")
            return RestrictedConnection(connection)
        with patch('gruk.security.registration.get_connection',side_effect=restricted_connection), \
                patch('gruk.database.auction.get_connection',side_effect=restricted_connection), \
                patch('gruk.routes.checkout.get_connection',side_effect=restricted_connection):
            self.assertEqual(self.register('Runtime '+self.token).status_code,303)
            result=self.entrance()
            self.assertEqual(result.json['stage'],'accepted',result.text)
            self.assertEqual(self.post_form('/checkout/address',{'address':'Test','city':'Test','state':'BC','postalCode':'Test','country':'Test'}).status_code,303)
        connection=restricted_connection()
        try:
            rights=connection.execute("SELECT HAS_PERMS_BY_NAME('dbo.customer','OBJECT','UPDATE','isAdmin','COLUMN'),HAS_PERMS_BY_NAME('dbo.auction_participant','OBJECT','DELETE')").fetchone()
            self.assertEqual(tuple(rights),(0,0))
        finally:
            connection.close()
