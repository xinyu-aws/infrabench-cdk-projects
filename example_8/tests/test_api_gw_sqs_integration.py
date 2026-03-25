
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from api_sqs_lambda.api_sqs_lambda_stack import ApiSqsLambdaStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ApiSqsLambdaStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_integration_response(template):
    # Test if IntegrationResponse is created with correct properties
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "Integration": {
            "IntegrationResponses": [
                {
                    "StatusCode": "200",
                    "ResponseTemplates": {
                        "application/json": ""
                    }
                }
            ]
        }
    })

def test_integration_options(template):
    # Test if IntegrationOptions are set correctly
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "Integration": {
            "Credentials": {
                "Fn::GetAtt": [Match.string_like_regexp("RestAPIRole"), "Arn"]
            },
            "RequestTemplates": {
                "application/json": "Action=SendMessage&MessageBody=$input.body"
            },
            "PassthroughBehavior": "NEVER",
            "RequestParameters": {
                "integration.request.header.Content-Type": "'application/x-www-form-urlencoded'"
            }
        }
    })

def test_aws_integration(template):
    # Test if AwsIntegration is created correctly
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "Integration": {
            "Type": "AWS",
            "IntegrationHttpMethod": "POST",
            "Uri": {
                "Fn::Join": [
                    "",
                    [
                        "arn:",
                        {"Ref": "AWS::Partition"},
                        ":apigateway:",
                        {"Ref": "AWS::Region"},
                        ":sqs:path/",
                        {"Ref": "AWS::AccountId"},
                        "/",
                        {"Fn::GetAtt": [Match.string_like_regexp("SQSQueue"), "QueueName"]}
                    ]
                ]
            }
        }
    })
