import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from stack.cdk import ImageContentSearchStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ImageContentSearchStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    
    return template_obj


def test_api_gateway_created(template):
    template.resource_count_is("AWS::ApiGateway::RestApi", 1)

def test_api_gateway_resources(template):
    template.resource_count_is("AWS::ApiGateway::Resource", 4)

def test_landing_page_lambda_integration(template):
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "HttpMethod": "GET",
        "ResourceId": Match.any_value(),
        "RestApiId": Match.any_value(),
        "Integration": {
            "Type": "AWS_PROXY",
            "IntegrationHttpMethod": "POST"
        }
    })

