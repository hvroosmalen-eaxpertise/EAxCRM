"""Generate the logical data model (LDM) in EAxCRM.qea from Markdown.

Thin wrapper: the logic lives in EAxModelSkills (engine/ldm_generate.py), and
EAxCRM's paths and names live in eacrm_configs.LDM.

Usage:
    python generate_ldm_from_md.py [--qea M:\\path\\EAxCRM.qea] [--md M:\\path\\EAxCRM-DataModel.md]

Idempotent: a GUID map in the state directory links MD and EA GUIDs.
'LDM' distinguishes this UML-class-based logical model from the physical
data model (PDM), which uses <<table>>-stereotyped classes and lives under pdm/.
"""
import argparse
import sys

from eacrm_configs import LDM, SCRIPT_DIR
from ldm_generate import run_ldm_generate


def main():
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="Generate UML data model in EAxCRM.qea")
    parser.add_argument("--qea", default=LDM.default_qea)
    parser.add_argument("--md", default=LDM.default_md)
    parser.add_argument("--state-dir", default=SCRIPT_DIR,
                        help="Directory for the changelog and GUID-map files (default: script dir). "
                             "Override in tests so runs against a sandboxed --qea don't touch the real ones.")
    args = parser.parse_args()
    run_ldm_generate(LDM, qea_path=args.qea, md_path=args.md, state_dir=args.state_dir)


if __name__ == "__main__":
    main()
