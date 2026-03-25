import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from athena_s3_glue.athena_s3_glue_stack import AthenaS3GlueStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return AthenaS3GlueStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_glue_crawler_role_created(template):
    template.has_resource_properties("AWS::IAM::Role", {
        "RoleName": "glue-crawler-role",
        "AssumeRolePolicyDocument": {
            "Statement": [{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "glue.amazonaws.com"
                }
            }]
        }
    })

def test_glue_crawler_role_has_correct_policies(template):
    template.has_resource_properties("AWS::IAM::Role", {
    "ManagedPolicyArns": Match.array_with([
        "arn:aws:iam::aws:policy/AmazonS3FullAccess"
        ])
    })

    template.has_resource_properties("AWS::IAM::Role", {
        "ManagedPolicyArns": Match.array_with([
            "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
        ])
    })

def test_glue_crawler_created(template):
    # Test basic properties
    template.has_resource_properties("AWS::Glue::Crawler", {
        "Name": "logs-crawler",
        "DatabaseName": "log-database"
    })

    # Test that both targets exist, regardless of order
    crawler_targets = template.has_resource_properties("AWS::Glue::Crawler", {
        "Targets": {
            "S3Targets": Match.array_with([
                {
                    "Path": {
                        "Fn::Join": ["", ["s3://", {"Ref": Match.string_like_regexp("logsbucket.*")}, "/products"]]
                    }
                }
            ])
        }
    })

    template.has_resource_properties("AWS::Glue::Crawler", {
        "Targets": {
            "S3Targets": Match.array_with([
                {
                    "Path": {
                        "Fn::Join": ["", ["s3://", {"Ref": Match.string_like_regexp("logsbucket.*")}, "/users"]]
                    }
                }
            ])
        }
    })
