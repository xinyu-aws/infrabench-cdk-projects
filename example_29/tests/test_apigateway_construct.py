import pathlib, sys, types
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
from aws_cdk import aws_apigateway as apigw
import pytest

# ── stub alpha module so other constructs import cleanly ──
stub = types.ModuleType("aws_cdk.aws_lambda_python_alpha")
class _Dummy: ...
stub.PythonFunction = _Dummy
sys.modules["aws_cdk.aws_lambda_python_alpha"] = stub

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC  = ROOT / "back-end"
sys.path.append(str(SRC))

from backend.stack_constructs.apigateway_constructs import ApiGatewayConstruct
from aws_cdk import aws_cognito as cognito

# ───────────── CDK fixtures ─────────────
@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    pool = cognito.UserPool(stack, "DummyPool")
    api   = ApiGatewayConstruct(stack, "Api", region="us-east-1", user_pool=pool)

    # Attach a single mock GET method so the authorizer is bound to a RestApi.
    api.rest_api.root.add_method(
        "GET",
        apigw.MockIntegration(),
        authorizer=api.cognito_authorizer,
        authorization_type=apigw.AuthorizationType.COGNITO
    )

    return Template.from_stack(stack)

# ─────────────── existing 10 tests stay exactly the same ───────────────
def test_web_acl_count(template):
    template.resource_count_is("AWS::WAFv2::WebACL", 1)

def test_web_acl_scope_and_default(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"Scope": "REGIONAL", "DefaultAction": {"Allow": Match.any_value()}},
    )

def test_web_acl_visibility_config(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"VisibilityConfig": {"CloudWatchMetricsEnabled": True,
                              "SampledRequestsEnabled": True,
                              "MetricName": Match.string_like_regexp(".*-WebACL$")}},
    )

def test_managed_rule_group_present(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"Rules": Match.array_with(
            [Match.object_like(
                {"Statement": {"ManagedRuleGroupStatement":
                               {"VendorName": "AWS",
                                "Name": "AWSManagedRulesCommonRuleSet"}}})])},
    )

def test_rule_priority_and_name(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"Rules": Match.array_with(
            [Match.object_like({"Name": "AWSManagedRules", "Priority": 0})])},
    )

def test_rule_override_action_count(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"Rules": Match.array_with(
            [Match.object_like({"OverrideAction": {"Count": {}}})])},
    )

def test_rule_visibility_metric_suffix(template):
    template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {"Rules": Match.array_with(
            [Match.object_like({"VisibilityConfig":
                {"MetricName": Match.string_like_regexp(".*-WebACL-AWSManagedRules$")}})])},
    )

def test_web_acl_association_count(template):
    template.resource_count_is("AWS::WAFv2::WebACLAssociation", 1)

def test_no_block_action_present(template):
    for props in template.find_resources("AWS::WAFv2::WebACL").values():
        assert "Block" not in props["Properties"]["DefaultAction"]
