#!/usr/bin/env python3
# ===========================================================================
#
# WARNING:
# - Some sections show how to create/update/delete objects in Nautobot.
# - This script is DRY-RUN by default. You must explicitly change DRY_RUN = False
#   and confirm you understand the consequences before making real changes.
#
# HOW TO USE:
# 1) Install requirements:
#      pip install pynautobot requests
# 2) Edit NB_URL and NB_TOKEN below (or set NAUTOBOT_TOKEN env variable).
# 3) Run the file: python3 nautobot_linear_tutorial.py
# 4) Read the comments as you go. The script will perform a few read-only demos
#    and show commented examples for write operations that will not execute
#    unless you toggle DRY_RUN.
#
# ===========================================================================

"""
Table of Contents (high level)

1. Imports and configuration
2. Connect to Nautobot using pynautobot
3. Simple read operations (sites, devices)
4. Filtering and pagination examples
5. Getting single objects (get vs filter)
6. Creating objects (site, device role, device type, device)
7. Updating objects (partial updates)
8. Deleting objects (with safety)
9. Working with related objects (how to reference site/role/type)
10. GraphQL example (direct requests)
11. CSV import example (idempotent pattern)
12. Rate limiting and sleep / polite API usage
13. Error handling examples
14. Serialization and saving results to JSON
15. Small "project" example explained step-by-step
16. Final notes and best practices

Note: This is intentionally verbose so you (or others reading it) understand
each step. If you want a shorter version or a version broken into modules,
ask and I will convert it.
"""

# -----------------------------------------------------------------------------
# 1) IMPORTS AND CONFIGURATION
# -----------------------------------------------------------------------------
# Standard library imports - used for file I/O, json, time, etc.
import os
import sys
import json
import csv
import time
import traceback
from typing import Optional

NB_TOKEN = os.environ.get("NAUTOBOT_TOKEN", "")
print(NB_TOKEN)

# Third-party imports - pynautobot wraps Nautobot's REST API
# If you don't have pynautobot installed, install with: pip install pynautobot
try:
    from pynautobot import api as pynautobot_api
except Exception:
    print("ERROR: pynautobot not installed.Install with: pip install pynautobot")
    raise

# requests - used for the GraphQL POST example below
try:
    import requests
except Exception:
    print("ERROR: requests not installed. Install with: pip install requests")
    raise

# -----------------------------------------------------------------------------

# Nautobot needs a URL and API token
# We are going to use environment variables for security and flexibility

# We fetch an environment variable here
# In python we can specify a default value
NB_URL = os.environ.get("NAUTOBOT_URL", "")
#                           Right Here  ^

# Because we want to make sure that the NAUTOBOT_URL is set, we are going to
# make sure it isn't the default value using an assert statement
# The assert statement creates a fatal error if a specified condition is not
# true

assert NB_URL != ""

# Nautobot API token

assert NB_TOKEN != ""

# If you would like to make actual changes to your nautobot instance
# You just need to change this variable to false
DRY_RUN = True

# For safety I am going to have the user confirm that they know DRY_RUN
# is not on, this is not required by nautobot and is just done for
# safety
if DRY_RUN:
    # This is how we prompt the user for input in Python
    # The user response is returned from input and can be saved in a variable
    r = input("DRY_RUN is set to false, confirm you want changes to be made (Y): ")

    assert r == "Y"

# HTTP timeout seconds for requests
HTTP_TIMEOUT = 30

# Pause between requests to avoid absolutely hammering the server
REQUEST_PAUSE = 0.25  # seconds

# -----------------------------------------------------------------------------
# Quick safety print so you don't accidentally run destructive operations
# -----------------------------------------------------------------------------
print("Nautobot Tutorial")
print("NB_URL =", NB_URL)
print("DRY_RUN =", DRY_RUN)
print("NOTE: This file includes examples that may modify Nautobot if DRY_RUN=False")
print("      Keep DRY_RUN=True unless you intend to perform writes/deletes\n")

print(f"Documentation for Nautobot endpoints can be found at {NB_URL}/api/docs/")

