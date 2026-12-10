import sqlite3
import unittest

import count_fields


class CountFieldsTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(':memory:')
        count_fields.initialize(self.conn)
        count_fields.initialize(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_save_fetch_and_station_isolation(self):
        self.assertEqual(count_fields.get_fields(self.conn, 'a'), [])
        claim = count_fields.save_field(self.conn, 'a', 'employees', 0, 'zero staff', 'source', 'approved')
        count_fields.save_field(self.conn, 'a', 'lanes', None)
        count_fields.save_field(self.conn, 'b', 'lanes', 2)
        self.assertEqual(count_fields.get_fields(self.conn, 'a'), [claim, {
            'station_id': 'a', 'field': 'lanes', 'value': None,
            'evidence': '', 'source': '', 'status': 'needs review'}])
        self.conn.row_factory = sqlite3.Row
        self.assertEqual(count_fields.get_fields(self.conn, 'a')[0], claim)

    def test_replacement_and_rollback(self):
        count_fields.save_field(self.conn, 'a', 'employees', 3, 'old', 'source', 'approved')
        self.conn.commit()
        claim = count_fields.save_field(self.conn, 'a', 'employees', None, 'new', '', 'rejected')
        self.assertEqual(count_fields.get_fields(self.conn, 'a'), [claim])
        self.conn.rollback()
        self.assertEqual(count_fields.get_fields(self.conn, 'a')[0]['value'], 3)

    def test_invalid_inputs_do_not_write(self):
        for value in (-1, True, 1.0, '1', 'Unknown', 2**63):
            with self.subTest(value=value), self.assertRaises(ValueError):
                count_fields.save_field(self.conn, 'a', 'employees', value)
        for args in [('', 'employees', 1), ('a', 'other', 1), (None, 'lanes', 1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                count_fields.save_field(self.conn, *args)
        for kwargs in ({'status': 'invalid'}, {'evidence': None}, {'source': 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                count_fields.save_field(self.conn, 'a', 'lanes', 1, **kwargs)
        self.assertEqual(count_fields.get_fields(self.conn, 'a'), [])

    def test_schema_rejects_invalid_direct_writes(self):
        for field, value, status in [('other', 1, 'approved'), ('lanes', -1, 'approved'),
                                     ('lanes', 1.5, 'approved'), ('lanes', 1, 'bad')]:
            with self.subTest(field=field, value=value, status=status), self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute('INSERT INTO count_fields VALUES (?, ?, ?, ?, ?, ?)',
                                  ('a', field, value, '', '', status))


if __name__ == '__main__':
    unittest.main()
