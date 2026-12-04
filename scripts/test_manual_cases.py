"""MySQL checks use temporary prefixed tables; existing tables are preserved."""
import json
from pathlib import Path
import secrets
import re
import tempfile
import unittest
from unittest.mock import patch

from mysql_database import Connection, ROOT, TABLES, initialize, settings
from seed_manual_cases import ACCOUNTS, load_fixtures, seed


class ManualCasesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        values = settings(config=ROOT / 'data/database-test.json')
        if not values['database'].startswith('lostfound_test_'):
            raise RuntimeError('A dedicated test configuration is required.')
        cls.prefix = 'manual_images_' + secrets.token_hex(6) + '_'
        prefix = cls.prefix
        class IsolatedTables(Connection):
            def execute(self, sql, parameters=None):
                sql = re.sub(r'\b(' + '|'.join(TABLES) + r')\b', lambda m: prefix + m[0], sql)
                if parameters:
                    parameters = tuple(prefix + value if isinstance(value, str) and value in TABLES else value for value in parameters)
                return super().execute(sql, parameters)
        cls.connection_class = IsolatedTables
        cls.values = values
        cls.connection = IsolatedTables(values)
        initialize(cls.connection)
        cls.temporary = tempfile.TemporaryDirectory(prefix='manual-images-', dir=ROOT / 'target')
        cls.work = Path(cls.temporary.name)
        cls.config = cls.work / 'database.json'
        cls.config.write_text(json.dumps(values), encoding='utf-8')
        cls.patch = patch('seed_manual_cases.connect', side_effect=lambda *args: cls.connection_class(cls.values))
        cls.patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.patch.stop()
        for table in reversed(TABLES):
            cls.connection.execute('DROP TABLE `' + table + '`')
        cls.connection.close()
        cls.temporary.cleanup()

    def test_append_repeat_and_image_ownership_preserve_old_records(self):
        c = self.connection
        c.execute("INSERT INTO users(username,display_name,password_hash,role,created_at) VALUES('existing','已有账号','keep-hash','USER','2026-12-01T00:00:00Z')")
        c.commit()
        manifest, created = seed(self.work / 'data', self.config, self.work / 'private-backup')
        self.assertTrue(created)
        self.assertEqual(52, len(manifest['items']))
        self.assertEqual(56, sum(len(row['images']) for row in manifest['items']))
        self.assertEqual('keep-hash', c.execute("SELECT password_hash FROM users WHERE username='existing'").fetchone()['password_hash'])
        self.assertEqual(0, c.execute('SELECT COUNT(*) AS n FROM attachments a JOIN item_images ii ON ii.attachment_id=a.id JOIN items i ON i.id=ii.item_id WHERE a.owner_id<>i.owner_id').fetchone()['n'])
        identifier = manifest['items'][0]['id']
        c.execute("UPDATE items SET status='CLOSED' WHERE id=?", (identifier,))
        c.commit()
        credential_path = self.work / 'data/manual-photo-credentials.json'
        original_credentials = credential_path.read_bytes()
        repeated, created = seed(self.work / 'data', self.config, self.work / 'private-backup')
        self.assertFalse(created)
        self.assertEqual(manifest, repeated)
        self.assertEqual(52, c.execute('SELECT COUNT(*) AS n FROM items').fetchone()['n'])
        self.assertEqual('CLOSED', c.execute('SELECT status FROM items WHERE id=?', (identifier,)).fetchone()['status'])
        self.assertEqual(original_credentials, credential_path.read_bytes())
        document = json.loads(Path(manifest['backup']).read_text(encoding='utf-8'))
        self.assertEqual(1, len(document['tables']['users']['rows']))

    def test_assets_are_real_unique_decodable_images(self):
        from PIL import Image
        cases = load_fixtures()['items']
        hashes = []
        import hashlib
        for case in cases:
            for name in case['images']:
                path = ROOT / 'fixtures/manual-cases' / name
                with Image.open(path) as image:
                    self.assertEqual((960, 600), image.size)
                    image.verify()
                hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(56, len(set(hashes)))


if __name__ == '__main__':
    unittest.main()
