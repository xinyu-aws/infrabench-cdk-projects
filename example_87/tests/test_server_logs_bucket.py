import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.infrab_buckets import ServerAccessLogsBucket

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ServerAccessLogsBucket(
        stack,
        "TestBucket",
        stack_name="test-stack"
    )
    return Template.from_stack(stack)

def test_bucket_configuration(template):
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {
                        "ServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "AES256"
                        }
                    }
                ]
            },
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True
            }
        }
    )

def test_bucket_logging_policy(template):
    template.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with([
                    Match.object_like({
                        "Action": "s3:PutObject",
                        "Principal": {
                            "Service": Match.array_with([
                                "delivery.logs.amazonaws.com",
                                "logging.s3.amazonaws.com"
                            ])
                        }
                    })
                ])
            }
        }
    )