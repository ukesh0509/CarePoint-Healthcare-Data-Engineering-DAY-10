"""Run a fresh, isolated MySQL staging demonstration against the shared cleaned files."""
import argparse,csv,json,logging,os
from pathlib import Path
from datetime import datetime,timedelta
from decimal import Decimal
from getpass import getpass
from extract import config,extract_baseline,extract_file,input_hashes,digest
from transform import verify_baseline,record_key
from load import setup,stage_count,write_batch,snapshot,read_payload
def save(path,obj):
    path=Path(path);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8');tmp.replace(path)
def counts(run):
    return {k:sum(d[k] for d in run['details']) for k in ('rows_read','inserted','updated','duplicate','stale','rejected')}
def one_fixture(out,name,source,cfg):
    f=out/(name+'.csv');spec=cfg['datasets'][name]
    if f.exists():raise FileExistsError(f'Choose a new output root: {f}')
    with f.open('w',encoding='utf-8',newline='') as w:
        writer=csv.DictWriter(w,fieldnames=spec['columns']);writer.writeheader();writer.writerow(source)
    return extract_file(f,spec)
def check_source_reconciliation(root,cfg,verified):
    with (root/cfg['upstream_report']).open(encoding='utf-8-sig') as f:
        rows={r['dataset']:r for r in csv.DictReader(f)}
    for n,spec in cfg['datasets'].items():
        if n=='patient_cross_reference':continue
        raw=root/cfg['raw_dir']/spec['file']
        with raw.open(encoding='utf-8-sig',newline='') as f:actual=sum(1 for _ in csv.DictReader(f))
        r=rows[n]
        if actual!=int(r['total_input_rows']) or verified['counts'][n]!=int(r['cleaned_output_rows']) or actual!=int(r['cleaned_output_rows'])+int(r['total_excluded_rows']):
            raise ValueError(f'Source reconciliation mismatch: {n}')
    all_r=rows['ALL_DATASETS_TOTAL']
    return {'raw_rows':int(all_r['total_input_rows']),'cleaned_rows':int(all_r['cleaned_output_rows']),'excluded_rows':int(all_r['total_excluded_rows'])}
