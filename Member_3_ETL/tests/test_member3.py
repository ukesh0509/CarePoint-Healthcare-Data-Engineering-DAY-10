import sys,unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from transform import plan,normalize_dataset,record_key,business_hash
from extract import config
def row(key='k',version='2026-12-01 00:00:00',h='a',secondary=None):
    return {'key':key,'version':datetime.fromisoformat(version) if version else None,'hash':h,'secondary':secondary}
class Member3Tests(unittest.TestCase):
    def test_insert(self):
        c,i,u=plan([row()],{});self.assertEqual((c['inserted'],len(i),len(u)),(1,1,0))
    def test_replay(self):
        r=row();c,i,u=plan([r],{'k':r});self.assertEqual((c['duplicate'],i,u),(1,[],[]))
    def test_newer(self):
        r=row(version='2026-12-02 00:00:00',h='b');c,i,u=plan([r],{'k':row()});self.assertEqual((c['updated'],len(u)),(1,1))
    def test_stale(self):
        r=row(version='2026-11-01 00:00:00',h='b');c,i,u=plan([r],{'k':row()});self.assertEqual((c['stale'],len(u)),(1,0))
    def test_equal_version_conflict(self):
        with self.assertRaises(ValueError):plan([row(h='b')],{'k':row()})
    def test_secondary_conflict(self):
        with self.assertRaises(ValueError):plan([row(key='x',secondary='TX1')],{'k':row(secondary='TX1')})
    def test_null_key(self):
        with self.assertRaises(ValueError):record_key({'payment_id':''},config()['datasets']['payments'])
    def test_metadata_not_business_change(self):
        self.assertEqual(business_hash({'payment_id':'P1','batch_id':'A'}),business_hash({'payment_id':'P1','batch_id':'B'}))
    def test_late_new_key(self):
        c,_,_=plan([row(key='late',version='2026-01-01 00:00:00')],{'k':row()});self.assertEqual(c['inserted'],1)
    def test_unversioned_conflict(self):
        with self.assertRaises(ValueError):plan([row(version=None,h='b')],{'k':row(version=None)})
if __name__=='__main__':unittest.main(verbosity=2)
