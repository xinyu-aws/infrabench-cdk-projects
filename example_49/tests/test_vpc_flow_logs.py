
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from constructs import Construct
from frontend_fargate_construct import FrontendFargateConstruct

class DummyApiAuthConstruct:
    pass

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack", env=cdk.Environment(region="us-west-2"))

class DummyApiAuthConstruct:
    class Domain:
        def __init__(self, domain_name="test-domain"):
            self.domain_name = domain_name

    class Client:
        def __init__(self, client_id="test-client-id"):
            self.user_pool_client_id = client_id

    class Api:
        def __init__(self, graphql_url="https://test-api.appsync-api.region.amazonaws.com/graphql"):
            self.graphql_url = graphql_url

    def __init__(self, 
                 domain_name="test-domain", 
                 client_id="test-client-id",
                 graphql_url="https://test-api.appsync-api.region.amazonaws.com/graphql"):
        self.domain = self.Domain(domain_name)
        self.client = self.Client(client_id)
        self.api = self.Api(graphql_url)

@pytest.fixture
def template(stack):
    construct = FrontendFargateConstruct(
        stack,
        "TestFrontendFargate",
        api_auth_construct=DummyApiAuthConstruct()
    )
    return Template.from_stack(stack)

def test_vpc_flow_logs_created(template):
    # Test if CloudWatch Log Group is created
    template.has_resource_properties(
        "AWS::Logs::LogGroup",
        {
            "RetentionInDays": 30
        }
    )

def test_vpc_flow_logs_iam_role(template):
    # Test if IAM Role for VPC Flow Logs is created
    template.has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Action": "sts:AssumeRole",
                    "Effect": "Allow",
                    "Principal": {
                        "Service": "vpc-flow-logs.amazonaws.com"
                    }
                }]
            }
        }
    )

def test_vpc_flow_logs_configuration(template):
    # Test VPC Flow Logs configuration
    template.has_resource_properties(
        "AWS::EC2::FlowLog",
        {
            "ResourceType": "VPC",
            "TrafficType": "ALL",
            "MaxAggregationInterval": 60
        }
    )
