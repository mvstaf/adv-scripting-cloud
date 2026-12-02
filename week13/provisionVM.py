# Import the needed credential and management objects from the libraries.
import os

from azure.identity import InteractiveBrowserCredential
from azure.mgmt.resource.resources import ResourceManagementClient
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.compute import ComputeManagementClient

# Acquire a credential object using browser-based sign-in.
credential = InteractiveBrowserCredential()

# Retrieve subscription ID from environment variable.
subscription_id = os.environ["AZURE_SUBSCRIPTION_ID"]

# Step 1: Retrieve your resource group
resource_client = ResourceManagementClient(credential, subscription_id)

RESOURCE_GROUP_NAME = "fall26-adv-scripting-mhussein"
LOCATION = "eastus"

rgList = resource_client.resource_groups.list()

print("Listing Resource Groups in this Subscription and Location...")
for group in list(rgList):
    print(f"{group.name}:{group.location}")

# Step 2: Provision a virtual network
# A VM needs a NIC; a NIC needs a VNet, subnet, and IP — so build those first.
# NOTE: newer Azure SDKs send dicts as-is, so keys use Azure's REST names
# (camelCase, nested under "properties").
VNET_NAME = "python-example-vnet"
SUBNET_NAME = "python-example-subnet"
IP_NAME = "python-example-ip"
IP_CONFIG_NAME = "python-example-ip-config"
NIC_NAME = "python-example-nic"
VNET_PREFIX = "10.0.0.0/16"
SUBNET_PREFIX = "10.0.0.0/24"

network_client = NetworkManagementClient(credential, subscription_id)

poller = network_client.virtual_networks.begin_create_or_update(
    RESOURCE_GROUP_NAME,
    VNET_NAME,
    {
        "location": LOCATION,
        "properties": {
            "addressSpace": {"addressPrefixes": [VNET_PREFIX]},
            # Subnet listed here too so re-running the script never tries to remove it
            "subnets": [
                {"name": SUBNET_NAME, "properties": {"addressPrefix": SUBNET_PREFIX}}
            ],
        },
    },
)
vnet_result = poller.result()
print(f"Provisioned virtual network {vnet_result.name} with address prefix {VNET_PREFIX}")

# Step 3: Provision the subnet
poller = network_client.subnets.begin_create_or_update(
    RESOURCE_GROUP_NAME,
    VNET_NAME,
    SUBNET_NAME,
    {"properties": {"addressPrefix": SUBNET_PREFIX}},
)
subnet_result = poller.result()
print(f"Provisioned virtual subnet {subnet_result.name} with address prefix {SUBNET_PREFIX}")

# Step 4: Provision a public IP address
poller = network_client.public_ip_addresses.begin_create_or_update(
    RESOURCE_GROUP_NAME,
    IP_NAME,
    {
        "location": LOCATION,
        "sku": {"name": "Standard"},
        "properties": {
            "publicIPAllocationMethod": "Static",
            "publicIPAddressVersion": "IPv4",
        },
    },
)
ip_address_result = poller.result()
print(f"Provisioned public IP address {ip_address_result.name}")

# Step 5: Provision the network interface (NIC)
poller = network_client.network_interfaces.begin_create_or_update(
    RESOURCE_GROUP_NAME,
    NIC_NAME,
    {
        "location": LOCATION,
        "properties": {
            "ipConfigurations": [
                {
                    "name": IP_CONFIG_NAME,
                    "properties": {
                        "subnet": {"id": subnet_result.id},
                        "publicIPAddress": {"id": ip_address_result.id},
                    },
                }
            ]
        },
    },
)
nic_result = poller.result()
print(f"Provisioned network interface client {nic_result.name}")

# Step 6: Provision the virtual machine
compute_client = ComputeManagementClient(credential, subscription_id)

VM_NAME = "Mustaf-VM"
USERNAME = "azureuser"
PASSWORD = "ChangePa$$w0rd24"

print(f"Provisioning virtual machine {VM_NAME}; this operation might take a few minutes.")

poller = compute_client.virtual_machines.begin_create_or_update(
    RESOURCE_GROUP_NAME,
    VM_NAME,
    {
        "location": LOCATION,
        "properties": {
            "hardwareProfile": {"vmSize": "Standard_DS1_v2"},
            "storageProfile": {
                "imageReference": {
                    "publisher": "Canonical",
                    "offer": "ubuntu-24_04-lts",
                    "sku": "server",
                    "version": "latest",
                }
            },
            "osProfile": {
                "computerName": VM_NAME,
                "adminUsername": USERNAME,
                "adminPassword": PASSWORD,
            },
            "networkProfile": {
                "networkInterfaces": [{"id": nic_result.id}]
            },
        },
    },
)
vm_result = poller.result()
print(f"Provisioned virtual machine {vm_result.name}")