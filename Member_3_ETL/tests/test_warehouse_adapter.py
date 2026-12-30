import sys,unittest
from pathlib import Path
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from warehouse_etl import classify,comparable,derive_doctors
class WarehouseAdapterTests(unittest.TestCase):
    spec={'key':['bill_id'],'version':'updated_at','secondary_key':None}
    def bill(self,version='2026-01-01 01:00:00',amount='10.00'):
        return {'bill_id':'B1','visit_id':'V1','bill_date':'2026-01-01','updated_at':version,'net_amount':amount,'batch_id':'B'}
    def test_replay_metadata(self):
        x=self.bill();y=dict(x,batch_id='another');self.assertTrue(comparable(x,y))
    def test_decimal_comparison(self):
        self.assertTrue(comparable({'amount':'10.00'},{'amount':Decimal('10.00')}))
    def test_new_full(self):
        c,_=classify('bills',[self.bill()],{},self.spec,'FULL');self.assertEqual(c['inserted'],1)
    def test_conflicting_full(self):
        with self.assertRaises(ValueError):classify('bills',[self.bill(amount='11.00')],{'["B1"]':self.bill()},self.spec,'FULL')
    def test_incremental_newer(self):
        c,_=classify('bills',[self.bill('2026-01-02 00:00:00','11.00')],{'["B1"]':self.bill()},self.spec,'INCREMENTAL');self.assertEqual(c['updated'],1)
    def test_stale(self):
        c,_=classify('bills',[self.bill()],{'["B1"]':self.bill('2026-01-02 00:00:00','11.00')},self.spec,'INCREMENTAL');self.assertEqual(c['stale'],1)
    def test_equal_version_conflict(self):
        with self.assertRaises(ValueError):classify('bills',[self.bill(amount='11.00')],{'["B1"]':self.bill()},self.spec,'INCREMENTAL')
    def test_tie_doctor(self):
        self.assertEqual(derive_doctors([{'doctor_id':'D1','department_id':'Z'},{'doctor_id':'D1','department_id':'A'}]),{'D1':'A'})
    def test_payment_ref(self):
        spec={'key':['payment_id'],'version':'updated_at','secondary_key':'transaction_reference'}
        old={'payment_id':'P1','transaction_reference':'T1','updated_at':'2026-01-01 00:00:00'}
        with self.assertRaises(ValueError):classify('payments',[dict(old,payment_id='P2')],{'["P1"]':old},spec,'FULL')
if __name__=='__main__':unittest.main(verbosity=2)
