import boto3
from botocore.exceptions import ClientError

ec2 = boto3.client("ec2", region_name="us-east-1")


def get_instance_security_groups():
    """Return {group_id: group_name} for every SG on every EC2 instance."""
    groups = {}
    paginator = ec2.get_paginator("describe_instances")
    for page in paginator.paginate():
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                instance_id = instance["InstanceId"]
                state = instance["State"]["Name"]
                print(f"\nInstance {instance_id} ({state})")
                for sg in instance.get("SecurityGroups", []):
                    print(f"  uses security group {sg['GroupName']} ({sg['GroupId']})")
                    groups[sg["GroupId"]] = sg["GroupName"]
    return groups


def port_22_in_rule(rule):
    """True if this ingress rule covers port 22 (all traffic, tcp range, etc)."""
    if rule.get("IpProtocol") == "-1":
        return True
    if rule.get("IpProtocol") not in ("tcp", "6"):
        return False
    return rule.get("FromPort", 0) <= 22 <= rule.get("ToPort", 0)


def check_and_fix_group(group_id, group_name):
    sg = ec2.describe_security_groups(GroupIds=[group_id])["SecurityGroups"][0]
    print(f"\nScanning security group {group_name} ({group_id})")

    if not sg["IpPermissions"]:
        print("  No inbound rules")
    found_open = False

    for rule in sg["IpPermissions"]:
        ports = "all" if rule["IpProtocol"] == "-1" else f"{rule.get('FromPort')}-{rule.get('ToPort')}"
        sources = [r["CidrIp"] for r in rule.get("IpRanges", [])] + \
                  [r["CidrIpv6"] for r in rule.get("Ipv6Ranges", [])] + \
                  [g["GroupId"] for g in rule.get("UserIdGroupPairs", [])]
        print(f"  Rule: protocol={rule['IpProtocol']} ports={ports} sources={sources}")

        if not port_22_in_rule(rule):
            continue

        open_v4 = [r for r in rule.get("IpRanges", []) if r["CidrIp"] == "0.0.0.0/0"]
        open_v6 = [r for r in rule.get("Ipv6Ranges", []) if r["CidrIpv6"] == "::/0"]
        if not open_v4 and not open_v6:
            print("    Port 22 is only open to specific sources - OK")
            continue

        found_open = True
        print("    WARNING: port 22 is open to the internet! Revoking...")
        ip_ranges = [{"CidrIp": r["CidrIp"]} for r in open_v4]
        ipv6_ranges = [{"CidrIpv6": r["CidrIpv6"]} for r in open_v6]
        bad_rule = {"IpProtocol": rule["IpProtocol"], "IpRanges": ip_ranges, "Ipv6Ranges": ipv6_ranges}
        if rule["IpProtocol"] != "-1":
            bad_rule["FromPort"] = rule["FromPort"]
            bad_rule["ToPort"] = rule["ToPort"]

        # Put back everything the old rule allowed EXCEPT port 22
        keep = []
        def add(proto, start, end):
            if start <= end:
                keep.append({"IpProtocol": proto, "FromPort": start, "ToPort": end,
                             "IpRanges": ip_ranges, "Ipv6Ranges": ipv6_ranges})
        if rule["IpProtocol"] == "-1":
            add("tcp", 0, 21)
            add("tcp", 23, 65535)
            keep.append({"IpProtocol": "udp", "FromPort": 0, "ToPort": 65535,
                         "IpRanges": ip_ranges, "Ipv6Ranges": ipv6_ranges})
            keep.append({"IpProtocol": "icmp", "FromPort": -1, "ToPort": -1,
                         "IpRanges": ip_ranges, "Ipv6Ranges": ipv6_ranges})
        else:
            add(rule["IpProtocol"], rule["FromPort"], 21)
            add(rule["IpProtocol"], 23, rule["ToPort"])

        try:
            ec2.revoke_security_group_ingress(GroupId=group_id, IpPermissions=[bad_rule])
            print(f"    SUCCESS: closed port 22 to the internet on {group_name}")
            if keep:
                ec2.authorize_security_group_ingress(GroupId=group_id, IpPermissions=keep)
                kept = ", ".join(f"{k['IpProtocol']} {k['FromPort']}-{k['ToPort']}" for k in keep)
                print(f"    Re-added the other ports from that rule (minus 22): {kept}")
        except ClientError as e:
            print(f"    ERROR fixing rule: {e.response['Error']['Message']}")

    if not found_open:
        print(f"  {group_name}: port 22 is NOT open to the internet")


def main():
    print("Checking all EC2 instances for port 22 open to 0.0.0.0/0 ...")
    groups = get_instance_security_groups()
    if not groups:
        print("No EC2 instances found.")
        return
    for group_id, group_name in groups.items():
        check_and_fix_group(group_id, group_name)
    print("\nScan complete.")


if __name__ == "__main__":
    main()