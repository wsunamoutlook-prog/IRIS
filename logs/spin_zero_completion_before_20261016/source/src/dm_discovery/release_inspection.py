"""Read-only inventory of supplied HEPData ZIP/tar packages; never infer acceptance.
No extraction, network requests, execution, or automatic experimental promotion.
"""
import hashlib
from pathlib import Path, PurePosixPath
import tarfile
import zipfile
import yaml


def inspect_release(path):
    path=Path(path)
    if path.stat().st_size>100_000_000:raise ValueError('Archive exceeds 100 MB inspection budget')
    raw=path.read_bytes()
    if raw.lstrip().lower().startswith((b'<!doctype html',b'<html')):
        raise ValueError('HTML/challenge page is not an experimental data package')
    if zipfile.is_zipfile(path):
        archive=zipfile.ZipFile(path)
        members=[(m.filename,m.file_size,m.is_dir(),bool((m.external_attr>>16)&0o170000==0o120000),m) for m in archive.infolist()]
        read=lambda m:archive.read(m)
    elif tarfile.is_tarfile(path):
        archive=tarfile.open(path,'r:*')
        members=[(m.name,m.size,m.isdir(),not(m.isdir() or m.isfile()),m) for m in archive.getmembers()]
        read=lambda m:archive.extractfile(m).read()
    else:raise ValueError('Expected a ZIP or tar archive, not an error page or single unknown file')
    rows=[];tables=[]
    try:
        if len(members)>1000 or sum(m[1] for m in members)>500_000_000:raise ValueError('Archive exceeds inventory budget')
        seen=set()
        for name,size,directory,link,member in members:
            rel=PurePosixPath(name)
            if name in seen or rel.is_absolute() or '..' in rel.parts or '\\' in name or link:
                raise ValueError('Unsafe/duplicate archive entry: '+name)
            seen.add(name)
            if directory:continue
            if size>10_000_000:raise ValueError('Entry exceeds 10 MB budget: '+name)
            data=read(member)
            row={'name':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
            if name.endswith(('.yaml','.yml')):
                docs=list(yaml.safe_load_all(data))
                for doc in docs:
                    if isinstance(doc,dict):
                        if 'data_file' in doc:
                            tables.append({k:doc[k] for k in ('name','description','data_file') if k in doc})
                        if 'dependent_variables' in doc:
                            row['dependent_variables']=[v.get('header',{}) for v in doc['dependent_variables']]
                            row['independent_variables']=[v.get('header',{}) for v in doc.get('independent_variables',[])]
            rows.append(row)
    finally:archive.close()
    return dict(status='inventoried_not_validated',archive_sha256=hashlib.sha256(raw).hexdigest(),
        filename=path.name,files=rows,submission_tables=tables,inference_tier=None,
        experimental_inference='blocked_pending_source_identity_response_likelihood_and_benchmark_review',
        review_required=['Match paper/collaboration/release version and table identity',
            'Audit sample overlap, cuts, units, target composition and normalization',
            'Check signal response, background PDFs, auxiliary observations and shared nuisances',
            'Validate applicable nuclear response and reproduce a declared numerical reference'])
