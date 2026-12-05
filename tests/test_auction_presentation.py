"""The ordinary room retains its entry guard and displays only the accepted guest."""

import unittest
from unittest.mock import patch
from app import app


class AuctionPresentationTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_presentation_does_not_bypass_entrance(self):
        for path in ('/auction', '/auction?seating=100'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertIn('/listprod', response.location)

    def test_room_uses_accepted_identity_without_preview_or_mutation(self):
        guest = {'id': 'presentation-test', 'name': 'Seat Reviewer', 'starting_ears': 50}
        with self.client.session_transaction() as state:
            state['auction_guest'] = guest.copy()
        mock = patch('gruk.routes.auction.participant', return_value=guest)
        mock.start()
        self.addCleanup(mock.stop)
        for production in (False, True):
            with patch.dict(app.config, PRODUCTION=production):
                for path in ('/auction', '/auction?seating=100&crowdstyle=original'):
                    with self.subTest(production=production, path=path):
                        response = self.client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertIn('data-guest-id="presentation-test"', response.text)
                        self.assertIn('data-guest-name="Seat Reviewer"', response.text)
                        for script in ('auction-character-art.js', 'auction-audience.js', 'auction-gruk.js'):
                            self.assertIn(script, response.text)
                        self.assertNotIn('seating-preview', response.text)
                        self.assertNotIn('gruk-preview', response.text)
        with self.client.session_transaction() as state:
            self.assertEqual(state['auction_guest'], guest)

    def test_display_name_is_escaped_in_character_data(self):
        with self.client.session_transaction() as state:
            state['auction_guest'] = {'id': 'escaping-test', 'name': '\"><img src=x onerror=alert(1)>'}
        with patch('gruk.routes.auction.participant', return_value={'id':'escaping-test', 'name':'\"><img src=x onerror=alert(1)>'}):
            response = self.client.get('/auction')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('<img src=x', response.text)
        self.assertIn('&lt;img', response.text)


if __name__ == '__main__':
    unittest.main()
