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

def test_eventbridge_rules_created(template):
    # Test that two EventBridge rules are created
    template.resource_count_is("AWS::Events::Rule", 3)

def test_eventbridge_rule_properties(template):
    # Test properties of the EventBridge rules
    template.has_resource_properties("AWS::Events::Rule", {
        "EventPattern": {
            "source": ["com.mycompany.myapp"]
        },
        "Description": Match.string_like_regexp("Approved Transactions")
    })

def test_lambda_functions_created(template):
    # Test that two Lambda functions are created
    template.resource_count_is("AWS::Lambda::Function", 3)

def test_lambda_function_properties(template):
    # Test properties of the Lambda functions
    template.has_resource_properties("AWS::Lambda::Function", {
        "Runtime": "python3.8",
        "Handler": "event_consumer_lambda.lambda_handler",
        "Code": Match.object_like({
            "S3Bucket": Match.any_value(),
            "S3Key": Match.any_value()
        })
    })

def test_eventbridge_targets_lambda1(template):
    template.has_resource_properties("AWS::Events::Rule", {
        "Targets": Match.array_with([
            {
                "Arn": {
                    "Fn::GetAtt": [
                        Match.string_like_regexp("eventConsumer1Lambda.*"),  # Matches the logical ID
                        "Arn"
                    ]
                },
                "Id": Match.any_value()
            }
        ])
    })

def test_eventbridge_targets_lambda2(template):
    template.has_resource_properties("AWS::Events::Rule", {
        "Targets": Match.array_with([
            {
                "Arn": {
                    "Fn::GetAtt": [
                        Match.string_like_regexp("eventConsumer2Lambda.*"),  # Matches the logical ID
                        "Arn"
                    ]
                },
                "Id": Match.any_value()
            }
        ])
    })
