"""Session-only auction entry checks. No database reads or writes are needed."""

import unittest
from flask import session
from app import app
from gruk.routes.auction import prepare_shop_visit, validate_name


class AuctionEntryTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        with self.client.session_transaction() as state:
            state['auction_csrf'] = 'entry-test-token'
            state['auction_stage'] = 'idle'

    def choose(self, action, **values):
        return self.client.post('/auction/entry', json={'action': action, **values},
                                headers={'X-CSRF-Token': 'entry-test-token'})

    def reach_name(self):
        self.assertEqual(self.choose('start').json['stage'], 'elf')
        self.assertEqual(self.choose('elf', answer='no').json['stage'], 'count')
        self.assertEqual(self.choose('count', answer='few').json['stage'], 'name')

    def test_requires_csrf_and_ordered_dialogue(self):
        self.assertEqual(self.client.post('/auction/entry', json={'action': 'start'}).status_code, 403)
        self.assertEqual(self.client.post('/auction/entry', json={'action': 'start'},
                         headers={'X-CSRF-Token': '\u00e9'}).status_code, 403)
        self.assertEqual(self.choose('name', name='Keenan').status_code, 409)
        self.assertEqual(self.choose('count', answer='hundreds').status_code, 409)
        self.assertEqual(self.client.get('/auction').status_code, 302)

    def test_malformed_choices_cannot_unlock(self):
        self.assertEqual(self.client.post('/auction/entry', json=['start'],
                         headers={'X-CSRF-Token': 'entry-test-token'}).status_code, 400)
        self.choose('start')
        self.assertEqual(self.choose('elf', answer=['no']).status_code, 409)
        self.assertEqual(self.choose('elf', answer='maybe').status_code, 409)
        self.assertEqual(self.client.get('/auction').status_code, 302)

    def test_elf_answer_closes_until_new_shop_visit(self):
        self.choose('start')
        self.assertEqual(self.choose('elf', answer='yes').json['stage'], 'rejected')
        self.assertEqual(self.choose('start').status_code, 409)
        self.assertEqual(self.client.get('/auction').status_code, 302)
        with app.test_request_context('/'):
            session['auction_stage'] = 'rejected'
            prepare_shop_visit()
            self.assertEqual(session['auction_stage'], 'idle')
            self.assertTrue(session['auction_csrf'])

    def test_none_closes_shop(self):
        self.choose('start')
        self.choose('elf', answer='no')
        self.assertEqual(self.choose('count', answer='none').json['stage'], 'rejected')
        self.assertEqual(self.choose('name', name='Keenan').status_code, 409)

    def test_each_positive_count_reaches_name(self):
        for answer in ('few', 'dozens', 'hundreds', 'lost-count'):
            with self.subTest(answer=answer):
                self.choose('start')
                self.choose('elf', answer='no')
                self.assertEqual(self.choose('count', answer=answer).json['stage'], 'name')

    def test_ordinary_name_errors_allow_correction(self):
        self.reach_name()
        for name in ('', 'A', '12345', '<script>alert(1)</script>', 'A' * 25, None, ['Name']):
            with self.subTest(name=name):
                response = self.choose('name', name=name)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json['stage'], 'name')
        self.assertEqual(self.choose('name', name='Keenan').json['stage'], 'accepted')

    def test_prohibited_name_rejects_without_publishing(self):
        self.reach_name()
        response = self.choose('name', name='Sh1t')
        self.assertEqual(response.json['stage'], 'rejected')
        self.assertNotIn('Sh1t', response.get_data(as_text=True))
        with self.client.session_transaction() as state:
            self.assertNotIn('auction_guest', state)
        self.assertEqual(self.choose('name', name='Keenan').status_code, 409)

    def test_best_effort_filter_handles_common_obfuscation(self):
        for name in ('s.h.i.t', 'ＳＨＩＴ', 'sh\u200bit', 'shiiit', 'shіt', 'sh!t'):
            with self.subTest(variant=name):
                self.assertTrue(validate_name(name)[2])
        for name in ('Scunthorpe', 'Cassandra', "O'Neil", 'Éowyn', 'Dragonborn 7'):
            with self.subTest(allowed=name):
                self.assertEqual(validate_name(name), (name, None, False))

    def test_explicit_variants_and_compound_insults_are_blocked(self):
        for name in ('fackface', 'FACKFACE', 'f4ckface', 'fack face', 'fack-face',
                     'f.a.c.k.f.a.c.e', 'ＦＡＣＫＦＡＣＥ', 'faackfaaace',
                     'LordFackface', 'Fackface123', 'fuk', 'phuck', 'facker',
                     'fuqhead', 'shyt', 'shite', 'Sh1tFace', 'shithead',
                     'dickhead', 'cockhead', 'bitchface', 'asshat', 'arsewipe',
                     'douchebag', 'bullshit', 'bitches', 'wankers', 'shit123',
                     'Captain Fuuuckface', 'assshole'):
            with self.subTest(name=name):
                self.assertTrue(validate_name(name)[2])

    def test_short_fragments_do_not_reject_ordinary_names(self):
        for name in ('Scunthorpe', 'Cassandra', 'Cassidy', 'Hancock', 'Cockburn',
                     'Dickinson', 'Fukuda', 'Fackler', 'Ashita', 'Niger',
                     'Ashley', 'Bastian', 'Alistair', 'Éowyn', "O'Neil", 'Gruk 123'):
            with self.subTest(name=name):
                self.assertEqual(validate_name(name), (name, None, False))

    def test_fackface_rejects_at_endpoint_without_saving_identity(self):
        self.reach_name()
        response = self.choose('name', name='fackface')
        self.assertEqual(response.json['stage'], 'rejected')
        self.assertNotIn('fackface', response.get_data(as_text=True))
        with self.client.session_transaction() as state:
            self.assertNotIn('auction_guest', state)
        self.assertEqual(self.client.get('/auction').status_code, 302)

    def test_accepted_name_identifies_guest_and_unlocks_placeholder(self):
        self.reach_name()
        response = self.choose('name', name='  Keenan   the Brave  ')
        self.assertEqual(response.json['name'], 'Keenan the Brave')
        self.assertEqual(response.json['stage'], 'accepted')
        result = self.client.get('/auction')
        self.assertEqual(result.status_code, 200)
        self.assertIn('Keenan the Brave', result.get_data(as_text=True))
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        with self.client.session_transaction() as state:
            identity = dict(state['auction_guest'])
        # Repeating submission cannot replace an already accepted identity.
        self.assertEqual(self.choose('name', name='Replacement').status_code, 409)
        self.assertEqual(self.choose('start').json['stage'], 'accepted')
        with self.client.session_transaction() as state:
            self.assertEqual(state['auction_guest'], identity)
        with app.test_request_context('/'):
            session['auction_guest'] = identity
            prepare_shop_visit()
            self.assertEqual(session['auction_stage'], 'accepted')
            self.assertEqual(session['auction_guest'], identity)


if __name__ == '__main__':
    unittest.main()
