import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
from unittest.mock import MagicMock
import aws_cdk.aws_lambda as lambda_
import pytest
from infra.constructs.feedback_db_construct import FeedbackDatabaseConstruct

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

def test_vpc_created(template):
    template.resource_count_is("AWS::EC2::VPC", 1)

def test_subnets_created(template):
    template.resource_count_is("AWS::EC2::Subnet", 2)  # 1 private per az

def test_nat_gateway_created(template):
    template.resource_count_is("AWS::EC2::NatGateway", 0)

def test_route_tables_created(template):
    template.resource_count_is("AWS::EC2::RouteTable", 2)  # 1 default, 1 shared for 2 isolated subnets

def test_vpc_flow_logs_created(template):
    template.has_resource_properties("AWS::EC2::FlowLog", {
        "ResourceType": "VPC",
        "TrafficType": "ALL",
        "LogDestinationType": "cloud-watch-logs"
    })

def test_vpc_endpoints_created(template):
    template.resource_count_is("AWS::EC2::VPCEndpoint", 2)  # S3 and Secrets Manager

def test_log_group_retention(template):
    template.has_resource_properties("AWS::Logs::LogGroup", {
        "RetentionInDays": 30
    })

def test_vpc_cidr(template):
    template.has_resource_properties("AWS::EC2::VPC", {
        "CidrBlock": Match.string_like_regexp(r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{2}")
    })

def test_subnet_configurations(template):
    # For isolated subnets, verify MapPublicIpOnLaunch is false
    template.has_resource_properties("AWS::EC2::Subnet", {
        "MapPublicIpOnLaunch": False,
        "Tags": Match.array_with([
            {
                "Key": "aws-cdk:subnet-type",
                "Value": "Isolated"
            }
        ])
    })
