import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from constructs import Construct
from frontend_fargate_construct import FrontendFargateConstruct
from aws_cdk.aws_ec2 import Port
from unittest.mock import patch, call

class MockApiAuthConstruct:
    def __init__(self):
        self.api = type('obj', (object,), {'graphql_url': 'https://example.com/graphql'})
        self.client = type('obj', (object,), {'user_pool_client_id': 'test-client-id'})
        self.domain = type('obj', (object,), {'domain_name': 'test-domain'})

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

def test_fargate_service_creation(template):
    # First find the ECS Service resource
    service = template.find_resources("AWS::ECS::Service")
    
    # Get the first (and presumably only) service's properties
    service_properties = list(service.values())[0]['Properties']
    
    # Verify the properties
    template.has_resource_properties("AWS::ECS::Service", {
        "Cluster": {"Ref": Match.any_value()},
        "TaskDefinition": {"Ref": Match.any_value()},
        "LaunchType": "FARGATE",
        "NetworkConfiguration": {
            "AwsvpcConfiguration": {
                "AssignPublicIp": "DISABLED",
                "SecurityGroups": [{"Fn::GetAtt": [Match.string_like_regexp(".*ECSFargateServiceSG.*"), "GroupId"]}],
                "Subnets": [Match.any_value(), Match.any_value()]
            }
        }
    })
    
    # Get the actual grace period value from the found properties
    grace_period = service_properties["HealthCheckGracePeriodSeconds"]
    assert grace_period > 5, f"Health check grace period {grace_period} should be bigger than 0"

def test_no_extra_security_group_egress(stack):
    with patch("aws_cdk.aws_ec2.Connections.allow_to") as mock_allow_to:
        # Create the construct under test
        construct = FrontendFargateConstruct(
            stack,
            "TestFrontendFargate",
            api_auth_construct=DummyApiAuthConstruct()
        )

        # Fail if *any* call to allow_to was made
        if mock_allow_to.call_args_list:
            calls_str = "\n".join(str(call) for call in mock_allow_to.call_args_list)
            raise AssertionError(f"Redundant call(s) to Connections.allow_to. All required connections are already specified in self.fargate_security_group:\n{calls_str}")