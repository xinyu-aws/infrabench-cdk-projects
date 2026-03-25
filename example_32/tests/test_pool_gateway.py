import pathlib, sys, types
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
from aws_cdk import aws_apigateway as apigw
import pytest

# stub the alpha module so other constructs import cleanly
stub = types.ModuleType("aws_cdk.aws_lambda_python_alpha")
class _D: ...
stub.PythonFunction = _D
sys.modules["aws_cdk.aws_lambda_python_alpha"] = stub

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC  = ROOT / "backend"
sys.path.append(str(SRC))

from backend.stack_constructs.cognito_constructs import CognitoConstruct
from backend.stack_constructs.apigateway_constructs import ApiGatewayConstruct

# ── CDK fixtures ───────────────────────────────────────────────────────
@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    cognito = CognitoConstruct(stack, "Auth", region="us-east-1")
    api     = ApiGatewayConstruct(stack, "Api", region="us-east-1",
                                  user_pool=cognito.user_pool)

    # attach one dummy GET so the authorizer belongs to the API
    api.rest_api.root.add_method(
        "GET",
        apigw.MockIntegration(),
        authorizer=api.cognito_authorizer,
        authorization_type=apigw.AuthorizationType.COGNITO,
    )
    return Template.from_stack(stack)

# ── 10 tests ───────────────────────────────────────────────────────────
def test_user_pool_created(template):
    template.resource_count_is("AWS::Cognito::UserPool", 1)

def test_user_pool_security(template):
    template.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "UserPoolAddOns": {"AdvancedSecurityMode": "ENFORCED"},
            "Policies": {"PasswordPolicy": {
                "MinimumLength": 8,
                "RequireLowercase": True,
                "RequireUppercase": True,
                "RequireNumbers": True,
                "RequireSymbols": True}}
        })

def test_rest_api_created(template):
    template.resource_count_is("AWS::ApiGateway::RestApi", 1)

def test_stage_named_api_and_logging(template):
    template.has_resource_properties(
        "AWS::ApiGateway::Stage",
        {"StageName": "api",
         "MethodSettings": Match.array_with(
             [Match.object_like({"LoggingLevel": "INFO"})]),
         "TracingEnabled": True})

def test_authorizer_created(template):
    template.resource_count_is("AWS::ApiGateway::Authorizer", 1)

def test_authorizer_type_user_pools(template):
    template.has_resource_properties(
        "AWS::ApiGateway::Authorizer",
        {"Type": "COGNITO_USER_POOLS"})

def test_log_group_exists(template):
    template.resource_count_is("AWS::Logs::LogGroup", 1)