# -----------------------------------------------------------------------------
# 2) CONNECT TO NAUTOBOT WITH PYNAUTOBOT
# -----------------------------------------------------------------------------
# We create a simple client object using pynautobot.api(...)
# This object gives access to Nautobot apps via attributes, e.g. nb.dcim, nb.ipam.
#
# The client itself does not validate credentials until you make a request.
# If the token is wrong, your first API call will return a 401/403.
# Create the client
nb_client = pynautobot.api(NB_URL, token=NB_TOKEN, timeout=HTTP_TIMEOUT)

# Quick sanity check, we will attempt to read the nautobot sites
# but handle errors gracefully
print("\n\nAttempting a quick read of Nautobot sites (this is read-only).")
try:
    # This will make a GET request to /api/dcim/device-types, which will list
    # sites saved in Nautobot (with a limit of 5)
    sites_sample = nb_client.dcim.device_types.all(limit=5)

    print("Sites:")
    # sites_sample is an iterable, we can print whatever we can find
    count = 0
    for s in sites_sample:
        print(f"  - {s.name} (slug={s.slug}, id={s.id})")
        count += 1
        if count >= 5:
            break
    if count == 0:
        print("  (No sites returned by the API or none exist.)")
except Exception as e:
    print("We can get error details with too", e)
    print("Could not read sites from Nautobot. Error details:")
    # This is a module that allows us to print out a record of all of the function
    # that have been called, which is invaluable for debugging
    traceback.print_exc()
    print("Proceeding, but many examples will not function without a working API.")
    # We continue so the file remains educational even without a working server.

# Pause a little to be polite
time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 3) SIMPLE READ OPERATIONS: LISTING SITES, DEVICES, AND MORE
# -----------------------------------------------------------------------------
# The canonical pattern for reading objects with pynautobot is:
#   nb.<app>.<endpoint>.all()      -> returns an iterable of all items (paginated)
#   nb.<app>.<endpoint>.filter(...) -> returns items matching criteria
#   nb.<app>.<endpoint>.get(...)    -> returns a single object by field(s)
#
# Example below demonstrate these patterns

print("\n--- LIST DEVICES (SAMPLE) ---")
try:
    # Example: list up to 10 devices with some fields
    for i, dev in enumerate(nb_client.dcim.devices.all()):
        # device.device_role and device.site are related objects; printing them directly shows their __str__
        role_name = dev.device_role.name if getattr(dev, "device_role", None) else "N/A"
        site_name = dev.site.name if getattr(dev, "site", None) else "N/A"
        print(f"{i + 1}. Device: {dev.name} | role: {role_name} | site: {site_name}")
        if i >= 9:
            print("  ... (listing truncated after 10 entries) ...")
            break
except Exception as e:
    print("Warning: Could not list devices. Error:", e)

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 4) FILTERING & PAGINATION - SELECTIVE READS
# -----------------------------------------------------------------------------
# Use .filter() to request specific records (server-side filtering)
# This reduces data transfer and is preferred if you know your filters
#
# Example filters: .filter(site='Ames', device_role='access') or using lookups like
# name__contains, status__slug, etc. Check your Nautobot schema for supported lookups

print("\n--- FILTER DEVICES BY STATUS (EXAMPLE) ---")
try:
    # Here we filter by the site name (exact match)
    filtered = nb_client.dcim.devices.filter(status="active")
    # Show up to 10 results
    for i, dev in enumerate(filtered):
        print(
            f"Filtered[{i + 1}]: {dev.name} | role: {getattr(dev.device_role, 'name', dev.device_role)}"
        )
        if i >= 9:
            break
except Exception as e:
    print(f"Could not filter devices by status='active'. Error: {e}")

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 5) GETTING SINGLE OBJECTS: .get() VS .filter()
# -----------------------------------------------------------------------------
# .get() fetches a single object by field(s) and returns None if not found.
# .filter() returns a list-like manager of matching objects.
# Use .get() when you expect exactly one result.

