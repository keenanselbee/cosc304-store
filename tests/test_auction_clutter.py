"""Round-based clutter expiry, including saved rooms from before the extra round."""
import unittest
from unittest.mock import MagicMock

from gruk.auction.sql_presentation import encode, new_round, reset, room_state


class ClutterLifetimeTests(unittest.TestCase):
    def test_floor_and_wall_survive_two_following_rounds(self):
        cursor = MagicMock()
        floor = dict(id='boot', surface='floor')
        wall = dict(id='tomato', surface='wall')
        # Old persisted snapshots have no older key; they need no migration.
        room = dict(eventId=1, presentationState=encode(dict(
            juice=dict(level=0, available=False), previous=[], current=[floor, wall], pools={})))

        def advance(round_id):
            new_round(cursor, room, round_id, dict(slug='thundergrumble'))
            state = room_state(room)
            return state['older'] + state['previous'] + state['current']

        self.assertEqual(advance(2), [floor, wall])
        self.assertEqual(advance(3), [floor, wall])
        self.assertEqual(advance(4), [])

    def test_full_volleys_remain_bounded_and_reset_clears_all_ages(self):
        cursor, room = MagicMock(), dict(eventId=1)
        for round_id in range(1, 10):
            new_round(cursor, room, round_id, dict(slug='thundergrumble'))
            state = room_state(room)
            state['current'] = [dict(id=f'{round_id}:{i}', surface='floor' if i % 2 else 'wall') for i in range(14)]
            room['presentationState'] = encode(state)
            all_debris = state['older'] + state['previous'] + state['current']
            self.assertEqual(len(all_debris), min(round_id, 3) * 14)
            self.assertTrue(all(int(entry['id'].split(':')[0]) >= round_id - 2 for entry in all_debris))
        reset(cursor, room)
        state = room_state(room)
        self.assertEqual(state['older'] + state['previous'] + state['current'], [])
