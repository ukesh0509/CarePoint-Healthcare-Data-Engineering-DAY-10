"""Member 3 adapter for the exact Member 2 warehouse. No DROP DATABASE or table replacement."""
import argparse,csv,hashlib,json,logging,re,uuid
from collections import Counter,defaultdict
from datetime import date,datetime,timedelta
from decimal import Decimal
from getpass import getpass
from pathlib import Path
from extract import config,extract_baseline,input_hashes
from transform import verify_baseline,canonical,record_key
from run_etl import check_source_reconciliation,save
TABLES={'department_master':'Department','patient_master':'Patient','patient_cross_reference':'Patient_Cross_Reference',
'appointments':'Appointment','visits':'Visit','lab_orders':'Lab_Order','prescriptions':'Prescription',
'pharmacy_dispensing':'Pharmacy_Dispensing','admissions_discharge':'Admission','bills':'Bill','payments':'Payment'}
DB='CarePoint_Healthcare_DB';DEMO='CarePoint_Member3_Warehouse_Demo'
SQL_FILES=('create_database.sql','create_tables.sql','create_constraints.sql','create_indexes.sql','create_staging_tables.sql','load_staging_to_warehouse.sql')
IGNORE={'batch_id','record_classification','dq_warnings','processing_timestamp'}
def qi(name):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name):raise ValueError('Invalid SQL identifier')
    return '`'+name+'`'
def clean_sql(path):
    return '\n'.join(line for line in path.read_text(encoding='utf-8-sig').splitlines() if not line.strip().startswith('--')).strip()
def sql_text(root,name,db):
    return clean_sql(root/'sql'/name).replace(DB,db)
def sql_hashes(root):
    return {n:hashlib.sha256((root/'sql'/n).read_text(encoding='utf-8-sig').replace('\r\n','\n').encode()).hexdigest() for n in SQL_FILES}
def ensure_schema(conn,root,db):
    if db not in (DB,DEMO):raise ValueError('Unapproved warehouse database')
    c=conn.cursor()
    def execute(s):
        c.execute(s)
        if c.with_rows:c.fetchall()
    for name in SQL_FILES[:2]:
        for s in sql_text(root,name,db).split(';'):
            if s.strip():execute(s)
    for name in SQL_FILES[2:4]:
        for s in sql_text(root,name,db).split(';'):
            s=s.strip()
            if not s:continue
            if s.upper().startswith('USE '):execute(s);continue
            if name=='create_constraints.sql':
                table=re.match(r'ALTER TABLE (\w+)',s,re.I).group(1)
                needs=set(re.findall(r'ADD CONSTRAINT (\w+)',s,re.I))
                c.execute('SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s',(db,table))
                present={x[0] for x in c.fetchall()}&needs
                if present==needs:continue
                if present:raise RuntimeError('Partially installed constraint group: '+table+'; ask Member 2 to review')
            else:
                idx,table=re.match(r'CREATE INDEX (\w+) ON (\w+)',s,re.I).groups()
                c.execute('SELECT COUNT(*) FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s',(db,table,idx))
                if c.fetchone()[0]:continue
            execute(s)
    for s in sql_text(root,'create_staging_tables.sql',db).split(';'):
        if s.strip():execute(s)
    proc=sql_text(root,'load_staging_to_warehouse.sql',db)
    create=re.search(r'(CREATE PROCEDURE .*?END)\$\$',proc,re.S|re.I).group(1)
    c.execute("SELECT ROUTINE_DEFINITION FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=%s AND ROUTINE_NAME='sp_publish_batch_to_warehouse'",(db,))
    existing=c.fetchone()
    norm=lambda x:re.sub(r'\s+',' ', '\n'.join(line for line in x.splitlines() if not line.strip().startswith('--'))).strip().lower()
    body=create[create.upper().index('BEGIN'):]
    if existing:
        if not existing[0] or norm(existing[0])!=norm(body):raise RuntimeError('Existing warehouse publication procedure differs; refusing to replace it')
    else:execute(create)
    c.close()
def norm(v):
    if v is None:return ''
    if isinstance(v,datetime):return v.isoformat(sep=' ')
    if isinstance(v,date):return v.isoformat()
    if isinstance(v,Decimal):return format(v,'f')
    return str(v)
