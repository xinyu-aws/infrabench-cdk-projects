import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from api_eventbridge_lambda.api_eventbridge_lambda import ApiEventBridgeLambdaStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ApiEventBridgeLambdaStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_api_gateway_created(template):
    # Test that an API Gateway is created
    template.resource_count_is("AWS::ApiGateway::RestApi", 1)

def test_api_gateway_properties(template):
    # Test properties of the API Gateway
    template.has_resource_properties("AWS::ApiGateway::RestApi", {
        "Name": "SampleAPI-EventBridge-Multi-Consumer"
    })

def test_api_gateway_integration(template):
    # Test that the API Gateway is integrated with the Lambda function
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "HttpMethod": "POST",
        "ResourceId": Match.any_value(),
        "RestApiId": Match.any_value(),
        "Integration": Match.object_like({
            "Type": "AWS_PROXY",
            "IntegrationHttpMethod": "POST",
            "Uri": {
                "Fn::Join": ["", [
                    "arn:",
                    {"Ref": "AWS::Partition"},
                    ":apigateway:",
                    {"Ref": "AWS::Region"},
                    Match.any_value(),  # ":lambda:path/2015-03-31/functions/"
                    {
                        "Fn::GetAtt": [
                            Match.string_like_regexp("eventProducerLambda.*"),  # This checks for the Lambda name
                            "Arn"
                        ]
                    },
                    "/invocations"
                ]]
            }
        })
    })

def test_api_resource_created(template):
    # Test that an 'items' resource is created
    template.has_resource_properties("AWS::ApiGateway::Resource", {
        "PathPart": "items",
        "ParentId": Match.any_value(),
        "RestApiId": Match.any_value()
    })

def test_api_method_created(template):
    # Test that a POST method is created for the 'items' resource
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "HttpMethod": "POST",
        "ResourceId": Match.any_value(),
        "RestApiId": Match.any_value()
    })
