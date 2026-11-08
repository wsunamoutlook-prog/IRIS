"""C-only compact wire protocol and audited terminal-checkpoint continuation.

Production source, evaluator and scientific contract are unchanged. This
supplemental deployment module is separately hashed in the recovery manifest.
"""
import argparse
import copy
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from dm_discovery.agent_providers import strict_json
from dm_discovery.amplitude_agent import immutable
from dm_discovery.contact_claude import ClaudeContactProvider, MODEL, http, load_private_key
from dm_discovery.joint_policy import JointConfig, JointProposal, response_schema
from dm_discovery.joint_search import JointLedger, build_graph, run, runtime_config
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import run_lock

VERSION = 'C-shared-structure-numeric-rows-1'
TOKEN_LIMIT = 16384
CONTEXT_RECEIPT_RESERVE = 4096
ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def compact_context_accounting():
    """C deployment only: count the compact JSON actually sent on the wire.

    The old coordinator counts whitespace-expanded JSON, then appends a small
    memory-selection receipt after trimming. In the actual round-4 checkpoint
    that falsely exceeds 300 kB even though the full wire payload fits. Replace
    only this module's JSON namespace for this coordinator invocation, never
    the process-wide json module. Reserve 4 kB for the appended memory receipt
    and wire instructions while trimming. Whitespace implements that size-only
    reserve and leaves parsed JSON values identical. Canonical digests, saved
    artifact serialization and the provider's final 300 kB guard are unchanged.
    """
    import dm_discovery.joint_search as core
    previous = core.json
    class CompactJSON:
        @staticmethod
        def dumps(value, *args, **kwargs):
            if kwargs.get('indent') is None:
                kwargs.setdefault('separators', (',', ':'))
            encoded = json.dumps(value, *args, **kwargs)
            if (isinstance(value, dict) and value.get('arm')=='C'
                    and 'optimizer' in value and 'memory_hash' in value):
                encoded += ' ' * CONTEXT_RECEIPT_RESERVE
            return encoded
        loads = staticmethod(json.loads)
    core.json = CompactJSON
    try:
        yield
    finally:
        core.json = previous


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wire_schema():
    schema = response_schema()
    schema['properties'].pop('points')
    schema['properties']['support'] = dict(type='array', items=dict(type='object',
        properties=dict(tensor_id=dict(type='string'), degree=dict(type='integer')),
        required=['tensor_id', 'degree'], additionalProperties=False))
    schema['properties']['rows'] = dict(type='array', items=dict(type='array', items=dict(type='number')))
    schema['required'] = list(schema['properties'])
    # Remove unused long-point definitions from the request, keeping weights
    # and relationship schemas. This does not change their validators.
    for name in ('ParameterPoint', 'Selection'):
        schema.get('$defs', {}).pop(name, None)
    return schema


def wire_context(context):
    if context.get('arm') != 'C':
        raise ValueError('Compact transport is restricted to C')
    out = copy.deepcopy(context)
    n = context['optimizer']['agent_batch']
    out['wire_format'] = dict(version=VERSION, required_rows=n,
        support='Declare the shared ordered [{tensor_id,degree},...] once. All rows use exactly this order.',
        row='[mass_GeV, splitting_coordinate, proton0_0, neutron0_0, proton1_0, neutron1_0, ...four coefficients per support item...]',
        labels='Rows have automatic labels a0, a1, ...; use batch:a0 etc in relationships. Do not output labels.',
        exact='Output every row explicitly, exactly '+str(n)+' distinct rows. Never abbreviate, interpolate, use code, or repeat the support in rows.',
        precision='Ordinary JSON numbers with enough precision for your intended parameters; avoid unnecessary decimal digits.',
        unchanged='All original physical bounds, forced support, memory, weights and relationship rules still apply. Degree zero requires proton1=neutron1=0.',
        size='Keep rationale concise; do not reproduce input bin arrays or narrate every row. Return the compact schema only, not the long points objects.')
    # All original feedback and memory values survive unchanged.
    if len(json.dumps(out, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()) > 300000:
        raise ValueError('Essential context plus compact-wire instructions exceeds original limit')
    return out


def decode_wire(raw, context):
    if not isinstance(raw, dict) or set(raw) != set(wire_schema()['properties']):
        raise ValueError('Compact proposal keys differ from schema')
    support = raw['support']; rows = raw['rows']
    if not isinstance(support, list) or not 1 <= len(support) <= 48:
        raise ValueError('Invalid shared support')
    for entry in support:
        if (not isinstance(entry, dict) or set(entry) != {'tensor_id', 'degree'}
                or not isinstance(entry['tensor_id'], str)
                or type(entry['degree']) is not int or entry['degree'] not in (0, 1)):
            raise ValueError('Invalid shared support entry')
    if len({s['tensor_id'] for s in support}) != len(support):
        raise ValueError('Duplicate shared support')
    if not isinstance(rows, list) or len(rows) != context['optimizer']['agent_batch']:
        raise ValueError(f"Exactly {context['optimizer']['agent_batch']} numeric rows required")
    points = []
    for index, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 2 + 4 * len(support):
            raise ValueError('Wrong numeric row width')
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in row):
            raise ValueError('Rows require finite JSON numbers; no booleans or expressions')
        selected = []
        for i, entry in enumerate(support):
            p0, n0, p1, n1 = row[2+4*i:6+4*i]
            if entry['degree'] == 0 and (p1 != 0 or n1 != 0):
                raise ValueError('Degree-zero derivative coefficients must be zero')
            selected.append(dict(entry, proton0=p0, neutron0=n0, proton1=p1, neutron1=n1))
        points.append(dict(label='a'+str(index), mass_GeV=row[0], splitting_coordinate=row[1], selected=selected))
    full = {k:v for k,v in raw.items() if k not in ('support', 'rows')}
    full['points'] = points
    proposal = JointProposal.model_validate(full)
    if proposal.round != context['round'] or proposal.memory_hash != context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    # Existing graph validation still enforces duplicate-point, forced-support,
    # branch, degree, relationship and all amplitude/physical conditions.
    return proposal.model_dump(mode='json')


