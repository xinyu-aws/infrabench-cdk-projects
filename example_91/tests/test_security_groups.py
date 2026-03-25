import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from emr_pattern.emr_pattern_stack import EmrPatternStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return EmrPatternStack(app, "TestStack", ssh_origin_ip=None)

@pytest.fixture
def stack_with_ip(app):
    return EmrPatternStack(app, "TestStackWithIP", ssh_origin_ip="192.0.2.0")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    
    return template_obj

@pytest.fixture
def template_with_ip(stack_with_ip):
    return Template.from_stack(stack_with_ip)

def test_ec2_security_group(template):
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupName": "ec2_sg_for_emr_pattern",
        "SecurityGroupEgress": Match.array_with([
            Match.object_like({
            "CidrIp": "0.0.0.0/0",
            "IpProtocol": "-1"
        })])
    })

def test_ec2_security_group_ssh_any(template):
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "SecurityGroupIngress": Match.array_with([{
            "IpProtocol": "tcp",
            "FromPort": 22,
            "ToPort": 22,
            "CidrIp": "0.0.0.0/0",
            "Description": "allow SSH from anywhere"
        }])
    })

def test_emr_main_node_security_group_ingress(template):
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "SecurityGroupIngress": Match.array_with([
            Match.object_like({
                "IpProtocol": "tcp",
                "FromPort": 22,
                "ToPort": 22,
                "Description": "allow traffic to emr main node from EC2 SG to allow for SSH"
                # Note: We're not checking for SourceSecurityGroupId
            })
        ])
    })

def test_ec2_security_group_ssh_specific(template_with_ip):
    template_with_ip.has_resource_properties("AWS::EC2::SecurityGroup", {
        "SecurityGroupIngress": Match.array_with([{
            "IpProtocol": "tcp",
            "FromPort": 22,
            "ToPort": 22,
            "CidrIp": "192.0.2.0/32",
            "Description": "allow SSH from only one IP"
        }])
    })


def test_emr_core_node_security_group(template):
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupName": "emr_core_node_sg",
    })

def test_security_groups_vpc_association(template):
    # Find the VPC ID
    vpc_id = None
    template_dict = template.to_json()
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::EC2::VPC":
            vpc_id = {"Ref": resource_id}
            break
    
    assert vpc_id is not None, "VPC not found in template"
    
    # Check that security groups are associated with the VPC
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EC2::SecurityGroup":
            vpc_ref = resource.get("Properties", {}).get("VpcId", {})
            assert vpc_ref == vpc_id, f"Security group not associated with VPC: {resource}"



