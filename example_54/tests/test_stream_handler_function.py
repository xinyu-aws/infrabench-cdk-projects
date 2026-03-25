
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.graphql_api_construct.api_auth_construct import ApiAuthConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ApiAuthConstruct(
        stack, 
        "TestApiAuth",
        agent_id="test-agent-id",
        agent_alias_id="test-alias-id",
        region="us-east-1",
        account="123456789012",
        redirect_uri="https://example.com"
    )
    return Template.from_stack(stack)

def test_stream_handler_function(template):
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "stream_handler.index.lambda_handler",
            "Runtime": "python3.13",
            "Code": {
                "S3Bucket": Match.any_value(),
                "S3Key": Match.any_value()
            },
            "Environment": {
                "Variables": {
                    "AGENT_SECRET_NAME": Match.any_value()
                }
            },
            "Timeout": 900,
            "TracingConfig": {
                "Mode": "Active"
            },
            "Role": Match.object_like({
                "Fn::GetAtt": [
                    Match.string_like_regexp("StreamHandler.*Role.*"),
                    "Arn"
                ]
            })
        }
    )

def test_stream_handler_layers(template):
    template.resource_count_is("AWS::Lambda::LayerVersion", 1)  # aws_lambda_powertools_layer is created from existing ARN, so it doesn't count

