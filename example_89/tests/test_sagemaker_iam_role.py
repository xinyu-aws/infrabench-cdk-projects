import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template
from sagemaker_multimodel_endpoint.sagemaker_multimodel_endpoint_stack import (
    SagemakerMultimodelEndpointStack,
)


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return SagemakerMultimodelEndpointStack(app, "TestStack")


@pytest.fixture
def template(stack):
    return Template.from_stack(stack)


def test_sagemaker_role_created(template):
    template.has_resource_properties(
        "AWS::IAM::Role",
        {
            "RoleName": Match.absent(),
            "AssumeRolePolicyDocument": Match.object_like(
                {
                    "Statement": Match.array_with(
                        [
                            Match.object_like(
                                {
                                    "Action": "sts:AssumeRole",
                                    "Effect": "Allow",
                                    "Principal": {"Service": "sagemaker.amazonaws.com"},
                                }
                            )
                        ]
                    )
                }
            ),
        },
    )


def test_sagemaker_role_has_managed_policy(template):
    # Check that the SageMaker role has the AmazonSageMakerFullAccess managed policy attachment
    template.has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": {
                "Statement": [
                    {
                        "Action": "sts:AssumeRole",
                        "Effect": "Allow",
                        "Principal": {"Service": "sagemaker.amazonaws.com"},
                    }
                ],
                "Version": "2012-10-17",
            },
            "ManagedPolicyArns": [
                {
                    "Fn::Join": [
                        "",
                        [
                            "arn:",
                            {"Ref": "AWS::Partition"},
                            ":iam::aws:policy/AmazonSageMakerFullAccess",
                        ],
                    ]
                }
            ],
        },
    )


def test_sagemaker_role_has_s3_permissions(template):
    # Test that the role has the required S3 permissions
    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        {
                            "Action": Match.array_with(
                                [
                                    "s3:GetObject",
                                    "s3:PutObject",
                                    "s3:DeleteObject",
                                    "s3:ListBucket",
                                ]
                            ),
                            "Effect": "Allow",
                            "Resource": "arn:aws:s3:::*",
                        }
                    ]
                )
            },
        },
    )
