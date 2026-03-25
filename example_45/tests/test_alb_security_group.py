
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from constructs import Construct
from frontend_fargate_construct import FrontendFargateConstruct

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
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack", env=cdk.Environment(region="us-west-2"))

@pytest.fixture
def template(stack):
    construct = FrontendFargateConstruct(
        stack,
        "TestFrontendFargate",
        api_auth_construct=DummyApiAuthConstruct()
    )
    return Template.from_stack(stack)

def test_alb_security_group_created(template):
    template.has_resource_properties(
        "AWS::EC2::SecurityGroup",
        {
            "GroupName": Match.string_like_regexp(".*-alb-sg"),
            "SecurityGroupEgress": [{
                "CidrIp": "0.0.0.0/0",
                "IpProtocol": "-1"
            }]
        }
    )

def test_alb_security_group_ingress_cloudfront(template):
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "FromPort": 80,
            "ToPort": 80,
            "IpProtocol": "tcp",
            "SourcePrefixListId": "pl-82a045eb"
        }
    )

def test_alb_security_group_ingress_self(template):
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "IpProtocol": "-1",
            "SourceSecurityGroupId": {"Fn::GetAtt": [Match.string_like_regexp(".*LoadBalancerSG.*"), "GroupId"]}
        }
    )