print("\n--- GET SINGLE DEVICE BY NAME (EXAMPLE) ---")
device_name_to_lookup = "cys-server"  # change to a real device name if you want
try:
    device_obj = nb_client.dcim.devices.get(name=device_name_to_lookup)
    if device_obj:
        print(
            f"Device found: name={device_obj.name}, slug={device_obj.slug}, id={device_obj.id}"
        )
    else:
        print(f"device named '{device_name_to_lookup}' not found (this is okay).")
except Exception as e:
    print("Error while getting device:", e)

time.sleep(REQUEST_PAUSE)

print("\n--- GET SINGLE MANUFACTURER BY NAME (EXAMPLE) ---")
device_manufacture_to_lookup = (
    "Cyputer Systems"  # change to a real device manufacture if you want
)
try:
    device_obj = nb_client.dcim.devices.get(manufacture=device_manufacture_to_lookup)
    if device_obj:
        print(
            f"Device found: manufacture={device_obj.manufacture}, slug={device_obj.slug}, id={device_obj.id}"
        )
    else:
        print(
            f"device manufactured '{device_manufacture_to_lookup}' not found (this is okay)."
        )
except Exception as e:
    print("Error while getting device:", e)

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 6) CREATING OBJECTS - SITES, DEVICE ROLES, DEVICE TYPES, DEVICES
# -----------------------------------------------------------------------------
# Creating objects with pynautobot uses the .create() method on an endpoint:
#   nb.dcim.sites.create(name="Name", slug="name-slug")
#   nb.dcim.device_roles.create(name="role", slug="role")
#   nb.dcim.device_types.create(model="C9300-24", manufacturer="Cisco")
#   nb.dcim.devices.create(name="host1", device_type="model", device_role="role", site="site")
#
# IMPORTANT: Some endpoints expect related objects (device_type, device_role, site)
# by name; other installations require numeric IDs. The examples below use names,
# which is common but not guaranteed. Test in your environment.

print("\n--- CREATE device EXAMPLE (DRY-RUN) ---")
new_device_name = "Tutorial device"
new_device_slug = "tutorial-device"

# This is how you would create a device.
# We will NOT call create() unless you set DRY_RUN = False.
if DRY_RUN:
    print(
        f"(DRY RUN) Would create device: name={new_device_name}, slug={new_device_slug}"
    )
else:
    try:
        # Create a device
        created_device = nb_client.dcim.devices.create(
            name=new_device_name, slug=new_device_slug
        )
        print(
            "Created device:",
            created_device.name,
            created_device.slug,
            created_device.id,
        )
    except Exception as e:
        print("Error creating device:", e)

time.sleep(REQUEST_PAUSE)

print("\n--- CREATE DEVICE ROLE EXAMPLE (DRY-RUN) ---")
dev_role_name = "access"
dev_role_slug = "access"

if DRY_RUN:
    print(
        f"(DRY RUN) Would create device role: name={dev_role_name}, slug={dev_role_slug}"
    )
else:
    try:
        created_role = nb_client.dcim.device_roles.create(
            name=dev_role_name, slug=dev_role_slug
        )
        print("Created device role:", created_role.name)
    except Exception as e:
        print("Error creating device role:", e)

time.sleep(REQUEST_PAUSE)

print("\n--- CREATE MANUFACTURER & DEVICE TYPE EXAMPLE (DRY-RUN) ---")
manufacturer_name = "Generic Manufacturer"
manufacturer_slug = "generic-manufacturer"
device_type_model = "GenericModel-1"

if DRY_RUN:
    print(f"(DRY RUN) Would create manufacturer: {manufacturer_name}")
    print(
        f"(DRY RUN) Would create device type: model={device_type_model}, manufacturer={manufacturer_name}"
    )
else:
    try:
        created_mf = nb_client.dcim.manufacturers.create(
            name=manufacturer_name, slug=manufacturer_slug
        )
        created_dt = nb_client.dcim.device_types.create(
            model=device_type_model, manufacturer=created_mf.name
        )
        print(
            "Created manufacturer and device type:", created_mf.name, created_dt.model
        )
    except Exception as e:
        print("Error creating manufacturer/device type:", e)

time.sleep(REQUEST_PAUSE)

