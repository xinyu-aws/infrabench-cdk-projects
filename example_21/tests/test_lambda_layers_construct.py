
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from infra.constructs.lambda_layers_construct import LambdaLayers

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = LambdaLayers(stack, "TestLambdaLayers")
    return Template.from_stack(stack)

def test_layer_properties(template):
    layer_resources = template.find_resources("AWS::Lambda::LayerVersion")
    actual_count = len(layer_resources)
    assert actual_count == 5, f"Expected 5 Lambda layers but found {actual_count}. Layer IDs: {', '.join(layer_resources.keys())}"

    # Test for source data processing layer
    template.has_resource("AWS::Lambda::LayerVersion", {
        "Properties": {
            "CompatibleArchitectures": ["x86_64"],
            "CompatibleRuntimes": ["python3.13"],
            "Description": "Lambda layer that contains libraries for source data processing from s3 files",
            "LayerName": "TestLambdaLayers-source-data-processing-layer"
        },
        "DeletionPolicy": "Delete"
    })

    # Test for psycopg2 layer
    template.has_resource("AWS::Lambda::LayerVersion", {
        "Properties": {
            "CompatibleArchitectures": ["x86_64"],
            "CompatibleRuntimes": ["python3.13"],
            "Description": "Lambda layer that contains psycopg2 library",
            "LayerName": "TestLambdaLayers-psycopg2-layer"
        },
        "DeletionPolicy": "Delete"
    })

    # Test for sqlparse layer
    template.has_resource("AWS::Lambda::LayerVersion", {
        "Properties": {
            "CompatibleArchitectures": ["x86_64"],
            "CompatibleRuntimes": ["python3.13"],
            "Description": "Lambda layer that contains sqlparse library",
            "LayerName": "TestLambdaLayers-sqlparse-layer"
        },
        "DeletionPolicy": "Delete"
    })

    # Test for requests layer
    template.has_resource("AWS::Lambda::LayerVersion", {
        "Properties": {
            "CompatibleArchitectures": ["x86_64"],
            "CompatibleRuntimes": ["python3.13"],
            "Description": "Lambda layer that contains aws requests library for oss",
            "LayerName": "TestLambdaLayers-requests-layer"
        },
        "DeletionPolicy": "Delete"
    })

    # Test for boto3 layer
    template.has_resource("AWS::Lambda::LayerVersion", {
        "Properties": {
            "CompatibleArchitectures": ["x86_64"],
            "CompatibleRuntimes": ["python3.13"],
            "Description": "Lambda layer that contains latest boto3 version",
            "LayerName": "TestLambdaLayers-boto3-layer"
        },
        "DeletionPolicy": "Delete"
    })