import pathlib, sys, types
import aws_cdk as cdk
from aws_cdk.assertions import Template
import pytest
from aws_cdk import aws_lambda as _lambda

# ── stub aws_lambda_python_alpha so the construct can be imported ──────────
dummy_mod = types.ModuleType("aws_cdk.aws_lambda_python_alpha")

class _FakePythonFunction(_lambda.Function):
    """Light‑weight stand‑in that still produces an AWS::Lambda::Function."""
    def __init__(self, scope, id_, **kwargs):
        kwargs.setdefault("code", _lambda.Code.from_inline("def handler(event, ctx): pass"))
        kwargs.setdefault("runtime", _lambda.Runtime.PYTHON_3_12)
        kwargs.setdefault("handler", "index.handler")
        kwargs.setdefault("architecture", _lambda.Architecture.ARM_64)
        super().__init__(scope, id_, **kwargs)

dummy_mod.PythonFunction = _FakePythonFunction
sys.modules["aws_cdk.aws_lambda_python_alpha"] = dummy_mod
# ────────────────────────────────────────────────────────────────────────────

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC  = ROOT / "backend"
sys.path.append(str(SRC))

from backend.stack_constructs.lambda_constructs import PythonFunctionConstruct

# ── CDK fixtures ─────────────────────────────────────────────────────────────
@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    PythonFunctionConstruct(
        stack,
        "MyFunction",
        memory_size = 512,
        timeout     = cdk.Duration.minutes(10),
        runtime     = _lambda.Runtime.PYTHON_3_12,
        handler     = "index.handler",
        architecture = _lambda.Architecture.ARM_64,
    )
    return Template.from_stack(stack)

# ── 10 precise assertions ────────────────────────────────────────────────────
def test_single_lambda(template):
    template.resource_count_is("AWS::Lambda::Function", 1)

def test_runtime_memory_timeout_architecture(template):
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Runtime": "python3.12",
            "MemorySize": 512,
            "Timeout": 600,
            "Architectures": ["arm64"],
            "Handler": "index.handler",
        },
    )

def test_no_environment_variables(template):
    props = next(iter(template.find_resources("AWS::Lambda::Function").values()))["Properties"]
    assert "Environment" not in props  or  props["Environment"]["Variables"] == {}

def test_dead_letter_not_configured(template):
    props = next(iter(template.find_resources("AWS::Lambda::Function").values()))["Properties"]
    assert "DeadLetterConfig" not in props

def test_exactly_one_role_and_policy(template):
    template.resource_count_is("AWS::IAM::Role",   1)
    template.resource_count_is("AWS::IAM::Policy", 1)

def test_policy_only_logs_actions(template):
    policy_props = next(iter(template.find_resources("AWS::IAM::Policy").values()))["Properties"]
    stmt = policy_props["PolicyDocument"]["Statement"][0]
    assert stmt["Action"] == [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
    ]
    assert stmt["Effect"] == "Allow"
    assert isinstance(stmt["Resource"], list) and len(stmt["Resource"]) == 2

def test_no_layers_aliases_versions(template):
    for t in [
        "AWS::Lambda::LayerVersion",
        "AWS::Lambda::Alias",
        "AWS::Lambda::Version",
        "AWS::Lambda::EventInvokeConfig",
    ]:
        template.resource_count_is(t, 0)

def test_no_other_lambda_related_resources(template):
    # guard against unexpected extras
    extras = [
        "AWS::Lambda::CodeSigningConfig",
        "AWS::Lambda::Permission",
        "AWS::Lambda::Url",
    ]
    for t in extras:
        template.resource_count_is(t, 0)

def test_policy_has_cdk_nag_suppression(template):
    policy = next(iter(template.find_resources("AWS::IAM::Policy").values()))
    assert "cdk_nag" in policy["Metadata"]
