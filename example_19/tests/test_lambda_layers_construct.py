import aws_cdk as cdk
from unittest.mock import patch, MagicMock
from aws_cdk.assertions import Template, Match
import pytest
import importlib
from pathlib import Path

lambda_layers_construct = importlib.import_module("infra.constructs.lambda_layers_construct")
LambdaLayers = getattr(lambda_layers_construct, "LambdaLayers")

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

def test_layer_creation_code_check():
    # Read the construct file
    current_dir = Path(__file__).parent
    construct_path = current_dir.parent / "infra" / "constructs" / "lambda_layers_construct.py"
    with open(construct_path, "r") as file:
        code_content = file.read()
    
    # Check for the presence of pip install requirements.txt
    assert "pip" in code_content and 'install' in code_content and "requirements.txt" in code_content, \
        "pip install requirements.txt not found in the code"
    
    # Check for BundlingOptions and DockerImage
    assert "BundlingOptions(" in code_content or "BundlingOptions.", "BundlingOptions not found in the code"
    assert "DockerImage(" in code_content or "DockerImage.", "DockerImage not found in the code"
    assert "binary" in code_content, "binary not found in the code for psycopg2"

@pytest.fixture
def template(stack):
    construct = LambdaLayers(stack, "TestLambdaLayers")
    return Template.from_stack(stack)

def test_layer_creation(template):
    # Check total new number of layers
    layer_resources = template.find_resources("AWS::Lambda::LayerVersion")
    actual_count = len(layer_resources)
    assert actual_count == 5, f"Expected 5 new created Lambda layers but found {actual_count}. Layer IDs: {', '.join(layer_resources.keys())}"

    # Check each layer has correct runtimes and architectures
    for layer_id, layer_props in layer_resources.items():
        properties = layer_props.get("Properties", {})
        
        # Check runtimes
        runtimes = properties.get("CompatibleRuntimes", [])
        assert runtimes == ["python3.13"], f"Layer {layer_id} has incorrect runtimes: {runtimes}"
        
        # Check architectures
        architectures = properties.get("CompatibleArchitectures", [])
        assert architectures == ["x86_64"], f"Layer {layer_id} has incorrect architectures: {architectures}"


