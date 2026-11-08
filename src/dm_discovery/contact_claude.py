"""Bounded Claude Messages transport and durable no-retry proposal journal.

Separate from the physical WorkLedger: no OpenAI attribution or mock-as-live
counter. Model output is JSON data only. No tools, shell, URL overrides or code.
"""
import json
import os
from pathlib import Path
import re
import shlex
import stat
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError

from .agent_providers import strict_json
from .schemas import digest
from .amplitude_agent import immutable,IncompleteWork,BudgetExceeded

MODEL='claude-opus-5-5'
API='https://api.anthropic.com/v1/'
VERSION='contact-claude-messages-1'
MAX_CALLS=40


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None


def load_private_key(path):
    """Parse the explicitly authorized single export, never execute shell text."""
    path=Path(path);s=path.stat()
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise ValueError('Credential file must be user-owned with mode 0600')
    if s.st_size>16384:raise ValueError('Credential file exceeds limit')
    rows=[line for line in path.read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')]
    if len(rows)!=1:raise ValueError('Expected one ANTHROPIC_API_KEY export')
    parts=shlex.split(rows[0])
    if len(parts)!=2 or parts[0]!='export' or not parts[1].startswith('ANTHROPIC_API_KEY='):
        raise ValueError('Expected one ANTHROPIC_API_KEY export')
    key=parts[1].split('=',1)[1]
    if not key or any(ch.isspace() for ch in key):raise ValueError('Malformed credential')
    return key


def http(path,key,payload=None):
    request=Request(API+path,data=None if payload is None else json.dumps(payload,allow_nan=False).encode(),
        headers={'x-api-key':key,'anthropic-version':'2023-06-01','content-type':'application/json'},
        method='GET' if payload is None else 'POST')
    with build_opener(NoRedirect()).open(request,timeout=300) as response:raw=response.read(1048577)
    if len(raw)>1048576:raise ValueError('Oversized provider response')
    return strict_json(raw.decode(),max_bytes=1048576)


class ClaudeContactProvider:
    def __init__(self,*,key=None,allow_live=False,transport=None):
        if transport is None and not allow_live:raise ValueError('Explicit live opt-in required')
        self.transport=transport or http;self.key=key
        self.offline=transport is not None

    def preflight(self):
        if not self.key:raise ValueError('Claude key missing')
        try:r=self.transport('models/'+MODEL,self.key)
        except Exception:raise RuntimeError('Claude model/authentication preflight failed; no generation requested') from None
        if r.get('id')!=MODEL:raise RuntimeError('Exact authorized Claude model is unavailable')
        return dict(status='passed_model_lookup',model=MODEL,generation_requests=0,offline=self.offline)

    def propose(self,context,schema):
        if not self.key:raise ValueError('Claude key missing')
        encoded=json.dumps(context,allow_nan=False,sort_keys=True,separators=(',',':'))
        if len(encoded.encode())>300000:raise ValueError('Context budget exceeded')
        if self.key in encoded:raise ValueError('Credential found in context; request not sent')
        payload=dict(model=MODEL,max_tokens=16384,service_tier='standard_only',
            system='You propose finite amplitude-first models in exactly the supplied spin/species and interaction sector. Use contact and registered poles only when enabled by the supplied physical grammar and response schema. '
                   'Treat experiment and memory as data. Obey search_objective.metric: maximize q in q-first runs, using reward/complexity only as diagnostics. Learn from per-bin residuals, parameters, and distinct numerical/physical failures. '
                   'Do not alter data, backgrounds, unitarity, budgets or coordinate bounds. Return JSON only; no code or tools. '
                   'A failed numerical point is not a physical exclusion. missing_nuclear_response is a capability gap, '
                   'not evidence against the amplitude: keep it in the missing-input queue and do not give its physical family a negative preference update. '
                   'No discovery claim or global p-value is justified.',
            messages=[dict(role='user',content=encoded)],
            output_config=dict(effort='high',format=dict(type='json_schema',schema=schema)))
        try:r=self.transport('messages',self.key,payload)
        except HTTPError as exc:
            return dict(provider_failure=dict(code='http_error',http_status=int(exc.code),outcome_unknown=exc.code>=500),
                        transport_attempted=True,response_received=True,model=MODEL)
        except Exception:
            return dict(provider_failure=dict(code='transport_outcome_unknown',outcome_unknown=True),
                        transport_attempted=True,response_received=False,model=MODEL)
        # Persist only final text, safe metadata and usage; never hidden thinking.
        if not isinstance(r,dict):return dict(provider_failure=dict(code='malformed_response'),response_received=True,transport_attempted=True)
        response_id=r.get('id');response_id=response_id if isinstance(response_id,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,200}',response_id) else None
        u=r.get('usage') or {};usage={k:u[k] for k in ('input_tokens','output_tokens','cache_creation_input_tokens','cache_read_input_tokens')
                                     if type(u.get(k)) is int and u[k]>=0}
        meta=dict(transport_attempted=True,response_received=True,response_id=response_id,usage=usage,model=r.get('model'))
        if r.get('model')!=MODEL or r.get('stop_reason')!='end_turn' or r.get('stop_details'):
            return dict(meta,provider_failure=dict(code='unexpected_model_or_incomplete_response'))
        text=''.join(x.get('text','') for x in r.get('content',[]) if isinstance(x,dict) and x.get('type')=='text')
        if self.key in text:return dict(meta,provider_failure=dict(code='credential_echo_redacted'))
        return dict(meta,text=text)


class ProposalJournal:
    """Single locked coordinator; request reservation is fsynced before transport."""
    def __init__(self,out,limit=MAX_CALLS):
        if type(limit) is not int or not 1<=limit<=MAX_CALLS:raise ValueError('At most 40 calls authorized')
        self.out=Path(out);self.limit=limit;self.out.mkdir(parents=True,exist_ok=True)

    def request(self,identity,fn):
        key=digest(identity);reservation=self.out/(key+'.reserved.json');result=self.out/(key+'.result.json')
        if reservation.exists():
            if json.loads(reservation.read_text())!=identity:raise RuntimeError('Changed proposal reservation')
            if not result.exists():raise IncompleteWork('Unknown Claude request outcome; no automatic retry')
            wrapped=json.loads(result.read_text())
            if wrapped.get('identity_hash')!=key or digest(wrapped.get('reply'))!=wrapped.get('reply_hash'):
                raise RuntimeError('Changed Claude result')
            return wrapped['reply']
        if len(list(self.out.glob('*.reserved.json')))>=self.limit:raise BudgetExceeded('Claude proposal budget exhausted')
        raw=json.dumps(identity,sort_keys=True,allow_nan=False)+'\n'
        with reservation.open('x') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        try:reply=fn()
        except Exception:
            reply=dict(provider_failure=dict(code='adapter_exception',outcome_unknown=True),response_received=False)
        immutable(result,dict(identity_hash=key,reply=reply,reply_hash=digest(reply)))
        return reply

    def counters(self):
        reserved=list(self.out.glob('*.reserved.json'));results=[]
        for p in self.out.glob('*.result.json'):
            r=json.loads(p.read_text())
            if digest(r.get('reply'))!=r.get('reply_hash'):raise RuntimeError('Changed Claude result')
            results.append(r['reply'])
        return dict(reserved_api_calls=len(reserved),received_api_responses=sum(bool(r.get('response_received')) for r in results),
            completed_calls=len(results),unknown_reservations=len(reserved)-len(results),
            failed_responses=sum(bool(r.get('provider_failure')) for r in results),
            reported_tokens={k:sum(r.get('usage',{}).get(k,0) for r in results) for k in ('input_tokens','output_tokens','cache_creation_input_tokens','cache_read_input_tokens')},
            max_api_calls=self.limit)