print("\n--- CREATE DEVICE EXAMPLE (DRY-RUN) ---")
device_name = "tutorial-device-01"
device_device = new_device_name  # "Tutorial device"
device_role = dev_role_name  # "access"
device_type = device_type_model  # "GenericModel-1"

# When creating a device, Nautobot generally expects strings for device_type/device_role/device
# that correspond to existing objects. If they don't exist, creation may fail.
if DRY_RUN:
    print(
        "(DRY RUN) Would create device:",
        f"name={device_name}, device={device_device}, role={device_role}, device_type={device_type}",
    )
else:
    try:
        created_device = nb_client.dcim.devices.create(
            name=device_name,
            device=device_device,
            device_role=device_role,
            device_type=device_type,
            # optional fields:
            # serial="SN-001",
            # asset_tag="AT-001",
        )
        print("Created device:", created_device.name)
    except Exception as e:
        print("Error creating device:", e)

# -----------------------------------------------------------------------------
# 7) UPDATING OBJECTS (PARTIAL UPDATE / PATCH)
# -----------------------------------------------------------------------------
# You can update objects by calling the update method on an instance.
# Example:
#   dev = nb_client.dcim.devices.get(name='device1')
#   dev.update(serial='NEW_SERIAL')
#
# Important: update() generally performs a PATCH/partial update.
# Some SDK usage also supports .save() which may behave differently.
# Be careful and test in your environment.

print("\n--- UPDATE DEVICE EXAMPLE (DRY-RUN) ---")
device_to_update = "tutorial-device-01"  # name of device to update

if DRY_RUN:
    print(f"(DRY RUN) Would update device {device_to_update}: set serial='SN-UPDATED'")
else:
    try:
        dev_obj = nb_client.dcim.devices.get(name=device_to_update)
        if dev_obj:
            updated = dev_obj.update(serial="SN-UPDATED")
            print("Updated device:", updated.name, "new serial:", updated.serial)
        else:
            print("Device not found for update.")
    except Exception as e:
        print("Error updating device:", e)

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 8) DELETING OBJECTS (USE WITH CAUTION)
# -----------------------------------------------------------------------------
# To delete an object call delete() on the instance:
#   dev = nb_client.dcim.devices.get(name='tutorial-device-01')
#   dev.delete()
#
# Always confirm you want to delete before running such code.

print("\n--- DELETE DEVICE EXAMPLE (DRY-RUN) ---")
device_to_delete = "tutorial-device-01"
if DRY_RUN:
    print(f"(DRY RUN) Would delete device: {device_to_delete}")
else:
    try:
        dev_obj = nb_client.dcim.devices.get(name=device_to_delete)
        if dev_obj:
            dev_obj.delete()
            print(f"Deleted device {device_to_delete}")
        else:
            print("Device not found, nothing to delete.")
    except Exception as e:
        print("Error deleting device:", e)

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 9) WORKING WITH RELATED OBJECTS - HOW TO REFERENCE THEM
# -----------------------------------------------------------------------------
# Many Nautobot endpoints accept relationships by name (string) in the POST body.
# Example: device_type can often be a model string, device_role a name, device a name.
# However behavior can vary; sometimes an ID is required. Inspect your Nautobot env.
#
# You can also fetch related objects first and use their IDs or names explicitly.

print("\n--- RELATED OBJECTS: LOOKUP EXAMPLES ---")
lookup_device = (
    nb_client.dcim.devices.get(name=new_device_name) if not DRY_RUN else None
)
if lookup_device:
    print("Lookup device returned:", lookup_device.name, lookup_device.id)
else:
    print("(DRY RUN or device not present) No device lookup performed.")

# Example: find a device role object
example_role = (
    nb_client.dcim.device_roles.get(name=dev_role_name) if not DRY_RUN else None
)
if example_role:
    print("Found role:", example_role.name, example_role.id)
else:
    print("(DRY RUN or role not present) No device role lookup performed.")

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 10) GRAPHQL USAGE - DIRECT HTTP POST EXAMPLE
# -----------------------------------------------------------------------------
# Nautobot has a GraphQL endpoint at /graphql/ which can perform nested queries.
# We'll show how to POST a GraphQL query using the requests library.
#
# This example demonstrates a query that asks for devices at a device (by slug).
# GraphQL is powerful for grabbing nested related data in a single request.

