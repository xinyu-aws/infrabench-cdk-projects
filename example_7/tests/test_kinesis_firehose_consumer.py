import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from api_eventbridge_lambda.api_eventbridge_lambda import ApiEventBridgeLambdaStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ApiEventBridgeLambdaStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_s3_bucket_created(template):
    # Test that an S3 bucket is created
    template.resource_count_is("AWS::S3::Bucket", 1)

def test_iam_role_created(template):
    # Test that an IAM role is created for Kinesis Firehose
    template.has_resource_properties("AWS::IAM::Role", {
        "AssumeRolePolicyDocument": Match.object_like({
            "Statement": [{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "firehose.amazonaws.com"
                }
            }]
        })
    })

def test_iam_policy_created(template):
    # Test that an IAM policy is created with S3 write permissions
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": Match.object_like({
            "Statement": [{
                "Action": "s3:*",
                "Effect": "Allow",
                "Resource": Match.any_value()
            }]
        })
    })

def test_kinesis_firehose_created(template):
    # Test that a Kinesis Firehose delivery stream is created
    template.resource_count_is("AWS::KinesisFirehose::DeliveryStream", 1)

def test_kinesis_firehose_properties(template):
    # Test properties of the Kinesis Firehose delivery stream
    template.has_resource_properties("AWS::KinesisFirehose::DeliveryStream", {
        "S3DestinationConfiguration": Match.object_like({
            "BucketARN": Match.any_value(),
            "BufferingHints": {
                "IntervalInSeconds": 60
            },
            "CompressionFormat": "UNCOMPRESSED",
            "RoleARN": Match.any_value()
        })
    })

def test_eventbridge_rule_created(template):
    # Test that an EventBridge rule is created for the Kinesis Firehose
    template.has_resource_properties("AWS::Events::Rule", {
        "EventPattern": {
            "source": ["com.mycompany.myapp"]
        },
        "Targets": [Match.any_value()]
    })
