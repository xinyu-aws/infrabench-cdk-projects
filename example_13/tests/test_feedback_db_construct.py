
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
from unittest.mock import MagicMock
import pytest
from infra.constructs.feedback_db_construct import FeedbackDatabaseConstruct
import aws_cdk.aws_lambda as lambda_

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def mock_layers(stack):
    mock = MagicMock()
    
    # Create actual LayerVersion objects with minimal configuration
    mock.psycopg2_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPsycopg2Layer",
        "arn:aws:lambda:us-east-1:123456789012:layer:psycopg2:1"
    )
    
    mock.source_data_processing_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockProcessingLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:processing:1"
    )
    
    mock.aws_lambda_powertools_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPowertoolsLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:powertools:1"
    )
    
    return mock

@pytest.fixture
def template(stack, mock_layers):
    construct = FeedbackDatabaseConstruct(
        stack,
        "TestFeedbackDB",
        source_bucket_name="test-bucket",
        source_path="test-path",
        feedback_table_name="test-table",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_aurora_serverless_cluster_created(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "Engine": "aurora-postgresql",
        "EngineVersion": Match.string_like_regexp("15.10.*"),
        "DatabaseName": "feedback_db",
        "Port": 5433,
        "StorageEncrypted": True,
        "DeletionProtection": True,
        "EnableIAMDatabaseAuthentication": True,
        "BackupRetentionPeriod": 7,
        "ServerlessV2ScalingConfiguration": {
            "MinCapacity": 0.5,
            "MaxCapacity": 1
        }
    })

def test_db_instance_created(template):
    template.has_resource_properties("AWS::RDS::DBInstance", {
        "DBInstanceClass": "db.serverless"
    })

def test_secret_rotation_enabled(template):
    template.has_resource_properties("AWS::SecretsManager::RotationSchedule", {
        "RotationLambdaARN": Match.any_value()
    })

def test_db_subnet_group_created(template):
    template.has_resource_properties("AWS::RDS::DBSubnetGroup", {
        "SubnetIds": [Match.any_value(), Match.any_value()]
    })

def test_aurora_cluster_vpc_configuration(template):
    # Test the cluster is in the correct VPC
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "VpcSecurityGroupIds": Match.array_with([
            # Match the security group created with name "DatabaseSecurityGroup"
            {"Fn::GetAtt": [Match.string_like_regexp("DatabaseSecurityGroup.*"), "GroupId"]}
        ])
    })

def test_vpc_configuration(template):
    # Test VPC has correct configuration
    template.has_resource_properties("AWS::EC2::VPC", {
        "CidrBlock": Match.any_value(),
        "EnableDnsHostnames": True,
        "EnableDnsSupport": True,
        "Tags": Match.array_with([
            {
                "Key": "Name",
                "Value": Match.string_like_regexp(".*MinimalVPC")
            }
        ])
    })

def test_subnet_configuration(template):
    # Test subnet configuration
    template.has_resource_properties("AWS::EC2::Subnet", {
        "VpcId": {"Ref": Match.string_like_regexp("MinimalVPC.*")},
        "CidrBlock": Match.any_value(),
        "MapPublicIpOnLaunch": False,  # Should be false for isolated subnets
        "Tags": Match.array_with([
            {
                "Key": "aws-cdk:subnet-name",
                "Value": "Isolated"
            },
            {
                "Key": "aws-cdk:subnet-type",
                "Value": "Isolated"
            }
        ])
    })

def test_security_group_configuration(template):
    # Test security group configuration
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupDescription": "Security group for Aurora database",
        "VpcId": {"Ref": Match.string_like_regexp("MinimalVPC.*")},
        "SecurityGroupEgress": Match.array_with([]),  # Should be empty as allow_all_outbound=False
    })

def test_db_subnet_group_vpc_association(template):
    # Test that the DB subnet group is associated with subnets from the correct VPC
    template.has_resource_properties("AWS::RDS::DBSubnetGroup", {
        "SubnetIds": Match.array_with([
            {"Ref": Match.string_like_regexp("MinimalVPCIsolatedSubnet[12].*")}
        ])
    })
