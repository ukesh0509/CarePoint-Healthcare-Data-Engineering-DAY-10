"""Copy verified Windows execution evidence; never copy credentials or entire database."""
import argparse,csv,json,shutil
from pathlib import Path
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    p=argparse.ArgumentParser();p.add_argument('--output-root',required=True);a=p.parse_args()
    root=Path(a.output_root).resolve();dest=Path(__file__).resolve().parents[1]/'reports'/'warehouse_execution'
    w=root/'warehouse';st=root/'staging'
    s=load(st/'execution_report.json');r=load(w/'warehouse_execution.json')
    assert all(v=='PASS' for v in s['checks'].values()) and s['raw_and_cleaned_inputs_unchanged']
    assert r['raw_and_member2_sql_unchanged'] and r['central_baseline_unchanged_by_drills']
    assert sum(r['central_baseline']['table_counts'].values())==50892 and r['central_baseline']['canonical_patients']==5162
    central=r['central_runs'];demo=r['demo_runs']
    assert central[0]['inserted']==50832 and central[1]['duplicate']==50832 and central[1]['inserted']==0
    assert demo[0]['status']=='FAILED' and demo[0]['inserted']==0 and 'chk_bill_charges' in demo[0]['error'].lower()
    assert demo[2]['updated']==2 and demo[3]['duplicate']==2 and demo[4]['duplicate']==5194 and demo[5]['stale']==2
    for label,name in [(w,'warehouse_contract.json'),(w,'warehouse_execution.json'),(w,'warehouse_run_report.csv'),(w,'warehouse_table_counts.csv'),(w,'warehouse_pipeline.log')]:
        dest.mkdir(parents=True,exist_ok=True);shutil.copyfile(label/name,dest/name);print('COPIED',name)
    print('FINAL EVIDENCE COLLECTION PASS: 50892 warehouse rows; isolated failure recovery and replays verified')
if __name__=='__main__':main()
