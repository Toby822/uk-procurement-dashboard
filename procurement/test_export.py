"""Reproduce dashboard content identity from a tiny synthetic SQLite cache."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest

from procurement.dashboard import export


class ExportIdentityTests(unittest.TestCase):
    def test_fingerprint_tracks_exact_embedded_subset(self):
        with tempfile.TemporaryDirectory() as root:
            db_path=Path(root)/'notices.sqlite3'
            with sqlite3.connect(db_path) as db:
                db.execute('CREATE TABLE release (payload TEXT, published TEXT, id TEXT, ocid TEXT)')
                for index,ocid in enumerate(['sample-a','sample-b']):
                    row=dict(ocid=ocid,id=f'release-{index}',date='2025-07-01T00:00:00Z',tag=['tender'])
                    db.execute('INSERT INTO release VALUES (?,?,?,?)',(json.dumps(row),row['date'],row['id'],ocid))
            hashes=[]
            for process,expected in [(None,2),('sample-a',1)]:
                output=Path(root)/'dashboard.html'
                export(db_path,output,process)
                html=output.read_text()
                embedded=re.search(r'^const data = (.*);$',html,re.M).group(1)
                identity=json.loads(re.search(r'^const sourceInfo = (.*);$',html,re.M).group(1))
                self.assertEqual(identity['release_count'],expected)
                self.assertEqual(len(json.loads(embedded)),expected)
                self.assertEqual(identity['sha256'],hashlib.sha256(embedded.encode('utf-8')).hexdigest())
                hashes.append(identity['sha256'])
            self.assertNotEqual(*hashes)
