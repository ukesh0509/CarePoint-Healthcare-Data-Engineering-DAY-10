"""Read the shared data without mutating it; exact schema and source lineage."""
import csv, hashlib, json
from pathlib import Path
import pandas as pd
HERE=Path(__file__).resolve().parent
def config():
    return json.loads((HERE/'config/pipeline_config.json').read_text(encoding='utf-8'))
def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def input_hashes(root,cfg):
    paths=[Path(root)/cfg['data_dir']/v['file'] for v in cfg['datasets'].values()]
    paths+=sorted((Path(root)/cfg['raw_dir']).glob('*.csv'))
    paths.append(Path(root)/cfg['upstream_report'])
    return {str(p.relative_to(root)):digest(p) for p in paths}
def extract_file(path,spec):
    path=Path(path); before=digest(path)
    df=pd.read_csv(path,dtype=str,keep_default_na=False,encoding='utf-8-sig')
    if list(df.columns)!=spec['columns']:
        raise ValueError(f'Schema mismatch: {path.name}')
    rows=df.to_dict(orient='records')
    if digest(path)!=before:raise ValueError(f'Input mutated while reading: {path}')
    return {'file':path.name,'sha256':before,'rows':rows}
def extract_baseline(root,cfg):
    return {n:extract_file(Path(root)/cfg['data_dir']/s['file'],s) for n,s in cfg['datasets'].items()}
