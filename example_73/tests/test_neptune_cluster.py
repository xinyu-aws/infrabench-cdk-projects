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


def test_neptune_instance_type(template):
    """Test that Neptune instance type is set to serverless"""
    template.has_resource_properties(
        "AWS::Neptune::DBInstance",
        {
            "DBInstanceClass": "db.serverless",
        },
    )


def test_neptune_cluster_created(template):
    """Test that a Neptune cluster is created with the correct configuration"""
    template.has_resource_properties(
        "AWS::Neptune::DBCluster",
        {
            "StorageEncrypted": True,
            "CopyTagsToSnapshot": True,
            "DeletionProtection": True,
        },
    )


def test_neptune_serverless_configuration(template):
    """Test that Neptune serverless scaling configuration is correctly set"""
    template.has_resource_properties(
        "AWS::Neptune::DBCluster",
        {
            "ServerlessScalingConfiguration": Match.object_like(
                {"MinCapacity": Match.exact(1.0), "MaxCapacity": Match.exact(3.0)}
            )
        },
    )


def test_neptune_backup_retention(template):
    """Test that backup retention is configured correctly"""
    template.has_resource_properties(
        "AWS::Neptune::DBCluster",
        {
            "BackupRetentionPeriod": 30,
        },
    )
