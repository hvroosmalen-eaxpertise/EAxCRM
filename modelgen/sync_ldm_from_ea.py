"""Read the logical data model (LDM) from EAxCRM.qea and write it as Markdown.

Reverse of generate_ldm_from_md.py:
  generate:  MD → EA (creates/updates elements, attributes, relationships)
  sync:      EA → MD (reads current EA state, writes MD file)

Thin wrapper: the logic lives in EAxModelSkills (engine/ldm_sync.py). Reads go
through EA's interop only (ea_session.sql_rows, which runs a SELECT via
Repository.SQLQuery). Paths and names live in eacrm_configs.LDM.

Usage:
    python sync_ldm_from_ea.py [--qea M:\\path\\EAxCRM.qea] [--md M:\\path\\EAxCRM-DataModel.md]
"""
import argparse
import sys

from eacrm_configs import LDM
from ldm_sync import run_ldm_sync


def main():
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="Sync data model from EA to Markdown")
    parser.add_argument("--qea", default=LDM.default_qea)
    parser.add_argument("--md", default=LDM.default_md)
    args = parser.parse_args()
    run_ldm_sync(LDM, qea_path=args.qea, md_path=args.md)


if __name__ == "__main__":
    main()
