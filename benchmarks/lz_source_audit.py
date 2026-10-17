"""Finite primary-source refresh for the LZ event programme. No inference."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import argparse
import hashlib
import json
import requests

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    ('lz_home', 'https://lz.lbl.gov/'),
    ('lz_paper_v1', 'https://arxiv.org/html/2609.02823v1'),
    ('lz_abstract', 'https://arxiv.org/abs/2609.02823'),
    ('hepdata_record', 'https://www.hepdata.net/record/182472?format=json'),
    ('hepdata_doi', 'https://doi.org/10.17182/hepdata.182472.v1'),
    ('kinematic_edge', 'https://arxiv.org/abs/2609.02608'),
    ('singlet_doublet', 'https://arxiv.org/abs/2609.07800'),
    ('boosted_momentum', 'https://arxiv.org/abs/2609.11600'),
    ('absorption', 'https://arxiv.org/abs/2609.01592'),
]


class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def text(self):
        if self.tag in ('script', 'style', 'annotation'):
            return ''
        if self.tag == 'math' and self.attrs.get('alttext'):
            return self.attrs['alttext']
        return ' '.join(c if isinstance(c, str) else c.text() for c in self.children)

    def find(self, tag):
        result = [self] if self.tag == tag else []
        for child in self.children:
            if isinstance(child, Node):
                result.extend(child.find(tag))
        return result


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def compact(text):
    return ' '.join(text.split())


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True)
    args = p.parse_args()
    out = ROOT/args.output
    out.mkdir(parents=True, exist_ok=False)
    records = []
    for name, url in SOURCES:
        row = dict(name=name, url=url, retrieved_at=datetime.now(timezone.utc).isoformat(), retries=0)
        try:
            with requests.get(url, stream=True, timeout=(10,25)) as response:
                body = bytearray()
                for chunk in response.iter_content(131072):
                    body.extend(chunk)
                    if len(body)>20_000_000:
                        raise ValueError('20 MB per-source acquisition bound exceeded')
                row.update(http_status=response.status_code,final_url=response.url,
                    content_type=response.headers.get('Content-Type'),bytes=len(body),
                    sha256=hashlib.sha256(body).hexdigest())
                file = out/(name+'.html')
                file.write_bytes(body)
                row['saved_as'] = str(file.relative_to(ROOT))
                hep = name.startswith('hepdata')
                row['role'] = ('unvalidated_release_response' if hep and response.ok else
                    'access_response_not_data' if not response.ok else 'primary_source_document')
                if response.ok and not hep:
                    doc = Document(bytes(body).decode('utf-8', errors='replace')).root
                    row['links'] = [dict(text=compact(a.text()),url=a.attrs.get('href')) for a in doc.find('a')
                        if any(s in a.attrs.get('href','').lower() for s in ('hepdata','2609.','data','preprint','github','zenodo'))]
                    blocks = [dict(id=n.attrs.get('id'),text=compact(n.text())) for n in doc.find('p')]
                    dump(out/(name+'_paragraphs.json'), blocks)
                    if name == 'lz_paper_v1':
                        tables = []
                        for t in doc.find('table'):
                            table = []
                            for tr in t.find('tr'):
                                table.append([dict(text=compact(td.text()),colspan=td.attrs.get('colspan','1'),
                                                   rowspan=td.attrs.get('rowspan','1')) for td in tr.children
                                              if isinstance(td,Node) and td.tag in ('td','th')])
                            tables.append(dict(id=t.attrs.get('id'), rows=table))
                        dump(out/'paper_tables.json',tables)
        except (requests.RequestException,ValueError) as error:
            row.update(status='retrieval_failed',error=str(error))
        records.append(row)
        dump(out/'manifest.json',dict(records=records, release_routes='collaboration home + HEPData record + DOI; no retries',
            inference_status='not_performed',event_dataset_available=False,
            warning='Paragraphs/tables are paper metadata, not an event-level likelihood. Validate any successful HEPData response separately.'))
        print(name,row.get('http_status',row.get('status')),flush=True)


if __name__ == '__main__':
    main()
