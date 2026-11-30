"""Create/update Requirements in EAxCRM.qea from Markdown model file.

Usage:
    python generate_requirements_from_md.py [--qea M:\\path\\EAxCRM.qea] [--md M:\\path\\EAxCRM-Requirements.md]
"""
import sys, os, argparse, json, re
import diagram_utils
import ea_session
from changelog import ChangeLog

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_QEA = r"M:\EAxCRM\models\EAxCRM.qea"
DEFAULT_MD = r"M:\EAxCRM\models\EAxCRM-Requirements.md"
GUID_MAP_PATH = os.path.join(SCRIPT_DIR, "requirements_guid_map.json")


def parse_md(path):
    """Parse requirements Markdown into a list of dicts."""
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    requirements = []
    current = None
    list_target = None  # tracks which multi-line list field subsequent "  - " lines belong to

    for line in lines:
        line = line.rstrip()
        # Detect requirement section header
        m = re.match(r"^### Requirement\u2014(\S+)", line)
        if m:
            if current:
                requirements.append(current)
            current = {"id": m.group(1), "name": "", "alias": "", "description": "",
                       "rationale": "", "test_cases": [],
                       "status": "Proposed", "version": "1.0", "guid": "", "parents": []}
            list_target = None
            continue
        if current is None:
            continue

        # Parse fields
        m = re.match(r"^- Name:\s*(.*)", line)
        if m:
            current["name"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- ID:\s*(.*)", line)
        if m:
            current["alias"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- Description:\s*(.*)", line)
        if m:
            current["description"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- Rationale:\s*(.*)", line)
        if m:
            current["rationale"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- Test Cases:\s*(.*)", line)
        if m:
            list_target = "test_cases"
            continue
        m = re.match(r"^- Status:\s*(.*)", line)
        if m:
            current["status"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- Version:\s*(.*)", line)
        if m:
            current["version"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- GUID:\s*(.*)", line)
        if m:
            current["guid"] = m.group(1).strip()
            list_target = None
            continue
        m = re.match(r"^- Entities:\s*(.*)", line)
        if m:
            entities_str = m.group(1).strip()
            if entities_str:
                current["entities"] = [e.strip() for e in entities_str.split(",")]
            list_target = None
            continue
        m = re.match(r"^- Parents:\s*(.*)", line)
        if m:
            list_target = "parents"
            continue
        m = re.match(r"^\s{2}-\s+(.+)", line)
        if m and len(line) > 4 and line.startswith("  - ") and list_target:
            item = m.group(1).strip()
            if list_target == "parents":
                if item and item != "(none \u2014 top-level)":
                    current.setdefault("parents", []).append(item)
            elif list_target == "test_cases":
                if item:
                    current.setdefault("test_cases", []).append(item)

    if current:
        requirements.append(current)
    return requirements


def load_guid_map():
    if os.path.exists(GUID_MAP_PATH):
        with open(GUID_MAP_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_guid_map(guid_map):
    with open(GUID_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(guid_map, f, indent=2)
    print(f"Saved {len(guid_map)} GUID mappings to {GUID_MAP_PATH}")


def get_tagged_value(elem, tag_name):
    """Return the current value of a Tagged Value on elem, or "" if unset."""
    elem.TaggedValues.Refresh()
    for i in range(elem.TaggedValues.Count):
        tv = elem.TaggedValues.GetAt(i)
        if tv.Name == tag_name:
            return tv.Value or ""
    return ""


def set_tagged_value(elem, tag_name, value):
    """Set a Tagged Value on elem, updating in place if it already exists
    (avoids duplicate tags on repeated syncs). Returns True if changed."""
    elem.TaggedValues.Refresh()
    for i in range(elem.TaggedValues.Count):
        tv = elem.TaggedValues.GetAt(i)
        if tv.Name == tag_name:
            if (tv.Value or "") != value:
                tv.Value = value
                tv.Update()
                return True
            return False
    if value:
        tv = elem.TaggedValues.AddNew(tag_name, value)
        tv.Update()
        return True
    return False


def rtf_escape(text):
    """Escape text for embedding in an RTF control-code stream."""
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == "{":
            out.append("\\{")
        elif ch == "}":
            out.append("\\}")
        elif ord(ch) > 127:
            out.append(f"\\u{ord(ch)}?")
        else:
            out.append(ch)
    return "".join(out)


def build_notes_rtf(req):
    """Build an RTF document for the Notes field: Description, then bold
    Rationale/Test Cases headers with a numbered, hanging-indent test-case
    list, matching EA's own rich-text Notes formatting."""
    lines = [r"{\rtf1\ansi\deff0"]
    lines.append(rtf_escape(req["description"]) + r"\par\par")
    if req.get("rationale"):
        lines.append(r"\b Rationale:\b0\par")
        lines.append(rtf_escape(req["rationale"]) + r"\par\par")
    if req.get("test_cases"):
        lines.append(r"\b Test Cases:\b0\par")
        for i, tc in enumerate(req["test_cases"], 1):
            lines.append(r"\li720\fi-360 " + f"{i}.\\tab " + rtf_escape(tc) + r"\par")
    lines.append("}")
    return "\n".join(lines)


def build_notes(repo, req):
    """Compose the EA Notes field in EA's internal rich-text format, via
    Repository.GetFieldFromFormat (direct assignment of RTF is not
    interpreted by EA — it shows the raw control codes as literal text)."""
    return repo.GetFieldFromFormat("RTF", build_notes_rtf(req))


def find_package(parent, name):
    for i in range(parent.Packages.Count):
        p = parent.Packages.GetAt(i)
        if p.Name == name:
            return p
        found = find_package(p, name)
        if found:
            return found
    return None


def main():
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="Generate requirements in EAxCRM.qea from Markdown")
    parser.add_argument("--qea", default=DEFAULT_QEA)
    parser.add_argument("--md", default=DEFAULT_MD)
    parser.add_argument("--package", default="EAxCRM Requirements",
                         help="Package that holds the requirements (created under the model root if missing).")
    parser.add_argument("--diagram", default="EAxCRM Requirements",
                         help="Name of the requirements diagram inside --package.")
    parser.add_argument("--state-dir", default=SCRIPT_DIR,
                         help="Directory for the changelog and GUID-map files (default: script dir). "
                              "Override in tests so runs against a sandboxed --qea don't touch the real ones.")
    args = parser.parse_args()

    global GUID_MAP_PATH
    GUID_MAP_PATH = os.path.join(args.state_dir, "requirements_guid_map.json")

    requirements = parse_md(args.md)
    print(f"Parsed {len(requirements)} requirements from MD")

    clog = ChangeLog(os.path.join(args.state_dir, "requirements_changelog.md"))
    clog.checkpoint("Parsed MD")

    # Build lookup by safe_id
    req_by_id = {}
    for r in requirements:
        req_by_id[r["id"]] = r

    guid_map = load_guid_map()
    print(f"Loaded {len(guid_map)} GUID mappings")

    try:
        import win32com.client
    except ImportError:
        print("FAIL: win32com not installed. Run: pip install pywin32")
        sys.exit(1)

    before_pids = ea_session.get_ea_pids()

    app = win32com.client.DispatchEx("EA.App")
    repo = app.Repository
    repo.OpenFile(args.qea)
    print(f"Connected: {repo.ConnectionString}")

    root = ea_session.get_model_root(repo)
    pkg = find_package(root, args.package)
    if not pkg:
        pkg = root.Packages.AddNew(args.package, "")
        pkg.Update()
        root.Packages.Refresh()
        print(f"  Created package '{args.package}'")

    try:
        # Build existing elements lookup
        pkg.Elements.Refresh()
        existing_by_name = {}
        existing_by_guid = {}
        for i in range(pkg.Elements.Count):
            el = pkg.Elements.GetAt(i)
            if el.Type == "Requirement":
                existing_by_name[el.Name] = el
                existing_by_guid[el.ElementGUID] = el

        # Track which elements we touched (to detect orphans later)
        touched_ids = set()

        # Create or update elements
        print("\n--- Requirements ---")
        for req in requirements:
            md_guid = req["guid"]
            existing = None

            # 1) Look up by EA GUID from map
            ea_guid = guid_map.get(md_guid) if md_guid else None
            if ea_guid:
                try:
                    existing = repo.GetElementByGuid(ea_guid)
                except:
                    pass

            # 2) Look up by MD GUID directly
            if not existing and md_guid and md_guid in existing_by_guid:
                existing = existing_by_guid[md_guid]

            # 3) Look up by name
            if not existing and req["name"] in existing_by_name:
                existing = existing_by_name[req["name"]]

            if existing:
                # Update existing
                changes = {}
                if existing.Name != req["name"]:
                    changes["Name"] = (existing.Name, req["name"])
                    existing.Name = req["name"]
                if existing.Alias != req["alias"]:
                    changes["Alias"] = (existing.Alias, req["alias"])
                    existing.Alias = req["alias"]
                notes_text = build_notes(repo, req)
                if (existing.Notes or "").strip() != notes_text:
                    changes["Notes"] = ((existing.Notes or "").strip(), notes_text)
                    existing.Notes = notes_text
                if existing.Status != req["status"]:
                    changes["Status"] = (existing.Status, req["status"])
                    existing.Status = req["status"]
                if existing.Version != req["version"]:
                    changes["Version"] = (existing.Version, req["version"])
                    existing.Version = req["version"]
                old_rationale = get_tagged_value(existing, "Rationale")
                if set_tagged_value(existing, "Rationale", req.get("rationale", "")):
                    changes["Rationale"] = (old_rationale, req.get("rationale", ""))
                test_cases_str = "\n".join(req.get("test_cases", []))
                old_test_cases = get_tagged_value(existing, "TestCases")
                if set_tagged_value(existing, "TestCases", test_cases_str):
                    changes["TestCases"] = (old_test_cases, test_cases_str)
                if changes:
                    existing.Update()
                    print(f"  Updated {req['alias']:8s}  {req['name']}")
                    clog.log("updated", req["id"], req["name"], "Requirement", existing.ElementGUID,
                             changes=changes)
                else:
                    print(f"  Current {req['alias']:8s}  {req['name']}")

                # Sync GUID map
                if md_guid:
                    guid_map[md_guid] = existing.ElementGUID
                else:
                    # Assign a placeholder GUID key
                    guid_map[f"_{req['id']}"] = existing.ElementGUID

                touched_ids.add(existing.ElementID)
            else:
                # Create new
                new_el = pkg.Elements.AddNew(req["name"], "Requirement")
                new_el.Alias = req["alias"]
                new_el.Notes = build_notes(repo, req)
                new_el.Status = req["status"]
                new_el.Version = req["version"]
                new_el.Update()
                set_tagged_value(new_el, "Rationale", req.get("rationale", ""))
                set_tagged_value(new_el, "TestCases", "\n".join(req.get("test_cases", [])))
                pkg.Elements.Refresh()

                # Store GUID mapping
                if md_guid:
                    guid_map[md_guid] = new_el.ElementGUID
                else:
                    guid_map[f"_{req['id']}"] = new_el.ElementGUID

                clog.log("created", req["id"], req["name"], "Requirement", new_el.ElementGUID)
                print(f"  Created {req['alias']:8s}  {req['name']}  [{new_el.ElementGUID}]")
                touched_ids.add(new_el.ElementID)

        # Refresh elements list to pick up new IDs and build GUID→element map
        pkg.Elements.Refresh()
        fresh_by_guid = {}
        fresh_by_id = {}
        for i in range(pkg.Elements.Count):
            el = pkg.Elements.GetAt(i)
            if el.Type == "Requirement":
                fresh_by_guid[el.ElementGUID] = el
                fresh_by_id[el.ElementID] = el

        # --- Connectors (Aggregation = parent-child) ---
        print("\n--- Relationships ---")

        # Build existing connector index: {(client_id, supplier_id): connector}
        existing_conns = {}
        for el_id, el in fresh_by_id.items():
            el.Connectors.Refresh()
            for j in range(el.Connectors.Count):
                conn = el.Connectors.GetAt(j)
                if conn.Type == "Aggregation":
                    existing_conns[(conn.ClientID, conn.SupplierID)] = conn

        def resolve_element(req):
            """Resolve a requirement dict to an EA element via GUID map."""
            ea_guid = guid_map.get(req.get("guid", "")) or guid_map.get(f"_{req['id']}")
            if ea_guid and ea_guid in fresh_by_guid:
                return fresh_by_guid[ea_guid]
            return None

        for req in requirements:
            child_el = resolve_element(req)
            if not child_el:
                print(f"  SKIP '{req['id']}': child element not found")
                continue

            for parent_id_str in req.get("parents", []):
                parent_req = req_by_id.get(parent_id_str)
                if not parent_req:
                    print(f"  WARN '{req['id']}': parent '{parent_id_str}' not in MD")
                    continue

                parent_el = resolve_element(parent_req)
                if not parent_el:
                    print(f"  WARN '{req['id']}': parent element '{parent_id_str}' not found")
                    continue

                # Check if connector already exists
                key = (child_el.ElementID, parent_el.ElementID)
                if key in existing_conns:
                    print(f"  Connector exists: {req['id']} -> {parent_id_str}")
                    del existing_conns[key]
                else:
                    conn = child_el.Connectors.AddNew("", "Aggregation")
                    conn.SupplierID = parent_el.ElementID
                    conn.Update()
                    clog.log("created", f"{req['id']}->{parent_id_str}", req["name"], "Aggregation", conn.ConnectorGUID)
                    print(f"  Created connector: {req['id']} -> {parent_id_str}")

        # --- Delete orphan connectors ---
        for (client_id, supplier_id), conn in existing_conns.items():
            try:
                child_el = fresh_by_id.get(client_id)
                parent_el = fresh_by_id.get(supplier_id)
                child_name = child_el.Name if child_el else str(client_id)
                parent_name = parent_el.Name if parent_el else str(supplier_id)
                src_el = repo.GetElementByID(client_id)
                src_el.Connectors.Refresh()
                for k in range(src_el.Connectors.Count):
                    c = src_el.Connectors.GetAt(k)
                    if c.ConnectorID == conn.ConnectorID:
                        src_el.Connectors.Delete(k)
                        print(f"  Deleted orphan connector: {child_name} -> {parent_name}")
                        break
            except:
                pass

        # --- Diagram ---
        print("\n--- Diagram ---")
        diag_guid_key = "_diagram_eax_requirements"
        existing_diag_guid = guid_map.get(diag_guid_key)

        diag = None
        if existing_diag_guid:
            try:
                diag = repo.GetDiagramByGuid(existing_diag_guid)
            except:
                diag = None

        if not diag:
            for i in range(pkg.Diagrams.Count):
                d = pkg.Diagrams.GetAt(i)
                if d.Name == args.diagram:
                    diag = d
                    break

        if not diag:
            diag = pkg.Diagrams.AddNew(args.diagram, "Logical")
            diag.Update()
            pkg.Update()
            guid_map[diag_guid_key] = diag.DiagramGUID
            save_guid_map(guid_map)
            print("  Created diagram — placing all requirements")

            object_ids = {}
            for req in requirements:
                el = resolve_element(req)
                if el:
                    object_ids[req["id"]] = el.ElementID

            eid_list = [req["id"] for req in requirements]
            positions = diagram_utils.compute_grid_positions(eid_list,
                default_size=(90, 70), per_row=8, cell_width=220, cell_height=100,
                h_gap=20, v_gap=20)
            count = diagram_utils.create_diagram_objects(diag, eid_list, object_ids, positions)
            print(f"  Placed {count} requirements on diagram")
        else:
            guid_map[diag_guid_key] = diag.DiagramGUID
            save_guid_map(guid_map)

            # Build set of element IDs already on the diagram
            diag.DiagramObjects.Refresh()
            placed = diagram_utils.get_placed_ids(diag)

            object_ids = {}
            for req in requirements:
                el = resolve_element(req)
                if el:
                    object_ids[req["id"]] = el.ElementID

            new_reqs = [req for req in requirements if object_ids.get(req["id"]) not in placed]
            if new_reqs:
                new_ids = [req["id"] for req in new_reqs]
                # Anchor new requirements just below the diagram's actual
                # current content instead of a blind index continuation.
                _, max_bottom = diagram_utils.get_diagram_extent(diag)
                new_positions = diagram_utils.compute_grid_positions(new_ids,
                    default_size=(90, 70), start_x=20, start_y=max_bottom + 40,
                    per_row=8, cell_width=220, cell_height=100, h_gap=20, v_gap=20)
                added = diagram_utils.add_missing_elements(diag, new_ids, object_ids, new_positions)
                print(f"  Added {added} new requirement(s) to existing diagram")
            else:
                print("  Diagram already has all requirements — preserving manual layout")

        # --- Entity → Requirement connectors (Realisation) ---
        print("\n--- Entity -> Requirement Realizations ---")

        # Find the EAxCRM Data Model package
        dm_pkg = None
        for i in range(root.Packages.Count):
            p = root.Packages.GetAt(i)
            if p.Name == "Data Architecture":
                for j in range(p.Packages.Count):
                    sp = p.Packages.GetAt(j)
                    if sp.Name == "EAxCRM Data Model":
                        dm_pkg = sp
                        break
                break

        entity_by_name = {}
        if dm_pkg:
            dm_pkg.Elements.Refresh()
            for i in range(dm_pkg.Elements.Count):
                el = dm_pkg.Elements.GetAt(i)
                entity_by_name[el.Name] = el

        # Build existing Realisation connectors: {entity_id: {req_id: connector}}
        # We iterate requirement elements to find Realisation connectors where they are the target
        existing_real = {}  # {(entity_id, req_id): connector}
        for el_id, el in fresh_by_id.items():
            el.Connectors.Refresh()
            for j in range(el.Connectors.Count):
                conn = el.Connectors.GetAt(j)
                if conn.Type == "Realisation" and conn.SupplierID == el.ElementID:
                    existing_real[(conn.ClientID, conn.SupplierID)] = conn

        new_real = 0
        matched_real = set()

        for req in requirements:
            req_el = resolve_element(req)
            if not req_el:
                continue
            for ent_name in req.get("entities", []):
                ent_el = entity_by_name.get(ent_name)
                if not ent_el:
                    print(f"  WARN '{req['id']}': entity '{ent_name}' not found in EA")
                    continue

                key = (ent_el.ElementID, req_el.ElementID)
                if key in existing_real:
                    matched_real.add(key)
                else:
                    conn = ent_el.Connectors.AddNew("", "Realisation")
                    conn.SupplierID = req_el.ElementID
                    conn.Update()
                    clog.log("created", f"{ent_name}->{req['id']}", ent_name, "Realisation", conn.ConnectorGUID)
                    print(f"  Created: {ent_name} -> {req['alias'] or req['id']}")
                    new_real += 1

        # Delete orphan Realisation connectors
        orphan_real = 0
        for (eid, rid), conn in existing_real.items():
            if (eid, rid) not in matched_real:
                try:
                    src_el = repo.GetElementByID(eid)
                    src_el.Connectors.Refresh()
                    for k in range(src_el.Connectors.Count):
                        c = src_el.Connectors.GetAt(k)
                        if c.ConnectorID == conn.ConnectorID:
                            src_el.Connectors.Delete(k)
                            orphan_real += 1
                            break
                except:
                    pass

        if new_real:
            print(f"  Created {new_real} new Realisation connector(s)")
        else:
            print("  All Realisation connectors exist")
        if orphan_real:
            print(f"  Deleted {orphan_real} orphan Realisation connector(s)")

        try:
            clog.checkpoint("Diagram complete")
        finally:
            clog.close()

        save_guid_map(guid_map)

    finally:
        spawned_pids = ea_session.get_ea_pids() - before_pids
        with ea_session.hang_guard(spawned_pids):
            try:
                repo.RefreshModelView(0)  # Full model tree refresh
                repo.RefreshOpenDiagrams(True)
            except Exception as e:
                print(f"  [refresh] RefreshModelView(0) failed: {e}")
            try:
                repo.CloseFile()
            except:
                pass
        killed = ea_session.kill_new_ea_processes(before_pids)
        if killed:
            print(f"  Cleaned up {len(killed)} zombie EA process(es)")


if __name__ == "__main__":
    main()
