"""Read-only schema checks; never executes the downloaded analysis code."""
from pathlib import Path
import io, json, tarfile, hashlib, re, csv
import xml.etree.ElementTree as ET
import numpy as np
P=Path(__file__).resolve().parent

def fits_sed(blob):
    pos=0
    while pos<len(blob):
        cards=[]
        while True:
            new=[blob[pos+i:pos+i+80].decode('ascii') for i in range(0,2880,80)]
            cards+=new;pos+=2880
            if any(x.startswith('END ') for x in new):break
        h={x[:8].strip():x[10:].split('/')[0].strip().strip("'").strip()
           for x in cards if x[8:10]=='= '}
        dims=[int(h['NAXIS'+str(i)]) for i in range(1,int(h.get('NAXIS',0))+1)]
        size=(int(np.prod(dims)) if dims else 0)*abs(int(h.get('BITPIX',8)))//8+int(h.get('PCOUNT',0))
        if h.get('EXTNAME')=='SED':
            fields=[]
            for i in range(1,int(h['TFIELDS'])+1):
                form=h['TFORM'+str(i)];m=re.fullmatch(r'(\d*)(D|E)',form)
                assert m,form
                count=int(m[1] or 1);typ='>f8' if m[2]=='D' else '>f4'
                fields.append((h['TTYPE'+str(i)],typ) if count==1 else (h['TTYPE'+str(i)],typ,(count,)))
            dt=np.dtype(fields);assert dt.itemsize==int(h['NAXIS1'])
            return np.frombuffer(blob,dtype=dt,count=int(h['NAXIS2']),offset=pos),h
        pos+=((size+2879)//2880)*2880
    raise ValueError('SED extension absent')

with tarfile.open(P/'dSphs.tar.gz') as t:
    fits=[m for m in t.getmembers() if m.name.endswith('.fits')]
    npys=[m for m in t.getmembers() if m.name.endswith('.npy')]
    sed_reports=[]
    for m in fits:
        a,h=fits_sed(t.extractfile(m).read())
        assert np.all(a['e_max']>a['e_min'])
        assert np.all(np.isfinite(a['norm_scan'])) and np.all(np.isfinite(a['dloglike_scan']))
        assert np.all(np.diff(a['norm_scan'],axis=1)>=0)
        sed_reports.append({'file':m.name,'bins':len(a),'scan_points':a['norm_scan'].shape[1],
                            'energy_min_MeV':float(a['e_min'].min()),'energy_max_MeV':float(a['e_max'].max())})
    shapes=set()
    for m in npys:
        a=np.load(io.BytesIO(t.extractfile(m).read()),allow_pickle=False)
        assert np.isfinite(a).all();shapes.add(a.shape)
root=ET.parse(P/'cms_exo_20_004.info').getroot();regs=root.findall('region');names=[r.attrib['id'] for r in regs]
assert len(set(names))==len(names)
V=np.zeros((len(regs),len(regs)))
for i,r in enumerate(regs):
    c={e.attrib['region']:float(e.text) for e in r.findall('covariance')}
    assert set(c)==set(names)
    V[i]=[c[n] for n in names]
    assert np.isclose(V[i,i],float(r.findtext('deltanb'))**2,rtol=1e-10)
symerr=float(np.max(np.abs(V-V.T)));assert symerr<1e-8
mineig=float(np.linalg.eigvalsh(V)[0]);assert mineig>=-1e-8
rep={'operation':'public_release_schema_audit','date':'2026-10-09','evaluator_version':None,
 'inference_tier':None,'reason':'No physical evaluator or experimental inference was run',
 'fermi':{'version':2,'SED_files':len(fits),'TS_arrays':len(npys),'TS_shapes':[list(s) for s in sorted(shapes)],
          'all_SED_scans_finite_and_ordered':True,'all_TS_arrays_finite':True,'sample':sed_reports[0],
          'all_SED_energy_ranges_MeV':sorted({(r['energy_min_MeV'],r['energy_max_MeV']) for r in sed_reports}),
          'not_verified':['likelihood normalization and bin factorization','spectral interpolation accuracy',
                          'sample membership and J priors','overlapping fields and published limit reproduction']},
 'cms_monojet':{'regions':len(regs),'covariance_shape':list(V.shape),'max_covariance_asymmetry':symerr,
                'min_covariance_eigenvalue':mineig,'diagonal_matches_error_squared':True,
                'not_verified':['preliminary-versus-final selection agreement','background fit conditioning',
                                'fixed-signal limit reproduction','event-generator and detector acceptance']},
 'files':{f.name:{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
          for f in sorted(P.iterdir()) if f.is_file() and f.suffix not in ['.py'] and f.name!='release_audit.json'}}
(P/'release_audit.json').write_text(json.dumps(rep,indent=2)+'\n')
print(json.dumps({k:v for k,v in rep.items() if k!='files'},indent=2))