print("\n--- GRAPHQL EXAMPLE (DIRECT REQUEST) ---")
graphql_url = NB_URL.rstrip("/") + "/graphql/"

# A sample query string - adjust the field names according to your Nautobot schema/version
graphql_query = """
query devicesBydevice($slug: String!) {
  dcim_devices(device: $slug) {
    id
    name
    device_role {
      name
    }
    device {
      name
    }
    primary_ip4 {
      address
    }
  }
}
"""

# Variables for the query - change 'tutorial-device' to a real slug as needed
variables = {"slug": "tutorial-device"}

if DRY_RUN:
    print("(DRY RUN) Would POST GraphQL query to", graphql_url)
    print("GraphQL query preview (first 200 chars):")
    print(graphql_query[:200].strip().replace("\n", " "))
else:
    try:
        headers = {
            "Authorization": f"Token {NB_TOKEN}",
            "Content-Type": "application/json",
        }
        r = requests.post(
            graphql_url,
            json={"query": graphql_query, "variables": variables},
            headers=headers,
            timeout=HTTP_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        print("GraphQL response keys:", list(data.keys()))
        # If 'data' in response, print a compact view
        if "data" in data:
            devices_data = data["data"].get("dcim_devices", [])
            for d in devices_data[:10]:
                role = d.get("device_role", {}).get("name")
                device = d.get("device", {}).get("name")
                ip = d.get("primary_ip4", {}).get("address")
                print(
                    f"Device: {d.get('name')} | role={role} | device={device} | IP={ip}"
                )
    except Exception as e:
        print("GraphQL request failed:", e)

time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 11) CSV IMPORT PATTERN (IDEMPOTENT)
# -----------------------------------------------------------------------------
# Common real-world task: import a CSV of devices. We show a simple idempotent
# pattern: if device exists, optionally update; if not, create.
#
# CSV format assumed:
#   name,device,device_role,device_type,serial,asset_tag
#
# This code reads a CSV and prints what it WOULD do (dry run). If DRY_RUN=False it will call create/update.

print("\n--- CSV IMPORT EXAMPLE (DRY-RUN) ---")
sample_csv = "tutorial_devices.csv"

# Create a small sample CSV for demonstration if it doesn't exist
if not os.path.exists(sample_csv):
    print("Creating a sample CSV:", sample_csv)
    with open(sample_csv, "w", newline="") as csvfile:
        w = csv.writer(csvfile)
        w.writerow(
            ["name", "device", "device_role", "device_type", "serial", "asset_tag"]
        )
        w.writerow(
            [
                "tut-device-01",
                "Tutorial device",
                "access",
                "GenericModel-1",
                "SN-100",
                "AT-100",
            ]
        )
        w.writerow(
            [
                "tut-device-02",
                "Tutorial device",
                "access",
                "GenericModel-1",
                "SN-101",
                "AT-101",
            ]
        )
        w.writerow(
            [
                "tut-device-03",
                "Tutorial device",
                "access",
                "GenericModel-1",
                "SN-102",
                "AT-102",
            ]
        )
    print(
        "Sample CSV created. Edit it to match your environment and rerun the import section if needed."
    )

print("Reading CSV:", sample_csv)
with open(sample_csv, newline="") as csvfile:
    reader = csv.DictReader(csvfile)
    for row in reader:
        name = row.get("name")
        device = row.get("device")
        role = row.get("device_role")
        dtype = row.get("device_type")
        serial = row.get("serial")
        asset_tag = row.get("asset_tag")
        print(
            f"Row: name={name}, device={device}, role={role}, type={dtype}, serial={serial}, asset_tag={asset_tag}"
        )
        # Check existence
        exists = None
        try:
            exists = nb_client.dcim.devices.get(name=name) if not DRY_RUN else None
        except Exception:
            # If the API call fails, we still want the script to demonstrate the pattern
            exists = None
        if exists:
            print(
                f"  -> Device {name} exists. Option: update fields if different (not implemented here)."
            )
        else:
            print(
                f"  -> Device {name} does not exist. Option: create device with these fields (dry-run)."
            )
            if not DRY_RUN:
                try:
                    nb_client.dcim.devices.create(
                        name=name,
                        device=device,
                        device_role=role,
                        device_type=dtype,
                        serial=serial,
                        asset_tag=asset_tag,
                    )
                    print(f"Created device {name}")
                except Exception as e:
                    print(f"Failed to create {name}: {e}")
        # Be polite to the API
        time.sleep(REQUEST_PAUSE)

