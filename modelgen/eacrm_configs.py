"""EAxCRM's concrete BPMN and wireframe configs.

The generic ProcessConfig / WireframeFlow types and the engines live in the
shared EAxModelSkills repo. This file only holds EAxCRM's instances and paths.
"""
import os

from bpmn_config import ProcessConfig
from wireframe_config import WireframeFlow
from ldm_config import LdmConfig

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
QEA = r"M:\EAxCRM\models\EAxCRM.qea"


CUSTOMER_ACCOUNT = ProcessConfig(
    default_qea=QEA,
    project_name="EAxCRM",
    name="Customer Account",
    package_name="Manage Customer Account Architecture",
    default_md=r"M:\EAxCRM\models\EAxCRM-CustomerAccountProcess.md",
    guid_map_file=os.path.join(SCRIPT_DIR, "customeraccount_guid_map.json"),
    collab_name="Manage Customer Account",
    collab_name_like="%Customer Account%",
    diagram_name="Manage Customer Account",
    diag_guid_key="_diagram_customeraccount",
    lane_ids_fallback=frozenset({"EAxpertise"}),
    model_id="cap-eacrm",
    purpose="BPMN 2.0 process model for creating and maintaining Customer Accounts in EAxCRM",
    header_name="Manage Customer Account Process",
    changelog_file=os.path.join(SCRIPT_DIR, "customeraccount_changelog.md"),
)

SALES = ProcessConfig(
    default_qea=QEA,
    project_name="EAxCRM",
    name="Sales",
    package_name="Sales Process Architecture",
    default_md=r"M:\EAxCRM\models\EAxCRM-SalesProcess.md",
    guid_map_file=os.path.join(SCRIPT_DIR, "sales_guid_map.json"),
    collab_name="EAxCRM Sales Process Architecture",
    collab_name_like="%Sales%",
    diagram_name="Sales Process Architecture",
    diag_guid_key="_diagram_sales",
    lane_ids_fallback=frozenset({"Customer", "EAxpertise", "Vendor"}),
    model_id="sp-eacrm",
    purpose="BPMN 2.0 sales process model for the EAxCRM system",
    header_name="Sales Process Architecture",
    changelog_file=os.path.join(SCRIPT_DIR, "sales_changelog.md"),
)

NEWSLETTER = ProcessConfig(
    default_qea=QEA,
    project_name="EAxCRM",
    name="Newsletter",
    package_name="Newsletter Process Architecture",
    default_md=r"M:\EAxCRM\models\EAxCRM-NewsletterProcess.md",
    guid_map_file=os.path.join(SCRIPT_DIR, "newsletter_guid_map.json"),
    collab_name="EAxCRM Newsletter Process Architecture",
    collab_name_like="%Newsletter%",
    diagram_name="Newsletter Process Architecture",
    diag_guid_key="_diagram_newsletter",
    model_id="nlp-eacrm",
    purpose="BPMN 2.0 newsletter process model for the EAxCRM system",
    header_name="Newsletter Process Architecture",
    changelog_file=os.path.join(SCRIPT_DIR, "newsletter_changelog.md"),
    hierarchical_format=True,
    generate_connector_categories=("SequenceFlow",),
    sync_connector_categories=("SequenceFlow", "MessageFlow"),
)


CUSTOMER_ACCOUNT_UI = WireframeFlow(
    default_qea=QEA,
    project_name="EAxCRM",
    name="Manage Customer Account UI",
    package_name="Manage Customer Account UI Architecture",
    default_md=r"M:\EAxCRM\models\EAxCRM-CustomerAccountUI.md",
    guid_map_file=os.path.join(SCRIPT_DIR, "customeraccount_ui_guid_map.json"),
    flow_id="ManageCustomerAccountUI",
    sitemap_diagram_name="Manage Customer Account UI — Sitemap",
    model_id="cap-ui-eacrm",
    purpose="Wireframe mockups for the Manage Customer Account screens",
    header_name="Manage Customer Account UI",
    changelog_file=os.path.join(SCRIPT_DIR, "customeraccount_ui_changelog.md"),
)


LDM = LdmConfig(
    name="EAxCRM",
    default_qea=QEA,
    default_md=r"M:\EAxCRM\models\EAxCRM-DataModel.md",
    package_name="EAxCRM Data Model",
    parent_package_name="Data Architecture",
    diagram_name="EAxCRM Data Model",
    diag_guid_key="_diagram_eax_datamodel",
    state_dir=SCRIPT_DIR,
    title="EAxCRM — Data Model",
    model_id="dm-eacrm",
    purpose="Logical data model for the EAxCRM Django application",
)
