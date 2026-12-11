"""SQLite-only migration, ownership, CAS and backup/restore mock; not D1 remote."""
import sqlite3
from pathlib import Path
import unittest
SQL=(Path(__file__).resolve().parents[1]/"migrations/0001_initial.sql").read_text()
class DatabaseTest(unittest.TestCase):
    def test_migration_and_restore(self):
        with sqlite3.connect(":memory:") as db, sqlite3.connect(":memory:") as backup:
            db.executescript(SQL)
            db.executescript(SQL)
            db.execute("INSERT INTO records VALUES (?,?,?,?,?)",("alice","note",1,0,"old"))
            db.execute("INSERT INTO records VALUES (?,?,?,?,?)",("bob","note",1,0,"other"))
            db.commit()
            db.backup(backup)
            self.assertEqual(db.execute("UPDATE records SET value=?,revision=revision+1 WHERE owner=? AND id=? AND revision=?",("new","alice","note",1)).rowcount,1)
            self.assertEqual(db.execute("UPDATE records SET value=? WHERE owner=? AND id=? AND revision=?",("stale","alice","note",1)).rowcount,0)
            self.assertEqual(db.execute("SELECT value FROM records WHERE owner=? AND id=?",("bob","note")).fetchone(),("other",))
            db.commit()
            backup.backup(db)
            self.assertEqual(db.execute("SELECT value,revision FROM records WHERE owner=? AND id=?",("alice","note")).fetchone(),("old",1))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO records VALUES (?,?,?,?,?)",("alice","bad",1,1,"not empty"))
if __name__=="__main__":
    unittest.main()
