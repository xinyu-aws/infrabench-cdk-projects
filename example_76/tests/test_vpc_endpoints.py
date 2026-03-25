import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.neptune_construct.neptune import NeptuneConstruct
import aws_cdk.aws_ec2 as ec2


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")


@pytest.fixture
def mock_vpc(stack):
    return ec2.Vpc(
        stack,
        "TestVPC",
        max_azs=2,
        subnet_configuration=[
            ec2.SubnetConfiguration(
                name="Private",
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                cidr_mask=24,
            )
        ],
    )


@pytest.fixture
def template(stack, mock_vpc):
    construct = NeptuneConstruct(
        stack,
        "TestNeptune",
        vpc=mock_vpc,
    )
    return Template.from_stack(stack)


def test_bedrock_vpc_endpoint_created(template):
    """Test that the Bedrock VPC Interface Endpoint is created with correct configuration"""
    template.has_resource_properties(
        "AWS::EC2::VPCEndpoint",
        {
            "ServiceName": {
                "Fn::Join": [
                    "",
                    Match.array_with(
                        ["com.amazonaws.", {"Ref": "AWS::Region"}, ".bedrock-runtime"]
                    ),
                ]
            },
            "VpcEndpointType": "Interface",
            "PrivateDnsEnabled": True,
            "SubnetIds": Match.any_value(),
            "SecurityGroupIds": Match.any_value(),
        },
    )


def test_bedrock_vpc_endpoint_security_groups(template):
    """Test that the Bedrock VPC Interface Endpoint uses the correct security group"""
    # Find the VPC Endpoint resource
    vpc_endpoints = template.find_resources("AWS::EC2::VPCEndpoint")

    # Get the logical ID of the Bedrock endpoint
    bedrock_endpoint_id = None
    for logical_id, resource in vpc_endpoints.items():
        if "bedrock-runtime" in str(resource["Properties"]["ServiceName"]):
            bedrock_endpoint_id = logical_id
            break

    assert bedrock_endpoint_id is not None, "Bedrock VPC endpoint not found"

    # Find the security group resource for VPC endpoints
    security_groups = template.find_resources("AWS::EC2::SecurityGroup")
    vpc_endpoint_sg_id = None
    for logical_id, resource in security_groups.items():
        if (
            resource.get("Properties", {}).get("GroupDescription")
            == "Security group for VPC Endpoints"
        ):
            vpc_endpoint_sg_id = logical_id
            break

    assert vpc_endpoint_sg_id is not None, "VPC Endpoint security group not found"


def test_bedrock_vpc_endpoint_removal_policy(template):
    """Test that the Bedrock VPC Interface Endpoint has the correct removal policy"""
    # Find the VPC Endpoint resource
    vpc_endpoints = template.find_resources("AWS::EC2::VPCEndpoint")

    # Get the logical ID of the Bedrock endpoint
    bedrock_endpoint_id = None
    for logical_id, resource in vpc_endpoints.items():
        if "bedrock-runtime" in str(resource["Properties"]["ServiceName"]):
            bedrock_endpoint_id = logical_id
            break

    assert bedrock_endpoint_id is not None, "Bedrock VPC endpoint not found"

    # Check the deletion policy is set to Delete (equivalent to DESTROY in CDK)
    endpoint_resource = vpc_endpoints[bedrock_endpoint_id]
    assert endpoint_resource.get("DeletionPolicy") == "Delete", (
        "Bedrock VPC endpoint does not have DESTROY removal policy"
    )
