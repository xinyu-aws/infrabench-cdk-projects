import pytest
from unittest.mock import Mock, call
from pathlib import Path
import os
import aws_cdk as cdk
from unittest.mock import ANY
import pytest
from infra.constructs.lambda_layers_construct import LambdaLayers

class PathEndsWith(str):
    def __eq__(self, other):
        return other.endswith(self)

@pytest.fixture
def app():
 return cdk.App()

@pytest.fixture
def stack(app):
 return cdk.Stack(app, "TestStack")

@pytest.fixture
def mock_create_layer(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(LambdaLayers, "_create_layer_from_asset", mock)
    return mock

def test_layer_creation_calls_num(stack, mock_create_layer):
    construct_id = "TestLambdaLayers"
    construct = LambdaLayers(stack, construct_id)
    root_path = Path(__file__).parent.parent

    assert mock_create_layer.call_count == 5, f"Expected 5 layer creations, but got {mock_create_layer.call_count}"

def test_layer_creation_calls(stack, mock_create_layer):
    construct_id = "TestLambdaLayers"
    construct = LambdaLayers(stack, construct_id)

    def assert_layer_call(path_suffix, binary=False):
        for call in mock_create_layer.call_args_list:
            args, kwargs = call
            
            # Check if called with positional arguments
            if args and path_suffix in str(args[1]):
                if binary:
                    if len(args) >= 4 and args[3] == binary:
                        return True
                    if 'binary' in kwargs and kwargs['binary'] == binary:
                        return True
                else:
                    return True

            # Check if called with keyword arguments
            if kwargs and 'path_to_layer_assets' in kwargs and path_suffix in str(kwargs['path_to_layer_assets']):
                if binary:
                    if kwargs.get('binary') == binary:
                        return True
                else:
                    return True
        
        return False

    # Test each layer
    assert assert_layer_call("assets/lambda/layers/source_data_processing"), "Source data processing layer not found"
    assert assert_layer_call("assets/lambda/layers/psycopg2", binary=True), "Psycopg2 layer not found"
    assert assert_layer_call("assets/lambda/layers/sqlparse"), "SQLParse layer not found"
    assert assert_layer_call("assets/lambda/layers/requests"), "Requests layer not found"
    assert assert_layer_call("assets/lambda/layers/boto3"), "Boto3 layer not found"

