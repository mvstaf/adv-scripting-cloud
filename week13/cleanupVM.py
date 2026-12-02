import os
from azure.identity import InteractiveBrowserCredential
from azure.mgmt.compute import ComputeManagementClient
from azure.mgmt.network import NetworkManagementClient

credential = InteractiveBrowserCredential()
subscription_id = os.environ["AZURE_SUBSCRIPTION_ID"]

RESOURCE_GROUP_NAME = "fall26-adv-scripting-mhussein"
VM_NAME = "Mustaf-VM"

compute_client = ComputeManagementClient(credential, subscription_id)
network_client = NetworkManagementClient(credential, subscription_id)

print(f"Deleting VM {VM_NAME}...")
compute_client.virtual_machines.begin_delete(RESOURCE_GROUP_NAME, VM_NAME).result()

# The OS disk is named after the VM, e.g. Mustaf-VM_OsDisk_1_xxxx
for disk in compute_client.disks.list_by_resource_group(RESOURCE_GROUP_NAME):
    if disk.name.startswith(VM_NAME):
        print(f"Deleting disk {disk.name}...")
        compute_client.disks.begin_delete(RESOURCE_GROUP_NAME, disk.name).result()

print("Deleting NIC...")
network_client.network_interfaces.begin_delete(RESOURCE_GROUP_NAME, "python-example-nic").result()

print("Deleting public IP...")
network_client.public_ip_addresses.begin_delete(RESOURCE_GROUP_NAME, "python-example-ip").result()

print("Deleting virtual network...")
network_client.virtual_networks.begin_delete(RESOURCE_GROUP_NAME, "python-example-vnet").result()

print("Cleanup complete. Resource group kept for Week 14.")