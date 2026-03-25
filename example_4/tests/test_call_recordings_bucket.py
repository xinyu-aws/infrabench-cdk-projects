import aws_cdk as cdk
import pytest
from amazon_connect.amazon_connect_stack import AmazonConnectStack
from aws_cdk.assertions import Match, Template


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return AmazonConnectStack(app, "TestAmazonConnectStack")


@pytest.fixture
def template(stack):
    return Template.from_stack(stack)


def test_s3_bucket_security_configuration(template):
    # Test that the S3 bucket has proper security configurations
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            },
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms"}}
                ]
            },
        },
    )


def test_s3_bucket_versioning_and_logging(template):
    # Test that versioning and logging are properly configured
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "VersioningConfiguration": {"Status": "Enabled"},
            "LoggingConfiguration": Match.object_like(
                {"DestinationBucketName": Match.any_value()}
            ),
        },
    )


def test_s3_bucket_lifecycle_rules(template):
    # Test that lifecycle rules are properly configured for 2-year expiration
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "LifecycleConfiguration": {
                "Rules": [
                    {
                        "Status": "Enabled",
                        "ExpirationInDays": 730,  # 2 years
                    }
                ]
            }
        },
    )


def test_connect_storage_config_created(template):
    # Test that the S3 storage config is associated with Amazon Connect instance
    template.has_resource_properties(
        "AWS::Connect::InstanceStorageConfig",
        {
            "ResourceType": "CALL_RECORDINGS",
            "StorageType": "S3",
            "S3Config": {
                "BucketName": Match.any_value(),
                "EncryptionConfig": {
                    "EncryptionType": "KMS",
                    "KeyId": Match.any_value(),
                },
            },
        },
    )
