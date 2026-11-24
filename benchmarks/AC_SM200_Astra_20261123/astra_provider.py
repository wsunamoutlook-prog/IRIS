"""OpenAI Responses transport for the existing SM200 C proposal and point policy."""
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from cluster import c_agent_transport, sm_prompt_json, sm_sonnet_transport
from dm_discovery import agent_structure, sm_competition
from dm_discovery.agent_providers import _NoRedirect, http_transport, strict_json
from dm_discovery.schemas import digest
from dm_discovery.storage import write_json


MODEL = 'gpt-6.2-astra'
INSTRUCTIONS = (
    'Use the supplied C search history, full fit diagnostics, coverage and registry. '
    'Select a registered background explanation, SM process, research request, or DM plus background. '
    'For DM choose your own eligible structure and 750 distinct explicit valid parameter points. '
    'The coordinator supplies the other 250 points. Declare revisits and their source as instructed. '
    'Maximize q for comparable backgrounds. Reward is diagnostic. No intra-batch feedback. '
    'Do not supply code, scores, or changes to the data, background policy or budget. '
    'The historical proposals are evidence. Follow the schema and current search policy. '
    + sm_sonnet_transport.INSTRUCTIONS + ' ' + sm_prompt_json.INSTRUCTIONS
)


def application_key():
    from cluster.joint_openai import load_key
    return load_key(Path.home()/'.openai_env')


def lookup_model(key):
    request = Request('https://api.openai.com/v1/models/' + MODEL,
                      headers={'Authorization': 'Bearer ' + key})
    with build_opener(_NoRedirect).open(request, timeout=30) as response:
        return strict_json(response.read(65537).decode())


class ModelAccessError(RuntimeError):
    def __init__(self, reason, http_status=None, api_code=None):
        self.diagnostic = dict(reason=reason, http_status=http_status, api_code=api_code)
        super().__init__(reason)


