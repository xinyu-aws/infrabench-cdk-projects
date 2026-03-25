
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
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
        knowledge_base_description="Test KB Description",
        embedding_model_id="test-model-id",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_knowledge_base_created(template):
    # Find and print all Bedrock KnowledgeBase resources
    kb_resources = template.find_resources("AWS::Bedrock::KnowledgeBase")
    print("\n=== Knowledge Base Resources ===")
    for kb_id, kb in kb_resources.items():
        print(f"\nKnowledge Base ID: {kb_id}")
        print(json.dumps(kb, indent=2))

    template.has_resource_properties("AWS::Bedrock::KnowledgeBase", {
        "Name": "test-kb",
        "Description": "Test KB Description",
        "KnowledgeBaseConfiguration": {
            "Type": "VECTOR",
            "VectorKnowledgeBaseConfiguration": {
                "EmbeddingModelArn": Match.object_like({
                    "Fn::Join": [
                        "",
                        [
                            "arn:",
                            Match.object_like({"Ref": "AWS::Partition"}),
                            ":bedrock:",
                            Match.object_like({"Ref": "AWS::Region"}),
                            "::foundation-model/test-model-id"
                        ]
                    ]
                })
            }
        },
        "StorageConfiguration": {
            "Type": "OPENSEARCH_SERVERLESS",
            "OpensearchServerlessConfiguration": {
                "CollectionArn": Match.object_like({
                    "Fn::GetAtt": [
                        Match.string_like_regexp("TestKBAgentCollection.*"),  # Using regex pattern
                        "Arn"
                    ]
                }),
                "VectorIndexName": "bedrock-knowledge-base-default-index",
                "FieldMapping": {
                    "MetadataField": "AMAZON_BEDROCK_METADATA",
                    "TextField": "AMAZON_BEDROCK_TEXT_CHUNK",
                    "VectorField": "bedrock-knowledge-base-default-vector"
                }
            }
        }
    })

def test_role_arn_set(template):
    template.has_resource_properties("AWS::Bedrock::KnowledgeBase", {
        "RoleArn": Match.object_like({
                    "Fn::GetAtt": [
                        Match.string_like_regexp("TestKBAgentKBRole.*"),  # Using regex pattern
                        "Arn"
                    ]})
    })
