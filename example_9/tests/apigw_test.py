import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match

from infra.api_stages_lambda_stack import ApiStagesLambdaStack  # adjust import based on your actual stack name


@pytest.fixture
def template():
    """
    Generate a mock stack that embeds the API Gateway construct for testing
    """
    app = cdk.App()
    stack = ApiStagesLambdaStack(app, "demo-api-gateway")
    return cdk.assertions.Template.from_stack(stack)

def test_api_name(template):
    template.has_resource_properties("AWS::ApiGateway::RestApi", {
        "Name": "MultiStageApi"
    })

def test_api_deployments_and_stages(template):
    # Check that we have 3 deployments (dev, test, prod)
    template.resource_count_is("AWS::ApiGateway::Deployment", 3)
    
    # Check that we have 3 stages with correct names
    template.has_resource_properties("AWS::ApiGateway::Stage", {
        "StageName": "prod"
    })
    template.has_resource_properties("AWS::ApiGateway::Stage", {
        "StageName": "dev"
    })
    template.has_resource_properties("AWS::ApiGateway::Stage", {
        "StageName": "test"
    })

def test_stage_info_resource_exists(template):
    template.has_resource_properties("AWS::ApiGateway::Resource", {
        "PathPart": "stage_info"
    })

def test_stage_info_iam_auth(template):
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "HttpMethod": "GET",
        "AuthorizationType": "AWS_IAM"
    })

def test_lambda_integration_config(template):
    template.has_resource_properties("AWS::ApiGateway::Method", {
        "Integration": Match.object_like({
            "Type": "AWS_PROXY",
            "Uri": {
                "Fn::Join": Match.array_with([
                    "",
                    Match.array_with([
                        Match.string_like_regexp(".*lambda.*"),
                        Match.string_like_regexp(".*\\$\\{stageVariables.lambdaAlias\\}.*")
                    ])
                ])
            }
        })
    })