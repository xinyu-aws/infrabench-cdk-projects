import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from emr_pattern.emr_pattern_stack import EmrPatternStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return EmrPatternStack(app, "TestStack", ssh_origin_ip=None)

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    return template_obj


def test_vpc_created(template):
    template.resource_count_is("AWS::EC2::VPC", 1)

def test_vpc_cidr(template):
    template.has_resource_properties("AWS::EC2::VPC", {
        "CidrBlock": "10.0.0.0/16"
    })

def test_vpc_name(template):
    template.has_resource_properties("AWS::EC2::VPC", {
        "Tags": Match.array_with([
            {
                "Key": "Name",
                "Value": "emr_cdk_vpc"
            }
        ])
    })

def test_subnet_configurations(template):
    template.resource_count_is("AWS::EC2::Subnet", 4)  # 2 public, 2 private

def test_nat_gateway(template):
    template.resource_count_is("AWS::EC2::NatGateway", 1)

def test_s3_gateway_endpoint(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the VPC endpoint
    endpoint_found = False
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EC2::VPCEndpoint":
            properties = resource.get("Properties", {})
            
            # Check VpcEndpointType
            if properties.get("VpcEndpointType") != "Gateway":
                continue
                
            # Check ServiceName - handle both string and Fn::Join
            service_name = properties.get("ServiceName")
            if isinstance(service_name, str) and "s3" in service_name:
                endpoint_found = True
                break
            elif isinstance(service_name, dict) and "Fn::Join" in service_name:
                join_parts = service_name["Fn::Join"][1]
                if any("s3" in str(part) for part in join_parts):
                    endpoint_found = True
                    break
    
    assert endpoint_found, "No S3 Gateway VPC endpoint found"

def test_vpc_removal_policy(template):
    template.has_resource("AWS::EC2::VPC", {
        "DeletionPolicy": "Retain"
    })