def business(row):return {k:norm(v) for k,v in row.items() if k not in IGNORE}
def comparable(a,b):return business(a)==business(b)
def derive_doctors(appointments):
    by=defaultdict(Counter)
    for r in appointments:by[r['doctor_id']][r['department_id']]+=1
    return {d:sorted(count,key=lambda k:(-count[k],k))[0] for d,count in by.items()}
def select_rows(conn,name,spec):
    c=conn.cursor(dictionary=True)
    c.execute('SELECT '+','.join(map(qi,spec['columns']))+' FROM '+qi(TABLES[name]))
    rows=[{k:norm(v) for k,v in x.items()} for x in c.fetchall()];c.close()
    return {record_key(r,spec):r for r in rows}
def classify(name,incoming,existing,spec,mode):
    """Full baseline accepts same records or missing records only; lab/bill incremental accepts newer records only."""
    result=[];count=Counter(inserted=0,updated=0,duplicate=0,stale=0)
    sec=spec.get('secondary_key')
    secondary={r[sec]:k for k,r in existing.items()} if sec else {}
    seen=set()
    for r in incoming:
        k=record_key(r,spec)
        if k in seen:raise ValueError(f'{name}: duplicate incoming key')
        seen.add(k)
        old=existing.get(k)
        if sec and r[sec] in secondary and secondary[r[sec]]!=k:raise ValueError('Payment reference collision')
        if not old:
            if mode=='INCREMENTAL' and name not in ('lab_orders','bills'):raise ValueError('Incremental inserts only supported for labs and bills')
            count['inserted']+=1;result.append(r)
            if sec:secondary[r[sec]]=k
            continue
        if comparable(r,old):count['duplicate']+=1;continue
        if mode=='FULL':raise ValueError(f'{name}: existing row differs from clean baseline; refusing overwrite')
        if name not in ('lab_orders','bills'):raise ValueError(f'{name}: incremental update not supported')
        if r['updated_at']<old['updated_at']:count['stale']+=1;continue
        if r['updated_at']==old['updated_at']:raise ValueError(f'{name}: conflicting equal-version row')
        immutable={'lab_orders':('lab_order_id','visit_id','test_code','ordered_at'),'bills':('bill_id','visit_id','bill_date')}
        if any(r[k]!=old[k] for k in immutable[name]):raise ValueError(f'{name}: immutable source columns changed')
        count['updated']+=1;result.append(r)
    if mode=='FULL' and set(existing)-seen:raise ValueError(f'{name}: unexpected existing warehouse keys; no deletes performed')
    return dict(count),result
def snapshot(conn):
    c=conn.cursor();counts={}
    for table in [*TABLES.values(),'Doctor']:
        c.execute('SELECT COUNT(*) FROM '+qi(table));counts[table]=c.fetchone()[0]
    c.execute('SELECT COUNT(DISTINCT canonical_patient_key) FROM Patient');patients=c.fetchone()[0]
    c.execute('SELECT COUNT(*) FROM Patient_Cross_Reference WHERE canonical_patient_key IS NULL');unresolved=c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount),0.00) FROM Payment WHERE payment_status='SUCCESS'");payment=norm(c.fetchone()[0])
    c.execute('SELECT COALESCE(SUM(net_amount),0.00) FROM Bill');bills=norm(c.fetchone()[0])
    c.close()
    return {'table_counts':counts,'canonical_patients':patients,'unresolved_xref':unresolved,'successful_payment_amount':payment,'bill_net_total':bills}
def verify_rows(conn,inputs,cfg):
    for n,src in inputs.items():
        spec=cfg['datasets'][n];expected={record_key(r,spec):r for r in src['rows']}
        actual=select_rows(conn,n,spec)
        if set(actual)!=set(expected) or any(not comparable(v,actual[k]) for k,v in expected.items()):raise AssertionError('Warehouse record mismatch: '+n)
    doctors=derive_doctors(inputs['appointments']['rows'])
    c=conn.cursor();c.execute('SELECT doctor_id,primary_department_id FROM Doctor');actual=dict(c.fetchall());c.close()
    if doctors!=actual:raise AssertionError('Derived doctor dimension mismatch')
