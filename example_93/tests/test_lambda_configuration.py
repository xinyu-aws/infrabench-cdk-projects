
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from stepfunctions.stepfunctions_stack import JobPollerStack
from aws_cdk import aws_lambda as _lambda

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return JobPollerStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_submit_lambda_created(template):
    # Find the Lambda that has a role with 'submitLambda' in its name
    template.has_resource_properties("AWS::Lambda::Function", {
        "Handler": "lambda_function.lambda_handler",
        "Runtime": "python3.9",
        "Role": Match.object_like({
            "Fn::GetAtt": [Match.string_like_regexp(".*SubmitLambda.*"), "Arn"]
        })
    })

def test_status_lambda_created(template):
    # Test if statusLambda is created with correct configuration
    template.has_resource_properties("AWS::Lambda::Function", {
        "Handler": "lambda_function.lambda_handler",
        "Runtime": "python3.9",
        "Role": Match.object_like({
            "Fn::GetAtt": [Match.string_like_regexp(".*StatusLambda.*"), "Arn"]
        })
    })

def test_lambda_functions_count(template):
    # Test if exactly two Lambda functions are created
    template.resource_count_is("AWS::Lambda::Function", 2)