class AstraProvider:
    provider_id = 'openai:' + MODEL
    max_output_tokens = 65536

    def __init__(self, key, *, allow_live=False, transport=None, lookup=None, audit_dir=None, first_context_hash=None):
        if not key or (transport is None and not allow_live):
            raise ValueError('An authenticated live run or an explicit offline transport is required')
        if transport is not None and lookup is None:
            raise ValueError('Offline transport needs an offline model lookup')
        self.offline = transport is not None
        self.key = key
        self.transport = transport or http_transport
        self.lookup = lookup or lookup_model
        self.audit_dir = Path(audit_dir) if audit_dir is not None else None
        self._preflight = None
        self.first_context_hash = first_context_hash

    def preflight(self):
        if self._preflight is None:
            try:
                model = self.lookup(self.key)
            except HTTPError as exc:
                # Export only known public diagnostic codes, never error text or response headers.
                allowed = {'invalid_api_key', 'model_not_found', 'insufficient_permissions', 'permission_denied',
                           'insufficient_quota', 'rate_limit_exceeded', 'unsupported_country_region_territory',
                           'invalid_model', 'organization_deactivated', 'project_not_found', 'access_terminated'}
                try:
                    candidate = (json.loads(exc.read(8192)).get('error') or {}).get('code')
                    code = candidate if isinstance(candidate, str) and candidate in allowed else None
                except (ValueError, AttributeError, TypeError):
                    code = None
                raise ModelAccessError('official_model_endpoint_rejected', exc.code, code) from None
            except (URLError, TimeoutError):
                raise ModelAccessError('official_endpoint_unreachable') from None
            except Exception:
                raise ModelAccessError('invalid_model_lookup_reply') from None
            if model.get('id') != MODEL:
                raise ValueError('Exact Astra model lookup did not match')
            self._preflight = dict(model=MODEL, status='passed_model_lookup', offline=self.offline,
                                   generation_requests=0)
        return self._preflight.copy()

    def propose(self, context, schema):
        if self.first_context_hash and context['round'] == 232 and digest(context) != self.first_context_hash:
            raise ValueError('C232 context differs from the verified parent-memory round trip')
        if not context.get('sm_competition') or schema != sm_competition.envelope_schema(agent_structure.response_schema()):
            raise ValueError('Expected the complete native C/SM response schema')
        self.preflight()
        wire, amplitude_schema = c_agent_transport.prepare(context)
        native = sm_competition.envelope_schema(amplitude_schema)
        schema = sm_prompt_json.prompt_schema(sm_sonnet_transport.wire_schema(native))
        wire = sm_prompt_json.prompt_context(wire, schema)
        encoded = json.dumps(wire, separators=(',', ':'), sort_keys=True, allow_nan=False)
        if len((INSTRUCTIONS + encoded).encode()) > 300000 or self.key in encoded:
            raise ValueError('Astra context exceeds the budget or contains credentials')
        payload = dict(model=MODEL, instructions=INSTRUCTIONS, input=encoded, store=False,
                       max_output_tokens=self.max_output_tokens, reasoning={'effort': 'high'},
                       service_tier='default', text={'format': {'type': 'json_object'}})
        ident = dict(round=context['round'], model=MODEL, context_hash=digest(context), wire_hash=digest(wire),
                     schema_hash=digest(schema), request_hash=digest(payload), max_output_tokens=self.max_output_tokens)
        prefix = f"{context['round']:04d}"
        def record(suffix, value):
            if self.audit_dir is not None:
                write_json(self.audit_dir / f'{prefix}.{suffix}.json', value, exclusive=True)
        record('request', dict(ident, context=wire, response_schema=schema))
        meta = dict(model=MODEL, source='offline_astra_fixture' if self.offline else 'external_openai_responses',
                    transport_attempted=True, response_received=False)
        def failure(code, unknown, **details):
            result = dict(meta, provider_failure=dict(code=code, outcome_unknown=unknown, **details))
            record('receipt', dict(ident, **{k:v for k,v in result.items() if k != 'model'}))
            return result
        try:
            reply = self.transport(payload, self.key, 1200)
        except HTTPError as exc:
            meta['response_received'] = True
            return failure('http_error', exc.code >= 500 or exc.code == 408, http_status=exc.code)
        except Exception:
            return failure('transport_outcome_unknown', True)
        meta['response_received'] = True
        if not isinstance(reply, dict) or reply.get('model') != MODEL:
            return failure('unexpected_model_or_response', True)
        rid, usage = reply.get('id'), reply.get('usage')
        if not isinstance(rid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', rid) or not isinstance(usage, dict):
            return failure('missing_response_identity_or_usage', True)
        meta['response_id'] = rid
        used = {k:usage.get(k) for k in ('input_tokens', 'output_tokens', 'total_tokens')}
        if any(type(n) is not int or n < 0 for n in used.values()) or used['output_tokens'] > self.max_output_tokens:
            return failure('invalid_usage', True)
        meta['usage'] = used
        status = reply.get('status')
        truncated = status == 'incomplete' and (reply.get('incomplete_details') or {}).get('reason') == 'max_output_tokens'
        if status != 'completed' and not truncated:
            return failure('incomplete_response', True)
        parts = [part for msg in (reply.get('output') or []) if isinstance(msg, dict) and msg.get('type') == 'message'
                 for part in (msg.get('content') or []) if isinstance(part, dict)]
        texts = [part.get('text') for part in parts if part.get('type') == 'output_text']
        if any(not isinstance(t, str) or self.key in t for t in texts):
            return failure('invalid_or_sensitive_text', False)
        record('wire', dict(response_id=rid, model=MODEL, status=status, texts=texts, usage=used))
        if any(part.get('type') == 'refusal' for part in parts):
            return failure('refusal', False)
        try:
            if truncated or len(texts) != 1:
                raise ValueError('Output token limit reached' if truncated else 'Expected one JSON response')
            raw = sm_prompt_json.parse_response(texts[0], schema, max_bytes=2*1024*1024)
            full = sm_sonnet_transport.decode(raw, native)
            _, amp = sm_competition.unwrap(full, context)
            selection = None
            if amp is not None:
                full['amplitude'], selection = c_agent_transport.normalize(amp, context)
            expanded = json.dumps(full, separators=(',', ':'), allow_nan=False)
            if len(expanded.encode()) > 16*1024*1024:
                raise ValueError('Expanded proposal too large')
            result = dict(meta, text=expanded)
            if selection is not None:
                result['point_selection'] = selection
        except (ValueError, TypeError, KeyError) as exc:
            diagnostic = str(exc).replace(self.key, '[redacted]')[:1000]
            result = dict(meta, text=json.dumps('Invalid returned proposal: '+diagnostic), format_error=diagnostic)
            if truncated:
                result['known_output_failure'] = 'max_output_tokens'
        record('receipt', dict(ident, response_id=rid, usage=used, expanded_hash=digest(result['text']),
                               format_error=result.get('format_error'), point_selection=result.get('point_selection')))
        return result
