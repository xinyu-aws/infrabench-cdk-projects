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
        source_path="test/path",
        account_id="123456789012",
        region="us-east-1",
        oss_collection_name="test-collection",
        knowledge_base_name="test-kb",
        knowledge_base_description="Test KB",
        embedding_model_id="test-model",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_no_bucket_creation(template):
    # Verify that no new bucket is being created
    # (since we're using from_bucket_name to reference an existing bucket)
    template.resource_count_is("AWS::S3::Bucket", 0)

def test_kb_datasource_creation(template):
    # Test if the Bedrock DataSource is created with all expected properties
    template.has_resource_properties(
        "AWS::Bedrock::DataSource",
        {
            "Name": "internal-docs-source-bucket",
            "DataSourceConfiguration": {
                "Type": "S3",
                "S3Configuration": {
                    "BucketArn": {
                        "Fn::Join": [
                            "",
                            [
                                "arn:",
                                Match.object_like({"Ref": "AWS::Partition"}),
                                Match.string_like_regexp(":s3:::test-bucket")
                            ]
                        ]
                    },
                    "InclusionPrefixes": ["test/path"]
                }
            },
            "DataDeletionPolicy": "RETAIN",
            # Check that it's linked to the correct knowledge base
            "KnowledgeBaseId": {
                "Fn::GetAtt": [
                    Match.string_like_regexp(".*KBforAgent.*"),  # Matches the KB id from existing code
                    "KnowledgeBaseId"
                ]
            }
        }
    )