import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from frontend_fargate_construct import FrontendFargateConstruct
from constructs import Construct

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

def test_cloudfront_distribution_creation(template):
    template.has_resource_properties("AWS::CloudFront::Distribution", {
        "DistributionConfig": {
            "DefaultCacheBehavior": {
                "ViewerProtocolPolicy": "redirect-to-https",
                "AllowedMethods": ["GET", "HEAD", "OPTIONS", "PUT", "PATCH", "POST", "DELETE"],
                "CachePolicyId": "4135ea2d-6df8-44a3-9df3-4b5a84be39ad",  # CachingDisabled policy ID
                "OriginRequestPolicyId": "216adef6-5c7f-47e4-b989-5492eafa07d3",  # AllViewer policy ID
                "Compress": True,
                "TargetOriginId": Match.any_value(),
                "FunctionAssociations": Match.array_with([
                    Match.object_like({
                        "EventType": "viewer-request",
                        "FunctionARN": Match.any_value()
                    })
                ])
            },
            "Enabled": True,
            "HttpVersion": Match.string_like_regexp("http2.*"),
            "IPV6Enabled": True,
            "Logging": {
                "Bucket": Match.any_value(),
                "IncludeCookies": True,
                "Prefix": Match.any_value()
            }
        }
    })

def test_cloudfront_function_association(template):
    template.has_resource_properties("AWS::CloudFront::Distribution", {
        "DistributionConfig": {
            "DefaultCacheBehavior": {
                "FunctionAssociations": Match.array_with([
                    Match.object_like({
                        "EventType": "viewer-request"
                    })
                ])
            }
        }
    })