# -----------------------------------------------------------------------------
# 12) RATE LIMITING / POLITENESS
# -----------------------------------------------------------------------------
# If you are scripting many operations, avoid hammering the Nautobot API.
# Use small delays (REQUEST_PAUSE) between calls, and consider batching.
# Some Nautobot installations may have rate limits or API guards.

print("\n--- RATE LIMITING / POLITENESS NOTE ---")
print(
    f"Using REQUEST_PAUSE = {REQUEST_PAUSE} seconds between API calls is a good default for small scripts."
)

# -----------------------------------------------------------------------------
# 13) ERROR HANDLING EXAMPLES
# -----------------------------------------------------------------------------
# Wrap API calls in try/except blocks. Log or print useful details.
# For production scripts, consider retries with backoff for transient errors.

print("\n--- ERROR HANDLING EXAMPLE ---")
try:
    # Attempt to get a device that may not exist - handle gracefully
    dev = nb_client.dcim.devices.get(name="nonexistent-device-xyz")
    if dev:
        print("Unexpectedly found device:", dev.name)
    else:
        print("Device 'nonexistent-device-xyz' not found (expected in most installs).")
except Exception as e:
    print("Caught an exception while fetching device:", e)
    traceback.print_exc()

# -----------------------------------------------------------------------------
# 14) SERIALIZATION: SAVING RESULTS TO JSON
# -----------------------------------------------------------------------------
# You might want to export a list of devices to JSON for reporting or to feed
# another automation tool. Here is a straightforward serialization pattern.
#
# Each resource returned by pynautobot has a .serialize() method that returns
# a dict representation of the object (useful for dumps).

print("\n--- EXPORT DEVICES TO JSON (SAMPLE) ---")
export_file = "devices_export.json"
try:
    sample_devices = []
    for i, dev in enumerate(nb_client.dcim.devices.all()):
        # Use serialize() to get a plain dict suitable for JSON
        try:
            d = dev.serialize()
        except Exception:
            # Some SDK objects expose attributes directly; fallback to custom dict
            d = {"name": getattr(dev, "name", None), "id": getattr(dev, "id", None)}
        sample_devices.append(d)
        if i >= 49:
            break  # limit exported sample to 50 items for tutorial
    # Write to file
    with open(export_file, "w") as fh:
        json.dump(sample_devices, fh, indent=2)
    print(f"Wrote {len(sample_devices)} devices to {export_file}")
except Exception as e:
    print("Could not export devices:", e)

# -----------------------------------------------------------------------------
# 15) SMALL PROJECT EXAMPLE: "ROSTER" EXPLAINED (NO AUTOMATIC CHANGES)
# -----------------------------------------------------------------------------
# We'll describe a small real-world pipeline you could implement with Nautobot:
# 1) Read a CSV of new hosts/devices to onboard
# 2) Validate referenced device, device_type, and device_role exist in Nautobot
# 3) If missing, either create minimal entries or log and skip
# 4) Create devices (dry-run default) and record created items to an output CSV
# 5) Optionally produce an Ansible inventory file from Nautobot data
#
# The code below demonstrates step 1-4 in a safe, read-only manner. It does
# not actually create objects unless you flip DRY_RUN to False.

print("\n--- SMALL PROJECT: ROSTER (EXPLANATORY RUN) ---")
project_csv = "roster_input.csv"

# Create a sample roster_input.csv if it doesn't exist
if not os.path.exists(project_csv):
    with open(project_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "device", "device_role", "device_type"])
        w.writerow(["roster-device-01", "Tutorial device", "access", "GenericModel-1"])
        w.writerow(["roster-device-02", "Tutorial device", "edge", "GenericModel-2"])
    print("Created sample roster_input.csv for demonstration.")

