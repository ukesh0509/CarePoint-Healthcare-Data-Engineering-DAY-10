"""Actual MySQL staging and run-control; never creates or edits Member 2 business tables."""
import json,re,uuid
from transform import normalize_dataset,plan,canonical
from datetime import datetime
DDL=[
"""CREATE TABLE IF NOT EXISTS m3_stage_records (
 dataset VARCHAR(40) NOT NULL, record_key VARCHAR(255) COLLATE utf8mb4_bin NOT NULL,
 secondary_key VARCHAR(100) COLLATE utf8mb4_bin NULL, source_updated_at DATETIME NULL,
 row_sha256 CHAR(64) NOT NULL, payload JSON NOT NULL, source_file VARCHAR(150) NOT NULL,
 source_sha256 CHAR(64) NOT NULL, source_line INT NOT NULL, run_id CHAR(36) NOT NULL,
 PRIMARY KEY(dataset,record_key), UNIQUE KEY uq_source_secondary(dataset,secondary_key)
) ENGINE=InnoDB""",
"""CREATE TABLE IF NOT EXISTS m3_etl_runs (
 run_id CHAR(36) PRIMARY KEY,batch_id VARCHAR(120) NOT NULL, mode VARCHAR(20) NOT NULL,
 start_time DATETIME(6) NOT NULL,end_time DATETIME(6) NULL,status VARCHAR(20) NOT NULL,error_summary TEXT NULL
) ENGINE=InnoDB""",
"""CREATE TABLE IF NOT EXISTS m3_etl_run_details (
 run_id CHAR(36) NOT NULL,source_name VARCHAR(50) NOT NULL,source_file VARCHAR(150) NOT NULL,
 source_sha256 CHAR(64) NOT NULL, rows_read INT NOT NULL, inserted INT NOT NULL,updated INT NOT NULL,
 skipped_duplicate INT NOT NULL,skipped_stale INT NOT NULL,rejected INT NOT NULL,
 status VARCHAR(20) NOT NULL, error_summary TEXT NULL, watermark DATETIME NULL,
 PRIMARY KEY(run_id,source_name), CONSTRAINT fk_m3_detail_run FOREIGN KEY(run_id) REFERENCES m3_etl_runs(run_id)
) ENGINE=InnoDB""",
"""CREATE TABLE IF NOT EXISTS m3_watermarks (
 dataset VARCHAR(40) PRIMARY KEY, last_source_updated_at DATETIME NOT NULL, run_id CHAR(36) NOT NULL
) ENGINE=InnoDB"""
]
def setup(conn,name):
    if not re.fullmatch(r'CarePoint_Member3_Stage(?:_[A-Za-z0-9_]{1,30})?',name):raise ValueError('Only the dedicated Member 3 staging DB may be used')
    c=conn.cursor()
    c.execute(f'CREATE DATABASE IF NOT EXISTS `{name}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
    c.execute(f'USE `{name}`')
    for sql in DDL:c.execute(sql)
    conn.commit();c.close()
def stage_count(conn):
    c=conn.cursor();c.execute('SELECT COUNT(*) FROM m3_stage_records');n=c.fetchone()[0];c.close();conn.commit();return n
def snapshot(conn):
    c=conn.cursor();c.execute('SELECT dataset,COUNT(*) FROM m3_stage_records GROUP BY dataset ORDER BY dataset')
    counts=dict(c.fetchall())
    c.execute("""SELECT COALESCE(SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(payload,'$.amount')) AS DECIMAL(16,2))),0)
        FROM m3_stage_records WHERE dataset='payments' AND JSON_UNQUOTE(JSON_EXTRACT(payload,'$.payment_status'))='SUCCESS'""")
    amount=str(c.fetchone()[0]);c.close();conn.commit();return {'counts':counts,'successful_payment_amount':amount}
def read_payload(conn,dataset,key):
    c=conn.cursor();c.execute('SELECT payload FROM m3_stage_records WHERE dataset=%s AND record_key=%s',(dataset,key))
    r=c.fetchone();c.close();conn.commit()
    return json.loads(r[0]) if r else None
def write_batch(conn,db_name,inputs,cfg,batch_id,mode,inject_failure_at=None):
    lock='carepoint_m3:'+db_name
    c=conn.cursor();c.execute('SELECT GET_LOCK(%s,10)',(lock,));locked=c.fetchone()[0];conn.commit()
    if locked!=1:c.close();raise RuntimeError('Could not acquire staging lock')
    run_id=str(uuid.uuid4());details=[];current=None;committed=False
    try:
        c.execute("INSERT INTO m3_etl_runs VALUES (%s,%s,%s,UTC_TIMESTAMP(6),NULL,'RUNNING',NULL)",(run_id,batch_id,mode));conn.commit()
        conn.start_transaction()
        for name,source in inputs.items():
            current=name
            spec=cfg['datasets'][name];incoming=normalize_dataset(name,source,spec)
            if len({r['key'] for r in incoming})!=len(incoming):raise ValueError('Duplicate keys inside input batch')
            c.execute('SELECT record_key,secondary_key,source_updated_at,row_sha256 FROM m3_stage_records WHERE dataset=%s FOR UPDATE',(name,))
            existing={k:{'secondary':sec,'version':v,'hash':h} for k,sec,v,h in c.fetchall()}
            counts,inserts,updates=plan(incoming,existing)
            def data(r):
                return (r['secondary'],r['version'],r['hash'],canonical(r['payload']),r['source_file'],r['source_sha256'],r['line'],run_id,name,r['key'])
            if inserts:c.executemany("""INSERT INTO m3_stage_records
                (secondary_key,source_updated_at,row_sha256,payload,source_file,source_sha256,source_line,run_id,dataset,record_key)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",[data(r) for r in inserts])
            if updates:c.executemany("""UPDATE m3_stage_records SET secondary_key=%s,source_updated_at=%s,row_sha256=%s,
                payload=%s,source_file=%s,source_sha256=%s,source_line=%s,run_id=%s WHERE dataset=%s AND record_key=%s""",[data(r) for r in updates])
            watermark=max((r['version'] for r in incoming if r['version'] is not None),default=None)
            if watermark:
                c.execute("""INSERT INTO m3_watermarks VALUES (%s,%s,%s) AS incoming
                    ON DUPLICATE KEY UPDATE run_id=IF(incoming.last_source_updated_at>m3_watermarks.last_source_updated_at,incoming.run_id,m3_watermarks.run_id),
                    last_source_updated_at=GREATEST(m3_watermarks.last_source_updated_at,incoming.last_source_updated_at)""",(name,watermark,run_id))
            details.append({'dataset':name,'source_file':source['file'],'source_sha256':source['sha256'],'rows_read':len(incoming),**dict(counts),'rejected':0,'watermark':watermark.isoformat(sep=' ') if watermark else None})
            if name==inject_failure_at:raise RuntimeError('CONTROLLED_FAILURE_AFTER_'+name)
        for d in details:
            c.execute("""INSERT INTO m3_etl_run_details VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'SUCCESS',NULL,%s)""",
                (run_id,d['dataset'],d['source_file'],d['source_sha256'],d['rows_read'],d['inserted'],d['updated'],d['duplicate'],d['stale'],0,d['watermark']))
        c.execute("UPDATE m3_etl_runs SET status='SUCCESS',end_time=UTC_TIMESTAMP(6) WHERE run_id=%s",(run_id,))
        conn.commit();committed=True
        return {'run_id':run_id,'batch_id':batch_id,'status':'SUCCESS','details':details}
    except Exception as ex:
        if committed:raise
        conn.rollback()
        # Audit the rolled-back attempt, not attempted inserts as committed.
        err=str(ex)[:1500]
        attempted={d['dataset']:d for d in details}
        for name,s in inputs.items():
            if name not in attempted and name!=current:continue
            d=attempted.get(name,{})
            c.execute("""INSERT INTO m3_etl_run_details VALUES (%s,%s,%s,%s,%s,0,0,0,0,%s,'ROLLED_BACK',%s,NULL)""",
                (run_id,name,s['file'],s['sha256'],d.get('rows_read',len(s['rows'])),len(s['rows']) if name==current and name not in attempted else 0,err))
        c.execute("UPDATE m3_etl_runs SET status='FAILED',error_summary=%s,end_time=UTC_TIMESTAMP(6) WHERE run_id=%s",(err,run_id));conn.commit()
        if inject_failure_at and err=='CONTROLLED_FAILURE_AFTER_'+inject_failure_at:
            return {'run_id':run_id,'batch_id':batch_id,'status':'FAILED','error':err,'attempted_details':details,'committed_rows':0}
        raise
    finally:
        c.execute('SELECT RELEASE_LOCK(%s)',(lock,));c.fetchone();conn.commit();c.close()
