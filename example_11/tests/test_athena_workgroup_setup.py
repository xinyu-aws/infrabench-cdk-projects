import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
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

def test_athena_workgroup_created(template):
    template.has_resource_properties("AWS::Athena::WorkGroup", {
        "Name": "log-auditing",
        "WorkGroupConfiguration": {
            "ResultConfiguration": {
                "OutputLocation": {
                    "Fn::Join": Match.array_with([
                        "",
                        Match.array_with([
                            "s3://",
                            Match.object_like({"Ref": Match.string_like_regexp("queryoutputbucket.*")})
                        ])
                    ])
                },
                "EncryptionConfiguration": {
                    "EncryptionOption": "SSE_S3"
                }
            }
        }
    })