class CompactCProvider(ClaudeContactProvider):
    def __init__(self, *, audit_dir=None, transport=None, **kwargs):
        self.audit_dir = None if audit_dir is None else Path(audit_dir)
        self.response_meta = None
        backend = transport or http
        def observed(path, key, payload=None):
            value = backend(path, key, payload)
            if payload is not None and isinstance(value, dict):
                # Never retain hidden thinking, secret headers, or raw transport.
                self.response_meta = dict(model=value.get('model'), stop_reason=value.get('stop_reason'),
                                          has_stop_details=bool(value.get('stop_details')))
            return value
        super().__init__(transport=observed, **kwargs)
        self.offline = transport is not None
        if transport is None and not kwargs.get('allow_live', False):
            raise ValueError('Explicit live opt-in required')

    def propose(self, context, schema):
        self.response_meta = None
        wire = wire_context(context); schema = wire_schema()
        identity = dict(round=context['round'], original_context_hash=digest(context),
                        wire_context_hash=digest(wire), schema_hash=digest(schema), version=VERSION)
        if self.audit_dir is not None:
            immutable(self.audit_dir/f'{context["round"]:04d}.request.json',
                      dict(identity, context=wire, response_schema=schema))
        reply = super().propose(wire, schema)
        receipt = dict(identity, safe_response=self.response_meta,
                       usage=reply.get('usage'), response_id=reply.get('response_id'))
        known_cut = (self.response_meta is not None
                     and self.response_meta['model'] == MODEL
                     and self.response_meta['stop_reason'] == 'max_tokens'
                     and reply.get('response_received')
                     and not (reply.get('provider_failure') or {}).get('outcome_unknown'))
        if known_cut:
            reply = {k:v for k,v in reply.items() if k != 'provider_failure'}
            message = 'C proposal rejected: output truncated at max_tokens; no points scored. Use compact numeric rows and a concise rationale.'
            # A JSON string is deliberately not a JointProposal. The unchanged
            # validator records a proposal error, learns it and advances. The
            # received, charged request is never retried or refunded.
            reply.update(text=json.dumps(message), known_output_failure='max_tokens')
            receipt['validation_error'] = message
        elif not reply.get('provider_failure'):
            receipt['wire_response_hash'] = digest(reply.get('text', ''))
            try:
                full = decode_wire(strict_json(reply['text']), context)
                reply['text'] = json.dumps(full, separators=(',', ':'), allow_nan=False)
                receipt['expanded_proposal_hash'] = digest(full)
            except (ValueError, KeyError, TypeError) as exc:
                message = 'C compact proposal rejected: '+str(exc)[:600]
                reply['text'] = json.dumps(message)
                receipt['validation_error'] = message
        reply['transport_version'] = VERSION
        reply['wire_receipt'] = receipt
        if self.audit_dir is not None:
            immutable(self.audit_dir/f'{context["round"]:04d}.receipt.json', receipt)
        return reply


