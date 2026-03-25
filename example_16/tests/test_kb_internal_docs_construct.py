import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.constructs.kb_internal_docs_construct import KnowledgeBaseInternalDocsConstruct
from unittest.mock import MagicMock
import aws_cdk.aws_lambda as lambda_

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def mock_layers(stack):
    mock = MagicMock()
    
    # Create actual LayerVersion objects with minimal configuration
    mock.psycopg2_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPsycopg2Layer",
        "arn:aws:lambda:us-east-1:123456789012:layer:psycopg2:1"
    )
    
    mock.source_data_processing_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockProcessingLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:processing:1"
    )
    
    mock.aws_lambda_powertools_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPowertoolsLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:powertools:1"
    )
    
    mock.requests_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockRequestsLayer",
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
    )
    return mock

@pytest.fixture
def template(stack, mock_layers):
    construct = KnowledgeBaseInternalDocsConstruct(
        stack,
        "TestKB",
        source_bucket_name="test-bucket",
        source_path="test-path",
        account_id="123456789012",
        region="us-east-1",
        oss_collection_name="test-collection",
        knowledge_base_name="test-kb",
        knowledge_base_description="Test Knowledge Base",
        embedding_model_id="test-model",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_opensearch_serverless_collection_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::Collection", {
        "Name": "test-collection",
        "Type": "VECTORSEARCH"
    })

def test_bedrock_knowledge_base_created(template):
    template.has_resource_properties("AWS::Bedrock::KnowledgeBase", {
        "Name": "test-kb",
        "KnowledgeBaseConfiguration": {
            "Type": "VECTOR",
            "VectorKnowledgeBaseConfiguration": {
                "EmbeddingModelArn": Match.any_value()
            }
        },
        "StorageConfiguration": {
            "Type": "OPENSEARCH_SERVERLESS"
        }
    })

def test_iam_role_for_knowledge_base_created(template):
    template.has_resource_properties("AWS::IAM::Role", {
        "AssumeRolePolicyDocument": {
            "Statement": [{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "bedrock.amazonaws.com"
                }
            }]
        }
    })