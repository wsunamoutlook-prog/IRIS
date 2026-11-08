"""Resolve only this checkpoint's freshly generated preparation artifacts."""
from pathlib import Path


def prepared_paths(root,output,record):
    root,output=Path(root).resolve(),Path(output).resolve()
    if record.get('prepared_output')!=str(output):
        raise ValueError('Preparation belongs to a different output checkpoint')
    paths=record.get('artifact_paths')
    if not isinstance(paths,dict) or set(paths)!={'inventory','poles','fixed'}:
        raise ValueError('Missing current preparation artifact paths')
    allowed=(root/'benchmarks/continuation_checks').resolve()
    result={}
    for name in ('inventory','poles','fixed'):
        rel=Path(paths[name])
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe preparation path')
        target=(root/rel).resolve()
        if not target.is_relative_to(allowed) or not allowed.is_relative_to(root):
            raise ValueError('Preparation artifacts outside this isolated project')
        if not target.is_dir():raise ValueError('Missing current preparation artifact directory')
        result[name]=target
    if len({p.parent for p in result.values()})!=1:
        raise ValueError('Preparation artifacts come from different checks')
    return result
