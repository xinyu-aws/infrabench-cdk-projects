import inspect
import aws_cdk as cdk
from aws_cdk.assertions import Template
import pytest
from infra.infrab_layers import InfraBenchLambdaLayers

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = InfraBenchLambdaLayers(
        stack,
        "TestLayers",
        stack_name="test-stack",
        architecture=cdk.aws_lambda.Architecture.X86_64,
        python_runtime=cdk.aws_lambda.Runtime.PYTHON_3_12
    )
    return Template.from_stack(stack)

def test_layer_bundling_configuration(template):
    template.has_resource_properties(
        "AWS::Lambda::LayerVersion",
        {
            "CompatibleRuntimes": ["python3.12"],
            "CompatibleArchitectures": ["x86_64"]
        }
    )

def test_layer_creation_implementation():
    """Test that the layer creation method meets the requirements"""
    source_code = inspect.getsource(InfraBenchLambdaLayers)
    
    # Check Docker bundling configuration - more flexible matching
    bundling_requirements = [
        "requirements.txt",
        "/asset-output/python",
        "pip",
        "--no-cache-dir",
    ]
    for req in bundling_requirements:
        assert req in source_code, f"Docker bundling not configured with required elements, no {req}"
    assert "compatible_runtimes=[self._runtime]" in source_code, "Runtime compatibility not configured"
    assert "compatible_architectures=[self._architecture]" in source_code, "Architecture compatibility not configured"