def reopen_checkpoint(root, out):
    """Advance only an already recorded, known billed terminal C rejection.

    The original failure row remains immutable. This inserts a separately
    audited checkpoint transition; no proposal or score is replaced.
    """
    root, out = Path(root), Path(out)
    contract = json.loads((out/'contract.json').read_text())
    if contract['config'].get('arm') != 'C': raise ValueError('Recovery restricted to C')
    cfg = JointConfig.model_validate(contract['config'])
    if source_fingerprint(root) != contract['source_hash']:
        raise ValueError('Production source changed')
    live = contract['provider'].startswith('claude:')
    with run_lock(out):
        ledger = JointLedger(out, runtime_config(cfg, live))
        if ledger.counters()['unresolved']:
            raise ValueError('Unresolved work; refusing to advance')
        folder = out/'output_recovery_v1'; folder.mkdir(exist_ok=True)
        prepared = folder/'prepared.json'; applied = folder/'applied.json'
        options = dict(configurable={'thread_id':'joint_C'}, recursion_limit=max(500, cfg.rounds*8+10))
        with sqlite3.connect(out/'checkpoints.sqlite', check_same_thread=False) as conn:
            saver = SqliteSaver(conn, serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
            app = build_graph(root, cfg, out, [], ledger, None, None, live=live).compile(checkpointer=saver)
            state = app.get_state(options)
            if applied.exists():
                receipt = json.loads(applied.read_text())
                if receipt['script_hash'] != sha(__file__) or receipt['contract_hash'] != digest(contract):
                    raise ValueError('Recovery script/contract changed')
                return receipt
            if prepared.exists():
                proof = json.loads(prepared.read_text())
                if proof['script_hash'] != sha(__file__) or proof['contract_hash'] != digest(contract):
                    raise ValueError('Recovery preparation changed')
                if state.next == ('advance',) and not state.values.get('provider_failure'):
                    if digest(state.values.get('memory')) != proof['memory_hash']:
                        raise ValueError('Checkpoint memory changed')
                    receipt = dict(proof, new_checkpoint=state.config, next_nodes=list(state.next))
                    immutable(applied, receipt); return receipt
            if state.next or not state.values.get('provider_failure'):
                raise ValueError('Expected terminal failed checkpoint')
            r = state.values['round']; memory = state.values['memory']
            if r >= cfg.rounds or ledger._counts['provider'] >= cfg.api_budget:
                raise ValueError('No remaining proposal budget')
            if [row['round'] for row in memory] != list(range(1, r+1)):
                raise ValueError('Noncontiguous checkpoint history')
            for row in memory:
                if json.loads((out/'rounds'/f'{row["round"]:04d}.json').read_text()) != row:
                    raise ValueError('Checkpoint/round record mismatch')
            row = memory[-1]
            if row.get('points_ref') or row.get('best_q') or row.get('best'):
                raise ValueError('Failed round unexpectedly has scored points')
            provider_entries = [e for e in ledger.rows if e['event']=='reserved'
                and e['kind']=='provider' and e['identity'].get('round')==r]
            if len(provider_entries) != 1: raise ValueError('Ambiguous failed provider reservation')
            wrapped = json.loads(ledger.result_path('provider', provider_entries[0]['key']).read_text())
            v = wrapped.get('value') or {}; fail = v.get('provider_failure') or {}
            if not (wrapped['status']=='returned' and v.get('response_received')
                    and v.get('transport_attempted') and v.get('model')==MODEL
                    and fail==dict(code='unexpected_model_or_incomplete_response')
                    and v.get('usage', {}).get('output_tokens')==TOKEN_LIMIT
                    and row.get('provider_failure')==fail and state.values['provider_failure']==fail):
                raise ValueError('Failure is not the known received C token-limit rejection')
            # All original files are already snapshotted/copied by the deployment.
            # Keep a small self-contained pre-transition record here too.
            proof = dict(version=VERSION, script_hash=sha(__file__), contract_hash=digest(contract),
                previous_checkpoint=state.config, failed_round=r, next_round=r+1,
                failed_reply_hash=digest(wrapped), memory_hash=digest(memory),
                journal_sha256=sha(out/'work.jsonl'), counters_before=ledger.counters(),
                remaining_proposal_calls=cfg.api_budget-ledger._counts['provider'],
                point_ceiling=cfg.point_budget, meaning='Keep billed failure and all results; advance, never replay')
            immutable(prepared, proof)
            if (out/'summary.json').exists():
                immutable(folder/'summary_before.json', json.loads((out/'summary.json').read_text()))
            app.update_state(options, dict(provider_failure={}, response={}, error='', items=[],
                proposal={}, result={}, points_ref={}), as_node='remember')
            after = app.get_state(options)
            if after.next != ('advance',) or digest(after.values['memory']) != proof['memory_hash']:
                raise RuntimeError('Unexpected recovery transition')
            receipt = dict(proof, new_checkpoint=after.config, next_nodes=list(after.next))
            immutable(applied, receipt)
            return receipt


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--credential', type=Path)
    p.add_argument('--allow-live', action='store_true')
    p.add_argument('--prepare-only', action='store_true')
    args = p.parse_args()
    if not args.prepare_only and (not args.allow_live or args.credential is None):
        p.error('Live continuation needs explicit opt-in and credential path')
    receipt = reopen_checkpoint(args.root, args.output)
    if args.prepare_only:
        print(json.dumps(receipt, indent=2)); return
    contract = json.loads((args.output/'contract.json').read_text())
    cfg = JointConfig.model_validate(contract['config'])
    provider = CompactCProvider(key=load_private_key(args.credential), allow_live=True,
                                audit_dir=args.output/'compact_transport_v1')
    with compact_context_accounting():
        summary = run(args.root, cfg, args.output, inventory=args.inventory, physical=True,
                      provider=provider, allow_live=True, resume=True)
    print(json.dumps(summary, indent=2))
    if summary['status']=='blocked': raise SystemExit(1)


if __name__ == '__main__': main()
