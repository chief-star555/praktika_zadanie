import csv
import io
import os
import tempfile
import unittest

import database
from app import app


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db = database.DATABASE
        database.DATABASE = os.path.join(self.tmp.name, 'test.db')
        database.init_db()
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def tearDown(self):
        database.DATABASE = self.original_db
        self.tmp.cleanup()

    def row(self, sql, args=()):
        conn = database.get_db()
        try:
            return conn.execute(sql, args).fetchone()
        finally:
            conn.close()

    def test_pages_and_pagination(self):
        for url in ('/', '/?page=2', '/?page=invalid', '/equipment/new', '/equipment/1/edit', '/employees', '/employees/new', '/departments', '/static/style.css', '/static/app.js'):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                response.close()
        self.assertIn('INV-2024-015', self.client.get('/?page=2').get_data(as_text=True))
        self.assertIn('На складе', self.client.get('/?q=INV-2024-006').get_data(as_text=True))

    def test_crud_transfers_and_restart(self):
        data = dict(inventory_number='TEST-001', title='Проверочный ноутбук', category='Ноутбук', status='В работе', employee_id='1')
        self.assertEqual(self.client.post('/equipment/new', data=data).status_code, 302)
        eid = self.row('SELECT id FROM equipment WHERE inventory_number=?', ('TEST-001',))['id']
        data.update(employee_id='2', title='Обновлённый')
        self.assertEqual(self.client.post(f'/equipment/{eid}/edit', data=data).status_code, 302)
        self.assertEqual(self.row('SELECT employee_id FROM equipment WHERE id=?', (eid,))[0], 2)
        data.update(employee_id='', status='В работе')
        self.assertEqual(self.client.post(f'/equipment/{eid}/edit', data=data).status_code, 302)
        row = self.row('SELECT employee_id, status FROM equipment WHERE id=?', (eid,))
        self.assertEqual(tuple(row), (None, 'На складе'))
        self.assertEqual(self.client.get(f'/equipment/{eid}/delete').status_code, 405)
        self.assertEqual(self.client.post(f'/equipment/{eid}/delete').status_code, 302)
        self.assertIsNone(self.row('SELECT id FROM equipment WHERE id=?', (eid,)))
        self.client.post('/equipment/1/delete')
        database.init_db()
        self.assertIsNone(self.row('SELECT id FROM equipment WHERE id=1'))

    def test_validation(self):
        valid = dict(inventory_number='NEW', title='Тест', category='ПК', status='В работе', employee_id='1')
        for changes in ({'title': ''}, {'inventory_number': 'INV-2024-001'}, {'employee_id': 'abc'}, {'employee_id': '999999'}, {'employee_id': '999999999999999999999999'}, {'category': 'нет'}, {'employee_id': '1', 'status': 'На складе'}):
            with self.subTest(changes=changes):
                self.assertEqual(self.client.post('/equipment/new', data={**valid, **changes}).status_code, 400)
        for dep in ('', 'abc', '9999', '999999999999999999999999'):
            self.assertEqual(self.client.post('/employees/new', data=dict(full_name='Тест', position='Тест', department_id=dep)).status_code, 400)
        self.assertEqual(self.client.post('/employees/new', data=dict(full_name='Тестовый сотрудник', position='Инженер', department_id='1')).status_code, 302)
        self.assertIsNotNone(self.row('SELECT id FROM employees WHERE full_name=?', ('Тестовый сотрудник',)))

    def test_filters_and_csv(self):
        self.assertIn('INV-2024-006', self.client.get('/?q=INV-2024-006').get_data(as_text=True))
        for q in ('ноутбук', 'Ноутбук', 'НОУТБУК'):
            self.assertIn('INV-2024-001', self.client.get('/', query_string={'q': q}).get_data(as_text=True))
            self.assertIn('INV-2024-001', self.client.get('/export.csv', query_string={'q': q}).get_data(as_text=True))
        response = self.client.get('/export.csv?status=В+ремонте')
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.data.decode('utf-8-sig')), delimiter=';'))
        self.assertGreater(len(rows), 1)
        self.assertTrue(all(r[3] == 'В ремонте' for r in rows[1:]))
        self.assertEqual(len(list(csv.reader(io.StringIO(self.client.get('/export.csv?department_id=1').data.decode('utf-8-sig')), delimiter=';')))-1, self.row('SELECT COUNT(*) FROM equipment e JOIN employees emp ON e.employee_id=emp.id WHERE emp.department_id=1')[0])

if __name__ == '__main__':
    unittest.main()