# Read and simulate processing
created_items = []
skipped_items = []
with open(project_csv, newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        name = row["name"]
        device = row["device"]
        role = row["device_role"]
        dtype = row["device_type"]
        print(
            f"Processing row: name={name}, device={device}, role={role}, type={dtype}"
        )

        # Check for existence
        exists = None
        try:
            exists = nb_client.dcim.devices.get(name=name) if not DRY_RUN else None
        except Exception:
            exists = None

        if exists:
            print(f"  - {name} already exists in Nautobot; skipping creation.")
            skipped_items.append(name)
            continue

        # Check device exists
        device_obj = None
        try:
            device_obj = (
                nb_client.dcim.devices.get(name=device) if not DRY_RUN else None
            )
        except Exception:
            device_obj = None

        if not device_obj:
            print(
                f"  - device {device} does not exist (in this demo we won't create it)."
            )
            # If you wanted to create it, you'd call nb_client.dcim.devices.create(...)

        # Check device role exists
        role_obj = None
        try:
            role_obj = (
                nb_client.dcim.device_roles.get(name=role) if not DRY_RUN else None
            )
        except Exception:
            role_obj = None

        if not role_obj:
            print(
                f"  - Device role {role} not found (in this demo we won't create it)."
            )

        # Check device type exists
        dt_obj = None
        try:
            dt_obj = (
                nb_client.dcim.device_types.get(model=dtype) if not DRY_RUN else None
            )
        except Exception:
            dt_obj = None

        if not dt_obj:
            print(
                f"  - Device type {dtype} not found (in this demo we won't create it)."
            )

        # Decide to create or skip
        if DRY_RUN:
            print(
                f"  - (DRY RUN) Would create device {name} with device={device}, role={role}, type={dtype}"
            )
            created_items.append(name + " (dry-run)")
        else:
            try:
                created = nb_client.dcim.devices.create(
                    name=name, device=device, device_role=role, device_type=dtype
                )
                print(f"  - Created device {created.name}")
                created_items.append(created.name)
            except Exception as e:
                print(f"  - Failed to create device {name}: {e}")
        time.sleep(REQUEST_PAUSE)

print("Project simulation complete.")
print("Created (simulated):", created_items)
print("Skipped:", skipped_items)

# -----------------------------------------------------------------------------
# 16) FINAL NOTES, BEST PRACTICES, AND NEXT STEPS
# -----------------------------------------------------------------------------
# This file has shown many of the common patterns for interacting with Nautobot:
# - Listing and filtering objects
# - Creating, updating, and deleting objects (with DRY-RUN protection)
# - GraphQL queries via requests
# - CSV import patterns and export to JSON
#
# Best practices recap:
#  - Always use an API token scoped to the minimum permissions needed for automation.
#  - Keep DRY_RUN enabled while developing and testing scripts.
#  - Prefer server-side filtering (.filter()) to reduce data transfer when possible.
#  - Consider caching lookups if you will do many name->id conversions.
#  - Be polite to the API: add small sleep between requests and handle rate limits.
#  - Use version control and create unit tests (pytest + responses or similar) to avoid regressions.
#  - Consider writing Nautobot Jobs (Django-based) for logic that should run inside Nautobot.
#
# Next steps (if you want to go further):
#  - Convert parts of this single file into a proper Python package/module.
#  - Add logging (Python logging module) instead of print statements.
#  - Add unit tests and mock the Nautobot API for test runs.
#  - Build Nautobot Jobs if you want UI-accessible job runs inside Nautobot.
#  - Integrate Nautobot as a source-of-truth in your Ansible/Kickstart pipeline.
#
# Final reassurance:
# - This file is intentionally linear and long so it is easy to read top-to-bottom.
# - You can copy/paste sections into a REPL or notebook to experiment.
#
print("\n--- END OF LINEAR NAUTOBOT TUTORIAL ---")
print("Remember: keep DRY_RUN=True until you're ready to make changes.")