def publish(conn,db,inputs,cfg,label,mode,fail=False):
    batch=('m3_'+label+'_'+uuid.uuid4().hex[:12])[:64]
    lock='carepoint_wh:'+db
    c=conn.cursor();c.execute('SELECT GET_LOCK(%s,10)',(lock,));locked=c.fetchone()[0]
    if locked!=1:c.close();raise RuntimeError('Warehouse lock unavailable')
    metrics=[];eligible={}
    try:
        for name,src in inputs.items():
            spec=cfg['datasets'][name];old=select_rows(conn,name,spec)
            counts,rows=classify(name,src['rows'],old,spec,mode)
            wm=max((r[spec['version']] for r in src['rows']),default=None) if spec['version'] else None
            metrics.append({'source':name,'rows_read':len(src['rows']),**counts,'rejected':0,'watermark':wm,'source_sha256':src['sha256']})
            eligible[name]=rows
        if fail:
            if db!=DEMO:raise RuntimeError('Failure injection allowed only in demo warehouse')
            eligible['bills']=[dict(r) for r in eligible['bills']]
            eligible['bills'][0]['net_amount']='-1.00' # stage accepts; real warehouse CHECK must reject
        conn.start_transaction()
        for n,rows in eligible.items():
            if not rows:continue
            cols=cfg['datasets'][n]['columns']
            def value(r,col):return batch if col=='batch_id' else (r[col] if r[col]!='' else None)
            q='INSERT INTO '+qi('stg_'+n)+' ('+','.join(map(qi,cols))+') VALUES ('+','.join(['%s']*len(cols))+')'
            for pos in range(0,len(rows),1000):c.executemany(q,[tuple(value(r,k) for k in cols) for r in rows[pos:pos+1000]])
        conn.commit()
        err=None
        try:
            c.execute('CALL sp_publish_batch_to_warehouse(%s)',(batch,))
            while True:
                if c.with_rows:c.fetchall()
                if not c.nextset():break
        except Exception as ex:
            err=ex
            conn.rollback()
            if not fail or getattr(ex,'errno',None)!=3819 or 'chk_bill_charges' not in str(ex).lower():raise
        if fail and err is None:raise AssertionError('Expected CHECK constraint failure was not raised')
        status='FAILED' if err else 'SUCCESS'
        if fail:
            for m in metrics:
                m.update(inserted=0,updated=0,duplicate=0,stale=0,rejected=0)
        # Preserve actual per-source counts in Member 2's existing audit table;
        # warehouse procedure logs one WAREHOUSE_PUBLISH attempt itself.
        conn.start_transaction()
        for m in metrics:
            c.execute("""INSERT INTO ETL_Run_Control
                (batch_id,source_name,load_mode,start_time,end_time,status,rows_read,inserted,updated,rejected,watermark_value,error_summary)
                VALUES (%s,%s,%s,NOW(),NOW(),%s,%s,%s,%s,%s,%s,%s)""",
                (batch,m['source'],mode,status,m['rows_read'],m['inserted'],m['updated'],m['rejected'],m['watermark'] if not err else None,str(err)[:1000] if err else None))
        # If procedure handler audit was rolled back by client or absent, insert/update the aggregate row.
        c.execute("""INSERT INTO ETL_Run_Control
            (batch_id,source_name,load_mode,start_time,end_time,status,rows_read,inserted,updated,rejected,error_summary)
            VALUES (%s,'WAREHOUSE_PUBLISH',%s,NOW(),NOW(),%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE load_mode=VALUES(load_mode),status=VALUES(status),rows_read=VALUES(rows_read),inserted=VALUES(inserted),updated=VALUES(updated),rejected=VALUES(rejected),error_summary=VALUES(error_summary)""",
            (batch,mode,status,*[sum(m[k] for m in metrics) for k in ('rows_read','inserted','updated','rejected')],str(err)[:1000] if err else None))
        conn.commit()
        summary={'batch_id':batch,'label':label,'mode':mode,'status':status,'source_metrics':metrics,'error':str(err) if err else None}
        summary.update({k:sum(m[k] for m in metrics) for k in ('rows_read','inserted','updated','duplicate','stale','rejected')})
        logging.info('%s %s: rows_read=%s inserted=%s updated=%s duplicate=%s stale=%s',label,status,*[summary[k] for k in ('rows_read','inserted','updated','duplicate','stale')])
        return summary
    except Exception:
        conn.rollback();raise
    finally:
        c.execute('SELECT RELEASE_LOCK(%s)',(lock,));c.fetchone();c.close()