def main():
    p=argparse.ArgumentParser();p.add_argument('--repo-root',default='.')
    p.add_argument('--output-root',required=True);p.add_argument('--database',default=None)
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=3306);p.add_argument('--user',default='root')
    p.add_argument('--preflight-only',action='store_true')
    a=p.parse_args();root=Path(a.repo_root).resolve();out=Path(a.output_root).resolve();cfg=config()
    if root==out or root in out.parents:raise ValueError('Keep results outside repository')
    out.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s | %(levelname)s | %(message)s',handlers=[logging.StreamHandler(),logging.FileHandler(out/'pipeline.log',encoding='utf-8')])
    before=input_hashes(root,cfg);inputs=extract_baseline(root,cfg)
    verified=verify_baseline(inputs,cfg)
    verified['upstream_reconciliation']=check_source_reconciliation(root,cfg,verified)
    verified['source_sha256']=before
    save(out/'preflight.json',verified)
    logging.info('PREFLIGHT PASS: %s business rows, %s staging rows (including xref), %s canonical patients',verified['business_rows'],verified['stage_rows'],verified['unique_canonical_patients'])
    logging.info('SOURCE RECONCILIATION: %s',verified['upstream_reconciliation'])
    if a.preflight_only:
        assert before==input_hashes(root,cfg)
        print('PRECHECK COMPLETE: no database modified')
        return
    if (out/'execution_report.json').exists() or (out/'fixtures').exists():
        raise ValueError('Choose a fresh output root; existing proof must not be overwritten')
    import mysql.connector
    password=getpass('MySQL password: ')
    conn=mysql.connector.connect(host=a.host,port=a.port,user=a.user,password=password,autocommit=False)
    db=a.database or cfg['stage_database'];results=[]
    try:
        setup(conn,db)
        if stage_count(conn)!=0:raise ValueError('Staging has rows. Use a fresh --database CarePoint_Member3_Stage_<suffix>; no data is deleted.')
        failure=write_batch(conn,db,inputs,cfg,'m3-controlled-failure','full',inject_failure_at='bills')
        assert failure['status']=='FAILED' and stage_count(conn)==0
        results.append(failure);logging.info('PARTIAL FAILURE PASS: billing failure rolled back all attempted tables; committed rows=0')
        baseline=write_batch(conn,db,inputs,cfg,cfg['batch_id'],'full');results.append(baseline)
        assert counts(baseline)['inserted']==verified['stage_rows']
        base=snapshot(conn)
        assert base['counts']==verified['counts'] and Decimal(base['successful_payment_amount'])==Decimal(verified['successful_payment_amount'])
        logging.info('FULL LOAD PASS: %s',counts(baseline))
        replay=write_batch(conn,db,inputs,cfg,'m3-baseline-replay','full');results.append(replay)
        assert counts(replay)['inserted']==counts(replay)['updated']==0 and snapshot(conn)==base
        logging.info('BASELINE REPLAY PASS: %s',counts(replay))
        fixtures=out/'fixtures';fixtures.mkdir()
        lab=dict(next(r for r in inputs['lab_orders']['rows'] if r['lab_status']=='PENDING' and r['sample_collected_at'] and not r['result_ready_at']))
        bill=dict(inputs['bills']['rows'][0])
        old_lab=dict(lab);old_bill=dict(bill)
        fmt='%Y-%m-%d %H:%M:%S'
        # Deliberately late event time, but a later source update timestamp; synthetic correction only.
        lab['result_ready_at']=(datetime.strptime(lab['sample_collected_at'],fmt)+timedelta(hours=2)).strftime(fmt)
        lab['lab_status']='COMPLETED'
        lab['updated_at']=(max(datetime.strptime(r['updated_at'],fmt) for r in inputs['lab_orders']['rows'])+timedelta(days=1)).strftime(fmt)
        lab['dq_warnings']='';lab['record_classification']='CORRECTED';lab['batch_id']='M3_DEMO_INCREMENTAL'
        bill['consultation_charge']=str(Decimal(bill['consultation_charge'])+Decimal('10.00'))
        bill['net_amount']=str(Decimal(bill['net_amount'])+Decimal('10.00'))
        bill['updated_at']=(max(datetime.strptime(r['updated_at'],fmt) for r in inputs['bills']['rows'])+timedelta(days=1)).strftime(fmt)
        bill['record_classification']='CORRECTED';bill['batch_id']='M3_DEMO_INCREMENTAL'
        delta={'lab_orders':one_fixture(fixtures,'lab_orders',lab,cfg),'bills':one_fixture(fixtures,'bills',bill,cfg)}
        inc=write_batch(conn,db,delta,cfg,'m3-incremental','incremental');results.append(inc)
        assert counts(inc)['updated']==2 and counts(inc)['inserted']==0 and snapshot(conn)==base
        assert read_payload(conn,'lab_orders',record_key(lab,cfg['datasets']['lab_orders']))==lab
        assert read_payload(conn,'bills',record_key(bill,cfg['datasets']['bills']))==bill
        logging.info('INCREMENTAL PASS: 1 late lab result and 1 bill correction')
        repeat=write_batch(conn,db,delta,cfg,'m3-incremental-replay','incremental');results.append(repeat)
        assert counts(repeat)['duplicate']==2 and counts(repeat)['inserted']==counts(repeat)['updated']==0
        payments=write_batch(conn,db,{'payments':inputs['payments']},cfg,'m3-payment-file-replay','incremental');results.append(payments)
        assert counts(payments)['duplicate']==verified['counts']['payments'] and snapshot(conn)==base
        logging.info('PAYMENT FILE REPLAY PASS: %s duplicate records, unchanged successful payment amount %s',counts(payments)['duplicate'],base['successful_payment_amount'])
        stale=write_batch(conn,db,{'lab_orders':inputs['lab_orders'],'bills':inputs['bills']},cfg,'m3-old-snapshot-replay','incremental');results.append(stale)
        assert counts(stale)['stale']==2 and counts(stale)['updated']==0
        assert read_payload(conn,'lab_orders',record_key(lab,cfg['datasets']['lab_orders']))==lab
        assert read_payload(conn,'bills',record_key(bill,cfg['datasets']['bills']))==bill
        assert before==input_hashes(root,cfg)
        result={'scope':'Dedicated MySQL staging only; final Member 2 warehouse integration pending','database':db,'raw_and_cleaned_inputs_unchanged':True,'preflight':verified,
                'final_snapshot':snapshot(conn),'runs':results,'incident_14':{'before':old_lab,'after':lab},'incident_18':{'before':old_bill,'after':bill},
                'checks':{'partial_failure_rollback':'PASS','full_load':'PASS','whole_batch_replay':'PASS','late_lab_incremental':'PASS','billing_incremental':'PASS','incremental_replay':'PASS','payment_file_replay':'PASS','stale_snapshot_protection':'PASS'}}
        save(out/'execution_report.json',result)
        with (out/'etl_run_report.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(['run_id','batch_id','status','rows_read','inserted','updated','duplicate','stale','rejected'])
            for run in results:
                d=counts(run) if run['status']=='SUCCESS' else {'rows_read':sum(x['rows_read'] for x in run['attempted_details']),**dict.fromkeys(['inserted','updated','duplicate','stale','rejected'],0)}
                w.writerow([run['run_id'],run['batch_id'],run['status'],*[d[k] for k in ['rows_read','inserted','updated','duplicate','stale','rejected']]])
        logging.info('MEMBER 3 STAGING DEMO PASS: %s staged rows; source files unchanged',stage_count(conn))
    finally:conn.close()
if __name__=='__main__':main()
