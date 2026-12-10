from concurrent.futures import ThreadPoolExecutor

from auction_sql_fixture import SqlAuctionCase
from gruk.auction import class_bonus, sql_backend as backend
from gruk.database.connection import get_connection


class ClassBonusTests(SqlAuctionCase):
    def test_present_customers_get_one_bonus_without_refunding_spending(self):
        self.sql('UPDATE auction_participant SET balance=35 WHERE eventId=? AND customerId=?',
                 self.event, int(self.alice['id'].split(':')[1]))
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'demo_mode': True},
            settings_revision=state['settings_revision']))
        self.presence(self.alice); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 235)
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 200)
        self.assertEqual(backend.get_room_state(self.bob)['me']['balance'], 100)
        self.presence(self.bob); self.presence(self.admin); backend.tick()
        self.assertEqual(backend.get_room_state(self.bob)['me']['balance'], 300)
        self.assertEqual(backend.get_room_state(self.admin)['me']['balance'], 100)
        self.sql('UPDATE auction_participant SET balance=20 WHERE eventId=? AND customerId=?',
                 self.event, int(self.alice['id'].split(':')[1]))
        for enabled in (False, True):
            state = backend.get_room_state(self.admin)
            backend.perform_action(self.admin, self.payload('settings', settings={'demo_mode': enabled},
                settings_revision=state['settings_revision']))
            backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 20)
        backend.perform_action(self.admin, self.payload('reset_room'))
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 20)
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 200)

    def test_simultaneous_grants_charge_once_and_rollback_keeps_bonus_available(self):
        customer = int(self.alice['id'].split(':')[1])
        with self.assertRaises(RuntimeError):
            with get_connection() as connection:
                class_bonus.grant(connection.cursor(), self.event, customer=customer)
                raise RuntimeError('rollback')
        self.assertEqual(self.sql('SELECT balance,classDemoBonus FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, customer), [(100, 0)])
        def grant(_):
            with get_connection() as connection:
                class_bonus.grant(connection.cursor(), self.event, customer=customer)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(grant, range(16)))
        self.assertEqual(self.sql('SELECT startingEars,balance,classDemoBonus FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, customer), [(100, 300, 200)])

    def test_balance_ceiling_defers_bonus_without_blocking_or_losing_it(self):
        customer = int(self.alice['id'].split(':')[1])
        self.sql('UPDATE auction_participant SET balance=1000000 WHERE eventId=? AND customerId=?', self.event, customer)
        with get_connection() as connection:
            class_bonus.grant(connection.cursor(), self.event, customer=customer)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 1000000)
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 0)
        self.sql('UPDATE auction_participant SET balance=999800 WHERE eventId=? AND customerId=?', self.event, customer)
        with get_connection() as connection:
            class_bonus.grant(connection.cursor(), self.event, customer=customer)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 1000000)
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 200)

    def test_existing_double_allowance_receives_only_missing_difference_once(self):
        customer = int(self.alice['id'].split(':')[1])
        self.sql('UPDATE auction_participant SET balance=17,classDemoBonus=startingEars WHERE eventId=? AND customerId=?',
                 self.event, customer)
        def grant(_):
            with get_connection() as connection:
                class_bonus.grant(connection.cursor(), self.event, customer=customer)
        with self.assertRaises(RuntimeError):
            with get_connection() as connection:
                class_bonus.grant(connection.cursor(), self.event, customer=customer)
                raise RuntimeError('rollback')
        self.assertEqual(self.sql('SELECT balance,classDemoBonus FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, customer), [(17, 100)])
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(grant, range(16)))
        self.assertEqual(self.sql('SELECT balance,classDemoBonus FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, customer), [(117, 200)])

    def test_existing_bonus_top_up_obeys_balance_ceiling_and_preserves_winnings(self):
        customer = int(self.alice['id'].split(':')[1])
        self.sql('UPDATE auction_participant SET balance=999901,classDemoBonus=startingEars WHERE eventId=? AND customerId=?',
                 self.event, customer)
        with get_connection() as connection:
            self.assertFalse(class_bonus.grant(connection.cursor(), self.event, customer=customer))
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 100)
        self.sql('UPDATE auction_participant SET balance=999900 WHERE eventId=? AND customerId=?', self.event, customer)
        with get_connection() as connection:
            self.assertTrue(class_bonus.grant(connection.cursor(), self.event, customer=customer))
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 1000000)
        self.assertEqual(backend.get_room_state(self.alice)['me']['class_demo_bonus'], 200)