def fixture(out,n,row,spec):
    from extract import extract_file
    f=out/(n+'.csv')
    with f.open('w',encoding='utf-8',newline='') as w:
        cw=csv.DictWriter(w,fieldnames=spec['columns']);cw.writeheader();cw.writerow(row)
    return extract_file(f,spec)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repo-root',default='.');p.add_argument('--output-root',required=True);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=3306);p.add_argument('--user',default='root')
    p.add_argument('--preflight-only',action='store_true')
    a=p.parse_args();root=Path(a.repo_root).resolve();out=Path(a.output_root).resolve()
    if root==out or root in out.parents:raise ValueError('Use external output root')
    out.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s | %(levelname)s | %(message)s',handlers=[logging.StreamHandler(),logging.FileHandler(out/'warehouse_pipeline.log',encoding='utf-8')])
    cfg=config();before=input_hashes(root,cfg);ddl_before=sql_hashes(root);inputs=extract_baseline(root,cfg)
    verified=verify_baseline(inputs,cfg);verified['upstream_reconciliation']=check_source_reconciliation(root,cfg,verified)
    expected={TABLES[n]:len(v['rows']) for n,v in inputs.items()};expected['Doctor']=len(derive_doctors(inputs['appointments']['rows']))
    logging.info('WAREHOUSE CONTRACT PASS: %s staged source rows + %s derived doctors = %s warehouse rows',verified['stage_rows'],expected['Doctor'],sum(expected.values()))
    save(out/'warehouse_contract.json',{'expected_counts':expected,'source_sha256':before,'ddl_sha256':ddl_before,'preflight':verified})
    if a.preflight_only:return
    if (out/'warehouse_execution.json').exists() or (out/'fixtures').exists():raise ValueError('Choose fresh external output root')
    import mysql.connector
    password=getpass('MySQL password: ')
    conn=mysql.connector.connect(host=a.host,port=a.port,user=a.user,password=password,autocommit=True)
    proof={}
    try:
        ensure_schema(conn,root,DB)
        prior=snapshot(conn)
        if any(prior['table_counts'].values()):
            # Do not overwrite or repair an unknown partial warehouse or changed baseline.
            if prior['table_counts']!=expected:raise ValueError('Central warehouse partially populated or differs from reference counts; coordinate with Member 2')
            verify_rows(conn,inputs,cfg)
        first=publish(conn,DB,inputs,cfg,'central_full','FULL')
        verify_rows(conn,inputs,cfg);base=snapshot(conn)
        assert base['table_counts']==expected and base['canonical_patients']==verified['unique_canonical_patients'] and base['unresolved_xref']==verified['xref_unresolved']
        assert Decimal(base['successful_payment_amount'])==Decimal(verified['successful_payment_amount'])
        replay=publish(conn,DB,inputs,cfg,'central_replay','FULL')
        assert replay['inserted']==replay['updated']==0 and replay['duplicate']==verified['stage_rows']
        verify_rows(conn,inputs,cfg);assert snapshot(conn)==base
        proof.update(central_baseline=base,central_runs=[first,replay])
        # The corrected batches and deliberate invalid rows are NEVER published into central baseline.
        ensure_schema(conn,root,DEMO)
        if any(snapshot(conn)['table_counts'].values()):raise ValueError('Demo warehouse already contains rows; no destructive reset performed. Use central evidence and ask for a new isolated demo name.')
        failed=publish(conn,DEMO,inputs,cfg,'demo_failure','FULL',fail=True)
        assert failed['status']=='FAILED' and not any(snapshot(conn)['table_counts'].values())
        loaded=publish(conn,DEMO,inputs,cfg,'demo_full','FULL');verify_rows(conn,inputs,cfg);assert snapshot(conn)==base
        fx=out/'fixtures';fx.mkdir()
        lab=dict(next(r for r in inputs['lab_orders']['rows'] if r['lab_status']=='PENDING' and r['sample_collected_at'] and not r['result_ready_at']))
        bill=dict(inputs['bills']['rows'][0]);old_lab=dict(lab);old_bill=dict(bill)
        fmt='%Y-%m-%d %H:%M:%S'
        lab.update(lab_status='COMPLETED',result_ready_at=(datetime.strptime(lab['sample_collected_at'],fmt)+timedelta(hours=2)).strftime(fmt),
                   updated_at=(max(datetime.strptime(r['updated_at'],fmt) for r in inputs['lab_orders']['rows'])+timedelta(days=1)).strftime(fmt),
                   dq_warnings='',record_classification='CORRECTED')
        bill.update(consultation_charge=str(Decimal(bill['consultation_charge'])+Decimal('10.00')),net_amount=str(Decimal(bill['net_amount'])+Decimal('10.00')),
                    updated_at=(max(datetime.strptime(r['updated_at'],fmt) for r in inputs['bills']['rows'])+timedelta(days=1)).strftime(fmt),
                    bill_status='REVISED',record_classification='CORRECTED')
        change={'lab_orders':fixture(fx,'lab_orders',lab,cfg['datasets']['lab_orders']),'bills':fixture(fx,'bills',bill,cfg['datasets']['bills'])}
        inc=publish(conn,DEMO,change,cfg,'demo_incremental','INCREMENTAL')
        assert inc['updated']==2 and inc['inserted']==0
        inc2=publish(conn,DEMO,change,cfg,'demo_incremental_replay','INCREMENTAL')
        assert inc2['duplicate']==2 and inc2['inserted']==inc2['updated']==0
        payments=publish(conn,DEMO,{'payments':inputs['payments']},cfg,'demo_payment_replay','INCREMENTAL')
        assert payments['duplicate']==expected['Payment'] and payments['inserted']==payments['updated']==0
        stale=publish(conn,DEMO,{'lab_orders':inputs['lab_orders'],'bills':inputs['bills']},cfg,'demo_stale_replay','INCREMENTAL')
        assert stale['stale']==2 and stale['inserted']==stale['updated']==0
        for n,r in [('lab_orders',lab),('bills',bill)]:
            spec=cfg['datasets'][n];actual=select_rows(conn,n,spec)[record_key(r,spec)]
            assert comparable(actual,r)
        final_demo=snapshot(conn);assert final_demo['table_counts']==base['table_counts']
        assert Decimal(final_demo['bill_net_total'])==Decimal(base['bill_net_total'])+10
        assert final_demo['successful_payment_amount']==base['successful_payment_amount']
        c=conn.cursor();c.execute('USE '+qi(DB));c.close()
        verify_rows(conn,inputs,cfg);assert snapshot(conn)==base
        assert before==input_hashes(root,cfg) and ddl_before==sql_hashes(root)
        proof.update(demo_database=DEMO,demo_runs=[failed,loaded,inc,inc2,payments,stale],demo_final=final_demo,
            lab_before=old_lab,lab_after=lab,bill_before=old_bill,bill_after=bill,
            raw_and_member2_sql_unchanged=True,central_baseline_unchanged_by_drills=True,
            scope='Actual MySQL warehouse, Team synthetic baseline; corrections tested only in isolated copy')
        save(out/'warehouse_execution.json',proof)
        with (out/'warehouse_run_report.csv').open('w',encoding='utf-8',newline='') as f:
            fields=['label','batch_id','mode','status','rows_read','inserted','updated','duplicate','stale','rejected']
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(proof['central_runs']+proof['demo_runs'])
        with (out/'warehouse_table_counts.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(['table','expected','actual','match'])
            for t,n in expected.items():w.writerow([t,n,base['table_counts'][t],n==base['table_counts'][t]])
        logging.info('WAREHOUSE INTEGRATION PASS: %s',base)
        logging.info('CENTRAL BASELINE UNCHANGED; isolated rollback, incremental, duplicate and stale replay checks PASS')
    finally:conn.close()
if __name__=='__main__':main()
