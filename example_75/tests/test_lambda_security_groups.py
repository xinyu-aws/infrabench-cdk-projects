import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import importlib.util
from unittest.mock import MagicMock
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
def neptune_construct(stack, mock_vpc):
    # Dynamically import the module to avoid issues with 'lambda' keyword
    spec = importlib.util.spec_from_file_location(
        "neptune", "infra/neptune_construct/neptune.py"
    )
    neptune_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(neptune_module)

    return neptune_module.NeptuneConstruct(stack, "TestNeptune", vpc=mock_vpc)


@pytest.fixture
def template(stack, neptune_construct):
    return Template.from_stack(stack)


def test_lambda_has_both_security_groups(template, neptune_construct):
    """Test that Lambda function has both Neptune and VPC endpoint security groups."""
    # Get the logical IDs of both security groups
    neptune_sg_id = neptune_construct.neptune_security_group.node.id
    vpc_endpoint_sg_id = neptune_construct.vpc_endpoint_security_group.node.id

    # Check that the Lambda function has both security groups assigned
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "VpcConfig": {
                "SecurityGroupIds": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Fn::GetAtt": Match.array_with(
                                    [
                                        Match.string_like_regexp(
                                            f".*{neptune_sg_id}.*"
                                        ),
                                        "GroupId",
                                    ]
                                )
                            }
                        ),
                        Match.object_like(
                            {
                                "Fn::GetAtt": Match.array_with(
                                    [
                                        Match.string_like_regexp(
                                            f".*{vpc_endpoint_sg_id}.*"
                                        ),
                                        "GroupId",
                                    ]
                                )
                            }
                        ),
                    ]
                )
            }
        },
    )


def test_vpc_endpoint_security_group_allows_lambda_access(template):
    """Test that VPC endpoint security group allows inbound traffic from Lambda's security group."""
    # Verify the security group allows inbound HTTPS traffic from within the VPC
    template.has_resource_properties(
        "AWS::EC2::SecurityGroup",
        {
            "GroupDescription": "Security group for VPC Endpoints",
            "SecurityGroupIngress": Match.array_with(
                [
                    Match.object_like(
                        {
                            "CidrIp": Match.any_value(),
                            "FromPort": 443,
                            "ToPort": 443,
                            "IpProtocol": "tcp",
                        }
                    )
                ]
            ),
        },
    )
