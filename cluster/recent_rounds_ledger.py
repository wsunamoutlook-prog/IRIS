"""Opt-in operational startup checks; frozen physics/source files stay unchanged.

Only previously verified, unchanged older result payloads can be reused.
The entire journal, every provider response and every profile/accounting result
are still checked. New/unverified payloads and the most recent proposal rounds
are always read and hashed. This does not detect silent old-file bit corruption
that leaves all recorded filesystem metadata unchanged until that file is read.
"""
import hashlib
import json
import stat
import time
from datetime import datetime, timezone
from pathlib import Path

from dm_discovery.joint_search import JointLedger
from dm_discovery.schemas import digest
from dm_discovery.storage import read_jsonl, write_json

VERSION = 'joint-recent-results-startup-1'


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for data in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()


def fingerprint(path):
    s = Path(path).lstat()
    if not stat.S_ISREG(s.st_mode):
        raise RuntimeError('Result is not a regular file: ' + str(path))
    return [s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


class RecentJointLedger(JointLedger):
    """Caller retains the original run lock, checkpoint and scientific gates."""

    def __init__(self, out, config, *, recent_rounds=3, force_full=False,
                 verified_recovery=None):
        if type(recent_rounds) is not int or recent_rounds not in (1, 3):
            raise ValueError('Explicit recent-round window must be 1 or 3')
        if config.family_reflection != 'off':
            raise ValueError('Recent-round startup is only supported without family reflection')
        self.out, self.config = Path(out), config
        self.path = self.out / 'work.jsonl'
        self.recent_rounds = recent_rounds
        self.cache_dir = self.out / 'startup_integrity'
        self._verified = {}
        self._last_published_provider = 0
        before = self._signature()
        self.rows = read_jsonl(self.path)
        self.reserved, self.completed = {}, {}
        self._counts, self._units = dict.fromkeys(self.kinds, 0), dict.fromkeys(self.kinds, 0)
        self._provider_results = []
        self._optimizer_evaluations = self._converged_profiles = 0
        previous, round_index = '0' * 64, 0
        completions = []
        for index, row in enumerate(self.rows):
            body = {k:v for k,v in row.items() if k != 'hash'}
            if row['previous'] != previous or digest(body) != row['hash']:
                raise RuntimeError('Changed work journal')
            previous = row['hash']
            key = (row['kind'], row['key'])
            self.result_path(*key)  # Validate kind and key before using a path.
            if row['event'] == 'reserved':
                if key in self.reserved:
                    raise RuntimeError('Duplicate reservation')
                if row['kind'] == 'provider':
                    r = row['identity'].get('round')
                    if type(r) is not int or r != round_index + 1:
                        raise RuntimeError('Recent-round startup requires consecutive proposal rounds')
                    round_index = r
                self.reserved[key] = row
                self._counts[row['kind']] += 1
                self._units[row['kind']] += row['units']
            elif row['event'] == 'completed':
                if key not in self.reserved or key in self.completed:
                    raise RuntimeError('Unpaired completion')
                self.completed[key] = row
                completions.append((index, round_index, key, row))
            else:
                raise RuntimeError('Unknown journal event')
        if self._signature() != before:
            raise RuntimeError('Journal changed during startup verification')

        cache, reason = (None, 'explicit_full') if force_full else self._load_cache()
        seed = None
        if cache is None and not force_full and verified_recovery is not None:
            # A legacy completed full scan can seed this optimization without
            # restarting or changing its running producer. Strict evidence and
            # file ctime/mtime bounds apply; unsupported evidence fails closed.
            seed = self._load_recovery_seed(Path(verified_recovery))
            reason = 'verified_legacy_full_scan'
        threshold = max(1, round_index - recent_rounds + 1)
        deep, reused = dict.fromkeys(self.kinds, 0), dict.fromkeys(self.kinds, 0)
        bytes_read = 0
        for index, r, key, row in completions:
            path = self.result_path(*key)
            try:
                stamp = fingerprint(path)
            except FileNotFoundError as exc:
                raise RuntimeError('Missing immutable work result: ' + str(path)) from exc
            name = key[0] + '/' + key[1]
            prior = None if cache is None else cache['files'].get(name)
            reusable = bool(prior and index < cache['journal_rows']
                            and prior == [row['result_hash'], stamp])
            if seed is not None and index < seed['journal_rows']:
                reusable = stamp[2] <= seed['verified_ns'] and stamp[3] <= seed['verified_ns']
            # Even before the first proposal, unclassified work is deep checked.
            check = key[0] in ('provider', 'profile') or r == 0 or r >= threshold or not reusable
            if check:
                result = json.loads(path.read_text())
                if digest(result) != row['result_hash'] or fingerprint(path) != stamp:
                    raise RuntimeError('Changed immutable work result: ' + str(path))
                self._account_result(key[0], result)
                deep[key[0]] += 1
                bytes_read += stamp[1]
            else:
                reused[key[0]] += 1
            self._verified[name] = [row['result_hash'], stamp]
        if self._signature() != before:
            raise RuntimeError('Journal changed during startup verification')
        self._journal_signature = before
        self.verification_report = dict(version=VERSION,
            at_utc=datetime.now(timezone.utc).isoformat(), recent_rounds=recent_rounds,
            mode='recent' if sum(reused.values()) else 'full', cache_reason=reason,
            last_proposal=round_index, first_recent_proposal=threshold,
            deep_checked=deep, reused_older_payloads=reused, payload_bytes_read=bytes_read,
            all_journal_records_checked=len(self.rows), all_provider_responses_checked=True,
            all_profile_accounting_checked=True, unresolved=len(self.reserved)-len(self.completed),
            old_contents_rehashed=not bool(sum(reused.values())),
            limitation='Older payloads rely on prior verification and unchanged inode/size/mtime/ctime; silent bit corruption without metadata change is detected only upon later checked access or a full audit.',
            scientific_contract_unchanged=True, original_budget_preserved=True,
            physical_scores=0, paid_requests=0)
        self._publish()

    def _identity(self):
        path = self.out / 'contract.json'
        return dict(out=str(self.out.resolve()), config_hash=digest(self.config.model_dump(mode='json')),
                    contract_sha256=file_sha(path) if path.exists() else None)

    def _load_cache(self):
        latest = self.cache_dir / 'latest.json'
        if not latest.exists():
            return None, 'no_prior_receipt'
        try:
            if self.cache_dir.is_symlink() or latest.is_symlink():
                raise ValueError('Verification cache must not be a symlink')
            pointer = json.loads(latest.read_text())
            receipt = self.cache_dir / pointer['file']
            if receipt.parent.resolve() != self.cache_dir.resolve() or receipt.is_symlink():
                raise ValueError('Invalid receipt path')
            if file_sha(receipt) != pointer['sha256']:
                raise ValueError('Receipt bytes changed')
            r = json.loads(receipt.read_text())
            if r['version'] != VERSION or r['identity'] != self._identity():
                raise ValueError('Receipt identity differs')
            n = r['journal_rows']
            if type(n) is not int or not 0 < n <= len(self.rows) or self.rows[n-1]['hash'] != r['journal_tail']:
                raise ValueError('Receipt journal prefix differs')
            if not isinstance(r['files'], dict):
                raise ValueError('Invalid result metadata')
            return r, 'matching_prior_receipt'
        except (OSError, ValueError, KeyError, TypeError):
            # No evidence is discarded, and an invalid optimization never
            # weakens the original full result check.
            return None, 'unusable_receipt_full_fallback'

    def _load_recovery_seed(self, path):
        r = json.loads(path.read_text())
        if (r.get('status') != 'passed' or r.get('real_api_calls') != 0
                or r.get('physical_scores') != 0 or not r.get('history_preserved')
                or not r.get('budget_preserved') or not r.get('startup_will_reverify_full_ledger')
                or Path(r['campaign']).resolve() / ('run_' + r['arm']) != self.out.resolve()
                or file_sha(self.out/'contract.json') != r['contract_sha256']):
            raise ValueError('Recovery receipt is not a verified unchanged run')
        phase = r.get('full_result_verification', {})
        proof_path = path.parent/'prior_phase_evidence.json'
        if file_sha(proof_path) != phase.get('evidence_sha256'):
            raise ValueError('Prior full-verification evidence changed')
        proof = json.loads(proof_path.read_text())
        if (proof['successful_boundary'] != r['boundary']
                or proof['verified_at_utc'] != phase['verified_at_utc']
                or proof['preflight_job'] != phase['reused_from_job']):
            raise ValueError('Prior full-verification phase differs')
        for name, h in proof['archived_files'].items():
            archived = path.parent/name
            if (archived.parent.resolve() != path.parent.resolve() or archived.is_symlink()
                    or file_sha(archived) != h):
                raise ValueError('Archived verification evidence changed')
        n = next((i+1 for i,row in enumerate(self.rows) if row['hash'] == r['boundary']['journal_hash']), None)
        if n is None:
            raise ValueError('Verified journal prefix missing')
        h = hashlib.sha256()
        with self.path.open('rb') as f:
            for _ in range(n):
                line = f.readline()
                if not line.endswith(b'\n'):
                    raise ValueError('Incomplete verified journal prefix')
                h.update(line)
        if h.hexdigest() != r['journal_sha256']:
            raise ValueError('Verified journal bytes changed')
        # Exact old rounds, not just their count, bind the full-scan evidence.
        history = [json.loads((self.out/'rounds'/f'{i:04d}.json').read_text())
                   for i in range(1, r['boundary']['closed_rounds']+1)]
        if digest(history) != r['boundary']['history_hash']:
            raise ValueError('Verified historical rounds changed')
        return dict(journal_rows=n, verified_ns=int(datetime.fromisoformat(phase['verified_at_utc']).timestamp()*1e9))

    def _publish(self):
        if (not self.rows or set(self.reserved) != set(self.completed)
                or len(self._verified) != len(self.completed)
                or not (self.out/'contract.json').is_file()):
            return
        self.cache_dir.mkdir(exist_ok=True)
        if self.cache_dir.is_symlink():
            raise RuntimeError('Verification cache must not be a symlink')
        name = str(time.time_ns()) + '_' + self.rows[-1]['hash'][:12] + '.json'
        r = dict(version=VERSION, identity=self._identity(), journal_rows=len(self.rows),
                 journal_tail=self.rows[-1]['hash'], files=self._verified,
                 checked_at_utc=datetime.now(timezone.utc).isoformat(),
                 startup_report=self.verification_report)
        write_json(self.cache_dir/name, r, exclusive=True)
        write_json(self.cache_dir/'latest.json', dict(file=name, sha256=file_sha(self.cache_dir/name)))
        self._last_published_provider = self._counts['provider']

    def complete(self, kind, identity, result):
        value = super().complete(kind, identity, result)
        key = digest(identity)
        # The inherited immutable write has just checked/written this exact
        # result. Preserve this fingerprint rather than refreshing old entries.
        self._verified[kind+'/'+key] = [digest(value), fingerprint(self.result_path(kind,key))]
        return value

    def assert_unchanged(self):
        super().assert_unchanged()
        # Called at the original graph's round boundary, under its run lock.
        # Persist verified-at-write results at most every three proposals.
        if self._counts['provider'] - self._last_published_provider >= 3:
            self._publish()
