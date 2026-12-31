"""Validate and plan deterministic full and incremental staging writes."""
import hashlib,json
from collections import Counter
from datetime import datetime
from decimal import Decimal
AUDIT={'batch_id','record_classification','dq_warnings','processing_timestamp'}
def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def business_hash(row):
    return hashlib.sha256(canonical({k:v for k,v in row.items() if k not in AUDIT}).encode()).hexdigest()
def record_key(row,spec):
    values=[row[k] for k in spec['key']]
    if not all(values):raise ValueError('Null business key')
    key=canonical(values)
    if len(key)>255:raise ValueError('Business key too long')
    return key
def version(row,spec):
    name=spec['version']
    if not name:return None
    return datetime.strptime(row[name],'%Y-%m-%d %H:%M:%S')
def normalize_dataset(name,source,spec):
    out=[]
    for i,row in enumerate(source['rows'],2):
        key=record_key(row,spec)
        secondary=row[spec['secondary_key']] if spec['secondary_key'] else None
        if spec['secondary_key'] and not secondary:raise ValueError(f'{name}: missing secondary key at row {i}')
        out.append({'key':key,'secondary':secondary,'version':version(row,spec),'hash':business_hash(row),
                    'payload':row,'source_file':source['file'],'source_sha256':source['sha256'],'line':i})
    return out
def verify_baseline(inputs,cfg):
    r={n:src['rows'] for n,src in inputs.items()}
    for n,spec in cfg['datasets'].items():
        if len(r[n])!=spec['expected_rows']:raise ValueError(f'{n}: expected {spec["expected_rows"]}, got {len(r[n])}')
        data=normalize_dataset(n,inputs[n],spec)
        if len({a['key'] for a in data})!=len(data):raise ValueError(f'{n}: duplicate business keys')
        secondary=[a['secondary'] for a in data if a['secondary'] is not None]
        if len(set(secondary))!=len(secondary):raise ValueError(f'{n}: duplicate transaction references')
    refs=[('appointments','patient_id','patient_master','patient_id',False),('appointments','department_id','department_master','department_id',False),
          ('visits','patient_id','patient_master','patient_id',False),('visits','department_id','department_master','department_id',False),('visits','appointment_id','appointments','appointment_id',True),
          ('lab_orders','visit_id','visits','visit_id',False),('prescriptions','visit_id','visits','visit_id',False),('pharmacy_dispensing','prescription_id','prescriptions','prescription_id',False),
          ('admissions_discharge','patient_id','patient_master','patient_id',False),('admissions_discharge','visit_id','visits','visit_id',False),
          ('bills','visit_id','visits','visit_id',False),('payments','bill_id','bills','bill_id',False)]
    results=[]
    for src,field,dst,key,nullable in refs:
        valid={a[key] for a in r[dst]}
        bad=sum(1 for a in r[src] if a[field] not in valid and not(nullable and not a[field]))
        results.append({'source':src,'field':field,'target':dst,'unmatched':bad})
        if bad:raise ValueError(f'{src}.{field}: {bad} unmatched records')
    x={(a['source_system'],a['source_patient_id']):a['canonical_patient_key'] for a in r['patient_cross_reference']}
    if any(not a['canonical_patient_key'] or x.get((a['source_system'],a['patient_id']))!=a['canonical_patient_key'] for a in r['patient_master']):
        raise ValueError('Accepted patient canonical mapping mismatch')
    return {'counts':{n:len(v) for n,v in r.items()},'business_rows':sum(len(v) for n,v in r.items() if n!='patient_cross_reference'),
            'stage_rows':sum(map(len,r.values())),'unique_canonical_patients':len({a['canonical_patient_key'] for a in r['patient_master']}),
            'xref_unresolved':sum(not a['canonical_patient_key'] for a in r['patient_cross_reference']),
            'successful_payment_amount':str(sum((Decimal(a['amount']) for a in r['payments'] if a['payment_status']=='SUCCESS'),Decimal('0.00'))),
            'reference_checks':results}
def plan(incoming,existing):
    """existing maps keys to rows with hash, version and secondary. Fail closed on conflict."""
    existing=dict(existing)
    secondary={r['secondary']:k for k,r in existing.items() if r['secondary'] is not None}
    counts=Counter(inserted=0,updated=0,duplicate=0,stale=0)
    inserts=[];updates=[]
    for row in incoming:
        k=row['key']; prev=existing.get(k)
        sec=row['secondary']
        if sec is not None and sec in secondary and secondary[sec]!=k:
            raise ValueError('Transaction reference collision across payment keys')
        if not prev:
            inserts.append(row);counts['inserted']+=1
        elif prev['hash']==row['hash']:
            counts['duplicate']+=1;continue
        elif row['version'] is not None and prev['version'] is not None and row['version']<prev['version']:
            counts['stale']+=1;continue
        elif row['version'] is not None and prev['version'] is not None and row['version']>prev['version']:
            if prev['secondary']!=sec:raise ValueError('Changing a transaction reference is forbidden')
            updates.append(row);counts['updated']+=1
        else:
            raise ValueError('Conflicting content for identical key/version; manual review required')
        if sec is not None:secondary[sec]=k
        existing[k]=row
    return counts,inserts,updates
