"""Read-only PDF vector digitization; not released numerical calibration data."""
from pathlib import Path
import json,hashlib,csv
import pdfplumber
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'benchmarks/lz_non_gaussian_20261025/figure2_reference'
out.mkdir(exist_ok=False)
pdf=ROOT/'data/lz_2d_sources_20261010/paper_v1.pdf'
p=pdfplumber.open(pdf).pages[3]
# Axis ticks from original vector paths, checked against rendered page labels.
x0,x800=87.130944,282.9278192;y5,y3=58.73373175,203.09107712184
rows=[]
for i,f,curve in [(0,'NR','mean'),(1,'NR','q90'),(2,'NR','q10'),(3,'ER','mean'),(5,'ER','q90'),(6,'ER','q10')]:
 c=p.curves[i]
 assert len(c['pts'])>450
 assert (c.get('dash') is None)==(curve=='mean')
 for x,y in c['pts']:
  s1=800*(x-x0)/(x800-x0);log2=5-2*(y-y5)/(y3-y5)
  if 50<=s1<=600:rows.append(dict(kind=f,curve=curve,S1c=s1,log10S2c=log2))
with (out/'curves.csv').open('x') as h:
 w=csv.DictWriter(h,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
protocol=dict(source='https://arxiv.org/pdf/2609.02823v1',pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
 page_zero_based=3,figure=2,method='PDF vector paths with axis-tick affine transform; approximate plot reference',
 curves='Flat energy, fixed S1; solid mean, dashed 10th/90th percentiles per caption',
 sigma_definition_confirmed=False,used_for_fit=False,
 coordinate_reading_tolerance_logS2=.005,
 predeclared_comparison=dict(S1c=[100,200,300,400,500,540,600],mean_abs_logS2=.02,quantile_abs_logS2=.03),
 limitation='No numerical calibration event sample, covariance, or extreme-tail probability supplied by this extraction.')
(out/'provenance.json').write_text(json.dumps(protocol,indent=2)+'\n')
p.to_image(resolution=150).save(out/'source_page.png')
print(json.dumps(dict(points=len(rows),output=str(out))))
