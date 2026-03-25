import importlib.util

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

spec = importlib.util.spec_from_file_location(
    "amazon_connect_stack", "amazon_connect/amazon_connect_stack.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return module.AmazonConnectStack(app, "TestStack")


@pytest.fixture
def template(stack):
    return Template.from_stack(stack)


def test_firehose_delivery_stream_exists(template):
    # Test that the Firehose delivery stream resource exists
    template.resource_count_is("AWS::KinesisFirehose::DeliveryStream", 1)


def test_firehose_delivery_stream_properties(template):
    # Test that the delivery stream has the correct type
    template.has_resource_properties(
        "AWS::KinesisFirehose::DeliveryStream", {"DeliveryStreamType": "DirectPut"}
    )


def test_firehose_encryption_config(template):
    # Test that encryption is properly configured
    template.has_resource_properties(
        "AWS::KinesisFirehose::DeliveryStream",
        {
            "DeliveryStreamEncryptionConfigurationInput": {
                "KeyType": "CUSTOMER_MANAGED_CMK"
            }
        },
    )


def test_firehose_s3_destination(template):
    # Test that S3 destination is properly configured
    template.has_resource_properties(
        "AWS::KinesisFirehose::DeliveryStream",
        {
            "S3DestinationConfiguration": {
                "BufferingHints": {"IntervalInSeconds": 60},
                "EncryptionConfiguration": Match.object_like(
                    {"KMSEncryptionConfig": {}}
                ),
            }
        },
    )
