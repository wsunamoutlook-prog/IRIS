"""Use the established application authentication on the compute node only.

No credential is exported to the local machine, argv, receipts, or logs.
The existing loader checks ownership/mode and parses without executing text.
"""
import os
import sys


def main():
    if sys.argv[1:2]!=['resume'] or '--allow-live' not in sys.argv[2:]:
        raise ValueError('Only explicitly authorized live continuation may authenticate')
    from dm_discovery.contact_claude import load_private_key
    from cluster.ac_sm200_c250 import main as resume_main
    os.environ['ANTHROPIC_API_KEY']=load_private_key('/users/wsun47/.anthropic_env')
    try:
        return resume_main()
    finally:
        os.environ.pop('ANTHROPIC_API_KEY',None)


if __name__=='__main__':raise SystemExit(main())
